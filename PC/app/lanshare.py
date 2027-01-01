# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import base64
import ipaddress
import json
import os
import re
import secrets
import socket
import struct
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal

from . import __version__
from .store import Store

PORT = 33222
MAX_FRAME = 12 * 1024 * 1024
MAX_IMAGE = 10 * 1024 * 1024
_PAIR_TIMEOUT = 60.0
_UPLOAD_TIMEOUT = 30.0

_RFC1918 = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)

def is_lan_ip(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in net for net in _RFC1918)

def local_private_ips() -> List[str]:
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = str(info[4][0])
            if is_lan_ip(ip):
                ips.add(ip)
    except Exception:
        pass
    for target in ("8.8.8.8", "192.168.1.1", "10.0.0.1", "172.16.0.1"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.2)
            s.connect((target, 9))
            ip = str(s.getsockname()[0])
            s.close()
            if is_lan_ip(ip):
                ips.add(ip)
        except Exception:
            pass
    return sorted(ips)

def _recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("连接已关闭")
        buf.extend(chunk)
    return bytes(buf)

def read_frame(conn: socket.socket) -> Optional[Dict[str, Any]]:
    try:
        head = _recv_exact(conn, 4)
        size = struct.unpack(">I", head)[0]
        if size <= 0 or size > MAX_FRAME:
            return None
        body = _recv_exact(conn, size)
        obj = json.loads(body.decode("utf-8"))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None

def write_frame(conn: socket.socket, obj: Dict[str, Any]) -> None:
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    conn.sendall(struct.pack(">I", len(data)) + data)

def _safe_name(name: str, default: str = "image.jpg") -> str:
    base = os.path.basename((name or "").replace("\\", "/")).strip()
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base)
    base = base.strip(". ")
    return base[:120] or default

def _safe_batch(batch: str) -> str:
    b = re.sub(r"[^A-Za-z0-9_-]", "", batch or "")[:48]
    return b or secrets.token_hex(4)

class LanShare(QObject):

    pair_requested = pyqtSignal(object)
    upload_requested = pyqtSignal(object)

    def __init__(
        self,
        store: Store,
        port: int = PORT,
        ips: Optional[List[str]] = None,
        allow_loopback: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.store = store
        self.port = int(port)
        self._ips = list(ips) if ips is not None else None
        self._allow_loopback = allow_loopback
        self._stop = threading.Event()
        self._started = False
        self._socks: List[socket.socket] = []
        self._threads: List[threading.Thread] = []

        self.device_path = store.root / "pc_device.json"
        self.trusted_path = store.root / "phone_devices.json"
        self.uploads_dir = store.root / "phone_uploads"
        self.device_id, self.device_name = self._load_device()
        self._trusted: Dict[str, Dict[str, Any]] = self._load_trusted()

    def _load_device(self):
        try:
            with open(str(self.device_path), "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and d.get("id"):
                return str(d["id"]), str(d.get("name") or socket.gethostname())
        except Exception:
            pass
        dev = {"id": secrets.token_hex(8), "name": socket.gethostname() or "电脑"}
        try:
            self.device_path.parent.mkdir(parents=True, exist_ok=True)
            with open(str(self.device_path), "w", encoding="utf-8") as f:
                json.dump(dev, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return dev["id"], dev["name"]

    def _load_trusted(self) -> Dict[str, Dict[str, Any]]:
        try:
            with open(str(self.trusted_path), "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return {str(k): v for k, v in d.items() if isinstance(v, dict)}
        except Exception:
            pass
        return {}

    def _save_trusted(self) -> None:
        try:
            tmp = self.trusted_path.with_name(self.trusted_path.name + ".tmp")
            with open(str(tmp), "w", encoding="utf-8") as f:
                json.dump(self._trusted, f, ensure_ascii=False, indent=2)
            os.replace(str(tmp), str(self.trusted_path))
        except Exception:
            pass

    def _allowed(self, ip: str) -> bool:
        if ip == "::1" or ip.startswith("127."):
            return True
        return is_lan_ip(ip)

    def _bound_ips(self) -> List[str]:
        if self._ips is not None:
            return [ip for ip in self._ips if ip]
        return local_private_ips()

    def start(self) -> bool:
        if self._started:
            return True
        self._started = True
        self._stop.clear()
        self._start_udp()
        for ip in self._bound_ips():
            self._start_tcp(ip)
        return bool(self._socks)

    def stop(self) -> None:
        self._stop.set()
        for s in self._socks:
            try:
                s.close()
            except Exception:
                pass
        self._socks = []
        self._started = False

    def is_running(self) -> bool:
        return self._started and bool(self._socks)

    def _start_udp(self) -> None:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            except Exception:
                pass
            s.bind(("0.0.0.0", self.port))
            s.settimeout(0.4)
        except Exception:
            return
        self._socks.append(s)
        t = threading.Thread(target=self._udp_loop, args=(s,), daemon=True)
        t.start()
        self._threads.append(t)

    def _start_tcp(self, ip: str) -> None:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((ip, self.port))
            s.listen(16)
            s.settimeout(0.4)
        except Exception:
            return
        self._socks.append(s)
        t = threading.Thread(target=self._tcp_loop, args=(s,), daemon=True)
        t.start()
        self._threads.append(t)

    def _udp_loop(self, s: socket.socket) -> None:
        while not self._stop.is_set():
            try:
                data, addr = s.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            if not self._allowed(addr[0]):
                continue
            try:
                obj = json.loads(data.decode("utf-8", errors="replace"))
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            dev_id = str(obj.get("id") or "")
            if not dev_id or dev_id == self.device_id:
                continue
            t = obj.get("t")
            if t not in (None, "", "discover"):
                continue
            reply = {
                "t": "discover",
                "id": self.device_id,
                "name": self.device_name,
                "ver": __version__,
                "port": self.port,
                "role": "pc",
            }
            try:
                s.sendto(json.dumps(reply, ensure_ascii=False).encode("utf-8"), addr)
            except OSError:
                pass

    def _tcp_loop(self, srv: socket.socket) -> None:
        while not self._stop.is_set():
            try:
                conn, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            t = threading.Thread(target=self._handle, args=(conn, addr), daemon=True)
            t.start()
            self._threads.append(t)

    def _handle(self, conn: socket.socket, addr) -> None:
        try:
            conn.settimeout(15.0)
            req = read_frame(conn)
            if req is None:
                return
            resp = self._dispatch(req, str(addr[0]))
            if resp is not None:
                write_frame(conn, resp)
        except Exception:
            pass
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def _auth(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        dev_id = str(req.get("id") or "")
        token = str(req.get("token") or "")
        info = self._trusted.get(dev_id)
        if not dev_id or not info or not token or str(info.get("token") or "") != token:
            return None
        return info

    def _dispatch(self, req: Dict[str, Any], peer: str) -> Optional[Dict[str, Any]]:
        t = str(req.get("t") or "")
        if t == "pair":
            return self._do_pair(req, peer)
        if t == "upload":
            return self._do_upload(req)
        if t == "results":
            return self._do_results(req)
        if t == "image":
            return self._do_image(req)
        return {"t": "err", "msg": "未知请求"}

    def _do_pair(self, req: Dict[str, Any], peer: str) -> Dict[str, Any]:
        dev_id = str(req.get("id") or "")
        if not dev_id:
            return {"t": "pair_deny"}
        payload = {
            "req": req,
            "addr": peer,
            "allow": None,
            "event": threading.Event(),
        }
        self.pair_requested.emit(payload)
        payload["event"].wait(_PAIR_TIMEOUT)
        if not payload.get("allow"):
            return {"t": "pair_deny"}
        token = secrets.token_hex(16)
        paired_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._trusted[dev_id] = {
            "name": str(req.get("name") or ""),
            "ver": str(req.get("ver") or ""),
            "token": token,
            "paired_at": paired_at,
        }
        self._save_trusted()
        return {
            "t": "pair_ok",
            "token": token,
            "id": self.device_id,
            "name": self.device_name,
            "ver": __version__,
            "paired_at": paired_at,
        }

    def answer_pair(self, payload: Dict[str, Any], allow: bool) -> None:
        payload["allow"] = bool(allow)
        try:
            payload["event"].set()
        except Exception:
            pass

    def _do_upload(self, req: Dict[str, Any]) -> Dict[str, Any]:
        req_id = str(req.get("req") or "")
        if self._auth(req) is None:
            return {"t": "err", "req": req_id, "msg": "未配对"}
        name = _safe_name(str(req.get("name") or ""))
        batch = _safe_batch(str(req.get("batch") or ""))
        data_b64 = req.get("data")
        if not isinstance(data_b64, str) or not data_b64:
            return {"t": "err", "req": req_id, "msg": "没有图片数据"}
        try:
            raw = base64.b64decode(data_b64)
        except Exception:
            return {"t": "err", "req": req_id, "msg": "图片数据无法解码"}
        if not raw or len(raw) > MAX_IMAGE:
            return {"t": "err", "req": req_id, "msg": "图片为空或过大"}
        folder = self.uploads_dir / batch
        try:
            folder.mkdir(parents=True, exist_ok=True)
            dst = folder / name
            tmp = folder / (name + ".part")
            with open(str(tmp), "wb") as f:
                f.write(raw)
            os.replace(str(tmp), str(dst))
        except Exception as e:
            return {"t": "err", "req": req_id, "msg": "保存失败：" + str(e)}
        payload = {
            "req": req,
            "batch": batch,
            "name": name,
            "note": str(req.get("note") or ""),
            "recheck": bool(req.get("recheck")),
            "path": str(dst),
            "result": {},
            "event": threading.Event(),
        }
        self.upload_requested.emit(payload)
        payload["event"].wait(_UPLOAD_TIMEOUT)
        r = payload.get("result") or {}
        if r.get("task_id"):
            return {"t": "upload_ok", "req": req_id, "task_id": str(r["task_id"]), "name": name}
        return {"t": "err", "req": req_id, "msg": str(r.get("msg") or "上传未被处理")}

    def answer_upload(self, payload: Dict[str, Any], result: Dict[str, Any]) -> None:
        payload["result"] = result or {}
        try:
            payload["event"].set()
        except Exception:
            pass

    def _do_results(self, req: Dict[str, Any]) -> Dict[str, Any]:
        if self._auth(req) is None:
            return {"t": "err", "msg": "未配对"}
        tasks = req.get("tasks") or []
        if not isinstance(tasks, list):
            tasks = []
        results: Dict[str, Any] = {}
        for tid in tasks[:300]:
            tid = str(tid)
            if not tid:
                continue
            results[tid] = self.store.read_result(tid)
        if req.get("since") is None:
            return {"t": "results_ok", "results": results, "total": 0, "progress": []}
        path = self.store.progress_path()
        lines: List[str] = []
        try:
            if path.exists():
                with open(str(path), "r", encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
        except Exception:
            lines = []
        total = len(lines)
        try:
            since = int(req.get("since") or 0)
        except (TypeError, ValueError):
            since = 0
        if since < 0 or since > total:
            since = 0
        entries: List[Dict[str, Any]] = []
        for line in lines[since:]:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                entries.append(obj)
        return {"t": "results_ok", "results": results, "total": total, "progress": entries}

    def _find_image(self, raw: str) -> str:
        name = os.path.basename((raw or "").replace("\\", "/"))
        if not name:
            return ""
        root = self.store.root.resolve()
        candidates: List[Path] = []
        if os.path.isabs(raw):
            p = Path(raw)
            try:
                p.resolve().relative_to(root)
                candidates.append(p)
            except Exception:
                pass
        for folder in (
            self.store.images_dir(),
            self.store.logs_dir,
            self.store.archive_dir,
            self.store.pending_dir,
            self.store.root,
            self.uploads_dir,
        ):
            candidates.append(folder / name)
        for p in candidates:
            try:
                if p.is_file():
                    return str(p)
            except Exception:
                continue
        for folder in (self.store.images_dir(), self.store.archive_dir, self.uploads_dir):
            try:
                for p in folder.rglob(name):
                    if p.is_file():
                        return str(p)
            except Exception:
                continue
        return ""

    def _do_image(self, req: Dict[str, Any]) -> Dict[str, Any]:
        if self._auth(req) is None:
            return {"t": "err", "msg": "未配对"}
        name = str(req.get("name") or "")
        found = self._find_image(name)
        if not found:
            return {"t": "err", "msg": "图片不存在"}
        try:
            if os.path.getsize(found) > MAX_IMAGE:
                return {"t": "err", "msg": "图片过大"}
            with open(found, "rb") as f:
                raw = f.read()
        except Exception:
            return {"t": "err", "msg": "图片无法读取"}
        return {
            "t": "image_ok",
            "name": os.path.basename(found),
            "data": base64.b64encode(raw).decode("ascii"),
        }

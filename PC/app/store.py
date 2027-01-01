# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from . import APP_ID

def data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / APP_ID
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_ID
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_ID

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(str(tmp), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(str(tmp), str(path))

class Store:

    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root else data_dir()
        self.exchange = self.root / "exchange"
        self.pending_dir = self.exchange / "pending"
        self.done_dir = self.exchange / "done"
        self.archive_dir = self.exchange / "archive"
        self.logs_dir = self.exchange / "logs"
        self.pending_dir.mkdir(parents=True, exist_ok=True)
        self.done_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / "state.json"
        self.state: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        try:
            with open(str(self.state_path), "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return {}

    def save(self) -> None:
        _write_json(self.state_path, self.state)

    def create_task(self, image_path: str, note: str) -> Dict[str, Any]:
        src = Path(image_path)
        now = datetime.now()
        task_id = now.strftime("%Y%m%d-%H%M%S-") + os.urandom(2).hex()
        ext = src.suffix.lower() or ".png"

        img_copy = self.pending_dir / ("task_%s%s" % (task_id, ext))
        shutil.copyfile(str(src), str(img_copy))

        task = {
            "task_id": task_id,
            "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "image_path": str(img_copy),
            "image_name": src.name,
            "note": note,
        }
        _write_json(self.pending_dir / ("task_%s.json" % task_id), task)
        return task

    def find_task_image(self, task_id: str) -> Optional[Path]:
        if not task_id:
            return None
        for folder in (self.pending_dir, self.archive_dir):
            try:
                for p in folder.glob("task_%s.*" % task_id):
                    if p.suffix.lower() != ".json":
                        return p
            except Exception:
                pass
        return None

    def archive_task(self, task_id: str) -> bool:
        if not task_id:
            return False
        moved = False
        try:
            files = list(self.pending_dir.glob("task_%s.*" % task_id))
        except Exception:
            return False
        for p in files:
            try:
                self.archive_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), str(self.archive_dir / p.name))
                moved = True
            except Exception:
                pass
        return moved

    def progress_path(self) -> Path:
        return self.logs_dir / "progress.jsonl"

    def images_dir(self) -> Path:
        return self.logs_dir / "images"

    def last_progress_file(self) -> str:
        p = self.progress_path()
        if not p.exists():
            return ""
        try:
            size = p.stat().st_size
            with open(str(p), "rb") as f:
                f.seek(max(0, size - 16384))
                data = f.read().decode("utf-8", errors="replace")
            for ln in reversed(data.splitlines()):
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    e = json.loads(ln)
                except Exception:
                    continue
                if isinstance(e, dict) and e.get("file"):
                    return str(e.get("file") or "").strip()
        except Exception:
            pass
        return ""

    def archive_progress(self) -> bool:
        p = self.progress_path()
        if not p.exists():
            return False
        try:
            self.archive_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            dst = self.archive_dir / ("progress_%s.jsonl" % stamp)
            n = 1
            while dst.exists():
                dst = self.archive_dir / ("progress_%s_%d.jsonl" % (stamp, n))
                n += 1
            shutil.move(str(p), str(dst))
            return True
        except Exception:
            return False

    def result_path(self, task_id: str) -> Path:
        return self.done_dir / ("result_%s.json" % task_id)

    def read_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        if not task_id:
            return None
        p = self.result_path(task_id)
        if not p.exists():
            return None
        try:
            with open(str(p), "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            return None
        return None

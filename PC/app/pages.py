# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from . import __version__, theme
from .process_view import ProcessDialog
from .zoom_view import PhotoZoomWindow
from .store import Store
from .widgets import Card, ImageCanvas, InfoDot, Page, hline, label, normalize_marks

POLL_MS = 1200

def parse_result(res: Dict[str, Any], img_w: float = 0.0, img_h: float = 0.0) -> Dict[str, Any]:
    if not isinstance(res, dict):
        return {"summary": "", "marks": [], "done": True}
    summary = res.get("summary")
    if not summary:
        summary = res.get("comment") or res.get("overall") or ""
    summary = str(summary).strip()
    raw_marks = res.get("marks")
    if raw_marks is None:
        raw_marks = res.get("annotations")
    marks = normalize_marks(raw_marks, img_w, img_h)
    done_val = res.get("done")
    if done_val is None:
        st = str(res.get("status") or "").strip().lower()
        done = st not in ("partial", "in_progress", "批改中")
    elif isinstance(done_val, str):
        done = done_val.strip().lower() not in ("false", "0", "no", "partial")
    else:
        done = bool(done_val)
    return {"summary": summary, "marks": marks, "done": done}

class GradePage(Page):
    toast_requested = pyqtSignal(str)
    about_requested = pyqtSignal()

    def __init__(self, store: Store, parent=None):
        super().__init__(
            "批改",
            "交换目录：%s\n"
            "点击发送后，程序在待批改目录生成 task_任务号.json（含 task_id、image_path、note，同目录有图片副本）；"
            "AI 把结果写到已批改目录的 result_任务号.json：summary 为总评语；结果可逐题更新，"
            "done 为 false 表示还在批改中、true 或缺省表示完成；"
            "marks 每项含 type（tick 对、cross 错、unclear 看不清、unanswered 未作答）、x、y（用户答案所在位置的中心，"
            "按图片宽高 0 到 1 归一化，原点在左上角；钩叉会挪到答案右侧紧挨答案绘制，不遮住答案）、"
            "question（原题目）、correct_answer（正确答案）、user_answer（用户答案），"
            "可选 size（标记宽度占图片短边的比例，默认 0.06）与 note（解析或评语："
            "错误题直接显示在下方，正确题不重复显示，看不清 / 未作答的说明收进旁边的 ⓘ 图标）。"
            "看不清的题目 type 用 unclear，图片上画黄色问号并计入上方「看不清」提示；"
            "未作答的题目 type 用 unanswered，同样画黄色问号、标「未作答」，不触发看不清提示；"
            "程序提示在备注区写下正确答案后重新发送，AI 重新批改该题并重新输出完整结果，等待期间保留当前批改结果。"
            "AI 边批改边把深度思考（think）、步骤说明（text）与中间图片（image）按批改顺序追加到"
            "logs 子目录的 progress.jsonl（全局一份，过程图片放 logs/images/），"
            "点结果卡片右上角「批改过程」查看所有照片的完整过程。"
            "备注整批共用一份，写一次即可；多张图片还有待发时，按钮显示「发送给 AI（还有 N 张）」，"
            "点一次把所有待发图片一起发送、一起批改。" % store.exchange,
            parent,
        )
        self.store = store
        self._items: List[Dict[str, Any]] = []
        self._index = 0
        self._process_dlg = None
        self._zoom_win = None
        self._view_path = ""
        self._phone_batch = ""

        ver = QPushButton("v" + __version__)
        ver.setObjectName("LinkBtn")
        ver.setCursor(Qt.PointingHandCursor)
        ver.setStyleSheet("color:#A7B1C2;font-size:11px;")
        ver.setToolTip("关于")
        ver.clicked.connect(self.about_requested.emit)
        self.head_right.addWidget(ver)

        btn_about = QPushButton("关于")
        btn_about.setObjectName("LinkBtn")
        btn_about.setCursor(Qt.PointingHandCursor)
        btn_about.setStyleSheet("font-size:12px;color:%s;" % theme.MUTED)
        btn_about.clicked.connect(self.about_requested.emit)
        self.head_right.addWidget(btn_about)

        left_card = Card(padding=12, spacing=8)
        left_card.setMinimumWidth(400)
        left_head = QHBoxLayout()
        left_head.setSpacing(8)
        self.img_name = label("未选择图片", size=12, color=theme.MUTED)
        self.img_name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        left_head.addWidget(self.img_name, 1)
        self.lbl_doing = label("", size=12, color=theme.MUTED)
        self.lbl_doing.setMaximumWidth(220)
        self.lbl_doing.setVisible(False)
        left_head.addWidget(self.lbl_doing, 0)
        self.btn_jump = QPushButton("跳转")
        self.btn_jump.setObjectName("LinkBtn")
        self.btn_jump.setCursor(Qt.PointingHandCursor)
        self.btn_jump.setStyleSheet("font-size:12px;")
        self.btn_jump.setToolTip("跳转到正在批改的照片")
        self.btn_jump.setVisible(False)
        self.btn_jump.clicked.connect(self._jump_to_doing)
        left_head.addWidget(self.btn_jump, 0)
        self.lbl_index = label("", size=12, color=theme.MUTED)
        left_head.addWidget(self.lbl_index, 0)
        self.btn_prev = QPushButton("上一张")
        self.btn_prev.setObjectName("LinkBtn")
        self.btn_prev.setCursor(Qt.PointingHandCursor)
        self.btn_prev.setStyleSheet("font-size:12px;")
        self.btn_prev.clicked.connect(lambda: self._step(-1))
        left_head.addWidget(self.btn_prev, 0)
        self.btn_next = QPushButton("下一张")
        self.btn_next.setObjectName("LinkBtn")
        self.btn_next.setCursor(Qt.PointingHandCursor)
        self.btn_next.setStyleSheet("font-size:12px;")
        self.btn_next.clicked.connect(lambda: self._step(1))
        left_head.addWidget(self.btn_next, 0)
        left_card.body().addLayout(left_head)
        left_card.add(hline())
        self.canvas = ImageCanvas()
        self.canvas.clicked.connect(self._open_zoom)
        left_card.body().addWidget(self.canvas, 1)

        res_card = Card()
        res_card.setMinimumWidth(280)
        res_title_row = QHBoxLayout()
        res_title_row.setSpacing(6)
        res_title_row.addWidget(label("批改结果", "CardTitle"))
        res_title_row.addStretch(1)
        self.btn_process = QPushButton("批改过程")
        self.btn_process.setObjectName("LinkBtn")
        self.btn_process.setCursor(Qt.PointingHandCursor)
        self.btn_process.setStyleSheet("font-size:12px;")
        self.btn_process.clicked.connect(self._open_process)
        res_title_row.addWidget(self.btn_process)
        res_card.body().addLayout(res_title_row)

        self.res_scroll = QScrollArea()
        self.res_scroll.setWidgetResizable(True)
        self.res_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.res_scroll.setFrameShape(QScrollArea.NoFrame)
        self.res_scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.res_scroll.setMinimumHeight(120)
        res_body = QWidget()
        res_body.setObjectName("ScrollBody")
        self.result_box = QVBoxLayout(res_body)
        self.result_box.setContentsMargins(0, 0, 6, 2)
        self.result_box.setSpacing(10)
        self.res_scroll.setWidget(res_body)
        res_card.body().addWidget(self.res_scroll, 1)

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(10)
        self.splitter.addWidget(left_card)
        self.splitter.addWidget(res_card)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([720, 390])
        self.splitter.splitterMoved.connect(self._on_splitter_moved)
        self.vbox.addWidget(self.splitter, 1)

        note_card = Card(padding=16, spacing=10)
        note_card.add(label("备注", "CardTitle"))
        note_row = QHBoxLayout()
        note_row.setSpacing(12)

        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText("写下需要 AI 注意的地方")
        self.note_edit.setFixedHeight(74)
        note_row.addWidget(self.note_edit, 1)

        act_col = QVBoxLayout()
        act_col.setSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_pick = QPushButton("选择图片")
        self.btn_pick.setObjectName("Ghost")
        self.btn_pick.setCursor(Qt.PointingHandCursor)
        self.btn_pick.setFixedHeight(36)
        self.btn_pick.setToolTip("可一次选择多张图片")
        self.btn_pick.clicked.connect(self._pick_image)
        btn_row.addWidget(self.btn_pick)

        self.btn_send = QPushButton("发送给 AI")
        self.btn_send.setObjectName("Primary")
        self.btn_send.setCursor(Qt.PointingHandCursor)
        self.btn_send.setFixedHeight(36)
        self.btn_send.setEnabled(False)
        self.btn_send.clicked.connect(self._send)
        btn_row.addWidget(self.btn_send)

        act_col.addLayout(btn_row)
        self.status_lb = label("未选择图片", size=12, color=theme.MUTED)
        act_col.addWidget(self.status_lb)
        note_row.addLayout(act_col)

        note_card.body().addLayout(note_row)
        self.vbox.addWidget(note_card)

        self._render_result_empty()
        self._update_nav()

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._persist)
        self.note_edit.textChanged.connect(lambda: self._save_timer.start(600))

        self._poll = QTimer(self)
        self._poll.timeout.connect(self._poll_result)
        self._poll.start(POLL_MS)

    def _pick_image(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择作业图片（可多选）", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if paths:
            self.set_images(paths)

    def set_images(self, paths: List[str]):
        valid = [p for p in paths if p and os.path.exists(p)]
        if not valid:
            self.toast_requested.emit("没有可打开的图片")
            return
        for old in self._items:
            tid = old.get("task_id")
            if tid:
                self.store.archive_task(str(tid))
        self.store.archive_progress()
        self._items = [
            {"path": p, "task_id": "", "result": None, "recheck": False} for p in valid
        ]
        self._index = 0
        self._show_current()
        self._persist()
        if len(valid) > 1:
            self.toast_requested.emit(
                "已选择 %d 张图片，可用「上一张」「下一张」切换" % len(valid)
            )

    def load_image(self, path: str) -> bool:
        if not path or not os.path.exists(path):
            self.toast_requested.emit("图片无法打开：" + path)
            return False
        self.set_images([path])
        return self.btn_send.isEnabled()

    def _step(self, delta: int):
        if not self._items:
            return
        new_idx = self._index + delta
        if new_idx < 0 or new_idx >= len(self._items):
            return
        self._index = new_idx
        self._show_current()
        self._persist()

    def _current_item(self) -> Optional[Dict[str, Any]]:
        if self._items and 0 <= self._index < len(self._items):
            return self._items[self._index]
        return None

    def _update_nav(self):
        n = len(self._items)
        show = n > 1
        self.lbl_index.setVisible(show)
        self.btn_prev.setVisible(show)
        self.btn_next.setVisible(show)
        if show:
            self.lbl_index.setText("%d / %d" % (self._index + 1, n))
            self.btn_prev.setEnabled(self._index > 0)
            self.btn_next.setEnabled(self._index < n - 1)
        waiting = sum(
            1
            for it in self._items
            if not it.get("task_id")
            and (it.get("path") or "")
            and os.path.exists(it["path"])
        )
        if n > 1 and waiting >= 1:
            self.btn_send.setText("发送给 AI（还有 %d 张）" % waiting)
        else:
            self.btn_send.setText("发送给 AI")
        self._update_doing()

    def _doing_index(self) -> int:
        if not self._items:
            return -1

        def unfinished(i: int) -> bool:
            it = self._items[i]
            if not it.get("task_id"):
                return False
            if it.get("recheck"):
                return True
            res = it.get("result")
            return not (isinstance(res, dict) and res.get("done", True))

        fname = ""
        try:
            fname = self.store.last_progress_file()
        except Exception:
            fname = ""
        if fname:
            base = os.path.basename(fname)
            for i, it in enumerate(self._items):
                if unfinished(i) and os.path.basename(it.get("path") or "") == base:
                    return i
        for i in range(len(self._items)):
            if unfinished(i):
                return i
        return -1

    def _update_doing(self):
        idx = self._doing_index()
        if idx < 0:
            self.lbl_doing.setVisible(False)
            self.btn_jump.setVisible(False)
            return
        name = os.path.basename(self._items[idx].get("path") or "") or "未命名"
        text = "正在批改：" + name
        self.lbl_doing.ensurePolished()
        fm = self.lbl_doing.fontMetrics()
        self.lbl_doing.setText(fm.elidedText(text, Qt.ElideMiddle, 220))
        self.lbl_doing.setToolTip(text)
        self.lbl_doing.setVisible(True)
        self.btn_jump.setVisible(len(self._items) > 1 and idx != self._index)

    def _jump_to_doing(self):
        idx = self._doing_index()
        if idx < 0:
            self._update_doing()
            return
        if idx != self._index:
            self._index = idx
            self._show_current()
            self._persist()

    def _show_current(self):
        item = self._current_item()
        if item is None:
            self._view_path = ""
            self.canvas.set_image(None)
            self.img_name.setText("未选择图片")
            self.img_name.setToolTip("")
            self.btn_send.setEnabled(False)
            self._render_result_empty()
            self.status_lb.setText("未选择图片")
            self._update_nav()
            self._sync_zoom()
            return

        path = item.get("path") or ""
        if not os.path.exists(path) and item.get("task_id"):
            p = self.store.find_task_image(item["task_id"])
            if p:
                path = str(p)
                item["path"] = path
        ok = bool(path) and os.path.exists(path) and self.canvas.set_image(path)
        if not ok:
            self.canvas.set_image(None)
        self._view_path = path if ok else ""
        self.img_name.setText("图片：" + os.path.basename(path) if path else "未选择图片")
        self.img_name.setToolTip(path)
        self.btn_send.setEnabled(bool(ok))
        self._update_nav()
        if not ok:
            self._render_result_empty()
            self.status_lb.setText("图片无法打开")
            self._sync_zoom()
            return
        self._refresh_current_result()

    def _refresh_current_result(self):
        item = self._current_item()
        if item is None:
            return
        tid = item.get("task_id") or ""
        if tid:
            raw = self.store.read_result(tid)
            if isinstance(raw, dict):
                item["result"] = parse_result(raw, *self.canvas.image_size())
                item["recheck"] = False
        res = item.get("result")
        if isinstance(res, dict):
            parsed = parse_result(res, *self.canvas.image_size())
            item["result"] = parsed
            self.canvas.set_marks(parsed["marks"])
            self._render_result(parsed)
            n = len(parsed["marks"])
            if item.get("recheck"):
                self.status_lb.setText("重新批改中")
            elif parsed.get("done", True):
                self.status_lb.setText("批改完成" if n == 0 else "完成，共 %d 处" % n)
            else:
                self.status_lb.setText("批改中，已出 %d 题" % n)
        elif item.get("task_id"):
            self.canvas.set_marks([])
            self._render_result_empty()
            self.status_lb.setText("等待批改")
        else:
            self.canvas.set_marks([])
            self._render_result_empty()
            self.status_lb.setText("未发送")
        self._sync_zoom()

    def restore(self):
        st = self.store.state
        self._archive_finished()
        sizes = st.get("split_sizes")
        if isinstance(sizes, list) and len(sizes) == 2:
            try:
                self.splitter.setSizes([max(1, int(sizes[0])), max(1, int(sizes[1]))])
            except (TypeError, ValueError):
                pass
        items: List[Dict[str, Any]] = []
        raw = st.get("images")
        if isinstance(raw, list):
            for it in raw:
                if not isinstance(it, dict):
                    continue
                path = str(it.get("path") or "")
                if not path:
                    continue
                items.append({
                    "path": path,
                    "task_id": str(it.get("task_id") or ""),
                    "result": it.get("result") if isinstance(it.get("result"), dict) else None,
                    "recheck": bool(it.get("recheck")),
                })
        elif st.get("image_path"):
            path = str(st.get("image_path") or "")
            tid = str(st.get("task_id") or "")
            if not os.path.exists(path) and tid:
                p = self.store.find_task_image(tid)
                if p:
                    path = str(p)
            if path:
                items.append({
                    "path": path,
                    "task_id": tid,
                    "result": st.get("result") if isinstance(st.get("result"), dict) else None,
                    "recheck": False,
                })
        note_text = st.get("note")
        if not isinstance(note_text, str):
            note_text = ""
            raw2 = st.get("images")
            if isinstance(raw2, list):
                for it in raw2:
                    if isinstance(it, dict) and it.get("note"):
                        note_text = str(it.get("note"))
                        break
        self.note_edit.blockSignals(True)
        self.note_edit.setPlainText(note_text)
        self.note_edit.blockSignals(False)
        self._items = items
        self._archive_orphans()
        if not items:
            self._index = 0
            self._show_current()
            return
        try:
            idx = int(st.get("current") or 0)
        except (TypeError, ValueError):
            idx = 0
        self._index = min(max(idx, 0), len(items) - 1)
        self._show_current()

    def _send(self):
        if not self._items:
            self.toast_requested.emit("请先选择图片")
            return
        cur = self._current_item()
        note = self.note_edit.toPlainText().strip()
        pending = [
            i
            for i, it in enumerate(self._items)
            if not it.get("task_id")
            and (it.get("path") or "")
            and os.path.exists(it["path"])
        ]

        if len(self._items) > 1 and pending:
            sent: List[int] = []
            failed: List[int] = []
            for i in pending:
                it = self._items[i]
                try:
                    task = self.store.create_task(it["path"], note)
                except Exception:
                    failed.append(i)
                    continue
                it["task_id"] = str(task["task_id"])
                it["result"] = None
                sent.append(i)
            if not sent:
                self.toast_requested.emit("任务写入失败")
                return
            if self._index in sent:
                self.canvas.set_marks([])
                self._render_result_empty()
                self.status_lb.setText("等待批改")
            self._persist()
            self._update_nav()
            self._sync_zoom()
            if failed:
                self.toast_requested.emit(
                    "已一起发送 %d 张图片，%d 张写入失败" % (len(sent), len(failed))
                )
            elif len(sent) > 1:
                self.toast_requested.emit("已一起发送 %d 张图片，等待批改" % len(sent))
            else:
                self.toast_requested.emit("任务已写入交换目录，等待批改")
            return

        item = cur
        if item is None:
            self.toast_requested.emit("请先选择图片")
            return
        path = item.get("path") or ""
        if not path or not os.path.exists(path):
            self.toast_requested.emit("请先选择一张存在的图片")
            return
        try:
            task = self.store.create_task(path, note)
        except Exception as e:
            self.toast_requested.emit("任务写入失败：" + str(e))
            return
        item["task_id"] = str(task["task_id"])
        if isinstance(item.get("result"), dict):
            item["recheck"] = True
            self.status_lb.setText("重新批改中")
            self._persist()
            self._update_nav()
            self.toast_requested.emit("已重新发送给 AI，当前批改结果先保留")
            return
        item["recheck"] = False
        item["result"] = None
        self.canvas.set_marks([])
        self._render_result_empty()
        self.status_lb.setText("等待批改")
        self._persist()
        self._update_nav()
        self._sync_zoom()
        self.toast_requested.emit("任务已写入交换目录，等待批改")

    def _poll_result(self):
        if not self._items:
            return
        self._update_doing()
        updated: List[int] = []
        finished: List[int] = []
        for i, item in enumerate(self._items):
            tid = item.get("task_id") or ""
            if not tid:
                continue
            prev = item.get("result")
            recheck = bool(item.get("recheck"))
            if isinstance(prev, dict) and prev.get("done", True) and not recheck:
                continue
            res = self.store.read_result(tid)
            if res is None:
                continue
            if i == self._index:
                w, h = self.canvas.image_size()
            else:
                pm = QPixmap(item.get("path") or "")
                w, h = (pm.width(), pm.height()) if not pm.isNull() else (0, 0)
            parsed = parse_result(res, w, h)
            if not recheck and isinstance(prev, dict) and prev == parsed:
                continue
            item["result"] = parsed
            item["recheck"] = False
            updated.append(i)
            if parsed.get("done", True):
                finished.append(i)
        if not updated:
            return
        self._persist()
        if finished:
            self._archive_finished()
        cur = self._index
        if cur in updated:
            self._refresh_current_result()
        if cur in finished:
            parsed = self._current_item()["result"]
            unclear = sum(1 for m in parsed.get("marks") or [] if m.get("type") == "unclear")
            if unclear:
                self.toast_requested.emit(
                    "有 %d 处看不清，请在备注区写下正确答案后重新发送" % unclear
                )
            else:
                self.toast_requested.emit("已收到批改结果")
        elif finished:
            if len(finished) == 1:
                it = self._items[finished[0]]
                self.toast_requested.emit(
                    "《%s》已收到批改结果" % os.path.basename(it.get("path") or "")
                )
            else:
                self.toast_requested.emit("已收到 %d 张图片的批改结果" % len(finished))

    def receive_phone_upload(self, batch: str, name: str, note: str, path: str, recheck: bool = False) -> Dict[str, Any]:
        if not path or not os.path.exists(path):
            return {"msg": "图片文件不存在"}
        new_batch = False
        if batch != self._phone_batch:
            for old in self._items:
                tid = old.get("task_id")
                if tid:
                    self.store.archive_task(str(tid))
            self.store.archive_progress()
            self._phone_batch = batch
            self._items = []
            self._index = 0
            new_batch = True
        text = (note or "").strip()
        self.note_edit.blockSignals(True)
        self.note_edit.setPlainText(text)
        self.note_edit.blockSignals(False)
        exists = None
        for i, it in enumerate(self._items):
            if os.path.basename(it.get("path") or "") == name:
                exists = i
                break
        try:
            task = self.store.create_task(path, text)
        except Exception as e:
            return {"msg": "任务写入失败：" + str(e)}
        tid = str(task["task_id"])
        if exists is not None and (recheck or isinstance(self._items[exists].get("result"), dict)):
            item = self._items[exists]
            item["task_id"] = tid
            item["recheck"] = isinstance(item.get("result"), dict)
            idx = exists
        else:
            self._items.append({"path": path, "task_id": tid, "result": None, "recheck": False})
            idx = len(self._items) - 1
        if new_batch:
            self._archive_orphans()
        self._index = idx
        self._show_current()
        self._persist()
        self._update_nav()
        self._sync_zoom()
        return {"task_id": tid, "index": idx}

    def _persist(self):
        self.store.state["note"] = self.note_edit.toPlainText()
        self.store.state["images"] = [
            {
                "path": it.get("path") or "",
                "task_id": it.get("task_id") or "",
                "result": it.get("result"),
                "recheck": bool(it.get("recheck")),
            }
            for it in self._items
        ]
        self.store.state["current"] = self._index
        for k in ("image_path", "task_id", "result"):
            self.store.state.pop(k, None)
        try:
            self.store.save()
        except Exception:
            pass

    def _on_splitter_moved(self, pos: int, index: int):
        self.store.state["split_sizes"] = self.splitter.sizes()
        self._save_timer.start(400)

    def _open_process(self):
        dlg = self._process_dlg
        if dlg is None:
            dlg = ProcessDialog(self.store, self)
            self._process_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _open_zoom(self):
        if not self.canvas.has_image() or not self._view_path:
            return
        win = self._zoom_win
        if win is None:
            win = PhotoZoomWindow(self.window())
            self._zoom_win = win
            try:
                mw = self.window()
                ww = max(880, min(1360, int(mw.width() * 0.82)))
                wh = max(640, min(900, int(mw.height() * 0.82)))
                win.resize(ww, wh)
                ctr = mw.frameGeometry().center()
                win.move(ctr.x() - ww // 2, ctr.y() - wh // 2)
            except Exception:
                pass
        win.set_content(self._view_path, list(self.canvas.marks()))
        win.show()
        win.raise_()
        win.activateWindow()

    def _sync_zoom(self):
        win = self._zoom_win
        if win is None or not win.isVisible():
            return
        if not self.canvas.has_image() or not self._view_path:
            win.set_content("", [])
            return
        win.set_content(self._view_path, list(self.canvas.marks()))

    def _archive_finished(self):
        try:
            files = list(self.store.pending_dir.glob("task_*.json"))
        except Exception:
            return
        for tf in files:
            stem = tf.stem
            if not stem.startswith("task_"):
                continue
            tid = stem[len("task_"):]
            if not tid:
                continue
            raw = self.store.read_result(tid)
            if not isinstance(raw, dict):
                continue
            if not parse_result(raw).get("done", True):
                continue
            self.store.archive_task(tid)

    def _archive_orphans(self):
        if not self._items:
            return
        valid = set()
        for it in self._items:
            tid = it.get("task_id")
            if tid:
                valid.add(str(tid))
        try:
            files = list(self.store.pending_dir.glob("task_*.json"))
        except Exception:
            return
        for tf in files:
            stem = tf.stem
            if not stem.startswith("task_"):
                continue
            tid = stem[len("task_"):]
            if not tid or tid in valid:
                continue
            self.store.archive_task(tid)

    def _clear_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _clear_result_box(self):
        self._clear_layout(self.result_box)
        QTimer.singleShot(0, self._scroll_result_top)

    def _scroll_result_top(self):
        bar = self.res_scroll.verticalScrollBar()
        bar.setValue(bar.minimum())

    def _render_result_empty(self):
        self._clear_result_box()
        self.result_box.addWidget(label("暂无结果", size=12, color=theme.MUTED))
        self.result_box.addStretch(1)

    def _render_result(self, res):
        self._clear_result_box()
        summary = res.get("summary") or ""
        marks = res.get("marks") or []
        unclear = sum(1 for m in marks if m.get("type") == "unclear")
        if unclear:
            tip = label(
                "有 %d 处看不清：请在下方备注区写下正确答案（注明题号），"
                "再点「发送给 AI」重新批改，将重新输出完整结果。" % unclear,
                size=12,
            )
            tip.setWordWrap(True)
            tip.setStyleSheet(
                "background:%s;color:#8A5300;border-radius:8px;padding:8px 10px;font-size:12px;"
                % theme.ORANGE_L
            )
            self.result_box.addWidget(tip)
        if summary:
            lb = label(summary, size=13)
            lb.setWordWrap(True)
            self.result_box.addWidget(lb)
        if marks and (summary or unclear):
            self.result_box.addWidget(hline())
        for m in marks:
            self._add_mark_block(m)
        if not summary and not marks:
            self.result_box.addWidget(label("批改完成，没有批注", size=12, color=theme.MUTED))
        self.result_box.addStretch(1)

    def _add_mark_block(self, m):
        kind = m.get("type")
        if kind == "tick":
            sym_txt, tag_txt, col, note_col = "✓", "正确", theme.GREEN, theme.GREEN_D
        elif kind == "cross":
            sym_txt, tag_txt, col, note_col = "✗", "错误", theme.RED, theme.RED
        elif kind == "unanswered":
            sym_txt, tag_txt, col, note_col = "?", "未作答", theme.ORANGE, "#B96A00"
        else:
            sym_txt, tag_txt, col, note_col = "?", "不清晰", theme.ORANGE, "#B96A00"
        question = m.get("question") or ""
        note = m.get("note") or ""
        correct_answer = m.get("correct_answer") or ""
        user_answer = m.get("user_answer") or ""

        block = QVBoxLayout()
        block.setSpacing(4)

        head = QHBoxLayout()
        head.setSpacing(8)
        if question:
            qlb = label(question, size=13)
            qlb.setWordWrap(True)
            head.addWidget(qlb, 1, Qt.AlignTop)
        elif note and kind == "cross":
            nlb = label(note, size=13, color=note_col)
            nlb.setWordWrap(True)
            head.addWidget(nlb, 1, Qt.AlignTop)
        else:
            head.addStretch(1)

        state_w = QWidget()
        sh = QHBoxLayout(state_w)
        sh.setContentsMargins(0, 0, 0, 0)
        sh.setSpacing(3)
        sh.addWidget(label(sym_txt, size=13, bold=True, color=col))
        sh.addWidget(label(tag_txt, size=13, bold=True, color=col))
        if kind in ("unclear", "unanswered") and note:
            sh.addSpacing(2)
            sh.addWidget(InfoDot(note, size=15))
        sh.addStretch(1)
        head.addWidget(state_w, 0, Qt.AlignTop)
        block.addLayout(head)

        ans = []
        if correct_answer:
            ans.append("正确答案：" + correct_answer)
        if user_answer:
            ans.append("用户答案：" + user_answer)
        if ans:
            alb = label("　".join(ans), size=12, color=theme.MUTED)
            alb.setWordWrap(True)
            block.addWidget(alb)

        if question and kind == "cross" and note:
            nlb = label(note, size=13, color=note_col)
            nlb.setWordWrap(True)
            block.addWidget(nlb)

        self.result_box.addLayout(block)

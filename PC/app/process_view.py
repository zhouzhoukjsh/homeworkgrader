# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .store import Store
from .widgets import InfoDot, label

POLL_MS = 1000

def read_progress_entries(store: Store, start_line: int = 0) -> Tuple[List[Dict[str, Any]], int]:
    path = store.progress_path()
    entries: List[Dict[str, Any]] = []
    try:
        with open(str(path), "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except FileNotFoundError:
        return entries, 0
    except Exception:
        return entries, start_line
    total = len(lines)
    if start_line < 0 or start_line > total:
        start_line = 0
    for line in lines[start_line:]:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if isinstance(obj, dict):
            entries.append(obj)
    return entries, total

def resolve_image_path(store: Store, raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    if os.path.exists(raw):
        return raw
    name = os.path.basename(raw)
    if name:
        for folder in (store.images_dir(), store.logs_dir, store.archive_dir,
                       store.pending_dir, store.exchange, store.root):
            cand = os.path.join(str(folder), name)
            if os.path.exists(cand):
                return cand
    if not os.path.isabs(raw):
        for base in (store.logs_dir, store.images_dir(), store.exchange, store.root):
            cand = os.path.join(str(base), raw)
            if os.path.exists(cand):
                return cand
    return raw

class ProcessDialog(QDialog):

    WIDTH = 780
    HEIGHT = 730
    IMG_MAX_H = 440
    EMPTY_TEXT = "暂无批改过程记录，AI 开始批改后，这里会按顺序显示所有照片的批改过程。"

    def __init__(self, store: Store, parent=None):
        super().__init__(parent)
        self.store = store
        self._line_count = 0
        self._queue: List[Dict[str, Any]] = []
        self._drag = None
        self._empty: Optional[QLabel] = None
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(False)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setStyleSheet(theme.app_qss())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        shell = QFrame()
        shell.setObjectName("Shell")
        shell.setStyleSheet(
            "QFrame#Shell{background:%s;border-radius:16px;border:1px solid %s;}"
            % (theme.CARD, theme.LINE)
        )
        outer.addWidget(shell)

        lay = QVBoxLayout(shell)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(label("批改过程", size=16, bold=True))
        head.addWidget(InfoDot(
            "AI 按顺序批改所有照片的完整工作过程（全局一份流水）：深度思考、步骤说明与中间图片"
            "（原图、网格定位图、裁剪放大图等），新内容约每秒自动刷新。",
            size=16,
        ))
        head.addStretch(1)
        close = QPushButton("✕")
        close.setCursor(Qt.PointingHandCursor)
        close.setFixedSize(26, 26)
        close.setStyleSheet(
            "QPushButton{border:none;background:transparent;color:%s;font-size:14px;border-radius:13px;}"
            "QPushButton:hover{background:%s;color:%s;}" % (theme.MUTED, theme.PAGE, theme.INK)
        )
        close.clicked.connect(self.accept)
        head.addWidget(close)
        lay.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.body = QWidget()
        self.body.setObjectName("ScrollBody")
        self.vbox = QVBoxLayout(self.body)
        self.vbox.setContentsMargins(0, 2, 6, 8)
        self.vbox.setSpacing(10)
        self.scroll.setWidget(self.body)
        lay.addWidget(self.scroll, 1)

        self._empty = label(self.EMPTY_TEXT, size=12, color=theme.MUTED)
        self.vbox.addWidget(self._empty)
        self.vbox.addStretch(1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(POLL_MS)

        self._drain_timer = QTimer(self)
        self._drain_timer.setInterval(15)
        self._drain_timer.timeout.connect(self._drain)
        QTimer.singleShot(0, self._poll)

    def _poll(self):
        entries, total = read_progress_entries(self.store, self._line_count)
        if total < self._line_count:
            self._queue.clear()
            self._drain_timer.stop()
            self._reset_body()
            self._line_count = 0
            entries, total = read_progress_entries(self.store, 0)
        self._line_count = total
        if not entries:
            return
        if self._empty is not None:
            self._empty.hide()
            self._empty.setParent(None)
            self._empty.deleteLater()
            self._empty = None
        self._queue.extend(entries)
        if not self._drain_timer.isActive():
            self._drain_timer.start()

    def _drain(self):
        deadline = time.monotonic() + 0.02
        while self._queue and time.monotonic() < deadline:
            w = self._build_entry(self._queue.pop(0))
            if w is not None:
                self.vbox.insertWidget(self.vbox.count() - 1, w)
        if not self._queue:
            self._drain_timer.stop()
            QTimer.singleShot(0, self._scroll_bottom)

    def _reset_body(self):
        self._clear_layout_items(self.vbox)
        self._empty = label(self.EMPTY_TEXT, size=12, color=theme.MUTED)
        self.vbox.addWidget(self._empty)
        self.vbox.addStretch(1)

    def _clear_layout_items(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout_items(item.layout())

    def _scroll_bottom(self):
        sb = self.scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _build_entry(self, e: Dict[str, Any]):
        kind = str(e.get("type") or "").strip().lower()
        text = str(e.get("text") or "").strip()
        title = str(e.get("title") or "").strip()
        file_name = str(e.get("file") or "").strip()
        if kind == "image":
            img = resolve_image_path(self.store, str(e.get("image") or ""))
            return self._build_image_block(img, title or text, file_name)
        if kind == "think":
            return self._build_text_block("思考", text, theme.BLUE, theme.BLUE_L, file_name)
        if kind == "done":
            return self._build_text_block("完成", text or "批改完成", theme.GREEN_D, theme.GREEN_L, file_name)
        body = text or title
        if not body:
            return None
        return self._build_text_block("步骤", body, theme.MUTED, theme.PAGE, file_name)

    def _build_text_block(self, tag_text: str, text: str, fg: str, bg: str, file_name: str = ""):
        if not text:
            return None
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        tag = QLabel(tag_text)
        tag.setAlignment(Qt.AlignCenter)
        tag.setFixedHeight(22)
        tag.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        tag.setStyleSheet(
            "background:%s;color:%s;border-radius:6px;padding:0 8px;"
            "font-size:11px;font-weight:700;" % (bg, fg)
        )
        lay.addWidget(tag, 0, Qt.AlignTop)
        if file_name:
            flb = label(file_name, size=11, color=theme.MUTED)
            flb.setMaximumWidth(150)
            flb.setToolTip(file_name)
            lay.addWidget(flb, 0, Qt.AlignTop)
        lb = label(text, size=13)
        lb.setWordWrap(True)
        lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(lb, 1)
        return w

    def _build_image_block(self, img_path: str, caption: str, file_name: str = ""):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        head_txt = "　".join(x for x in (file_name, caption) if x)
        if head_txt:
            cap = label(head_txt, size=12, color=theme.MUTED)
            cap.setWordWrap(True)
            lay.addWidget(cap)

        max_w = self.WIDTH - 22 * 2 - 12
        pic = QLabel()
        loaded = False
        if img_path and os.path.exists(img_path):
            pm = QPixmap(img_path)
            if not pm.isNull():
                scale = min(1.0, max_w / float(pm.width()), self.IMG_MAX_H / float(pm.height()))
                if scale < 1.0:
                    pm = pm.scaled(
                        max(1, int(pm.width() * scale)),
                        max(1, int(pm.height() * scale)),
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation,
                    )
                pic.setPixmap(pm)
                pic.setStyleSheet(
                    "border:1px solid %s;border-radius:8px;padding:2px;background:#FFFFFF;"
                    % theme.LINE
                )
                loaded = True
        if loaded:
            lay.addWidget(pic, 0, Qt.AlignLeft)
        else:
            name = os.path.basename(img_path) if img_path else "未填写路径"
            lay.addWidget(label("图片未找到：" + name, size=12, color=theme.MUTED))
        return w

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag)

# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import os
from typing import Any, Dict, List

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from . import theme
from .widgets import InfoDot, ZoomCanvas, label

class PhotoZoomWindow(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowFlags(
            Qt.Window
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinMaxButtonsHint
            | Qt.WindowCloseButtonHint
        )
        self.setWindowTitle("照片放大")
        self.setStyleSheet(theme.app_qss())
        self.setMinimumSize(480, 380)
        self.resize(980, 760)
        self._cur_path = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.canvas = ZoomCanvas(self)
        lay.addWidget(self.canvas, 1)

        bar = QWidget()
        bar.setObjectName("ZoomBar")
        bar.setFixedHeight(30)
        bar.setStyleSheet(
            "QWidget#ZoomBar{background:%s;border-top:1px solid %s;}"
            % (theme.CARD, theme.LINE)
        )
        h = QHBoxLayout(bar)
        h.setContentsMargins(12, 0, 12, 0)
        h.setSpacing(8)
        h.addWidget(InfoDot("滚轮放大缩小，按住左键拖动，双击还原视图，悬停批注看说明", size=15))
        h.addStretch(1)
        self.zoom_lb = label("缩放 100%", size=11, color=theme.MUTED)
        h.addWidget(self.zoom_lb)
        lay.addWidget(bar)

        self.canvas.zoomChanged.connect(self._on_zoom)

    def _on_zoom(self, z: float):
        pct = int(round(z * 100))
        self.zoom_lb.setText("缩放 %d%%" % pct)

    def content_path(self) -> str:
        return self._cur_path

    def set_content(self, path: str, marks: List[Dict[str, Any]]):
        path = path or ""
        if path and path == self._cur_path and self.canvas.has_image():
            self.canvas.set_marks(marks or [])
            return
        self._cur_path = path
        if path and self.canvas.set_image(path):
            name = os.path.basename(path)
            self.setWindowTitle("照片放大 - " + name if name else "照片放大")
            self.canvas.set_marks(marks or [])
            self._on_zoom(self.canvas.zoom_factor())
            return
        self._cur_path = ""
        self.canvas.set_image(None)
        self.canvas.set_marks([])
        self.setWindowTitle("照片放大")
        self._on_zoom(1.0)

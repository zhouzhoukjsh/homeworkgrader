# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, __version__, theme

TICK_WORDS = ("tick", "check", "correct", "right", "✓", "√", "对钩", "对")
CROSS_WORDS = ("cross", "wrong", "×", "✗", "x", "叉")
UNCLEAR_WORDS = ("unclear", "unknown", "illegible", "看不清", "不清晰", "?")
UNANSWERED_WORDS = ("unanswered", "no_answer", "noanswer", "blank", "empty", "missing",
                    "未作答", "未答", "空白", "没做", "未做")

def label(text: str, object_name: str = "", size: Optional[int] = None,
          bold: bool = False, color: Optional[str] = None) -> QLabel:
    lb = QLabel(text)
    if object_name:
        lb.setObjectName(object_name)
    css = []
    if size:
        css.append("font-size:%dpx;" % size)
    if bold:
        css.append("font-weight:700;")
    if color:
        css.append("color:%s;" % color)
    if css:
        lb.setStyleSheet("".join(css))
    return lb

def hline() -> QFrame:
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet("background:%s;" % theme.LINE)
    return f

class Card(QFrame):

    def __init__(self, parent=None, padding: int = 18, spacing: int = 12):
        super().__init__(parent)
        self.setObjectName("Card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(padding, padding, padding, padding)
        self._lay.setSpacing(spacing)

    def body(self) -> QVBoxLayout:
        return self._lay

    def add(self, w):
        self._lay.addWidget(w)
        return w

class InfoDot(QWidget):

    def __init__(self, text: str, size: int = 16, parent=None, color: Optional[str] = None):
        super().__init__(parent)
        self.text = text
        self._color = color or theme.MUTED
        self.setFixedSize(size, size)
        self.setCursor(Qt.WhatsThisCursor)
        self.setToolTip(text)
        self.setToolTipDuration(15000)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = float(self.width())
        col = QColor(self._color)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(col, max(1.0, s * 0.095)))
        p.drawEllipse(QRectF(s * 0.09, s * 0.09, s * 0.82, s * 0.82))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QRectF(s * 0.44, s * 0.26, s * 0.12, s * 0.12))
        p.drawRoundedRect(QRectF(s * 0.445, s * 0.46, s * 0.11, s * 0.30), s * 0.055, s * 0.055)

class Page(QWidget):

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(26, 20, 26, 0)
        self.root.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(10)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.title_lb = QLabel(title)
        self.title_lb.setStyleSheet(
            "font-size:20px;font-weight:700;color:%s;" % theme.INK
        )
        title_row.addWidget(self.title_lb)
        if subtitle:
            self.sub_dot = InfoDot(subtitle, size=17)
            title_row.addWidget(self.sub_dot)
        title_row.addStretch(1)

        col = QVBoxLayout()
        col.setSpacing(3)
        col.addLayout(title_row)
        head.addLayout(col)
        head.addStretch(1)

        self.head_right = QHBoxLayout()
        self.head_right.setSpacing(8)
        head.addLayout(self.head_right)
        self.root.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.body = QWidget()
        self.body.setObjectName("ScrollBody")
        self.vbox = QVBoxLayout(self.body)
        self.vbox.setContentsMargins(0, 2, 6, 22)
        self.vbox.setSpacing(14)
        self.scroll.setWidget(self.body)
        self.root.addWidget(self.scroll, 1)

    def add(self, w):
        self.vbox.addWidget(w)
        return w

    def stretch(self):
        self.vbox.addStretch(1)

class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedWidth(340)
        self._drag = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        shell = QFrame()
        shell.setObjectName("Shell")
        shell.setStyleSheet(
            "QFrame#Shell{background:%s;border-radius:16px;"
            "border:1px solid %s;}" % (theme.CARD, theme.LINE)
        )
        outer.addWidget(shell)

        lay = QVBoxLayout(shell)
        lay.setContentsMargins(26, 20, 26, 20)
        lay.setSpacing(6)

        def line_center(text: str, size: int, color=None):
            lb = label(text, size=size, bold=True, color=color)
            lb.setAlignment(Qt.AlignCenter)
            return lb

        def line(icon: QPixmap, text: str, size: int, side: int, gap: int = 10):
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(gap)
            h.addStretch(1)
            pic = QLabel()
            pic.setFixedSize(side, side)
            pic.setScaledContents(True)
            pic.setPixmap(icon)
            h.addWidget(pic, 0, Qt.AlignVCenter)
            h.addWidget(label(text, size=size, bold=True), 0, Qt.AlignVCenter)
            h.addStretch(1)
            return w

        lay.addWidget(line_center("关于", 13, theme.MUTED))
        lay.addSpacing(12)

        assets = Path(__file__).resolve().parent.parent / "assets"
        zz = QPixmap(str(assets / "zzxt.png"))
        if zz.isNull():
            zz = theme.make_app_icon(68).pixmap(34, 34)
        else:
            zz = zz.scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        lay.addWidget(line(zz, "ZhouSys", 15, 34))
        lay.addSpacing(12)
        lay.addWidget(line(theme.make_app_icon(96).pixmap(44, 44), APP_NAME, 21, 44, 12))
        lay.addSpacing(4)
        lay.addWidget(line_center("v" + __version__, 12, theme.MUTED))
        lay.addSpacing(6)
        lay.addWidget(line_center("软件由 AI 生成", 12, theme.MUTED))
        lay.addSpacing(10)

        btn = QPushButton("知道了")
        btn.setObjectName("Primary")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(34)
        btn.setMinimumWidth(110)
        btn.clicked.connect(self.accept)
        foot = QHBoxLayout()
        foot.addStretch(1)
        foot.addWidget(btn)
        foot.addStretch(1)
        lay.addLayout(foot)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag)

def normalize_marks(raw: Any, img_w: float = 0.0, img_h: float = 0.0) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if not isinstance(raw, list):
        return out
    for m in raw:
        if not isinstance(m, dict):
            continue
        kind = str(m.get("type", "")).strip().lower()
        if kind in TICK_WORDS:
            kind = "tick"
        elif kind in CROSS_WORDS:
            kind = "cross"
        elif kind in UNCLEAR_WORDS:
            kind = "unclear"
        elif kind in UNANSWERED_WORDS:
            kind = "unanswered"
        else:
            continue
        region = m.get("region")
        x = y = None
        if isinstance(region, (list, tuple)) and len(region) == 4:
            try:
                x0, y0, x1, y1 = (float(v) for v in region)
                bx = float(m.get("bx"))
                by = float(m.get("by"))
            except (TypeError, ValueError):
                x0 = None
            if x0 is not None and x1 > x0 and y1 > y0:
                x = min(1.0, max(0.0, x0 + bx * (x1 - x0)))
                y = min(1.0, max(0.0, y0 + by * (y1 - y0)))
        if x is None or y is None:
            try:
                x = float(m.get("x"))
                y = float(m.get("y"))
            except (TypeError, ValueError):
                continue
            if (abs(x) > 1.0 or abs(y) > 1.0) and img_w > 0 and img_h > 0:
                x = x / float(img_w)
                y = y / float(img_h)
            x = min(1.0, max(0.0, x))
            y = min(1.0, max(0.0, y))
        try:
            size = float(m.get("size", 0.06))
        except (TypeError, ValueError):
            size = 0.06
        size = min(0.25, max(0.025, size))
        out.append({
            "type": kind,
            "x": x,
            "y": y,
            "size": size,
            "question": str(m.get("question") or m.get("stem") or "").strip(),
            "correct_answer": str(m.get("correct_answer") or m.get("answer") or "").strip(),
            "user_answer": str(m.get("user_answer") or m.get("student_answer") or "").strip(),
            "note": str(m.get("note") or "").strip(),
        })
    return out

class ImageCanvas(QWidget):

    MARGIN = 6
    HINT_TIP = "点击图片放大查看"
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pix: Optional[QPixmap] = None
        self._marks: List[Dict[str, Any]] = []
        self._hover = -1
        self._press_pos: Optional[QPointF] = None
        self.setMouseTracking(True)
        self.setMinimumSize(360, 300)

    def set_image(self, path: Optional[str]) -> bool:
        self._marks = []
        self._hover = -1
        self._press_pos = None
        self.setToolTip("")
        self.unsetCursor()
        if not path:
            self._pix = None
            self.update()
            return False
        pix = QPixmap(path)
        if pix.isNull():
            self._pix = None
            self.update()
            return False
        self._pix = pix
        self.setCursor(Qt.PointingHandCursor)
        if self.HINT_TIP:
            self.setToolTip(self.HINT_TIP)
        self.update()
        return True

    def has_image(self) -> bool:
        return self._pix is not None and not self._pix.isNull()

    def image_size(self):
        if not self.has_image():
            return 0, 0
        return self._pix.width(), self._pix.height()

    def set_marks(self, marks: List[Dict[str, Any]]) -> None:
        w, h = self.image_size()
        self._marks = normalize_marks(marks, w, h)
        self._hover = -1
        self.setToolTip(self.HINT_TIP if self.has_image() and self.HINT_TIP else "")
        self.update()

    def marks(self) -> List[Dict[str, Any]]:
        return self._marks

    def _image_rect(self) -> QRectF:
        if not self.has_image():
            return QRectF()
        w, h = self.width(), self.height()
        pw, ph = self._pix.width(), self._pix.height()
        if pw <= 0 or ph <= 0:
            return QRectF()
        aw, ah = max(1, w - 2 * self.MARGIN), max(1, h - 2 * self.MARGIN)
        s = min(aw / float(pw), ah / float(ph))
        dw, dh = pw * s, ph * s
        return QRectF((w - dw) / 2.0, (h - dh) / 2.0, dw, dh)

    def _mark_center(self, m: Dict[str, Any], ir: QRectF):
        cx = ir.x() + m["x"] * ir.width()
        cy = ir.y() + m["y"] * ir.height()
        rad = self._mark_radius(m, ir)
        kind = m.get("type")
        left_ext = 0.86 if kind == "tick" else (0.68 if kind == "cross" else 0.55)
        answer = str(m.get("user_answer") or "").strip()
        n = min(8, max(1, len(answer)))
        half_w = 0.5 + 0.42 * (n - 1)
        cx = cx + rad * (half_w + left_ext + 0.18)
        cy = cy - rad * 0.15
        if ir.width() > 0:
            cx = min(cx, ir.right() - rad * 0.95)
        return cx, cy

    def _mark_radius(self, m: Dict[str, Any], ir: QRectF) -> float:
        base = min(ir.width(), ir.height())
        return max(7.0, m["size"] * base * 0.5)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        if not self.has_image():
            pen = QPen(QColor("#C9D2DF"), 1.4, Qt.DashLine)
            p.setPen(pen)
            p.setBrush(QColor("#F8FAFD"))
            r = QRectF(10, 10, max(1, self.width() - 20), max(1, self.height() - 20))
            p.drawRoundedRect(r, 12, 12)
            f = theme.ui_font()
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor(theme.MUTED))
            p.drawText(r, Qt.AlignCenter, "未选择图片")
            p.end()
            return

        ir = self._image_rect()
        p.drawPixmap(ir, self._pix, QRectF(self._pix.rect()))

        for m in self._marks:
            cx, cy = self._mark_center(m, ir)
            rad = self._mark_radius(m, ir)
            w = max(3.0, rad * 0.26)
            halo = QPen(QColor(255, 255, 255, 215), w + 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

            if m["type"] in ("unclear", "unanswered"):
                f = theme.ui_font()
                f.setPixelSize(max(14, int(rad * 2.4)))
                f.setBold(True)
                br = QFontMetrics(f).boundingRect("?")
                path = QPainterPath()
                path.addText(
                    QPointF(cx - br.width() / 2.0 - br.left(), cy - br.height() / 2.0 - br.top()),
                    f,
                    "?",
                )
                halo_txt = QPen(
                    QColor(255, 255, 255, 225),
                    max(2.5, rad * 0.18),
                    Qt.SolidLine,
                    Qt.RoundCap,
                    Qt.RoundJoin,
                )
                p.setBrush(Qt.NoBrush)
                p.setPen(halo_txt)
                p.drawPath(path)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.ORANGE))
                p.drawPath(path)
                continue

            color = QColor(theme.GREEN if m["type"] == "tick" else theme.RED)
            ink = QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

            if m["type"] == "tick":
                pts = QPolygonF([
                    QPointF(cx - rad * 0.86, cy + rad * 0.02),
                    QPointF(cx - rad * 0.22, cy + rad * 0.70),
                    QPointF(cx + rad * 0.92, cy - rad * 0.70),
                ])
                p.setBrush(Qt.NoBrush)
                p.setPen(halo)
                p.drawPolyline(pts)
                p.setPen(ink)
                p.drawPolyline(pts)
            else:
                lines = (
                    (QPointF(cx - rad * 0.68, cy - rad * 0.68), QPointF(cx + rad * 0.68, cy + rad * 0.68)),
                    (QPointF(cx + rad * 0.68, cy - rad * 0.68), QPointF(cx - rad * 0.68, cy + rad * 0.68)),
                )
                p.setBrush(Qt.NoBrush)
                p.setPen(halo)
                for a, b in lines:
                    p.drawLine(a, b)
                p.setPen(ink)
                for a, b in lines:
                    p.drawLine(a, b)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_pos = QPointF(e.pos())
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._press_pos is not None:
            pos = QPointF(e.pos())
            moved = math.hypot(pos.x() - self._press_pos.x(), pos.y() - self._press_pos.y())
            self._press_pos = None
            if moved <= 4.0 and self.has_image():
                self.clicked.emit()
        super().mouseReleaseEvent(e)

    def mouseMoveEvent(self, e):
        if not self.has_image() or not self._marks:
            QToolTip.hideText()
            return
        ir = self._image_rect()
        pos = QPointF(e.pos())
        best, best_d = -1, 1e18
        for i, m in enumerate(self._marks):
            cx, cy = self._mark_center(m, ir)
            rad = self._mark_radius(m, ir)
            d = math.hypot(pos.x() - cx, pos.y() - cy)
            if d <= rad * 1.4 and d < best_d:
                best, best_d = i, d
        if best != self._hover:
            self._hover = best
            note = self._marks[best]["note"] if best >= 0 else ""
            if note:
                QToolTip.showText(e.globalPos(), note, self)
            else:
                QToolTip.hideText()

    def leaveEvent(self, e):
        self._hover = -1
        QToolTip.hideText()

class ZoomCanvas(ImageCanvas):

    HINT_TIP = ""
    ZOOM_MIN = 0.4
    ZOOM_MAX = 16.0
    zoomChanged = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._dragging = False
        self._drag_last = QPointF()

    def set_image(self, path: Optional[str]) -> bool:
        ok = super().set_image(path)
        if ok:
            self._zoom = 1.0
            self._pan = QPointF(0.0, 0.0)
            self.setCursor(Qt.OpenHandCursor)
            self.zoomChanged.emit(self._zoom)
        return ok

    def zoom_factor(self) -> float:
        return self._zoom

    def pan_offset(self) -> QPointF:
        return self._pan

    def zoom_by(self, factor: float, anchor: Optional[QPointF] = None) -> None:
        if not self.has_image() or factor <= 0:
            return
        if anchor is None:
            anchor = QPointF(self.width() / 2.0, self.height() / 2.0)
        old = self._image_rect()
        if old.width() <= 0 or old.height() <= 0:
            return
        rx = (anchor.x() - old.x()) / old.width()
        ry = (anchor.y() - old.y()) / old.height()
        nz = min(self.ZOOM_MAX, max(self.ZOOM_MIN, self._zoom * factor))
        if abs(nz - self._zoom) < 1e-9:
            return
        self._zoom = nz
        base = self._fit_rect()
        dw, dh = base.width() * nz, base.height() * nz
        cx = anchor.x() + dw * (0.5 - rx)
        cy = anchor.y() + dh * (0.5 - ry)
        self._pan = QPointF(cx - self.width() / 2.0, cy - self.height() / 2.0)
        self.zoomChanged.emit(nz)
        self.update()

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        if self.has_image():
            self.setCursor(Qt.OpenHandCursor)
        self.zoomChanged.emit(self._zoom)
        self.update()

    def _fit_rect(self) -> QRectF:
        if not self.has_image():
            return QRectF()
        w, h = self.width(), self.height()
        pw, ph = self._pix.width(), self._pix.height()
        if pw <= 0 or ph <= 0:
            return QRectF()
        aw, ah = max(1, w - 2 * self.MARGIN), max(1, h - 2 * self.MARGIN)
        s = min(aw / float(pw), ah / float(ph))
        dw, dh = pw * s, ph * s
        return QRectF((w - dw) / 2.0, (h - dh) / 2.0, dw, dh)

    def _image_rect(self) -> QRectF:
        r = self._fit_rect()
        if r.isNull() or r.isEmpty():
            return r
        dw, dh = r.width() * self._zoom, r.height() * self._zoom
        cx = self.width() / 2.0 + self._pan.x()
        cy = self.height() / 2.0 + self._pan.y()
        return QRectF(cx - dw / 2.0, cy - dh / 2.0, dw, dh)

    def wheelEvent(self, e):
        if not self.has_image():
            return
        delta = e.angleDelta().y()
        if delta:
            self.zoom_by(1.0015 ** delta, QPointF(e.pos()))
            e.accept()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.has_image():
            self._dragging = True
            self._drag_last = QPointF(e.pos())
            self.setCursor(Qt.ClosedHandCursor)
            QToolTip.hideText()
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._dragging:
            cur = QPointF(e.pos())
            self._pan = QPointF(
                self._pan.x() + cur.x() - self._drag_last.x(),
                self._pan.y() + cur.y() - self._drag_last.y(),
            )
            self._drag_last = cur
            self.update()
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._dragging and e.button() == Qt.LeftButton:
            self._dragging = False
            self.setCursor(Qt.OpenHandCursor)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self.has_image():
            self.reset_view()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

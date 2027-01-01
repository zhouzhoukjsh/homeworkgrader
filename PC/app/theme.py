# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

GREEN = "#16A05A"
GREEN_D = "#0C7F43"
GREEN_L = "#EFFAF3"
BLUE = "#2468E8"
BLUE_L = "#F2F6FF"
ORANGE = "#F59A18"
ORANGE_L = "#FFF7EA"
RED = "#EF4B43"
RED_L = "#FFF2F1"
INK = "#14213D"
MUTED = "#687184"
LINE = "#E6EAF1"
PAGE = "#F5F7FB"
CARD = "#FFFFFF"

FONT_CANDIDATES = (
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "微软雅黑",
    "PingFang SC",
    "苹方-简",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "思源黑体",
    "WenQuanYi Micro Hei",
    "DengXian",
    "等线",
)

WEAK_FAMILIES = {"", "ms shell dlg", "ms shell dlg 2", "sans serif", "simsun", "宋体", "tahoma"}

def pick_font_family() -> str:
    try:
        from PyQt5.QtGui import QFontDatabase

        families = set(QFontDatabase().families())
        lower = {name.lower(): name for name in families}
        for name in FONT_CANDIDATES:
            if name in families:
                return name
            hit = lower.get(name.lower())
            if hit:
                return hit
    except Exception:
        pass
    return ""

def app_font_family() -> str:
    try:
        from PyQt5.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            family = app.font().family()
            if family and family.lower() not in WEAK_FAMILIES:
                return family
    except Exception:
        pass
    return pick_font_family() or "Microsoft YaHei"

def ui_font(base=None):
    from PyQt5.QtGui import QFont
    from PyQt5.QtWidgets import QApplication

    if base is not None:
        return QFont(base)
    app = QApplication.instance()
    if app is not None:
        return QFont(app.font())
    return QFont()

def font_qss() -> str:
    return '* { font-family: "%s"; }' % app_font_family()

def app_qss(font_family=None) -> str:
    family = font_family or app_font_family()
    return """
    * {
        font-family: "%s";
        font-size: 13px;
        color: %s;
    }
    QWidget#Root { background: %s; }

    /* ---------- 侧边导航 ---------- */
    QWidget#Sidebar {
        background: %s;
        border-right: 1px solid %s;
    }

    /* ---------- 卡片 ---------- */
    QFrame#Card {
        background: %s;
        border: 1px solid %s;
        border-radius: 14px;
    }
    QLabel#CardTitle { font-size: 15px; font-weight: 700; }
    QLabel#Muted { color: %s; }
    QLabel#Tiny { color: %s; font-size: 11px; }

    /* ---------- 按钮 ---------- */
    QPushButton#Primary {
        background: %s;
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 9px 20px;
        font-size: 14px;
        font-weight: 700;
    }
    QPushButton#Primary:hover { background: %s; }
    QPushButton#Primary:disabled { background: #BFD9CB; color: #F2F7F4; }
    QPushButton#Ghost {
        background: %s;
        color: %s;
        border: 1px solid %s;
        border-radius: 10px;
        padding: 8px 16px;
    }
    QPushButton#Ghost:hover { border-color: %s; color: %s; }
    QPushButton#Danger {
        background: %s;
        color: %s;
        border: none;
        border-radius: 10px;
        padding: 6px 12px;
    }
    QPushButton#Danger:hover { background: #FFE3E1; }
    QPushButton#LinkBtn {
        background: transparent;
        border: none;
        color: %s;
        padding: 2px 4px;
    }
    QPushButton#LinkBtn:hover { text-decoration: underline; }
    QPushButton#LinkBtn:disabled { color: #C4CBD8; }

    /* ---------- 输入 ---------- */
    QLineEdit, QPlainTextEdit {
        background: %s;
        border: 1px solid %s;
        border-radius: 8px;
        padding: 6px 8px;
        selection-background-color: %s;
    }
    QLineEdit:focus, QPlainTextEdit:focus {
        border-color: %s;
        background: %s;
    }

    /* ---------- 分隔条 ---------- */
    QSplitter::handle { background: transparent; }
    QSplitter::handle:hover { background: %s; border-radius: 4px; }

    /* ---------- 滚动 ---------- */
    QScrollArea { background: transparent; border: none; }
    QWidget#ScrollBody { background: transparent; }
    QScrollBar:vertical {
        background: transparent; width: 8px; margin: 2px;
    }
    QScrollBar::handle:vertical {
        background: #D3DAE5; border-radius: 4px; min-height: 30px;
    }
    QScrollBar::handle:vertical:hover { background: #B9C3D2; }
    QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
    QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

    QToolTip {
        background: %s; color: #FFFFFF; border: none;
        padding: 6px 8px; border-radius: 6px;
    }
    """ % (
        family, INK, PAGE,
        CARD, LINE,
        CARD, LINE, MUTED, MUTED,
        GREEN, GREEN_D, CARD, INK, LINE, GREEN, GREEN_D, RED_L, RED, GREEN_D,
        PAGE, LINE, GREEN, GREEN, CARD, GREEN_L,
        INK,
    )

def make_app_icon(size: int = 128):
    from PyQt5.QtCore import QPointF, QRectF, Qt
    from PyQt5.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap

    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#1FB36B"))
    grad.setColorAt(1.0, QColor("#0C7F43"))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    r = size * 0.26
    p.drawRoundedRect(QRectF(0, 0, size, size), r, r)

    s = float(size)
    pen = QPen(QColor("#FFFFFF"), s * 0.06, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(s * 0.255, s * 0.17, s * 0.49, s * 0.66), s * 0.055, s * 0.055)
    p.drawLine(QPointF(s * 0.355, s * 0.335), QPointF(s * 0.585, s * 0.335))
    p.drawLine(QPointF(s * 0.355, s * 0.455), QPointF(s * 0.475, s * 0.455))
    tick = QPen(QColor("#FFFFFF"), s * 0.075, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(tick)
    p.drawPolyline(
        QPointF(s * 0.365, s * 0.615),
        QPointF(s * 0.465, s * 0.705),
        QPointF(s * 0.640, s * 0.535),
    )
    p.end()
    return QIcon(pm)

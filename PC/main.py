# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication

from app import APP_NAME, theme
from app.main_window import MainWindow
from app.store import Store

def main() -> int:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    fam = theme.pick_font_family()
    if fam:
        f = QFont(fam)
        f.setPixelSize(13)
        app.setFont(f)

    app.setWindowIcon(theme.make_app_icon(128))
    app.setStyleSheet(theme.app_qss())

    store = Store()
    win = MainWindow(store)
    win.show()
    return app.exec_()

if __name__ == "__main__":
    sys.exit(main())

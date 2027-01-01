# ZhouSys提醒您，本程序由AI生成

from __future__ import annotations

from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtWidgets import QLabel, QMessageBox, QVBoxLayout, QWidget

from . import APP_NAME, theme
from .lanshare import LanShare
from .pages import GradePage
from .store import Store
from .widgets import AboutDialog

class MainWindow(QWidget):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.setObjectName("Root")
        self.setWindowTitle(APP_NAME)
        self.setStyleSheet(theme.app_qss())
        self.resize(1200, 820)
        self.setMinimumSize(980, 660)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.toast = QLabel("")
        self.toast.setAlignment(Qt.AlignCenter)
        self.toast.setWordWrap(True)
        self.toast.setStyleSheet(
            "background:%s;color:%s;padding:7px 14px;"
            "font-size:12px;font-weight:600;border-bottom:1px solid %s;"
            % (theme.GREEN_L, theme.GREEN_D, theme.LINE)
        )
        self.toast.hide()
        root.addWidget(self.toast)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast.hide)

        self.grade_page = GradePage(store)
        root.addWidget(self.grade_page, 1)

        self.grade_page.toast_requested.connect(self.show_toast)
        self.grade_page.about_requested.connect(self._show_about)

        self.grade_page.restore()

        self.lan = LanShare(store, parent=self)
        self.lan.pair_requested.connect(self._on_pair_request)
        self.lan.upload_requested.connect(self._on_upload_request)
        self.lan.start()

    def _on_pair_request(self, payload):
        req = payload.get("req") or {}
        name = str(req.get("name") or "未知设备")
        allow = False
        try:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle("手机配对")
            box.setText("手机「%s」请求配对" % name)
            box.setInformativeText("允许后它可以上传照片到本机批改。")
            allow_btn = box.addButton("允许", QMessageBox.YesRole)
            box.addButton("拒绝", QMessageBox.NoRole)
            box.exec_()
            allow = box.clickedButton() is allow_btn
        finally:
            self.lan.answer_pair(payload, allow)
        if allow:
            self.show_toast("已与手机「%s」配对" % name)

    def _on_upload_request(self, payload):
        result = {}
        try:
            result = self.grade_page.receive_phone_upload(
                str(payload.get("batch") or ""),
                str(payload.get("name") or ""),
                str(payload.get("note") or ""),
                str(payload.get("path") or ""),
                bool(payload.get("recheck")),
            )
        except Exception as e:
            result = {"msg": str(e)}
        finally:
            self.lan.answer_upload(payload, result)
        if result.get("task_id"):
            self.show_toast("手机上传：%s" % payload.get("name"))

    def closeEvent(self, e):
        try:
            self.lan.stop()
        except Exception:
            pass
        for attr in ("_process_dlg", "_zoom_win"):
            w = getattr(self.grade_page, attr, None)
            if w is not None:
                try:
                    w.close()
                except Exception:
                    pass
        super().closeEvent(e)

    def _show_about(self):
        AboutDialog(self).exec_()

    def show_toast(self, text: str, ms: int = 2600):
        self.toast.setText(text)
        self.toast.show()
        self._toast_timer.start(ms)

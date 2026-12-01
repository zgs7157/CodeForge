"""Qt 应用入口：组装 QApplication、桥接、主窗口与后台服务。"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app import service as service_mod
from app.qt import theme
from app.qt.bridge import Bridge
from app.qt.main_window import MainWindow


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("CodeForge 铸码工坊")
    app.setStyleSheet(theme.QSS)

    bridge = Bridge()
    bridge.bind()
    service_mod.SERVICE.start_background()

    win = MainWindow(bridge)
    win.show()
    win.raise_()
    win.activateWindow()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())

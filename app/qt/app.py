"""Qt 应用入口：组装 QApplication、桥接、主窗口与后台服务。"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app import service as service_mod
from app import lan_server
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

    # 拉起局域网 API 服务（供安卓 APP 的 LAN 模式对接）；起不来不阻断界面。
    try:
        lan_server.LAN.start()
    except Exception as e:  # noqa: BLE001
        bridge.toast.emit(f"局域网服务未启动：{e}")

    win = MainWindow(bridge)
    win.show()
    win.raise_()
    win.activateWindow()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())

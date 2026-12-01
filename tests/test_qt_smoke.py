"""Qt 主窗口离屏构造冒烟：不进事件循环，验证窗口、三栏壳层、五页弹窗与悬浮窗。"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from PySide6.QtWidgets import QApplication

from app import service as service_mod
from app.qt.bridge import Bridge
from app.qt.main_window import MainWindow
from app.qt.settings_dialog import SettingsDialog
from app.qt.hud_widget import HudWidget


def test_main_window_builds():
    app = QApplication.instance() or QApplication(sys.argv)
    bridge = Bridge()
    bridge.bind()
    service_mod.SERVICE.start_background()
    win = MainWindow(bridge)
    app.processEvents()

    assert win.windowTitle() == "CodeForge · 铸码工坊"
    assert type(win.sidebar).__name__ == "Sidebar"
    assert type(win.task_panel).__name__ == "TaskPanel"

    dlg = SettingsDialog(bridge, win)
    app.processEvents()
    assert [p[0] for p in dlg._pages] == [
        "账号与档案", "推理来源", "API Key", "通用", "本地模型"]

    hud = HudWidget(win)
    hud.update_event({"phase": "plan", "status": "running", "message": "需求解析"})
    hud.update_event({"phase": "__end__", "status": "ok", "message": ""})
    app.processEvents()

"""CodeForge 主窗口：顶部栏 + 三栏（侧栏项目 / 左控制面板 / 右结果区），对齐旧网页版布局。"""
from __future__ import annotations

from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QVBoxLayout, QWidget)

from app.qt import theme
from app.qt.bridge import Bridge
from app.qt.sidebar import Sidebar
from app.qt.task_panel import TaskPanel
from app.qt.settings_dialog import SettingsDialog
from app.qt.hud_widget import HudWidget


class MainWindow(QMainWindow):
    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._settings: SettingsDialog | None = None
        self._hud: HudWidget | None = None
        self.setWindowTitle("CodeForge · 铸码工坊")
        self.resize(1500, 950)
        self.setMinimumSize(1100, 720)

        self._build_ui()
        self.bridge.engine.connect(self._on_engine)
        self.bridge.toast.connect(self._toast)

    # ------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QWidget()
        rl = QVBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)

        self.sidebar = Sidebar(self.bridge)
        self.sidebar.setFixedWidth(232)
        self.task_panel = TaskPanel(self.bridge)

        rl.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.sidebar)
        body.addWidget(self.task_panel, 1)
        rl.addLayout(body, 1)

        self.setCentralWidget(root)
        self.statusBar().setStyleSheet(f"background:{theme.PANEL}; color:{theme.MUTED};")

        # 侧栏 / 顶栏信号
        self.sidebar.new_task.connect(self.task_panel.new_task)
        self.sidebar.open_settings.connect(self.open_settings)
        self.sidebar.load_project.connect(self.task_panel.load_project)

    def _build_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(58)
        h = QHBoxLayout(bar)
        h.setContentsMargins(18, 0, 18, 0)
        h.setSpacing(14)

        mark = QPushButton("⌘")
        mark.setObjectName("LogoMark")
        mark.setFixedSize(28, 28)
        title = QLabel("CodeForge")
        title.setObjectName("LogoTitle")
        sub = QLabel("铸码工坊 · 本地代码大模型")
        sub.setObjectName("LogoSub")
        h.addWidget(mark)
        h.addWidget(title)
        h.addWidget(sub)

        h.addStretch(1)

        self.engine_pill = QLabel("● 连接中…")
        self.engine_pill.setObjectName("Pill")
        h.addWidget(self.engine_pill)

        self.btn_new = QPushButton("新任务")
        self.btn_models = QPushButton("模型库")
        self.btn_hud = QPushButton("悬浮窗")
        self.btn_hud.setCheckable(True)
        self.btn_reload = QPushButton("重载模型")
        for b in (self.btn_new, self.btn_models, self.btn_hud, self.btn_reload):
            h.addWidget(b)

        self.btn_new.clicked.connect(self.task_panel.new_task)
        self.btn_models.clicked.connect(self.open_settings)
        self.btn_hud.toggled.connect(self._toggle_hud)
        self.btn_reload.clicked.connect(self._reload_model)
        return bar

    # ------------------------------------------------------------ 动作
    def open_settings(self) -> None:
        if self._settings is None:
            self._settings = SettingsDialog(self.bridge, self)
        self._settings.refresh_all()
        self._settings.show()
        self._settings.raise_()
        self._settings.activateWindow()

    def _reload_model(self) -> None:
        self.bridge.run(self.bridge.svc.model_start,
                        on_ok=lambda _r: self.bridge.toast.emit("正在重载模型"),
                        on_fail=lambda e: self.bridge.toast.emit(e))

    def _toggle_hud(self, checked: bool) -> None:
        if checked and self._hud is None:
            self._hud = HudWidget(self)
            self.bridge.event.connect(self._hud.update_event)
            self._hud.activate_main.connect(self._raise_main)
            geo = self.screen().availableGeometry()
            self._hud.move(geo.right() - self._hud.width() - 24, geo.top() + 96)
        if self._hud is not None:
            self._hud.show() if checked else self._hud.hide()

    def _raise_main(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        if self._hud is not None:
            self._hud.close()
        super().closeEvent(event)

    # ------------------------------------------------------------ 信号
    def _on_engine(self, eng: dict) -> None:
        state = eng.get("state", "idle")
        color = {"ready": theme.OK, "loading": theme.WARN, "error": theme.BAD}.get(state, theme.DIM)
        text = eng.get("message") or "未启动"
        if state == "ready":
            text = (eng.get("model") or "模型就绪").replace("\\", "/").split("/")[-1]
        self.engine_pill.setText(f"<span style='color:{color}'>●</span> {text}")

    def _toast(self, msg: str) -> None:
        self.statusBar().showMessage(msg, 4000)

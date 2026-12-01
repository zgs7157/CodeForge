"""设置 / 模型库弹窗：左侧导航 + 右侧页面栈，对齐旧网页版设置弹窗。

页面复用既有面板：账号与档案、模型与云端（来源 / Key / 本地模型）、通用偏好。
"""
from __future__ import annotations

from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from app.qt.bridge import Bridge
from app.qt.account_panel import AccountPanel
from app.qt.settings_panel import SettingsPanel
from app.qt.cloud_panels import SourcePanel, ApiKeyPanel, LocalModelPanel


class SettingsDialog(QDialog):
    def __init__(self, bridge: Bridge, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.bridge = bridge
        self.setWindowTitle("设置")
        self.resize(820, 620)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 左导航
        nav = QWidget()
        nav.setObjectName("Sidebar")
        self._nav_layout = QVBoxLayout(nav)
        self._nav_layout.setContentsMargins(8, 8, 8, 8)
        self._nav_layout.setSpacing(2)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.stack = QStackedWidget()
        self._pages: list[tuple[str, QWidget, QPushButton]] = []

        root.addWidget(nav, 0)
        root.addWidget(self.stack, 1)

        self._add_page("账号与档案", AccountPanel(bridge))
        self._add_page("推理来源", SourcePanel(bridge))
        self._add_page("API Key", ApiKeyPanel(bridge))
        self._add_page("通用", SettingsPanel(bridge))
        self._add_page("本地模型", LocalModelPanel(bridge))

        self.nav_group.buttonClicked.connect(lambda b: self.stack.setCurrentIndex(
            self._pages.index(next(p for p in self._pages if p[2] is b))))

    def _add_page(self, title: str, widget: QWidget) -> None:
        btn = QPushButton(title)
        btn.setObjectName("SetNav")
        btn.setCheckable(True)
        self.nav_group.addButton(btn)
        self._nav_layout.addWidget(btn)
        idx = self.stack.addWidget(widget)
        self._pages.append((title, widget, btn))
        if idx == 0:
            btn.setChecked(True)

    def refresh_all(self) -> None:
        for _t, w, _b in self._pages:
            if hasattr(w, "refresh"):
                try:
                    w.refresh()
                except Exception:
                    pass

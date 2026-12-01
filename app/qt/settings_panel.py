"""设置面板：界面偏好、清除记忆、关于与运行说明。"""
from __future__ import annotations

from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from app.qt import theme
from app.qt.bridge import Bridge
from app import prefs

VERSION = "1.2.0"


class SettingsPanel(QWidget):
    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(12)

        title = QLabel("设置")
        title.setStyleSheet("font-size:16px;font-weight:700;")
        root.addWidget(title)

        # 偏好
        pref_card = QWidget()
        pref_card.setObjectName("Card")
        pv = QVBoxLayout(pref_card)
        self.pref_label = QLabel("")
        self.pref_label.setObjectName("Muted")
        self.pref_label.setWordWrap(True)
        self.btn_reset_prefs = QPushButton("清除本地偏好记忆")
        pv.addWidget(self.pref_label)
        pv.addWidget(self.btn_reset_prefs)
        root.addWidget(pref_card)

        # 关于
        about = QWidget()
        about.setObjectName("Card")
        av = QVBoxLayout(about)
        self.about_label = QLabel(f"CodeForge 铸码工坊 · 桌面版 {VERSION}")
        self.about_label.setStyleSheet("font-weight:700;")
        note = QLabel("原生 Qt 桌面应用，无本地回环端口、无浏览器窗口；项目与配置都保存在本机。"
                      "关闭主窗口即退出整个客户端，后台引擎线程随之结束。")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        av.addWidget(self.about_label)
        av.addWidget(note)
        root.addWidget(about)
        root.addStretch(1)

        self.btn_reset_prefs.clicked.connect(self._reset_prefs)

    def refresh(self) -> None:
        p = prefs.load()
        mode = "电脑 Agent" if p.get("mode") == "agent" else "代码工坊"
        lang = p.get("language", "auto")
        self.pref_label.setText(
            f"当前偏好：{mode} · 等级 {p.get('level', 'standard')} · 语言 {lang} · "
            f"全部允许：{'是' if p.get('allowAll') else '否'}")

    def _reset_prefs(self) -> None:
        prefs.reset()
        self.refresh()
        self.bridge.toast.emit("偏好已清除，重启后生效")

"""CodeForge 桌面悬浮窗：无边框置顶小窗，实时显示当前任务进度。

路线 C 不再起独立进程、不轮询回环端口；由主窗口把服务事件经 Bridge 转发过来更新。
拖动移动位置，✕ 关闭，双击唤起主界面。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from app.qt import theme

CODE_STAGES = ["plan", "generate", "project", "static", "testgen", "test",
               "repair", "review", "done"]
AGENT_STAGES = ["plan", "generate", "action", "done"]

_STATUS_COLOR = {"running": theme.ACCENT, "pending": theme.WARN, "ok": theme.OK,
                 "fail": theme.BAD, "info": theme.MUTED}
_MODE_LABEL = {"code": "代码工坊", "agent": "电脑 Agent"}


class HudWidget(QWidget):
    activate_main = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setFixedSize(320, 132)
        self._drag_pos: QPoint | None = None
        self._mode = "code"
        self._status = "idle"

        self._build()
        self._reset()

    def _build(self) -> None:
        self.setObjectName("Hud")
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        top = QHBoxLayout()
        self.dot = QLabel("●")
        self.head = QLabel("CodeForge · 待命")
        self.head.setStyleSheet("font-weight:700;")
        self.step = QLabel("")
        self.step.setObjectName("Dim")
        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(20, 20)
        self.close_btn.clicked.connect(self.close)
        top.addWidget(self.dot)
        top.addWidget(self.head, 1)
        top.addWidget(self.step)
        top.addWidget(self.close_btn)
        root.addLayout(top)

        self.msg = QLabel("没有正在处理的任务")
        self.msg.setObjectName("Muted")
        self.msg.setWordWrap(True)
        root.addWidget(self.msg)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        root.addWidget(self.bar)

        self.foot = QLabel("双击打开主界面")
        self.foot.setObjectName("Dim")
        root.addWidget(self.foot)

    # ------------------------------------------------------------ 状态
    def _reset(self) -> None:
        self._status = "idle"
        self.dot.setStyleSheet(f"color:{theme.DIM};")
        self.head.setText("CodeForge · 待命")
        self.step.setText("")
        self.msg.setText("没有正在处理的任务")
        self.bar.setValue(0)
        self.foot.setText("双击打开主界面")

    def update_event(self, ev: dict) -> None:
        phase = ev.get("phase")
        status = ev.get("status", "info")
        msg = ev.get("message", "") or ""

        if phase == "approval":
            self._status = "pending"
            self.dot.setStyleSheet(f"color:{theme.WARN};")
            self.head.setText(f"CodeForge · {_MODE_LABEL.get(self._mode, '待命')}")
            self.msg.setText("⚠ 等你批准这个操作")
            self.foot.setText("⚠ 等你批准 · 双击打开主界面")
            return

        stages = CODE_STAGES if phase in CODE_STAGES else AGENT_STAGES
        if phase in CODE_STAGES:
            self._mode = "code"
        elif phase in AGENT_STAGES:
            self._mode = "agent"

        if phase in stages:
            idx = stages.index(phase)
            total = len(stages)
            self._status = status
            self.step.setText(f"{idx + 1}/{total} 步")
            self.bar.setValue(round((idx / total) * 100))
            color = _STATUS_COLOR.get(status, theme.MUTED)
            self.dot.setStyleSheet(f"color:{color};")
            self.head.setText(f"CodeForge · {_MODE_LABEL[self._mode]}")
            if msg:
                self.msg.setText(msg[:40])
            if status == "ok":
                self.foot.setText("完成 · 双击打开主界面")
            elif status == "fail":
                self.foot.setText("已停止 · 双击打开主界面")
            else:
                self.foot.setText("进行中 · 双击打开主界面")
            return

        if phase == "result":
            self._status = "ok"
            self.bar.setValue(100)
            self.dot.setStyleSheet(f"color:{theme.OK};")
            self.msg.setText(msg or "任务完成")
            self.foot.setText("完成 · 双击打开主界面")
            return
        if phase == "error":
            self._status = "fail"
            self.dot.setStyleSheet(f"color:{theme.BAD};")
            self.msg.setText(msg[:40] or "任务出错")
            self.foot.setText("已停止 · 双击打开主界面")
            return
        if phase == "__end__":
            self._reset()
            return
        if msg:
            self.msg.setText(msg[:40])

    # ------------------------------------------------------------ 拖动 / 双击
    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            e.accept()

    def mouseMoveEvent(self, e) -> None:
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)
            e.accept()

    def mouseReleaseEvent(self, _e) -> None:
        self._drag_pos = None

    def mouseDoubleClickEvent(self, _e) -> None:
        self.activate_main.emit()

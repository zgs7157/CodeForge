"""主窗口侧栏：新任务、主项目 / 归档列表、清理历史、底部用户行。

对齐旧网页版左侧栏结构；项目操作通过右键菜单完成，复用 AppService 既有方法。
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QInputDialog, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPushButton,
                               QLabel, QVBoxLayout, QWidget)

from app.qt import theme
from app.qt.bridge import Bridge

ROLE_NAME = Qt.UserRole
ROLE_ARCH = Qt.UserRole + 1


class Sidebar(QWidget):
    new_task = Signal()
    open_settings = Signal()
    load_project = Signal(str)

    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._build()
        self.bridge.projects_changed.connect(self.refresh)
        self.bridge.user_changed.connect(self._refresh_user)
        self.refresh()
        self._refresh_user()

    def _build(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 16, 12, 12)
        v.setSpacing(6)

        self.btn_new = QPushButton("✏️  新工作任务")
        self.btn_new.setObjectName("SideNew")
        v.addWidget(self.btn_new)

        v.addWidget(_sec("项目"))
        self.list_main = QListWidget()
        v.addWidget(self.list_main, 3)

        v.addWidget(_sec("归档"))
        self.list_archive = QListWidget()
        v.addWidget(self.list_archive, 1)

        self.btn_clear = QPushButton("清理历史项目")
        self.btn_clear.setObjectName("SideNew")
        v.addWidget(self.btn_clear)

        v.addStretch(1)

        # 用户行
        self.user_row = QWidget()
        self.user_row.setObjectName("UserRow")
        ur = QHBoxLayout(self.user_row)
        ur.setContentsMargins(8, 9, 8, 9)
        self.avatar = QPushButton("?")
        self.avatar.setObjectName("Avatar")
        self.avatar.setFixedSize(28, 28)
        self.uname = QLabel("未登录")
        self.uname.setObjectName("Muted")
        self.btn_gear = QPushButton("⚙")
        self.btn_gear.setObjectName("SideNew")
        self.btn_gear.setFixedSize(30, 30)
        ur.addWidget(self.avatar)
        ur.addWidget(self.uname, 1)
        ur.addWidget(self.btn_gear)
        v.addWidget(self.user_row)

        # 信号
        self.btn_new.clicked.connect(self.new_task.emit)
        self.btn_gear.clicked.connect(self.open_settings.emit)
        self.user_row.mousePressEvent = lambda _e: self.open_settings.emit()
        self.btn_clear.clicked.connect(self._clear)
        self.list_main.itemClicked.connect(lambda it: self._select(it, False))
        self.list_archive.itemClicked.connect(lambda it: self._select(it, True))
        self.list_main.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_archive.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_main.customContextMenuRequested.connect(
            lambda p: self._menu(p, self.list_main, False))
        self.list_archive.customContextMenuRequested.connect(
            lambda p: self._menu(p, self.list_archive, True))

    # ------------------------------------------------------------ 数据
    def refresh(self) -> None:
        self._fill(self.list_main, self.bridge.svc.projects(), False)
        self._fill(self.list_archive, self.bridge.svc.archive(), True)

    def _fill(self, lst: QListWidget, items: list[dict], archived: bool) -> None:
        lst.clear()
        for p in items:
            tag = f" · {p['level']}" if p.get("level") else ""
            zipmark = " · 📦" if p.get("zip") else ""
            icon = "🗄" if archived else "📁"
            it = QListWidgetItem(f"{icon} {p['name']}{tag}{zipmark}\n{p['time']}")
            it.setData(ROLE_NAME, p["name"])
            it.setData(ROLE_ARCH, archived)
            lst.addItem(it)

    def _refresh_user(self) -> None:
        svc = self.bridge.svc
        name = svc.session.get("name", "") if svc.is_logged_in() else ""
        self.uname.setText(name or "未登录")
        self.uname.setObjectName("Muted" if not name else "Text")
        self.avatar.setText((name or "?")[0:1].upper())

    def _select(self, item: QListWidgetItem, archived: bool) -> None:
        if not archived:
            self.load_project.emit(item.data(ROLE_NAME))

    # ------------------------------------------------------------ 右键菜单
    def _menu(self, pos, lst: QListWidget, archived: bool) -> None:
        item = lst.itemAt(pos)
        if not item:
            return
        name = item.data(ROLE_NAME)
        menu = QMenu(self)
        if not archived:
            menu.addAction("打开目录", lambda: self._open(name))
            menu.addAction("下载 ZIP", lambda: self._zip(name))
            menu.addAction("改名", lambda: self._rename(name))
            menu.addAction("归档", lambda: self._archive(name))
            menu.addAction("删除", lambda: self._delete(name))
        else:
            menu.addAction("恢复", lambda: self._unarchive(name))
            menu.addAction("删除", lambda: self._delete(name))
        menu.exec(lst.viewport().mapToGlobal(pos))

    def _open(self, name: str) -> None:
        try:
            self.bridge.svc.open_project(name)
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _zip(self, name: str) -> None:
        zp = self.bridge.svc.zip_path(name)
        if not zp:
            self.bridge.toast.emit("还没生成压缩包")
            return
        target, _ = QFileDialog.getSaveFileName(self, "导出 ZIP", f"{name}.zip", "ZIP (*.zip)")
        if not target:
            return
        shutil.copyfile(zp, target)
        self.bridge.toast.emit("已导出 ZIP")

    def _rename(self, name: str) -> None:
        new, ok = QInputDialog.getText(self, "重命名", "新项目名称：", text=name)
        if not ok or not new.strip():
            return
        try:
            self.bridge.svc.rename_project(name, new.strip())
            self.bridge.toast.emit("已改名")
            self.refresh()
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _archive(self, name: str) -> None:
        if QMessageBox.question(self, "归档", f"归档项目「{name}」？归档后不在主列表显示。") \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            self.bridge.svc.archive_project(name)
            self.bridge.toast.emit("已归档")
            self.refresh()
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _unarchive(self, name: str) -> None:
        try:
            self.bridge.svc.unarchive_project(name)
            self.bridge.toast.emit("已恢复")
            self.refresh()
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _delete(self, name: str) -> None:
        if QMessageBox.question(self, "删除", f"删除项目「{name}」？文件和 ZIP 都会删掉，不可恢复。",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            self.bridge.svc.delete_project(name)
            self.bridge.toast.emit("已删除")
            self.refresh()
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _clear(self) -> None:
        if not self.bridge.svc.is_logged_in():
            self.bridge.toast.emit("请先登录后再清理历史项目")
            return
        if QMessageBox.question(self, "清理历史", "清理所有未归档的历史项目？归档保留，此操作不可恢复。",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            res = self.bridge.svc.clear_projects()
            self.bridge.toast.emit(f"已清理 {res.get('deleted', 0)} 个项目")
            self.refresh()
        except Exception as e:
            self.bridge.toast.emit(str(e))


def _sec(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("SideSec")
    return lb

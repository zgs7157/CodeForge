"""服务桥接：把 AppService 的后台事件/状态转成 Qt 信号，并提供后台任务执行器。"""
from __future__ import annotations

import traceback
from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal, QTimer

from app import service as service_mod


class Worker(QThread):
    """在后台线程执行一个返回值的函数，结果/错误回主线程。"""

    ok = Signal(object)
    fail = Signal(str)

    def __init__(self, func: Callable, *args, **kwargs) -> None:
        super().__init__()
        self._func = func
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            self.ok.emit(self._func(*self._args, **self._kwargs))
        except Exception as e:  # noqa: BLE001 - 透传到界面弹窗
            self.fail.emit(f"{e}\n{traceback.format_exc()[-800:]}")


class Bridge(QObject):
    event = Signal(dict)              # 任务进度事件
    engine = Signal(dict)             # 引擎状态快照
    toast = Signal(str)               # 轻提示
    approval = Signal(dict)           # Agent / 试运行审批请求
    user_changed = Signal()            # 登录态变化
    projects_changed = Signal()        # 项目列表有增删改

    def __init__(self, svc: service_mod.AppService | None = None) -> None:
        super().__init__()
        self.svc = svc or service_mod.SERVICE
        self._bound = False
        self._workers: set[Worker] = set()
        self._timer = QTimer(self)
        self._timer.setInterval(2000)
        self._timer.timeout.connect(self._poll_engine)

    def bind(self) -> None:
        if self._bound:
            return
        self._bound = True
        # 审批由 service 内部 Event 挂起：界面监听 approval 信号后调 svc.approve(...) 解除。
        self.svc.on_event = self._on_event
        self._timer.start()

    # ------------------------------------------------------------ 回调转发
    def _on_event(self, ev: dict) -> None:
        phase = ev.get("phase")
        if phase == "approval":
            self.approval.emit(ev.get("request") or {})
        self.event.emit(ev)

    def _poll_engine(self) -> None:
        self.engine.emit(dict(self.svc.engine))

    # ------------------------------------------------------------ 便捷调用
    def run(self, func: Callable, *args, on_ok: Callable | None = None,
            on_fail: Callable | None = None, **kwargs) -> Worker:
        w = Worker(func, *args, **kwargs)
        if on_ok:
            w.ok.connect(on_ok)
        if on_fail:
            w.fail.connect(on_fail)
        # 必须保留 Python 侧强引用：局部变量一回收，底层 QThread 会在运行中被析构，
        # 表现为点击「开始铸造」后进程直接崩溃（0xc0000409）。任务结束后再释放。
        self._workers.add(w)

        def _drop() -> None:
            self._workers.discard(w)
            w.deleteLater()

        w.finished.connect(_drop)
        w.start()
        return w

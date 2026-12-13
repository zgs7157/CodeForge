"""任务执行面板：代码工坊 / 电脑 Agent、进度阶段、日志、产物查看、审批。"""
from __future__ import annotations

import os
import time
import shutil

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QPushButton, QTabWidget, QTextEdit,
                               QVBoxLayout, QWidget, QFrame, QMessageBox)

from app.qt import theme
from app.qt.bridge import Bridge
from app import prefs

CHIP_PROMPTS = {
    "CSV 统计分析工具": "写一个命令行工具，读取 CSV 文件，统计每个部门的平均工资和人数，支持 --file 参数，文件不存在或格式错误时给出友好提示。",
    "批量重命名脚本": "写一个批量重命名脚本，按规则给指定目录下的文件加序号前缀，支持 --dry-run 预览、--pattern 过滤，并防止覆盖已有文件。",
    "带测试的日期计算库": "写一个日期工具库，提供两个函数：计算两个日期之间的工作日数量和判断某天是否为节假日，要有完整单元测试。",
    "命令行记账本": "写一个命令行记账本，数据存本地 JSON，支持添加、删除、列出、按月份汇总支出，输出对齐的表格。",
    "文件去重工具": "写一个文件去重工具，扫描指定目录，按内容哈希找出重复文件，列出结果并支持 --delete 安全删除。",
}

STAGES_CODE = [("plan", "需求解析"), ("generate", "生成代码"), ("project", "写入项目"),
               ("static", "静态检查"), ("testgen", "编写测试"), ("test", "运行测试"),
               ("repair", "自修复"), ("review", "代码审查"), ("done", "打包交付")]
STAGES_AGENT = [("plan", "接管电脑"), ("generate", "思考决策"), ("action", "执行动作"),
                ("done", "收尾")]

STAGE_MAP = {k: k for k, _ in STAGES_CODE}


class TaskPanel(QWidget):
    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self.busy = False
        self.task_id: str | None = None
        self.mode = "code"
        self.level = "standard"
        self.files: dict[str, str] = {}
        self.current: str | None = None
        self.pending: dict | None = None
        self.project: str | None = None
        self._stage_rows: dict[str, tuple[QLabel, QLabel]] = {}
        self.prefs = prefs.load()
        self._t0 = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        self._build()
        self._apply_prefs()
        self.bridge.event.connect(self._on_event)

    # ------------------------------------------------------------ 构建
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(12)
        root.addWidget(self._build_left(), 0)
        root.addWidget(self._build_right(), 1)

    def _build_left(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)
        w.setFixedWidth(380)

        # 模式
        mode_row = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        self.btn_code = QPushButton("代码工坊")
        self.btn_agent = QPushButton("电脑 Agent")
        for b in (self.btn_code, self.btn_agent):
            b.setCheckable(True)
            self.mode_group.addButton(b)
            mode_row.addWidget(b)
        self.btn_code.setChecked(True)
        v.addLayout(mode_row)
        self.mode_hint = QLabel("代码工坊：输入需求 → 生成代码 → 自测 → 交付")
        self.mode_hint.setObjectName("Muted")
        self.mode_hint.setWordWrap(True)
        v.addWidget(self.mode_hint)

        self.allow_all = QCheckBox("全部允许：Agent 执行动作不再逐条确认（危险命令仍会拦下问）")
        self.allow_all.setVisible(False)
        v.addWidget(self.allow_all)

        # 需求
        v.addWidget(_label("需求描述"))
        self.req = QPlainTextEdit()
        self.req.setPlaceholderText("用一句话说清你要什么，例如：写一个命令行工具，读取 CSV，输出每个部门的平均工资，要有参数校验和异常提示。")
        self.req.setFixedHeight(110)
        self.req.textChanged.connect(self._count)
        v.addWidget(self.req)
        self.counter = QLabel("0 字")
        self.counter.setObjectName("Dim")
        v.addWidget(self.counter)

        self.req_hint = QLabel("")
        self.req_hint.setStyleSheet(f"color:{theme.WARN};font-size:12px;")
        self.req_hint.setWordWrap(True)
        self.req_hint.setVisible(False)
        v.addWidget(self.req_hint)

        v.addWidget(_label("示例需求（点一下自动填进上面的框）"))
        chips = QGridLayout()
        chips.setSpacing(6)
        positions = list(CHIP_PROMPTS.items())
        for i, (text, _prompt) in enumerate(positions):
            b = QPushButton(text)
            b.setObjectName("Chip")
            b.clicked.connect(lambda _x, p=CHIP_PROMPTS[text]: self._apply_chip(p))
            chips.addWidget(b, i // 3, i % 3)
        v.addLayout(chips)

        # 语言（工坊）
        v.addWidget(_label("目标语言"))
        self.lang = QComboBox()
        for code, label in self.bridge.svc.langs().items():
            self.lang.addItem(label, code)
        self.lang.setCurrentIndex(0)
        v.addWidget(self.lang)

        # 等级
        v.addWidget(_label("推理等级（越高越稳，也越慢）"))
        lv_row = QHBoxLayout()
        self.level_group = QButtonGroup(self)
        self.level_group.setExclusive(True)
        self._level_btns: dict[str, QPushButton] = {}
        for key, meta in self.bridge.svc.levels().items():
            b = QPushButton(meta["label"])
            b.setCheckable(True)
            b.setProperty("level", key)
            self.level_group.addButton(b)
            self._level_btns[key] = b
            lv_row.addWidget(b)
            if key == self.level:
                b.setChecked(True)
        v.addLayout(lv_row)
        self.lv_desc = QLabel("")
        self.lv_desc.setObjectName("Muted")
        self.lv_desc.setWordWrap(True)
        v.addWidget(self.lv_desc)

        # 动作
        self.btn_run = QPushButton("开始铸造")
        self.btn_run.setObjectName("Primary")
        v.addWidget(self.btn_run)
        self.btn_cancel = QPushButton("取消任务")
        self.btn_cancel.setVisible(False)
        v.addWidget(self.btn_cancel)
        self.btn_emergency = QPushButton("紧急关停所有任务")
        v.addWidget(self.btn_emergency)

        self.foot_hint = QLabel("生成物落在 projects/：自动落盘 → 写测试 → 跑测试 → 自修复 → 打包 zip。")
        self.foot_hint.setObjectName("Dim")
        self.foot_hint.setWordWrap(True)
        v.addWidget(self.foot_hint)
        v.addStretch(1)

        # 信号
        self.btn_code.clicked.connect(lambda: self._set_mode("code"))
        self.btn_agent.clicked.connect(lambda: self._set_mode("agent"))
        self.level_group.buttonClicked.connect(self._on_level)
        self.lang.currentIndexChanged.connect(lambda: self._save_prefs())
        self.allow_all.toggled.connect(lambda: self._save_prefs())
        self.btn_run.clicked.connect(self._start)
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_emergency.clicked.connect(self._emergency)
        self._refresh_level_desc()
        return w

    def _build_right(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)

        # 审批条
        self.approval = QFrame()
        self.approval.setObjectName("Card")
        av = QVBoxLayout(self.approval)
        self.ap_head = QLabel("⚠ Agent 请求执行操作，需要你批准")
        self.ap_head.setStyleSheet(f"color:{theme.WARN};font-weight:700;")
        self.ap_body = QTextEdit()
        self.ap_body.setReadOnly(True)
        self.ap_body.setMaximumHeight(130)
        ap_row = QHBoxLayout()
        self.ap_deny = QPushButton("拒绝")
        self.ap_allow = QPushButton("允许")
        self.ap_allow.setObjectName("Primary")
        self.ap_allow_all = QPushButton("允许，并全部允许")
        ap_row.addWidget(self.ap_deny)
        ap_row.addWidget(self.ap_allow)
        ap_row.addWidget(self.ap_allow_all)
        av.addWidget(self.ap_head)
        av.addWidget(self.ap_body)
        av.addLayout(ap_row)
        self.approval.setVisible(False)
        v.addWidget(self.approval)

        # 进度标题 + 计时
        tl_row = QHBoxLayout()
        self.tl_title = QLabel("铸造进度")
        self.tl_title.setStyleSheet("font-weight:700;color:" + theme.TEXT + ";")
        self.elapsed = QLabel("--")
        self.elapsed.setObjectName("Dim")
        tl_row.addWidget(self.tl_title)
        tl_row.addStretch(1)
        tl_row.addWidget(self.elapsed)
        v.addLayout(tl_row)

        # 阶段
        self.stage_box = QVBoxLayout()
        v.addLayout(self.stage_box)
        self._build_stages("code")

        # 产物 / 测试 / 日志
        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(240)
        self.tabs.setDocumentMode(True)
        self.file_list = QListWidget()
        self.code_view = QTextEdit()
        self.code_view.setReadOnly(True)
        self.code_view.setObjectName("Code")
        file_page = QWidget()
        fl = QHBoxLayout(file_page)
        self.file_list.setFixedWidth(220)
        fl.addWidget(self.file_list)
        fl.addWidget(self.code_view, 1)
        self.test_view = QTextEdit()
        self.test_view.setReadOnly(True)
        self.test_view.setObjectName("Code")
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setObjectName("Log")
        self.tabs.addTab(file_page, "产物文件")
        self.tabs.addTab(self.test_view, "测试报告")
        self.tabs.addTab(self.log_view, "运行日志")
        v.addWidget(self.tabs, 1)

        delivery_row = QHBoxLayout()
        self.delivery = QLabel("")
        self.delivery.setObjectName("Muted")
        self.delivery.setWordWrap(True)
        self.btn_open_dir = QPushButton("打开目录")
        self.btn_zip = QPushButton("下载 ZIP")
        self.btn_runit = QPushButton("试运行")
        self.btn_open_dir.setEnabled(False)
        self.btn_zip.setEnabled(False)
        self.btn_runit.setEnabled(False)
        delivery_row.addWidget(self.delivery, 1)
        delivery_row.addWidget(self.btn_runit)
        delivery_row.addWidget(self.btn_open_dir)
        delivery_row.addWidget(self.btn_zip)
        v.addLayout(delivery_row)

        self.ap_deny.clicked.connect(lambda: self._decide("deny", False))
        self.ap_allow.clicked.connect(lambda: self._decide("allow", False))
        self.ap_allow_all.clicked.connect(lambda: self._decide("allow", True))
        self.file_list.itemClicked.connect(self._show_file)
        self.btn_open_dir.clicked.connect(self._open_project)
        self.btn_zip.clicked.connect(self._download_zip)
        self.btn_runit.clicked.connect(self._run_it)
        return w

    def _build_stages(self, mode: str) -> None:
        # 清空旧行
        while self.stage_box.count():
            item = self.stage_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._stage_rows.clear()
        stages = STAGES_AGENT if mode == "agent" else STAGES_CODE
        for key, name in stages:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 2, 0, 2)
            dot = QLabel("●")
            dot.setFixedWidth(16)
            name_lb = QLabel(name)
            name_lb.setFixedWidth(90)
            state_lb = QLabel("等待")
            state_lb.setObjectName("Dim")
            msg_lb = QLabel("")
            msg_lb.setObjectName("Muted")
            rl.addWidget(dot)
            rl.addWidget(name_lb)
            rl.addWidget(state_lb)
            rl.addWidget(msg_lb, 1)
            self.stage_box.addWidget(row)
            self._stage_rows[key] = (dot, state_lb, msg_lb)

    # ------------------------------------------------------------ 交互状态
    def _set_mode(self, mode: str) -> None:
        self.mode = mode
        self.allow_all.setVisible(mode == "agent")
        self.lang.setVisible(mode == "code")
        self.mode_hint.setText(
            "电脑 Agent：自己规划步骤、动手操作，动作逐条等你批准" if mode == "agent"
            else "代码工坊：输入需求 → 生成代码 → 自测 → 交付")
        self.foot_hint.setText(
            "Agent 的工作目录在 projects/：每步动手前都会先问你要不要批准，全部允许后不再逐条打扰。"
            if mode == "agent"
            else "生成物落在 projects/：自动落盘 → 写测试 → 跑测试 → 自修复 → 打包 zip。")
        self.btn_run.setText("交给 Agent" if mode == "agent" else "开始铸造")
        self.tl_title.setText("Agent 运行轨迹" if mode == "agent" else "铸造进度")
        self._build_stages(mode)
        self._refresh_level_desc()
        self._save_prefs()

    def _on_level(self, btn: QPushButton) -> None:
        self.level = btn.property("level")
        self._refresh_level_desc()
        self._save_prefs()

    def _refresh_level_desc(self) -> None:
        meta = self.bridge.svc.levels().get(self.level, {})
        self.lv_desc.setText(meta.get("desc", ""))

    def _apply_prefs(self) -> None:
        p = self.prefs
        self._set_mode(p.get("mode", "code"))
        self.level = p.get("level", "standard")
        btn = self._level_btns.get(self.level)
        if btn:
            btn.setChecked(True)
        idx = self.lang.findData(p.get("language", "auto"))
        if idx >= 0:
            self.lang.setCurrentIndex(idx)
        self.allow_all.setChecked(bool(p.get("allowAll", False)))
        self._refresh_level_desc()

    def _save_prefs(self) -> None:
        prefs.save({"mode": self.mode, "level": self.level,
                    "language": self.lang.currentData(), "allowAll": self.allow_all.isChecked()})

    def _count(self) -> None:
        text = self.req.toPlainText()
        self.counter.setText(f"{len(text)} 字")
        if text.strip() and self.req_hint.isVisible():
            self.req_hint.setVisible(False)

    def _apply_chip(self, prompt: str) -> None:
        self.req.setPlainText(prompt)
        self.req.setFocus()
        self._count()

    def _start_timer(self) -> None:
        self._t0 = time.time()
        self.elapsed.setText("0s")
        self._timer.start()

    def _stop_timer(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        self.elapsed.setText(f"{round(time.time() - self._t0)}s")

    # ------------------------------------------------------------ 启动 / 控制
    def _start(self) -> None:
        req = self.req.toPlainText().strip()
        if not req:
            self.req_hint.setText("先写需求，或点下面任意一个示例自动填入")
            self.req_hint.setVisible(True)
            self.req.setFocus()
            self.bridge.toast.emit("先写需求")
            return
        if self.busy:
            self.req_hint.setText("任务进行中，先取消再开新任务")
            self.req_hint.setVisible(True)
            self.bridge.toast.emit("任务进行中，先取消再开新任务")
            return
        if self.bridge.svc.engine.get("state") != "ready":
            self.req_hint.setText("本地模型还没加载好，等右上角指示灯变绿再点")
            self.req_hint.setVisible(True)
            self.bridge.toast.emit("本地模型还没加载好，等指示灯变绿")
            return
        self.req_hint.setVisible(False)

        self._reset_run()
        self.busy = True
        self._set_busy_ui(True)
        if self.mode == "agent":
            policy = "auto" if self.allow_all.isChecked() else "ask"
            self.bridge.run(self.bridge.svc.start_agent, req, self.level, policy,
                            on_ok=self._on_started, on_fail=self._on_start_fail)
        else:
            lang = self.lang.currentData()
            self.bridge.run(self.bridge.svc.start_code, req, lang, self.level,
                            on_ok=self._on_started, on_fail=self._on_start_fail)

    def _reset_run(self) -> None:
        self._stop_timer()
        self.elapsed.setText("--")
        self.files.clear()
        self.current = None
        self.project = None
        self.file_list.clear()
        self.code_view.clear()
        self.test_view.clear()
        self.log_view.clear()
        self.delivery.setText("")
        for dot, state_lb, msg_lb in self._stage_rows.values():
            state_lb.setText("等待")
            msg_lb.setText("")
            dot.setStyleSheet(f"color:{theme.DIM};")
        self.btn_open_dir.setEnabled(False)
        self.btn_zip.setEnabled(False)
        self.btn_runit.setEnabled(False)

    def _set_busy_ui(self, busy: bool) -> None:
        self.btn_run.setEnabled(not busy)
        self.btn_cancel.setVisible(busy)
        if not busy:
            self.btn_run.setText("交给 Agent" if self.mode == "agent" else "开始铸造")

    def _on_started(self, tid: str) -> None:
        self.task_id = tid
        self._start_timer()
        self._append_log("任务已开始")

    def _on_start_fail(self, err: str) -> None:
        self.busy = False
        self._set_busy_ui(False)
        self._append_log("失败：" + err.split("\n")[0])
        self.bridge.toast.emit(err.split("\n")[0])

    def _cancel(self) -> None:
        if not self.task_id:
            return
        try:
            self.bridge.svc.cancel(self.task_id)
            self._append_log("已请求取消任务")
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _emergency(self) -> None:
        res = self.bridge.svc.emergency_stop()
        self.bridge.toast.emit(f"已紧急关停，结束 {res.get('stopped', 0)} 个任务")
        self.busy = False
        self._set_busy_ui(False)

    # ------------------------------------------------------------ 事件
    def _on_event(self, ev: dict) -> None:
        phase = ev.get("phase")
        if phase == "approval":
            self._show_approval(ev.get("request") or {})
            return
        if phase == "thought":
            self._append_log("💭 " + ev.get("message", ""))
            return
        if phase == "log":
            self._append_log(ev.get("message", ""))
            return
        if phase == "file":
            name = (ev.get("message") or "").split("（")[0]
            if ev.get("detail"):
                self.files[name] = ev["detail"]
                self._refresh_files()
            return
        if phase == "action":
            self._set_stage("action", ev.get("status"), ev.get("message", ""))
            self._append_log(ev.get("message", "") + ("\n" + str(ev.get("detail"))[:800] if ev.get("detail") else ""))
            return
        if phase in STAGE_MAP:
            self._set_stage(phase, ev.get("status"), ev.get("message", ""))
        if phase == "test" and ev.get("detail"):
            self.test_view.setPlainText(ev["detail"])
        self._append_log(ev.get("message", ""))
        if ev.get("detail") and phase not in ("file", "test"):
            self._append_log("   " + str(ev["detail"])[:2000])

        if phase in ("result", "error", "__end__"):
            self._finish(ev)

    def _set_stage(self, key: str, status: str, msg: str) -> None:
        row = self._stage_rows.get(key)
        if not row:
            return
        dot, state_lb, msg_lb = row
        color = {"running": theme.ACCENT, "ok": theme.OK, "fail": theme.BAD}.get(status, theme.DIM)
        dot.setStyleSheet(f"color:{color};")
        state_lb.setText({"running": "进行中", "ok": "完成", "fail": "失败"}.get(status, "等待"))
        if msg:
            msg_lb.setText(msg)

    def _append_log(self, text: str) -> None:
        if not text:
            return
        t = time.strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"{t} {text}")

    def _refresh_files(self) -> None:
        self.file_list.clear()
        for path in self.files:
            self.file_list.addItem(QListWidgetItem(path))
        if self.files and self.current not in self.files:
            self.current = next(iter(self.files))
            self._show_file(self.file_list.item(0))

    def _show_file(self, item: QListWidgetItem) -> None:
        self.current = item.text()
        self.code_view.setPlainText(self.files.get(self.current, ""))
        self._refresh_runit()

    def _refresh_runit(self) -> None:
        name = (self.current or "").lower()
        can = bool(self.project) and name.endswith((".py", ".js", ".mjs"))
        self.btn_runit.setEnabled(can)

    # ------------------------------------------------------------ 审批
    def _show_approval(self, req: dict) -> None:
        self.pending = req
        args = req.get("args") or {}
        if req.get("action") == "shell":
            body = f"动作：执行命令\n$ {args.get('command', '')}"
        elif req.get("action") == "run_file":
            body = f"动作：试运行入口文件\n{args.get('entry', '')}"
        else:
            body = "动作：" + req.get("action", "") + "\n" + \
                   "\n".join(f"{k}：{v}" for k, v in args.items())
        self.ap_body.setPlainText(body)
        self.approval.setVisible(True)
        self.tabs.setCurrentIndex(2)

    def _decide(self, decision: str, allow_all: bool) -> None:
        if not self.pending:
            return
        rid = self.pending.get("id")
        try:
            self.bridge.svc.approve(rid, decision, allow_all)
        except Exception as e:
            self.bridge.toast.emit(str(e))
        self._append_log("✅ 已允许" if decision == "allow" else "⛔ 已拒绝")
        if allow_all:
            self.allow_all.setChecked(True)
        self.pending = None
        self.approval.setVisible(False)

    # ------------------------------------------------------------ 收尾
    def _finish(self, ev: dict) -> None:
        self.busy = False
        self._stop_timer()
        self._set_busy_ui(False)
        self.approval.setVisible(False)
        res = ev.get("result")
        if not res and ev.get("detail"):
            try:
                import json
                res = json.loads(ev["detail"])
            except Exception:
                res = None
        if ev.get("phase") == "error":
            self.bridge.toast.emit("任务出错：" + ev.get("message", ""))
            return
        if not res:
            self.bridge.toast.emit("铸造失败")
            return

        if self.mode == "agent" or res.get("workdir"):
            workdir = res.get("workdir", "")
            self.project = workdir.replace("\\", "/").rstrip("/").split("/")[-1] or None
            ok = res.get("ok")
            steps = res.get("steps") or []
            self.delivery.setText(f"{self.project or ''} · {'已完成' if ok else '未完成（步数上限）'} · {len(steps)} 步")
            self.bridge.toast.emit("Agent 执行完毕，成果在 " + self.project if ok
                                   else "Agent 到达步数上限，已停止")
        else:
            proj = res.get("project", "")
            self.project = proj.replace("\\", "/").rstrip("/").split("/")[-1] or None
            tests = res.get("tests") or {}
            files = res.get("files") or []
            self.delivery.setText(
                f"{self.project or ''} · {res.get('level_label', '')} · {res.get('elapsed', 0)}s · "
                f"{len(files)} 个文件" + ("" if res.get("verified") else " · ⚠ 测试未全绿"))
            if tests.get("output"):
                self.test_view.setPlainText(tests["output"])
            self.bridge.toast.emit("铸造完成，测试全绿，可下载 ZIP" if res.get("verified")
                                   else "铸造完成，但测试未全绿，建议看测试报告")
            for f in files:
                name = f if isinstance(f, str) else f.get("name", "")
                if name and name not in self.files:
                    self.files[name] = ""
            self._refresh_files()
        if self.project:
            self.btn_open_dir.setEnabled(True)
            self.btn_zip.setEnabled(True)
        self.bridge.projects_changed.emit()

    def _open_project(self) -> None:
        if not self.project:
            return
        try:
            self.bridge.svc.open_project(self.project)
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _download_zip(self) -> None:
        if not self.project:
            return
        zp = self.bridge.svc.zip_path(self.project)
        if not zp:
            self.bridge.toast.emit("还没生成压缩包")
            return
        target, _ = QFileDialog.getSaveFileName(self, "导出 ZIP", f"{self.project}.zip", "ZIP (*.zip)")
        if not target:
            return
        shutil.copyfile(zp, target)
        self.bridge.toast.emit("已导出 ZIP")

    # ------------------------------------------------------------ 试运行
    def _run_it(self) -> None:
        if not self.project or not self.current:
            return
        entry = os.path.basename(self.current)
        self.bridge.toast.emit("正在请求试运行审批…")
        self.bridge.run(self.bridge.svc.run_file, self.project, entry, self.task_id,
                        on_ok=self._run_ok, on_fail=self._run_fail)

    def _run_ok(self, res: dict) -> None:
        out = res.get("output") or res.get("error") or "无输出"
        self.test_view.setPlainText(f"{out}\n[退出码] {res.get('code', '-')}")
        self.tabs.setCurrentIndex(1)

    def _run_fail(self, err: str) -> None:
        head = err.split("\n")[0]
        self.bridge.toast.emit(head)
        self.test_view.setPlainText("试运行失败：" + head)
        self.tabs.setCurrentIndex(1)

    # ------------------------------------------------------------ 对外操作
    def new_task(self) -> None:
        if self.busy:
            self.bridge.toast.emit("任务进行中，先取消再开新任务")
            return
        self.task_id = None
        self.pending = None
        self.req.clear()
        self._reset_run()
        self.bridge.toast.emit("已开启新任务")

    def load_project(self, name: str) -> None:
        if self.busy:
            self.bridge.toast.emit("任务进行中，先取消再切换")
            return
        try:
            files = self.bridge.svc.project_files(name)
        except Exception as e:
            self.bridge.toast.emit(str(e))
            return
        self._reset_run()
        self.project = name
        self.files.clear()
        for rel in files:
            try:
                data = self.bridge.svc.read_file(name, rel)
                self.files[rel] = data.get("content", "")
            except Exception:
                self.files[rel] = ""
        self._refresh_files()
        self.delivery.setText(name)
        self.btn_open_dir.setEnabled(True)
        self.btn_zip.setEnabled(True)


def _label(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setStyleSheet(f"font-weight:700;color:{theme.TEXT};")
    return lb

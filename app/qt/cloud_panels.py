"""设置弹窗内的云端 / 模型三页：推理来源、API Key、本地模型。

从旧 `ModelPanel` 拆出，对齐旧网页版设置弹窗的五页导航（账号 / 推理来源 /
API Key / 通用 / 本地模型）。三页各自独立刷新与保存，后端按字段合并配置。
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QRadioButton, QVBoxLayout, QWidget)

from app.qt import theme
from app.qt.bridge import Bridge

PROVIDERS = {
    "deepseek": {
        "label": "DeepSeek",
        "base": "https://api.deepseek.com",
        "models": ["deepseek-v4-flash", "deepseek-v4-pro"],
        "note": "V4 Flash 快且便宜，V4 Pro 更稳更贵；旧的 deepseek-chat / deepseek-reasoner 已于 2026-07 下线。",
    },
    "zhipu": {
        "label": "智谱 GLM",
        "base": "https://open.bigmodel.cn/api/paas/v4",
        "models": ["glm-5.4", "glm-5.3", "glm-5.3-flash", "glm-4.7", "glm-4.6"],
        "note": "GLM-5.4 是当前旗舰（原生视觉、1M 上下文）；GLM-5.3 / 4.7 写代码也够用。",
    },
    "claude": {
        "label": "Claude（Anthropic）",
        "base": "https://api.anthropic.com",
        "models": ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5", "claude-sonnet-4-6"],
        "note": "走 Anthropic Messages 协议，Key 形如 sk-ant-...。Sonnet 性价比最好，Opus 更强更贵，Haiku 最快。",
    },
    "moonshot": {
        "label": "Moonshot Kimi",
        "base": "https://api.moonshot.cn/v1",
        "models": ["kimi-k2.6", "kimi-k2.5", "kimi-k2-thinking"],
        "note": "Kimi 长上下文强；kimi-k2-thinking 适合需要推理链的活。",
    },
    "qwen": {
        "label": "通义千问 DashScope",
        "base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": ["qwen3.6-plus", "qwen3.5-plus", "qwen-plus", "qwen-turbo"],
        "note": "DashScope 兼容模式；qwen3.6-plus 综合最稳，qwen-turbo 最便宜。",
    },
    "gemini": {
        "label": "Google Gemini",
        "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "models": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"],
        "note": "走 Gemini 的 OpenAI 兼容端点；Flash 系列延迟低，适合边写边改。",
    },
    "openai": {
        "label": "OpenAI",
        "base": "https://api.openai.com/v1",
        "models": ["gpt-5", "gpt-4.1", "gpt-4o", "gpt-4o-mini", "o4-mini"],
        "note": "官方接口；没有稳定直连条件时可以改用下面的 OpenRouter。",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base": "https://openrouter.ai/api/v1",
        "models": ["openai/gpt-4o-mini", "anthropic/claude-sonnet-4.5",
                   "deepseek/deepseek-chat", "google/gemini-2.5-flash"],
        "note": "一个 Key 调多家模型，模型名写成「厂商/模型」的形式。",
    },
    "custom": {
        "label": "自定义接口",
        "base": "",
        "models": [],
        "note": "任意 OpenAI 兼容接口（或 /anthropic 结尾的 Anthropic 兼容接口）都可以填。",
    },
}

_LOAD_MODE = {"full": "全量", "partial": "部分卸载", "no": "跑不动", "cpu": "CPU"}


# ---------------------------------------------------------------------- 推理来源
class SourcePanel(QWidget):
    """本地模型 / 云端 API 二选一，切换即保存 engine_mode。"""

    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(12)

        card = QWidget()
        card.setObjectName("Card")
        f = QFormLayout(card)
        self.rb_local = QRadioButton("本地模型（GGUF，跑在本机显卡）")
        self.rb_cloud = QRadioButton("云端 API（OpenAI 兼容或 Claude 均可）")
        self.group = QButtonGroup(self)
        self.group.addButton(self.rb_local)
        self.group.addButton(self.rb_cloud)
        f.addRow(self.rb_local)
        f.addRow(self.rb_cloud)
        hint = QLabel("切到云端后，在「API Key」页填接口信息；本地模型在「本地模型」页管理。")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        f.addRow(hint)
        root.addWidget(card)
        root.addStretch(1)

        self.rb_local.toggled.connect(self._save)

    def refresh(self) -> None:
        try:
            cloud = self.bridge.svc.model_catalog().get("cloud") or {}
        except Exception:
            cloud = {}
        mode = cloud.get("engine_mode", "local")
        self.rb_local.blockSignals(True)
        self.rb_cloud.blockSignals(True)
        (self.rb_cloud if mode == "cloud" else self.rb_local).setChecked(True)
        self.rb_local.blockSignals(False)
        self.rb_cloud.blockSignals(False)

    def _save(self) -> None:
        mode = "cloud" if self.rb_cloud.isChecked() else "local"
        try:
            self.bridge.svc.update_cloud_config({"engine_mode": mode})
            self.bridge.toast.emit("推理来源已保存")
        except Exception as e:
            self.bridge.toast.emit(str(e))


# ---------------------------------------------------------------------- API Key
class ApiKeyPanel(QWidget):
    """云端接口：服务商预设 + 可编辑模型下拉 + Key + Base URL + 连接测试。Key 不回显。"""

    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(12)

        card = QWidget()
        card.setObjectName("Card")
        f = QFormLayout(card)

        self.provider = QComboBox()
        for key, spec in PROVIDERS.items():
            self.provider.addItem(spec["label"], key)

        self.model = QComboBox()
        self.model.setEditable(True)   # 下拉是候选，模型名也可以直接敲
        self.model.setInsertPolicy(QComboBox.NoInsert)

        self.le_key = QLineEdit()
        self.le_key.setEchoMode(QLineEdit.Password)
        self.le_key.setPlaceholderText("API Key（留空保留已存 Key）")
        self.le_base = QLineEdit()
        self.le_base.setPlaceholderText("https://api.deepseek.com")

        row = QHBoxLayout()
        self.btn_save = QPushButton("保存")
        self.btn_save.setObjectName("Primary")
        self.btn_test = QPushButton("测试连接")
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_test)
        row.addStretch(1)

        f.addRow("服务商", self.provider)
        f.addRow("模型", self.model)
        f.addRow("Key", self.le_key)
        f.addRow("Base URL", self.le_base)
        f.addRow(row)
        root.addWidget(card)

        self.note = QLabel("")
        self.note.setObjectName("Muted")
        self.note.setWordWrap(True)
        root.addWidget(self.note)
        root.addStretch(1)

        self.provider.currentIndexChanged.connect(self._on_provider)
        self.le_base.textChanged.connect(self._update_note)
        self.model.currentTextChanged.connect(self._update_note)
        self.btn_save.clicked.connect(self._save)
        self.btn_test.clicked.connect(self._test)

    def refresh(self) -> None:
        try:
            cloud = self.bridge.svc.model_catalog().get("cloud") or {}
        except Exception:
            cloud = {}
        provider = (cloud.get("cloud_provider") or "").strip().lower()
        if provider not in PROVIDERS:
            provider = self._guess_provider(cloud.get("cloud_base_url", ""))
        idx = self.provider.findData(provider)
        self.provider.blockSignals(True)
        self.provider.setCurrentIndex(max(0, idx))
        self.provider.blockSignals(False)
        self.le_base.setText(cloud.get("cloud_base_url", ""))
        self._fill_models(provider, cloud.get("cloud_model", ""))
        # Key 不回显：已存 Key 显示为占位提示
        self.le_key.setText("")
        self.le_key.setPlaceholderText("API Key（已保存，留空不修改）" if cloud.get("cloud_api_key") else "API Key")
        self._update_note()

    def _guess_provider(self, base: str) -> str:
        b = (base or "").lower().rstrip("/")
        for key, spec in PROVIDERS.items():
            preset = (spec.get("base") or "").lower().rstrip("/")
            if preset and (b == preset or b.startswith(preset)):
                return key
        if "anthropic" in b:
            return "claude"
        return "custom"

    def _fill_models(self, provider: str, current: str = "") -> None:
        spec = PROVIDERS.get(provider) or {}
        models = list(spec.get("models") or [])
        current = (current or "").strip()
        if current and current not in models:
            models.insert(0, current)
        self.model.blockSignals(True)
        self.model.clear()
        self.model.addItems(models)
        self.model.setCurrentText(current or (models[0] if models else ""))
        self.model.blockSignals(False)

    def _on_provider(self, _idx: int) -> None:
        key = self.provider.currentData()
        spec = PROVIDERS.get(key) or {}
        if spec.get("base"):
            self.le_base.setText(spec["base"])
        models = spec.get("models") or []
        self._fill_models(key, models[0] if models else "")
        self._update_note()

    def _protocol(self) -> str:
        key = self.provider.currentData()
        base = self.le_base.text().strip().rstrip("/").lower()
        model = self.model.currentText().strip().lower()
        if key == "claude" or "anthropic" in base or model.startswith("claude"):
            return "Anthropic Messages"
        return "OpenAI 兼容"

    def _update_note(self, *_args) -> None:
        spec = PROVIDERS.get(self.provider.currentData()) or {}
        note = spec.get("note") or "任意 OpenAI 兼容接口都可以填。"
        self.note.setText(f"{note}\n当前协议：{self._protocol()}；Key 只存本机配置文件，不会上传。")

    def _save(self) -> None:
        body = {
            "cloud_provider": self.provider.currentData(),
            "cloud_api_key": self.le_key.text().strip(),
            "cloud_base_url": self.le_base.text().strip(),
            "cloud_model": self.model.currentText().strip(),
        }
        try:
            self.bridge.svc.update_cloud_config(body)
            self.bridge.toast.emit("云端接口已保存")
            self.refresh()
        except Exception as e:
            self.bridge.toast.emit(str(e))

    def _test(self) -> None:
        self.bridge.run(self.bridge.svc.cloud_test,
                        on_ok=lambda r: self.bridge.toast.emit(
                            "连接成功：" + (r.get("output") or "ok") if r.get("ok")
                            else "连接失败：" + r.get("error", "")),
                        on_fail=lambda e: self.bridge.toast.emit(e))


# ---------------------------------------------------------------------- 本地模型
class LocalModelPanel(QWidget):
    """硬件探测、本地 GGUF 模型列表与引擎切换 / 重载 / 停止。"""

    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._models: list[dict] = []
        self._build()
        self.bridge.engine.connect(self._on_engine)
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(12)

        self.hw_label = QLabel("正在探测硬件…")
        self.hw_label.setObjectName("Muted")
        root.addWidget(self.hw_label)

        self.model_list = QListWidget()
        root.addWidget(self.model_list, 1)

        ops = QHBoxLayout()
        self.btn_switch = QPushButton("切换选中模型")
        self.btn_reload = QPushButton("重载模型")
        self.btn_stop = QPushButton("停止引擎")
        ops.addWidget(self.btn_switch)
        ops.addWidget(self.btn_reload)
        ops.addWidget(self.btn_stop)
        ops.addStretch(1)
        root.addLayout(ops)

        self.btn_switch.clicked.connect(self._switch)
        self.btn_reload.clicked.connect(self._reload)
        self.btn_stop.clicked.connect(self._stop)

    def refresh(self) -> None:
        try:
            data = self.bridge.svc.model_catalog()
        except Exception as e:
            self.hw_label.setText(f"模型目录加载失败：{e}")
            return
        hw = data.get("hardware") or {}
        gpu = hw.get("gpu") or {}
        self.hw_label.setText(
            f"硬件：{gpu.get('name', '未知显卡')} · 显存 {hw.get('vram_mb', 0)} MB · "
            f"内存 {hw.get('ram_gb', 0)} GB")
        self._models = data.get("models") or []
        self.model_list.clear()
        current_vendor = ""
        for m in self._models:
            vendor = m.get("vendor") or "其他"
            if vendor != current_vendor:
                current_vendor = vendor
                count = sum(1 for x in self._models if (x.get("vendor") or "其他") == vendor)
                if "（" in vendor:
                    head = QListWidgetItem(f"{vendor} · {count} 个")
                else:
                    head = QListWidgetItem(f"{vendor}（{count}）")
                head.setFlags(Qt.ItemIsEnabled)  # 分组标题不可选中
                f = head.font()
                f.setBold(True)
                head.setFont(f)
                head.setForeground(QColor("#8b8b96"))
                self.model_list.addItem(head)
            marks = []
            if m.get("current"):
                marks.append("当前")
            if m.get("recommended"):
                marks.append("推荐")
            if m.get("installed"):
                marks.append("已装")
            marks.append(_LOAD_MODE.get(m.get("load_mode"), ""))
            text = f"{m['name']} {m.get('quant', '')} · {m.get('size_gb', 0)} GB · {' / '.join(x for x in marks if x)}"
            item = QListWidgetItem("    " + text)
            item.setData(0x0100, m["id"])
            self.model_list.addItem(item)

    def _on_engine(self, eng: dict) -> None:
        if eng.get("state") == "ready":
            self.hw_label.setText("引擎就绪：" + (eng.get("model") or "模型已加载"))

    def _selected_id(self) -> str | None:
        item = self.model_list.currentItem()
        return item.data(0x0100) if item else None

    def _switch(self) -> None:
        mid = self._selected_id()
        if not mid:
            self.bridge.toast.emit("先选一个模型")
            return
        self.bridge.toast.emit("正在切换模型（下载/重启期间请稍候）…")
        self.bridge.run(self.bridge.svc.switch_model, mid,
                        on_ok=lambda _r: self.refresh(),
                        on_fail=lambda e: self.bridge.toast.emit(e))

    def _reload(self) -> None:
        self.bridge.run(self.bridge.svc.model_start,
                        on_ok=lambda _r: self.bridge.toast.emit("正在重载模型"),
                        on_fail=lambda e: self.bridge.toast.emit(e))

    def _stop(self) -> None:
        try:
            self.bridge.svc.model_stop()
            self.bridge.toast.emit("引擎已停止")
        except Exception as e:
            self.bridge.toast.emit(str(e))

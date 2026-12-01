"""设置弹窗内的云端 / 模型三页：推理来源、API Key、本地模型。

从旧 `ModelPanel` 拆出，对齐旧网页版设置弹窗的五页导航（账号 / 推理来源 /
API Key / 通用 / 本地模型）。三页各自独立刷新与保存，后端按字段合并配置。
"""
from __future__ import annotations

from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QRadioButton, QVBoxLayout, QWidget)

from app.qt import theme
from app.qt.bridge import Bridge

CLOUD_PRESETS = {
    "deepseek": ("DeepSeek", "https://api.deepseek.com", "deepseek-chat"),
    "moonshot": ("Moonshot Kimi", "https://api.moonshot.cn/v1", "moonshot-v1-8k"),
    "zhipu": ("智谱 GLM", "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"),
    "qwen": ("通义千问 DashScope", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "openai": ("OpenAI", "https://api.openai.com/v1", "gpt-4o-mini"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
    "custom": ("自定义接口", "", ""),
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
        self.rb_cloud = QRadioButton("云端 API（OpenAI 兼容，如 DeepSeek）")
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
    """云端接口预设、模型名、Key、Base URL 与连接测试。Key 不回显。"""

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

        self.preset = QComboBox()
        for key, (label, _b, _m) in CLOUD_PRESETS.items():
            self.preset.addItem(label, key)
        self.le_model = QLineEdit()
        self.le_model.setPlaceholderText("模型名，如 deepseek-chat")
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

        f.addRow("接口", self.preset)
        f.addRow("模型", self.le_model)
        f.addRow("Key", self.le_key)
        f.addRow("Base URL", self.le_base)
        f.addRow(row)
        root.addWidget(card)

        note = QLabel("支持任意 OpenAI 兼容接口；Key 只存本机配置文件，不会上传。")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        root.addWidget(note)
        root.addStretch(1)

        self.preset.currentIndexChanged.connect(self._on_preset)
        self.btn_save.clicked.connect(self._save)
        self.btn_test.clicked.connect(self._test)

    def refresh(self) -> None:
        try:
            cloud = self.bridge.svc.model_catalog().get("cloud") or {}
        except Exception:
            cloud = {}
        self.le_base.setText(cloud.get("cloud_base_url", ""))
        self.le_model.setText(cloud.get("cloud_model", ""))
        # Key 不回显：已存 Key 显示为占位提示
        self.le_key.setText("")
        self.le_key.setPlaceholderText("API Key（已保存，留空不修改）" if cloud.get("cloud_api_key") else "API Key")

    def _on_preset(self, _idx: int) -> None:
        key = self.preset.currentData()
        _label, base, model = CLOUD_PRESETS[key]
        if base:
            self.le_base.setText(base)
        if model:
            self.le_model.setText(model)

    def _save(self) -> None:
        body = {
            "cloud_api_key": self.le_key.text().strip(),
            "cloud_base_url": self.le_base.text().strip(),
            "cloud_model": self.le_model.text().strip(),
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
        for m in self._models:
            marks = []
            if m.get("current"):
                marks.append("当前")
            if m.get("recommended"):
                marks.append("推荐")
            if m.get("installed"):
                marks.append("已装")
            marks.append(_LOAD_MODE.get(m.get("load_mode"), ""))
            text = f"{m['name']} {m.get('quant', '')} · {m.get('size_gb', 0)} GB · {' / '.join(x for x in marks if x)}"
            item = QListWidgetItem(text)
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

"""统一路径解析：区分只读程序根与可写数据目录。

- 源码运行（非 frozen）：以仓库根为 APP_ROOT，所有目录沿用现有结构。
- PyInstaller 打包（frozen）：onefile 会把代码解压到临时 `_MEIPASS`，不能往里写数据；
  因此可写目录（projects / config / prefs / accounts / logs）与外部部署的引擎、模型
  都按 **exe 同级目录** 解析，保证退出后数据不丢、模型可复用。
"""
from __future__ import annotations

import sys
from pathlib import Path


def _app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


APP_ROOT = _app_root()

# 可写数据目录/文件
PROJECTS = APP_ROOT / "projects"
ARCHIVE_DIR = PROJECTS / "_archive"
LOG_DIR = APP_ROOT / "logs"
CONFIG_FILE = APP_ROOT / "config.json"
PREFS_FILE = APP_ROOT / ".prefs.json"
ACCOUNTS_FILE = APP_ROOT / "accounts.json"
AUTH_TOKEN_FILE = APP_ROOT / ".auth_token"
SESSION_FILE = APP_ROOT / ".session.json"   # 云端登录态缓存（关窗口重开免登录）

# 外部部署的大体积资源（不打进 onefile）
MODELS_DIR = APP_ROOT / "models"
LLAMA_DIR = APP_ROOT / "llama"


def runtime_dir(*parts: str) -> Path:
    """在可写根下取目录并确保存在。"""
    d = APP_ROOT.joinpath(*parts)
    d.mkdir(parents=True, exist_ok=True)
    return d

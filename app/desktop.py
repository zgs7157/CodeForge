"""CodeForge 桌面客户端启动入口（原生 Qt 窗口，无回环服务、无浏览器）。"""
from __future__ import annotations

import sys
from pathlib import Path

# 让 `app.xxx` 包与顶层业务模块（forge/llm/agent 等）都可被导入
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.qt.app import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run())

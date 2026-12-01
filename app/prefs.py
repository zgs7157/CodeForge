"""界面偏好本地持久化（未登录也保存在本机 JSON）。"""
from __future__ import annotations

import json
from pathlib import Path

from paths import PREFS_FILE

DEFAULTS = {"mode": "code", "level": "standard", "language": "auto", "allowAll": False}


def load() -> dict:
    try:
        data = json.loads(PREFS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {**DEFAULTS, **data}
    except Exception:
        pass
    return dict(DEFAULTS)


def save(prefs: dict) -> None:
    try:
        PREFS_FILE.write_text(json.dumps({**DEFAULTS, **prefs}, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    except Exception:
        pass


def reset() -> None:
    try:
        if PREFS_FILE.exists():
            PREFS_FILE.unlink()
    except Exception:
        pass

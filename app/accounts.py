"""本机账号与档案存储。

账号只存在这台机器的 accounts.json 里（PBKDF2 加盐哈希，不存明文密码）；
档案包导出后可在另一台机器导入，迁移时不用逐项重配。
"""
from __future__ import annotations

import hashlib
import json
import secrets
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCOUNTS_FILE = ROOT / "accounts.json"

MIN_NAME, MAX_NAME = 2, 20
MIN_PASSWORD = 6


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                               salt.encode("utf-8"), 200_000).hex()


def _load() -> dict:
    try:
        data = json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("users"), dict):
            return data
    except Exception:
        pass
    return {"users": {}}


def _save(data: dict) -> None:
    ACCOUNTS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                              encoding="utf-8")


def list_names() -> list[str]:
    return sorted(_load()["users"].keys())


def register(name: str, password: str) -> str:
    name = (name or "").strip()
    if not (MIN_NAME <= len(name) <= MAX_NAME):
        raise ValueError(f"名字需要 {MIN_NAME}–{MAX_NAME} 个字符")
    if len(password or "") < MIN_PASSWORD:
        raise ValueError(f"密码至少 {MIN_PASSWORD} 位")
    data = _load()
    if name in data["users"]:
        raise ValueError("该名字已存在，换一个或直接登录")
    salt = secrets.token_hex(8)
    data["users"][name] = {
        "salt": salt,
        "hash": _hash(password, salt),
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "settings": {},
    }
    _save(data)
    return name


def verify(name: str, password: str) -> bool:
    user = _load()["users"].get((name or "").strip())
    if not user:
        return False
    return secrets.compare_digest(_hash(password, user["salt"]), user["hash"])


def get_user(name: str) -> dict | None:
    return _load()["users"].get((name or "").strip())


def save_settings(name: str, settings: dict) -> None:
    data = _load()
    user = data["users"].get((name or "").strip())
    if not user:
        return
    user["settings"] = dict(settings or {})
    _save(data)


def export_bundle(name: str, config: dict) -> dict:
    """生成可迁移的档案包：账号凭据 + 应用配置。"""
    user = get_user(name)
    if not user:
        raise ValueError("账号不存在")
    return {
        "version": 1,
        "kind": "codeforge-profile",
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "user": {
            "name": name,
            "salt": user["salt"],
            "hash": user["hash"],
            "created": user.get("created", ""),
            "settings": user.get("settings", {}),
        },
        "config": config,
    }


def import_bundle(bundle: dict) -> str:
    """导入档案包，返回导入的用户名。已存在则覆盖凭据与配置。"""
    if not isinstance(bundle, dict) or bundle.get("kind") != "codeforge-profile":
        raise ValueError("不是有效的 CodeForge 档案包")
    user = bundle.get("user") or {}
    name = (user.get("name") or "").strip()
    if not (MIN_NAME <= len(name) <= MAX_NAME):
        raise ValueError("档案包里的用户名不合法")
    if not user.get("salt") or not user.get("hash"):
        raise ValueError("档案包里缺少凭据信息")
    data = _load()
    data["users"][name] = {
        "salt": user["salt"],
        "hash": user["hash"],
        "created": user.get("created", time.strftime("%Y-%m-%d %H:%M:%S")),
        "settings": user.get("settings", {}) or {},
    }
    _save(data)
    return name

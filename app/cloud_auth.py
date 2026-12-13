"""云端账号后端代理。

桌面客户端不直连网页版页面，而是由本机服务转发到云端 CodeForge 账号服务。
协议从网页版前端还原：

- 基地址 ``WEB_BASE``；每个请求先取首页 HTML 里的 ``csrfToken``，
  同时放 cookie ``suda-csrf-token`` 与请求头 ``X-Suda-Csrf-Token``，
  否则后端回 403「csrf token not found in cookie」。
- 登录/注册返回 ``{token, user}``；后续请求带
  ``X-App-Auth-Token: Bearer <token>``。
"""
from __future__ import annotations

import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.request

WEB_BASE = "https://4mkp9kkvkdfeh.doubaoapps.com/app/app_17ju6y5tx97"
ORIGIN = "https://4mkp9kkvkdfeh.doubaoapps.com"
TIMEOUT = 20

_csrf_cache = {"token": "", "ts": 0.0}

# 直连：绕过本机可能存在的代理环境变量，doubaoapps 域名可直连。
# 必须带 cookie 罐：服务器下发 suda_web_did（设备号）与 suda-csrf-token，
# 验证码记录是按设备号存档的，只手工塞 csrf 会让每次请求都像新设备，
# 发码和绑定落在两条记录上，绑定就会回「验证码无效或已过期」。
_cookies = http.cookiejar.CookieJar()
_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPCookieProcessor(_cookies),
)


class CloudAuthError(Exception):
    """云端账号服务不可达或返回业务错误。``status`` 为本机服务回给前端的 HTTP 码。"""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _csrf() -> str:
    if _csrf_cache["token"] and time.time() - _csrf_cache["ts"] < 600:
        return _csrf_cache["token"]
    req = urllib.request.Request(
        WEB_BASE + "/", headers={"User-Agent": "CodeForge-Desktop"})
    try:
        with _opener.open(req, timeout=TIMEOUT) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
    except Exception as e:  # noqa: BLE001 - 网络异常统一转成可读提示
        raise CloudAuthError(f"无法连接账号服务器：{e}", 502)
    m = re.search(r'csrfToken"\s*:\s*"([^"]+)"', html)
    if not m:
        raise CloudAuthError("账号服务器未返回 CSRF 令牌", 502)
    _csrf_cache["token"] = m.group(1)
    _csrf_cache["ts"] = time.time()
    return _csrf_cache["token"]


def _parse(raw: str) -> dict:
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {"data": data}
    except Exception:
        return {"raw": raw[:300]}


def _message(payload: dict, fallback: str) -> str:
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, dict):
        return err.get("message") or err.get("code") or fallback
    if isinstance(err, str):
        return err
    return payload.get("message") or fallback


def _log(method: str, path: str, status: int, payload: dict) -> None:
    """把每次账号请求的要素记到 logs/account.log，方便出问题时对时间线。"""
    try:
        import paths
        log_dir = paths.APP_ROOT / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        names = ",".join(sorted(c.name for c in _cookies)) or "-"
        line = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} {method} {path} -> {status}"
                f" | msg={_message(payload, '')[:80]!r} | cookies={names}\n")
        with open(log_dir / "account.log", "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:  # noqa: BLE001 - 日志失败绝不影响主流程
        pass


def _request(method: str, path: str, body: dict | None = None,
             bearer: str | None = None, _retry: bool = True) -> tuple[int, dict]:
    token = _csrf()
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Referer": WEB_BASE + "/",
        "Origin": ORIGIN,
        "X-Suda-Csrf-Token": token,
        # Cookie 交给 cookie 罐自动带上（csrf + suda_web_did），不要再手工覆盖
        "User-Agent": "CodeForge-Desktop",
    }
    if bearer:
        headers["X-App-Auth-Token"] = "Bearer " + bearer
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(WEB_BASE + path, data=data,
                                 headers=headers, method=method)
    try:
        with _opener.open(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            payload = _parse(raw)
            _log(method, path, resp.status, payload)
            return resp.status, payload
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore")
        status = e.code
        if status == 403 and "csrf" in raw.lower() and _retry:
            _csrf_cache["token"] = ""
            return _request(method, path, body, bearer, _retry=False)
        payload = _parse(raw)
        _log(method, path, status, payload)
        return status, payload
    except Exception as e:  # noqa: BLE001
        raise CloudAuthError(f"账号服务器请求失败：{e}", 502)


def _require_ok(status: int, payload: dict, ok_statuses=(200, 201)) -> dict:
    if status not in ok_statuses:
        raise CloudAuthError(_message(payload, f"账号服务返回 {status}"),
                             401 if status in (401, 403) else status)
    return payload


def login(username: str, password: str) -> dict:
    status, payload = _request("POST", "/api/auth/login",
                               {"username": username, "password": password})
    return _require_ok(status, payload, (200,))


def register(username: str, password: str) -> dict:
    status, payload = _request("POST", "/api/auth/register",
                                {"username": username, "password": password})
    return _require_ok(status, payload, (200, 201))


def me(bearer: str) -> dict:
    status, payload = _request("GET", "/api/auth/me", bearer=bearer)
    return _require_ok(status, payload)


def binding(bearer: str) -> dict:
    status, payload = _request("GET", "/api/account/binding", bearer=bearer)
    return _require_ok(status, payload)


def verification_status(bearer: str | None = None) -> dict:
    status, payload = _request("GET", "/api/verification/status", bearer=bearer)
    return _require_ok(status, payload)


def change_password(bearer: str, old_password: str, new_password: str) -> dict:
    status, payload = _request("POST", "/api/account/change-password",
                               {"oldPassword": old_password,
                                "newPassword": new_password}, bearer=bearer)
    return _require_ok(status, payload)


def send_email_code(bearer: str, email: str) -> dict:
    status, payload = _request("POST", "/api/verification/send",
                               {"target": email, "type": "email",
                                "purpose": "bind_email"}, bearer=bearer)
    return _require_ok(status, payload)


def bind_email(bearer: str, email: str, code: str, current_password: str) -> dict:
    # 网页版实际提交 {email, verificationToken, currentPassword}：验证码字段名是
    # verificationToken，不是 code。发 code 时后端当作没填，回「请输入验证码」。
    body: dict = {"email": email, "currentPassword": current_password}
    if code:
        body["verificationToken"] = code
    status, payload = _request("POST", "/api/account/bind-email", body,
                               bearer=bearer)
    return _require_ok(status, payload)


def recover(email: str) -> dict:
    """按邮箱找回账号。云端目前未开放自助找回接口；404 时给出明确提示。"""
    try:
        status, payload = _request("POST", "/api/auth/forgot-password",
                                   {"email": email})
    except CloudAuthError:
        raise
    if status == 404:
        raise CloudAuthError("账号服务器暂未开放邮箱自助找回，请在网页版联系管理员重置", 404)
    return _require_ok(status, payload)

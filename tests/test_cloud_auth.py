"""云端账号代理单元测试：不打真实网络，用假 opener 校验请求头与错误映射。"""
import io
import json
import http.cookiejar
import urllib.error

import cloud_auth as ca


class FakeResp:
    def __init__(self, status, body):
        self.status = status
        self._body = body

    def read(self):
        return json.dumps(self._body).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, responses):
        self.responses = responses
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        return self.responses.pop(0)


def _http_error(code, body):
    return urllib.error.HTTPError("http://x", code, "err", {},
                                  io.BytesIO(json.dumps(body).encode("utf-8")))


def _hdr(req, name):
    for k, v in req.header_items():
        if k.lower() == name.lower():
            return v
    return None


def test_login_sends_csrf_and_bearer(monkeypatch):
    monkeypatch.setattr(ca, "_csrf_cache", {"token": "abc", "ts": 9e9})
    # csrf 现在由 cookie 罐统一携带，这里换一个干净的罐验证它确实带走该 cookie
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, "suda-csrf-token", "abc", None, False, "x", False, False,
        "/", True, False, None, False, None, None, {}))
    monkeypatch.setattr(ca, "_cookies", jar)
    opener = FakeOpener([FakeResp(200, {"token": "jwt", "user": {"username": "u"}})])
    monkeypatch.setattr(ca, "_opener", opener)

    res = ca.login("u", "secret1")
    assert res["token"] == "jwt"
    req = opener.requests[0]
    assert _hdr(req, "X-Suda-Csrf-Token") == "abc"
    assert {c.name: c.value for c in ca._cookies}.get("suda-csrf-token") == "abc"
    # 不再手工拼 Cookie 头，交给 HTTPCookieProcessor，避免盖掉 suda_web_did
    assert _hdr(req, "Cookie") is None
    assert _hdr(req, "X-App-Auth-Token") is None
    assert json.loads(req.data) == {"username": "u", "password": "secret1"}


def test_change_password_sends_bearer(monkeypatch):
    monkeypatch.setattr(ca, "_csrf_cache", {"token": "abc", "ts": 9e9})
    opener = FakeOpener([FakeResp(200, {})])
    monkeypatch.setattr(ca, "_opener", opener)

    ca.change_password("jwt", "old1", "newsecret")
    req = opener.requests[0]
    assert _hdr(req, "X-App-Auth-Token") == "Bearer jwt"
    assert json.loads(req.data) == {"oldPassword": "old1", "newPassword": "newsecret"}


def test_error_message_mapped(monkeypatch):
    monkeypatch.setattr(ca, "_csrf_cache", {"token": "abc", "ts": 9e9})
    opener = FakeOpener([_http_error(401, {"error": {"message": "名字或密码不正确"}})])
    monkeypatch.setattr(ca, "_opener", opener)

    try:
        ca.login("u", "wrong")
        assert False, "应抛出 CloudAuthError"
    except ca.CloudAuthError as e:
        assert e.status == 401
        assert "名字或密码不正确" in str(e)


def test_recover_404_hint(monkeypatch):
    monkeypatch.setattr(ca, "_csrf_cache", {"token": "abc", "ts": 9e9})
    opener = FakeOpener([_http_error(404, {"code": 404, "message": "Not Found"})])
    monkeypatch.setattr(ca, "_opener", opener)

    try:
        ca.recover("a@b.com")
        assert False, "应抛出 CloudAuthError"
    except ca.CloudAuthError as e:
        assert e.status == 404
        assert "暂未开放" in str(e)

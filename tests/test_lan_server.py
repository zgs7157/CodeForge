"""局域网 API 服务单元测试：起真实本地服务，注入假推理函数，不连引擎。"""
import json
import urllib.error
import urllib.request

import lan_server


def _get(port: int, path: str):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def _post(port: int, body: dict):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/chat", data=data,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_health_ok_when_engine_ready():
    captured = {}

    def fake_health():
        return {"status": "ok", "mode": "local"}

    srv = lan_server.LanServer(port=0, chat_fn=lambda m: "x", health_fn=fake_health)
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, body = _get(port, "/health")
        assert status == 200
        assert body["status"] == "ok"
        assert body["engine"]["mode"] == "local"
    finally:
        srv.stop()


def test_health_unavailable_when_engine_down():
    srv = lan_server.LanServer(port=0, chat_fn=lambda m: "x", health_fn=lambda: None)
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, body = _get(port, "/health")
        assert status == 503
        assert body["status"] == "unavailable"
    finally:
        srv.stop()


def test_chat_appends_prompt_to_history():
    seen = {}

    def fake_chat(messages):
        seen["messages"] = messages
        return "铸造结果"

    srv = lan_server.LanServer(port=0, chat_fn=fake_chat, health_fn=lambda: {"status": "ok"})
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, body = _post(port, {
            "messages": [{"role": "user", "content": "你好"}],
            "prompt": "写个加法函数",
        })
        assert status == 200
        assert body["reply"] == "铸造结果"
        assert seen["messages"] == [
            {"role": "user", "content": "你好"},
            {"role": "user", "content": "写个加法函数"},
        ]
    finally:
        srv.stop()


def test_chat_prompt_only_when_no_history():
    seen = {}

    def fake_chat(messages):
        seen["messages"] = messages
        return "ok"

    srv = lan_server.LanServer(port=0, chat_fn=fake_chat, health_fn=lambda: {"status": "ok"})
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, body = _post(port, {"prompt": "单条提问"})
        assert status == 200
        assert seen["messages"] == [{"role": "user", "content": "单条提问"}]
    finally:
        srv.stop()


def test_chat_empty_body_returns_400():
    srv = lan_server.LanServer(port=0, chat_fn=lambda m: "x", health_fn=lambda: {"status": "ok"})
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, body = _post(port, {"messages": [], "prompt": ""})
        assert status == 400
        assert "error" in body
    finally:
        srv.stop()


def test_chat_engine_error_returns_500():
    def boom(messages):
        raise RuntimeError("推理失败")

    srv = lan_server.LanServer(port=0, chat_fn=boom, health_fn=lambda: {"status": "ok"})
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, body = _post(port, {"prompt": "触发错误"})
        assert status == 500
        assert "推理失败" in body["error"]
    finally:
        srv.stop()


def test_unknown_route_404():
    srv = lan_server.LanServer(port=0, chat_fn=lambda m: "x", health_fn=lambda: {"status": "ok"})
    srv.start()
    try:
        port = srv._httpd.server_address[1]
        status, _ = _get(port, "/nope")
        assert status == 404
    finally:
        srv.stop()


def test_build_messages_filters_bad_entries():
    msgs = lan_server._build_messages({
        "messages": [{"role": "user", "content": "有效"}, {"role": "assistant"}, "x"],
        "prompt": "末尾",
    })
    assert msgs == [
        {"role": "user", "content": "有效"},
        {"role": "user", "content": "末尾"},
    ]

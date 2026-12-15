"""云端双协议：地址拼接、协议判定与 Anthropic 请求体。"""
import io
import json

import pytest

import llm as llm  # conftest 已把 app/ 加入 sys.path


def test_openai_url_no_double_version():
    assert llm._openai_url("https://api.deepseek.com") == "https://api.deepseek.com/v1/chat/completions"
    assert llm._openai_url("https://api.moonshot.cn/v1") == "https://api.moonshot.cn/v1/chat/completions"
    assert llm._openai_url("https://open.bigmodel.cn/api/paas/v4") == "https://open.bigmodel.cn/api/paas/v4/chat/completions"
    assert llm._openai_url("https://dashscope.aliyuncs.com/compatible-mode/v1") == \
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    assert llm._openai_url("https://generativelanguage.googleapis.com/v1beta/openai") == \
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert llm._openai_url("https://api.openai.com/v1/") == "https://api.openai.com/v1/chat/completions"


def test_anthropic_url():
    assert llm._anthropic_url("https://api.anthropic.com") == "https://api.anthropic.com/v1/messages"
    assert llm._anthropic_url("https://api.anthropic.com/v1") == "https://api.anthropic.com/v1/messages"
    assert llm._anthropic_url("https://api.deepseek.com/anthropic") == \
        "https://api.deepseek.com/anthropic/v1/messages"


@pytest.mark.parametrize("provider,base,model,expected", [
    ("claude", "https://api.anthropic.com", "claude-sonnet-5-5", True),
    ("anthropic", "", "claude-haiku-5-5", True),
    ("zhipu", "https://open.bigmodel.cn/api/paas/v4", "glm-5.4", False),
    ("", "https://api.deepseek.com/anthropic", "anything", True),
    ("", "https://api.anthropic.com/v1", "x", True),
    ("custom", "https://my.gateway/v1", "claude-sonnet-4-6", True),
    ("deepseek", "https://api.deepseek.com", "deepseek-v4-flash", False),
])
def test_is_anthropic(provider, base, model, expected):
    assert llm.is_anthropic(provider, base, model) is expected


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_chat_anthropic_builds_payload(monkeypatch):
    cfg = llm.default_config() if hasattr(llm, "default_config") else None
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _Resp(json.dumps({
            "content": [{"type": "text", "text": "好"}, {"type": "tool_use", "id": "x"}]
        }).encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    backend = llm.CloudBackend()
    out = backend._chat_anthropic(
        "sk-ant-test", "https://api.anthropic.com", "claude-sonnet-5-5",
        [{"role": "system", "content": "系统提示"},
         {"role": "user", "content": "嗨"}],
        0.2, 512, ["STOP"], 30,
    )
    assert out == "好"
    assert captured["url"] == "https://api.anthropic.com/v1/messages"
    assert captured["headers"]["x-api-key"] == "sk-ant-test"
    assert captured["headers"]["anthropic-version"] == llm.ANTHROPIC_VERSION
    body = captured["body"]
    assert body["system"] == "系统提示"
    assert body["messages"] == [{"role": "user", "content": "嗨"}]
    assert body["stop_sequences"] == ["STOP"]
    assert body["max_tokens"] == 512
    assert "stop" not in body and "stream" not in body


def test_chat_anthropic_prepends_user_turn(monkeypatch):
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _Resp(json.dumps({"content": [{"type": "text", "text": "ok"}]}).encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    out = llm.CloudBackend()._chat_anthropic(
        "k", "https://api.anthropic.com", "claude-haiku-5-5",
        [{"role": "assistant", "content": "先说话"}], 0.2, 64, None, 30)
    assert out == "ok"
    assert [m["role"] for m in captured["body"]["messages"]] == ["user", "assistant"]

"""桌面端局域网 API 服务：给安卓 APP 的 LAN 模式对接。

旧版回环网页层已剥离；本模块是一个仅监听局域网的轻量 HTTP 服务，
不做界面、不渲染页面，只暴露两个给手机客户端调用的接口：

- ``GET  /health``      健康检查，200 表示推理可用；否则 503。
- ``POST /api/chat``     发一段对话，返回 ``{"reply": "..."}``。

推理走统一分发入口 ``llm.SERVER.chat``（本地引擎或云端，跟随桌面当前配置）。
服务在守护线程里跑，随桌面进程退出；绑定地址与端口可用环境变量覆盖：

- ``CODEFORGE_LAN_HOST``  默认 ``0.0.0.0``（局域网可达）
- ``CODEFORGE_LAN_PORT``  默认 ``18090``

安全说明：该服务只面向同一局域网的受信设备，不做公网暴露；请求不携带
云端 Key，Key 始终留在电脑本地。
"""
from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

import llm

DEFAULT_PORT = 18090


def _default_health():
    return llm.health()


def _default_chat(messages: list[dict]) -> str:
    return llm.SERVER.chat(messages, max_tokens=2048, temperature=0.2)


def _build_messages(body: dict) -> list[dict]:
    """从请求体里拼出 OpenAI 风格消息列表。

    - ``messages``：可选的历史对话 ``[{role, content}, ...]``；
    - ``prompt``：本轮用户输入，追加到历史末尾。
    """
    history = body.get("messages")
    if not isinstance(history, list):
        history = []
    cleaned: list[dict] = []
    for m in history:
        if isinstance(m, dict) and m.get("content"):
            cleaned.append({"role": m.get("role", "user"), "content": str(m["content"])})
    prompt = str(body.get("prompt") or "").strip()
    if prompt:
        cleaned.append({"role": "user", "content": prompt})
    if not cleaned:
        raise ValueError("messages 与 prompt 不能同时为空")
    return cleaned


class _Handler(BaseHTTPRequestHandler):
    server_version = "CodeForgeLAN/1.0"

    # 静音默认访问日志，避免刷屏；需要时可覆写
    def log_message(self, fmt, *args):  # noqa: A003
        return

    def _send_json(self, code: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.rstrip("/") == "/health":
            info = self.server.health_fn()  # type: ignore[attr-defined]
            if info:
                self._send_json(200, {"status": "ok", "engine": info})
            else:
                self._send_json(503, {"status": "unavailable"})
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path.rstrip("/") != "/api/chat":
            self._send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            body = json.loads(raw.decode("utf-8") or "{}")
            messages = _build_messages(body)
            reply = self.server.chat_fn(messages)  # type: ignore[attr-defined]
            self._send_json(200, {"reply": reply})
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            self._send_json(500, {"error": str(e)[:400]})


class LanServer:
    """局域网 HTTP 服务包装；可注入 chat/health 函数便于测试。"""

    def __init__(self, host: str | None = None, port: int | None = None,
                 chat_fn: Callable[[list[dict]], str] | None = None,
                 health_fn: Callable[[], object] | None = None) -> None:
        self.host = host or os.environ.get("CODEFORGE_LAN_HOST", "0.0.0.0")
        self.port = port or int(os.environ.get("CODEFORGE_LAN_PORT", str(DEFAULT_PORT)))
        self._chat_fn = chat_fn or _default_chat
        self._health_fn = health_fn or _default_health
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._httpd is not None

    def start(self) -> None:
        if self._httpd is not None:
            return
        httpd = ThreadingHTTPServer((self.host, self.port), _Handler)
        httpd.daemon_threads = True
        httpd.chat_fn = self._chat_fn  # type: ignore[attr-defined]
        httpd.health_fn = self._health_fn  # type: ignore[attr-defined]
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is None:
            return
        try:
            self._httpd.shutdown()
            self._httpd.server_close()
        except Exception:
            pass
        self._httpd = None
        self._thread = None

    def __enter__(self) -> "LanServer":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


# 模块级单例，桌面启动时拉起
LAN = LanServer()

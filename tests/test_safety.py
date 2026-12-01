"""CodeForge 安全与核心逻辑单元测试。"""
import agent
import forge
import service


def test_parse_action_plain():
    act = agent.parse_action('{"thought":"x","action":"finish","args":{"summary":"ok"}}')
    assert act["action"] == "finish"
    assert act["args"]["summary"] == "ok"


def test_parse_action_codeblock():
    text = '```json\n{"action":"shell","args":{"command":"ls"}}\n```'
    act = agent.parse_action(text)
    assert act["action"] == "shell"


def test_parse_action_invalid():
    assert agent.parse_action("这里没有 JSON") is None


def test_slug_ascii():
    assert agent._slug("Hello World!") == "hello-world"


def test_dangerous_shell_blocked():
    ag = agent.Agent.__new__(agent.Agent)
    assert ag.is_dangerous("shell", {"command": "Remove-Item -Recurse C:\\Users"})
    assert ag.is_dangerous("shell", {"command": "format C:"})
    assert not ag.is_dangerous("shell", {"command": "Get-ChildItem"})
    assert not ag.is_dangerous("run_python", {"path": "main.py"})


def test_forge_safe_name_traversal():
    assert forge.Forge._safe_name("../../etc/passwd") == "etc/passwd"
    assert forge.Forge._safe_name("`../a/b.txt`") == "a/b.txt"
    assert forge.Forge._safe_name("") == ""


def test_forge_cancel_event():
    f = forge.Forge("演示需求")
    assert not f.cancelled.is_set()
    f._cancel_check()  # 未取消不应抛错
    f.cancelled.set()
    try:
        f._cancel_check()
        assert False, "取消后应抛 ForgeError"
    except forge.ForgeError:
        pass


def test_service_blacklist():
    assert service._dangerous_hit("os.system('format c: /q')")
    assert service._dangerous_hit("print('hello world')") is None


def test_levels_present():
    assert {"fast", "standard", "deep", "ultra"} <= set(forge.LEVELS)

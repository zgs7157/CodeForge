"""项目列表、归档与名称校验单元测试。"""
from pathlib import Path

import server


def test_valid_name_rules():
    assert server._valid_name("demo-app")
    assert server._valid_name("a")
    assert not server._valid_name("")
    assert not server._valid_name("../evil")
    assert not server._valid_name("a/b")
    assert not server._valid_name("a\\b")
    assert not server._valid_name("x" * 41)


def test_project_list_excludes_archive(monkeypatch, tmp_path):
    projects = tmp_path / "projects"
    archive = projects / "_archive"
    projects.mkdir()
    archive.mkdir()
    (projects / "alpha").mkdir()
    (projects / "beta").mkdir()
    (projects / "beta.zip").write_bytes(b"x")
    (archive / "old").mkdir()

    monkeypatch.setattr(server, "PROJECTS", projects)
    monkeypatch.setattr(server, "ARCHIVE_DIR", archive)

    names = {p["name"] for p in server.project_list()}
    assert names == {"alpha", "beta"}
    beta = next(p for p in server.project_list() if p["name"] == "beta")
    assert beta["zip"] is True


def test_archive_list(monkeypatch, tmp_path):
    projects = tmp_path / "projects"
    archive = projects / "_archive"
    archive.mkdir(parents=True)
    (archive / "old-one").mkdir()

    monkeypatch.setattr(server, "PROJECTS", projects)
    monkeypatch.setattr(server, "ARCHIVE_DIR", archive)

    assert {p["name"] for p in server.archive_list()} == {"old-one"}


def test_zip_for_keeps_trailing_dot_in_name():
    pdir = Path("projects/v1.2")
    assert server._zip_for(pdir) == Path("projects/v1.2.zip")


def test_prune_keeps_running_tasks(monkeypatch):
    import time as _time
    now = _time.time()
    monkeypatch.setattr(server, "TASKS", {
        "done_old": {"finished": True, "created": now - 7200},
        "running_old": {"finished": False, "created": now - 7200},
        "done_recent": {"finished": True, "created": now},
    })
    server._prune_tasks()
    assert "running_old" in server.TASKS
    assert "done_old" not in server.TASKS
    assert "done_recent" in server.TASKS


def test_scan_sources_recurses_and_skips_env(tmp_path):
    (tmp_path / "main.py").write_text("import helper", encoding="utf-8")
    (tmp_path / "helper.py").write_text("os.system('format c:')", encoding="utf-8")
    venv = tmp_path / ".venv"
    venv.mkdir()
    (venv / "skip.py").write_text("os.system('rm -rf /')", encoding="utf-8")
    src = server._scan_project_sources(tmp_path)
    assert "helper" in src
    assert "format c:" in src
    assert "rm -rf" not in src


def test_public_cloud_masks_key(monkeypatch):
    monkeypatch.setattr(server.llm, "read_config", lambda: {
        "engine_mode": "cloud", "cloud_api_key": "secret-key",
        "cloud_base_url": "https://api.deepseek.com", "cloud_model": "deepseek-chat"})
    pub = server._public_cloud()
    assert pub["cloud_api_key"] == "***"
    assert pub["cloud_base_url"] == "https://api.deepseek.com"


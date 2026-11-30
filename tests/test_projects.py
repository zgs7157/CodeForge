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

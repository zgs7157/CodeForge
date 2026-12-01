"""AppService 编排层单元测试（不联网、不起引擎线程）。"""
import pytest

import service


def _svc() -> service.AppService:
    return service.AppService()


def test_valid_name_rules():
    assert service._valid_name("demo-app")
    assert not service._valid_name("")
    assert not service._valid_name("../evil")
    assert not service._valid_name("a/b")
    assert not service._valid_name("a\\b")
    assert not service._valid_name("x" * 41)


def test_cloud_public_masks_key(monkeypatch):
    monkeypatch.setattr(service.llm, "read_config", lambda: {
        "engine_mode": "cloud", "cloud_api_key": "secret-key",
        "cloud_base_url": "https://api.deepseek.com", "cloud_model": "deepseek-chat"})
    svc = _svc()
    pub = svc.cloud_public()
    assert pub["cloud_api_key"] == "***"
    assert pub["cloud_base_url"] == "https://api.deepseek.com"


def test_update_cloud_blank_key_keeps_existing(monkeypatch):
    store = {"cloud_api_key": "keep-me", "engine_mode": "local",
             "cloud_base_url": "", "cloud_model": ""}
    monkeypatch.setattr(service.llm, "read_config", lambda: dict(store))
    monkeypatch.setattr(service.llm, "save_config", lambda c: store.update(c))
    svc = _svc()
    svc.update_cloud_config({"cloud_api_key": "", "engine_mode": "cloud"})
    assert store["cloud_api_key"] == "keep-me"
    assert store["engine_mode"] == "cloud"


def test_session_set_and_logout():
    svc = _svc()
    res = {"token": "t-123", "user": {"username": "zgs7157", "isAdmin": True}}
    svc._set_session(res)
    assert svc.is_logged_in()
    assert svc.current_user["username"] == "zgs7157"
    svc.logout()
    assert not svc.is_logged_in()


def test_project_list_excludes_archive(monkeypatch, tmp_path):
    projects = tmp_path / "projects"
    archive = projects / "_archive"
    projects.mkdir()
    archive.mkdir()
    (projects / "alpha").mkdir()
    (projects / "beta").mkdir()
    monkeypatch.setattr(service, "PROJECTS", projects)
    monkeypatch.setattr(service, "ARCHIVE_DIR", archive)
    svc = _svc()
    names = {p["name"] for p in svc.projects()}
    assert names == {"alpha", "beta"}


def test_rename_rejects_bad_name(monkeypatch, tmp_path):
    projects = tmp_path / "projects"
    projects.mkdir()
    (projects / "old").mkdir()
    monkeypatch.setattr(service, "PROJECTS", projects)
    svc = _svc()
    with pytest.raises(ValueError):
        svc.rename_project("old", "../escape")
    with pytest.raises(KeyError):
        svc.rename_project("nope", "newname")


def test_approve_unknown_id_raises():
    svc = _svc()
    with pytest.raises(KeyError):
        svc.approve("no-such-rid", "allow")


def test_change_password_too_short():
    svc = _svc()
    svc.session = {"name": "x", "bearer": "b", "user": {"username": "x"}}
    with pytest.raises(ValueError):
        svc.change_password("old", "123")

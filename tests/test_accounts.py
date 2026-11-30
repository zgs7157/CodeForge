"""本机账号与档案包单元测试。"""
import accounts


def test_register_and_verify(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    accounts.register("alice", "secret1")
    assert accounts.verify("alice", "secret1")
    assert not accounts.verify("alice", "wrong-pass")
    assert not accounts.verify("ghost", "secret1")


def test_duplicate_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    accounts.register("bob", "secret1")
    try:
        accounts.register("bob", "secret1")
        assert False, "重复名字应被拒绝"
    except ValueError:
        pass


def test_invalid_input_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    try:
        accounts.register("x", "12345")  # 密码太短
        assert False
    except ValueError:
        pass


def test_export_import_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "a.json")
    accounts.register("carol", "secret1")
    bundle = accounts.export_bundle("carol", {"engine_mode": "cloud"})
    assert bundle["kind"] == "codeforge-profile"

    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "b.json")
    name = accounts.import_bundle(bundle)
    assert name == "carol"
    assert accounts.verify("carol", "secret1")


def test_import_rejects_bad_bundle(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "c.json")
    try:
        accounts.import_bundle({"kind": "nope"})
        assert False
    except ValueError:
        pass

"""本地模型目录的完整性约束（不联网）。"""
import catalog


def test_ids_and_files_unique():
    ids = [m["id"] for m in catalog.CATALOG]
    files = [m["file"] for m in catalog.CATALOG]
    assert len(ids) == len(set(ids))
    assert len(files) == len(set(files))


def test_entries_well_formed():
    for m in catalog.CATALOG:
        for key in ("id", "name", "params", "quant", "size_gb", "quality",
                    "repo", "file", "note"):
            assert key in m, (m["id"], key)
        assert m["file"].endswith(".gguf")
        assert "/" in m["repo"]
        assert m["size_gb"] > 0 and 0 < m["quality"] <= 100


def test_recommend_shape():
    hw = {"gpu": None, "vram_mb": 6144, "ram_gb": 16.0, "ram_free_gb": 12.0,
          "cpu": "test", "cores": 6, "disk_free_gb": 100.0}
    d = catalog.recommend(hw)
    assert d["recommended"]
    assert len(d["models"]) == len(catalog.CATALOG)
    assert sum(1 for m in d["models"] if m["recommended"]) == 1

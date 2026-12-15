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
    assert sum(v["count"] for v in d["vendors"]) == len(catalog.CATALOG)


def test_vendor_grouping():
    assert catalog.vendor_of({"id": "gemma3-4b-q4"}) == "谷歌 Gemini（Gemma）"
    assert catalog.vendor_of({"id": "glm4-9b-q4"}) == "GLM"
    assert catalog.vendor_of({"id": "deepseek-r1-7b-q4"}) == "DeepSeek"
    assert catalog.vendor_of({"id": "qwen3-8b-q4"}) == "Qwen"
    hw = {"gpu": None, "vram_mb": 6144, "ram_gb": 16.0, "ram_free_gb": 12.0,
          "cpu": "test", "cores": 6, "disk_free_gb": 100.0}
    vendors = [m["vendor"] for m in catalog.recommend(hw)["models"]]
    # 同厂商必须连续，不能被打散成多段
    seen, prev = set(), None
    for v in vendors:
        if v != prev:
            assert v not in seen, v
            seen.add(v)
        prev = v

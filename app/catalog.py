"""硬件探测 + 模型目录 + 自动推荐。

思路：先量出显存/内存/CPU，再从候选 GGUF 目录里挑「能全量塞进显存里质量最高的那个」，
塞不下的降级（部分卸载，速度掉一半以上），显存太小的退到小参数模型。
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

import psutil

from paths import APP_ROOT as ROOT, MODELS_DIR as MODELS, CONFIG_FILE as CONFIG

# --------------------------------------------------------------- 探测


def _nvidia():
    exe = Path(r"C:\Windows\System32\nvidia-smi.exe")
    if not exe.exists():
        return None
    try:
        out = subprocess.run([str(exe), "--query-gpu=name,memory.total,driver_version",
                              "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=8).stdout.strip()
        if not out:
            return None
        line = out.splitlines()[0]
        name, vram, drv = [x.strip() for x in line.split(",")]
        return {"name": name, "vram_mb": int(float(vram)), "driver": drv}
    except Exception:
        return None


def probe() -> dict:
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage(str(ROOT)) if ROOT.exists() else None
    cpu = os.environ.get("PROCESSOR_IDENTIFIER", "")
    cores = psutil.cpu_count(logical=True) or 0
    gpu = _nvidia()
    return {
        "gpu": gpu,
        "vram_mb": (gpu or {}).get("vram_mb", 0),
        "ram_gb": round(ram.total / 1e9, 1),
        "ram_free_gb": round(ram.available / 1e9, 1),
        "cpu": cpu,
        "cores": cores,
        "disk_free_gb": round(disk.free / 1e9, 1) if disk else 0,
    }


# --------------------------------------------------------------- 目录
# quality 是相对打分（同档位里越大越强）；size_gb 是 Q4/Q5/Q8 量化后的实际体积
CATALOG = [
    {
        "id": "qwen-coder-1.5b-q4",
        "name": "Qwen2.5-Coder-1.5B",
        "params": "1.5B", "quant": "Q4_K_M", "size_gb": 1.05, "quality": 42,
        "repo": "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF",
        "file": "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        "note": "4G 显存以下的保底方案：飞快，但复杂需求容易写错",
    },
    {
        "id": "qwen-coder-3b-q4",
        "name": "Qwen2.5-Coder-3B",
        "params": "3B", "quant": "Q4_K_M", "size_gb": 2.0, "quality": 55,
        "repo": "Qwen/Qwen2.5-Coder-3B-Instruct-GGUF",
        "file": "qwen2.5-coder-3b-instruct-q4_k_m.gguf",
        "note": "8G 内存 / 4G 显存的最优解，速度约为 7B 的两倍",
    },
    {
        "id": "qwen-coder-7b-q4",
        "name": "Qwen2.5-Coder-7B",
        "params": "7B", "quant": "Q4_K_M", "size_gb": 4.47, "quality": 78,
        "repo": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "file": "qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "note": "6G 显存（GTX 1060/1660）的甜点，代码质量与速度平衡",
    },
    {
        "id": "qwen-coder-7b-q5",
        "name": "Qwen2.5-Coder-7B",
        "params": "7B", "quant": "Q5_K_M", "size_gb": 5.34, "quality": 82,
        "repo": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "file": "qwen2.5-coder-7b-instruct-q5_k_m.gguf",
        "note": "8G 显存可以全量塞下，比 Q4 略强；6G 卡会很挤",
    },
    {
        "id": "deepseek-v2-lite-q4",
        "name": "DeepSeek-Coder-V2-Lite",
        "params": "16B MoE（激活 2.4B）",
        "quant": "Q4_K_M", "size_gb": 9.65, "quality": 86,
        "repo": "lmstudio-community/DeepSeek-Coder-V2-Lite-Instruct-GGUF",
        "file": "DeepSeek-Coder-V2-Lite-Instruct-Q4_K_M.gguf",
        "note": "MoE 结构，激活参数少所以跑得动，需要 12G 显存才舒服",
    },
    {
        "id": "qwen-coder-14b-q4",
        "name": "Qwen2.5-Coder-14B",
        "params": "14B", "quant": "Q4_K_M", "size_gb": 8.9, "quality": 90,
        "repo": "Qwen/Qwen2.5-Coder-14B-Instruct-GGUF",
        "file": "qwen2.5-coder-14b-instruct-q4_k_m.gguf",
        "note": "12G 显存档位的首选，长任务与自修复明显更稳",
    },
    {
        "id": "qwen-coder-32b-q4",
        "name": "Qwen2.5-Coder-32B",
        "params": "32B", "quant": "Q4_K_M", "size_gb": 19.6, "quality": 97,
        "repo": "Qwen/Qwen2.5-Coder-32B-Instruct-GGUF",
        "file": "qwen2.5-coder-32b-instruct-q4_k_m.gguf",
        "note": "24G 显存才玩得转，本机级别天花板",
    },
    # ---------------------------------------------------------------- 通识/推理系
    {
        "id": "gemma3-4b-q4",
        "name": "Gemma 3 4B",
        "params": "4B", "quant": "Q4_K_M", "size_gb": 2.32, "quality": 52,
        "repo": "unsloth/gemma-3-4b-it-GGUF",
        "file": "gemma-3-4b-it-Q4_K_M.gguf",
        "note": "Google 开源分支，多语言与常识问答强；写代码不如同尺寸 Coder 系",
    },
    {
        "id": "qwen3-4b-q4",
        "name": "Qwen3-4B-Instruct-2507",
        "params": "4B", "quant": "Q4_K_M", "size_gb": 2.33, "quality": 62,
        "repo": "unsloth/Qwen3-4B-Instruct-2507-GGUF",
        "file": "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        "note": "4B 档里综合最均衡，不吐思考过程，响应快",
    },
    {
        "id": "glm4-9b-q4",
        "name": "GLM-4-9B-0414",
        "params": "9B", "quant": "Q4_K_M", "size_gb": 5.74, "quality": 76,
        "repo": "unsloth/GLM-4-9B-0414-GGUF",
        "file": "GLM-4-9B-0414-Q4_K_M.gguf",
        "note": "智谱开源版，中文写作与工具调用听话；8G 显存跑得动",
    },
    {
        "id": "gemma3-12b-q4",
        "name": "Gemma 3 12B",
        "params": "12B", "quant": "Q4_K_M", "size_gb": 6.8, "quality": 74,
        "repo": "unsloth/gemma-3-12b-it-GGUF",
        "file": "gemma-3-12b-it-Q4_K_M.gguf",
        "note": "12B 多语言底子好，长文总结稳；6G 显存要靠内存 offload，速度一般",
    },
    {
        "id": "deepseek-r1-7b-q4",
        "name": "DeepSeek-R1-Distill-Qwen-7B",
        "params": "7B", "quant": "Q4_K_M", "size_gb": 4.36, "quality": 72,
        "repo": "unsloth/DeepSeek-R1-Distill-Qwen-7B-GGUF",
        "file": "DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf",
        "note": "带推理链的蒸馏版，难题会先想再答；输出偏长，等得久一点",
    },
    {
        "id": "qwen3-8b-q4",
        "name": "Qwen3-8B",
        "params": "8B", "quant": "Q4_K_M", "size_gb": 4.68, "quality": 80,
        "repo": "Qwen/Qwen3-8B-GGUF",
        "file": "Qwen3-8B-Q4_K_M.gguf",
        "note": "通识与代码兼顾的 8B 主力；默认会带思考段，耗 token 略多",
    },
    {
        "id": "qwen3-14b-q4",
        "name": "Qwen3-14B",
        "params": "14B", "quant": "Q4_K_M", "size_gb": 8.38, "quality": 88,
        "repo": "unsloth/Qwen3-14B-GGUF",
        "file": "Qwen3-14B-Q4_K_M.gguf",
        "note": "14B 通识天花板，复杂重构比 Coder-14B 更会讲道理；12G 显存才舒服",
    },
]

# 显存里还要留出图形界面/系统占用的余量
VRAM_OVERHEAD_MB = 620

# 模型库分组：按厂商归类（Gemma 归到 Google，不按模型名首字母）
VENDOR_RULES = (
    ("gemma", "谷歌 Gemini（Gemma）"),
    ("glm", "GLM"),
    ("deepseek", "DeepSeek"),
    ("qwen", "Qwen"),
)


def vendor_of(entry) -> str:
    for prefix, label in VENDOR_RULES:
        if entry["id"].startswith(prefix):
            return label
    return "其他"


def local_files() -> dict:
    out = {}
    if MODELS.exists():
        for p in MODELS.glob("*.gguf"):
            out[p.name] = round(p.stat().st_size / 1e9, 2)
    return out


def config_model() -> str:
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        return cfg.get("model_file", "")
    except Exception:
        return ""


def evaluate(entry, hw) -> dict:
    vram_budget = max(0, hw["vram_mb"] - VRAM_OVERHEAD_MB) / 1024.0   # GB
    need = entry["size_gb"] * 1.03
    if vram_budget <= 0:
        fit, mode = False, "cpu"
    elif need <= vram_budget:
        fit, mode = True, "full"
    elif need <= vram_budget * 2.6:
        fit, mode = False, "partial"
    else:
        fit, mode = False, "no"
    files = local_files()
    installed = entry["file"] in files
    score = entry["quality"] * (1.0 if mode == "full" else 0.62 if mode == "partial" else 0.18)
    # 内存紧张时略微打压大模型（mmap 会反复换页）
    if entry["size_gb"] > hw["ram_gb"] * 0.45:
        score *= 0.82
    return {"fit": fit, "load_mode": mode, "installed": installed, "score": round(score, 1),
            "vram_budget_gb": round(vram_budget, 2)}


def recommend(hw=None) -> dict:
    hw = hw or probe()
    rows = []
    for e in CATALOG:
        ev = evaluate(e, hw)
        rows.append({**{k: e[k] for k in ("id", "name", "params", "quant", "size_gb",
                                           "quality", "repo", "file", "note")},
                     "vendor": vendor_of(e), **ev})
    usable = [r for r in rows if r["load_mode"] in ("full", "partial")]
    best = max(usable, key=lambda r: r["score"]) if usable else min(rows, key=lambda r: r["size_gb"])
    for r in rows:
        r["recommended"] = r["id"] == best["id"]
        r["current"] = Path(config_model()).name == r["file"] if config_model() else False
    # 分组展示：同厂商排在一起，组内按得分降序；厂商顺序按各组最好成绩排
    vendor_best = {}
    for r in rows:
        v = r["vendor"]
        vendor_best[v] = max(vendor_best.get(v, 0), r["score"])
    vendor_rank = {v: i for i, v in enumerate(
        sorted(vendor_best, key=lambda v: -vendor_best[v]))}
    rows.sort(key=lambda r: (vendor_rank.get(r["vendor"], 99), -r["score"], r["size_gb"]))
    return {"hardware": hw, "recommended": best["id"], "models": rows,
            "vendors": [{"name": v, "count": sum(1 for r in rows if r["vendor"] == v)}
                        for v in sorted(vendor_rank, key=vendor_rank.get)],
            "current_file": Path(config_model()).name if config_model() else ""}


# --------------------------------------------------------------- 下载
def download(entry, on_progress=None) -> Path:
    """从 ModelScope 拉到 models 目录。on_progress(done_bytes, total_bytes)。"""
    MODELS.mkdir(parents=True, exist_ok=True)
    target = MODELS / entry["file"]
    if target.exists():
        return target
    url = f"https://modelscope.cn/models/{entry['repo']}/resolve/master/{entry['file']}"
    tmp = target.with_suffix(".part")
    req = urllib.request.Request(url, headers={"User-Agent": "CodeForge/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1024 * 512)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if on_progress:
                on_progress(done, total)
    if total and tmp.stat().st_size < total:
        raise IOError(f"下载不完整：{tmp.stat().st_size}/{total}")
    tmp.replace(target)
    return target


def apply_model(entry) -> dict:
    """把 config.json 的 model_file 指过去（只改配置，重启引擎由调用方做）。"""
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        cfg = {}
    cfg["model_file"] = entry["file"]
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "model_file": cfg["model_file"], "at": time.time()}


if __name__ == "__main__":
    print(json.dumps(recommend(), ensure_ascii=False, indent=2))

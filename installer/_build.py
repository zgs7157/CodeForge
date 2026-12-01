"""打包安装程序：payload.zip（CodeForge.exe + 图标）+ PyInstaller onefile 向导。

链路（路线 C / Qt 原生）：
  1. `_build_qt.py` 先产出 `dist/CodeForge.exe`（自包含 Python + Qt + 后端模块）；
  2. 本脚本把该 exe 与 assets 打成 payload.zip；
  3. PyInstaller 再把 installer.py 向导打成 `CodeForge-Setup.exe`，内嵌 payload.zip。

引擎 llama.cpp 与 GGUF 模型体积大、外部部署，不打进包。
"""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INS = ROOT / "installer"
DIST = INS / "dist"
EXE = DIST / "CodeForge.exe"
ASSETS = ROOT / "assets"
PAYLOAD = INS / "payload.zip"


def build_payload():
    if not EXE.exists():
        raise SystemExit(f"缺少客户端 exe：{EXE}，请先运行 _build_qt.py")
    if PAYLOAD.exists():
        PAYLOAD.unlink()
    n = 0
    with zipfile.ZipFile(PAYLOAD, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(EXE, "CodeForge.exe")
        n += 1
        if ASSETS.exists():
            for p in ASSETS.iterdir():
                if p.is_file():
                    z.write(p, f"assets/{p.name}")
                    n += 1
    print(f"payload.zip: {n} files, {PAYLOAD.stat().st_size/1e6:.1f} MB")


def build_exe():
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
            "--name", "CodeForge-Setup",
            "--icon", str(ASSETS / "codeforge.ico"),
            "--add-data", f"{PAYLOAD};.",
            "--distpath", str(INS / "dist"),
            "--workpath", str(INS / "build"),
            "--specpath", str(INS / "build"),
            str(INS / "installer.py")]
    r = subprocess.run(args, cwd=str(INS), capture_output=True, text=True, timeout=900)
    print(r.stdout[-1500:])
    if r.returncode != 0:
        print("STDERR", r.stderr[-2000:])
        return False
    exe = INS / "dist" / "CodeForge-Setup.exe"
    print("exe:", exe.exists(), f"{exe.stat().st_size/1e6:.1f} MB" if exe.exists() else "")
    return exe.exists()


if __name__ == "__main__":
    build_payload()
    ok = build_exe()
    sys.exit(0 if ok else 1)

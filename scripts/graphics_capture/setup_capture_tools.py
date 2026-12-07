"""
setup_capture_tools.py
----------------------
Downloads and extracts official Windows release archives for:
  1. apitrace (32-bit x86 Win32 build, matching 32-bit iTunes 10.7)
  2. DXVK (32-bit x86 d3d9.dll -> Vulkan translation layer)
  3. RenderDoc (portable Windows build for Vulkan/D3D11 frame inspection)
  4. dgVoodoo2 (optional fallback D3D9 -> D3D11 translation layer)

Everything is isolated inside `private-research/tools/` (gitignored).
Original iTunes binaries in `C:\Program Files (x86)\iTunes\` are NEVER modified.
"""

from __future__ import annotations

import json
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT / "private-research" / "tools"
DOWNLOADS_DIR = TOOLS_DIR / "_downloads"

HEADERS = {"User-Agent": "CoverFlow-Research-ToolSetup/1.0"}


def github_latest_assets(repo: str) -> list[dict]:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("assets", [])


def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [cached] {dest.name}")
        return dest
    print(f"  [downloading] {url} -> {dest.name}")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as out:
        shutil.copyfileobj(resp, out)
    return dest


def extract_archive(archive: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    name = archive.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive, "r") as zf:
            zf.extractall(out_dir)
    elif name.endswith(".tar.gz") or name.endswith(".tgz"):
        with tarfile.open(archive, "r:gz") as tf:
            tf.extractall(out_dir)
    elif name.endswith(".7z"):
        # Use 7z if available or powershell/tar
        import subprocess
        seven = shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        if Path(seven).exists():
            subprocess.run([str(seven), "x", "-y", f"-o{out_dir}", str(archive)], check=True)
        else:
            # Windows 11 bsdtar (tar.exe) supports .7z natively!
            subprocess.run(["tar", "-xf", str(archive), "-C", str(out_dir)], check=True)
    else:
        raise ValueError(f"Unsupported archive format: {archive}")


def setup_apitrace() -> dict:
    print("\n=== Setting up 32-bit apitrace ===")
    assets = github_latest_assets("apitrace/apitrace")
    target = None
    for a in assets:
        n = a["name"].lower()
        if "win32" in n and (n.endswith(".7z") or n.endswith(".zip")):
            target = a
            break
    if not target:
        return {"error": "No win32 asset found", "assets": [a["name"] for a in assets]}
    arch = download_file(target["browser_download_url"], DOWNLOADS_DIR / target["name"])
    dest = TOOLS_DIR / "apitrace-win32"
    if not dest.exists():
        extract_archive(arch, dest)
    exes = [str(p) for p in dest.rglob("apitrace.exe")]
    d3d9s = [str(p) for p in dest.rglob("d3d9.dll")]
    return {"asset": target["name"], "apitrace_exe": exes, "d3d9_wrapper": d3d9s}


def setup_dxvk() -> dict:
    print("\n=== Setting up DXVK (32-bit d3d9.dll -> Vulkan) ===")
    assets = github_latest_assets("doitsujin/dxvk")
    target = None
    for a in assets:
        n = a["name"].lower()
        if n.endswith(".tar.gz") and "native" not in n and "src" not in n:
            target = a
            break
    if not target:
        return {"error": "No dxvk tar.gz asset found", "assets": [a["name"] for a in assets]}
    arch = download_file(target["browser_download_url"], DOWNLOADS_DIR / target["name"])
    dest = TOOLS_DIR / "dxvk"
    if not dest.exists():
        extract_archive(arch, dest)
    x32_d3d9 = [str(p) for p in dest.rglob("x32/d3d9.dll")]
    return {"asset": target["name"], "x32_d3d9": x32_d3d9}


def setup_renderdoc() -> dict:
    print("\n=== Setting up RenderDoc (portable Windows build) ===")
    # Check official RenderDoc latest release on GitHub or renderdoc.org
    assets = github_latest_assets("baldurk/renderdoc")
    # RenderDoc GitHub releases sometimes link to renderdoc.org; check tag
    req = urllib.request.Request("https://api.github.com/repos/baldurk/renderdoc/releases/latest", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        rel = json.loads(resp.read().decode("utf-8"))
    tag = rel.get("tag_name", "").lstrip("v")
    if not tag:
        return {"error": "Could not determine RenderDoc latest version"}
    url = f"https://renderdoc.org/stable/{tag}/RenderDoc_{tag}_64.zip"
    arch = download_file(url, DOWNLOADS_DIR / f"RenderDoc_{tag}_64.zip")
    dest = TOOLS_DIR / "renderdoc"
    if not dest.exists():
        extract_archive(arch, dest)
    cmd_exes = [str(p) for p in dest.rglob("renderdoccmd.exe")]
    gui_exes = [str(p) for p in dest.rglob("qrenderdoc.exe")]
    return {"version": tag, "renderdoccmd": cmd_exes, "qrenderdoc": gui_exes}


def main() -> int:
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, fn in [("apitrace", setup_apitrace), ("dxvk", setup_dxvk), ("renderdoc", setup_renderdoc)]:
        try:
            report[name] = fn()
        except Exception as exc:
            report[name] = {"error": str(exc)}
    out_file = TOOLS_DIR / "tools-setup-report.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\n=== Tools Setup Summary ===")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

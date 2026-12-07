"""
audit_tools.py
--------------
Checks available Python analysis packages and installed Windows reverse-engineering,
debugging, and graphics tracing tools.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PYTHON_PACKAGES = [
    "numpy",
    "scipy",
    "cv2",
    "matplotlib",
    "sympy",
    "PIL",
    "pefile",
    "capstone",
    "lief",
    "psutil",
    "win32api",
    "frida",
    "mss",
    "pyautogui",
]

CLI_TOOLS = [
    "ffmpeg",
    "ffprobe",
    "ghidra",
    "analyzeHeadless",
    "apitrace",
    "qapitrace",
    "x64dbg",
    "x32dbg",
    "windbg",
    "cdb",
    "dumpbin",
    "llvm-objdump",
    "objdump",
    "strings",
    "listdlls",
    "procexp",
    "procmon",
    "renderdoccmd",
    "qrenderdoc",
    "git",
    "node",
    "npm",
    "cl",
    "g++",
    "clang++",
    "cmake",
    "java",
]

COMMON_TOOL_GLOBS = [
    r"C:\Program Files\RenderDoc*",
    r"C:\Program Files\Ghidra*",
    r"C:\ghidra*",
    r"C:\Tools\*",
    r"C:\Sysinternals*",
    r"C:\Program Files (x86)\Windows Kits\10\Debuggers\*",
    r"C:\Program Files\x64dbg*",
    r"C:\apitrace*",
    str(Path.home() / "Downloads" / "*ghidra*"),
    str(Path.home() / "Downloads" / "*apitrace*"),
    str(Path.home() / "Downloads" / "*x64dbg*"),
    str(Path.home() / "Downloads" / "*Dependencies*"),
]


def check_python_env(py_exe: str) -> dict:
    code = (
        "import importlib.util, json, sys; "
        f"pkgs = {PYTHON_PACKAGES!r}; "
        "res = {p: (importlib.util.find_spec(p) is not None) for p in pkgs}; "
        "print(json.dumps({'version': sys.version.split()[0], 'packages': res}))"
    )
    try:
        out = subprocess.check_output([py_exe, "-c", code], text=True, stderr=subprocess.DEVNULL)
        return json.loads(out.strip())
    except Exception as exc:
        return {"error": str(exc)}


def main() -> int:
    py_candidates = [sys.executable]
    for p in [
        r"C:\Python314\python.exe",
        str(Path.home() / "AppData" / "Local" / "Programs" / "Python" / "Python311" / "python.exe"),
    ]:
        if p not in py_candidates and Path(p).exists():
            py_candidates.append(p)

    report = {
        "python_environments": {p: check_python_env(p) for p in py_candidates},
        "cli_on_path": {t: shutil.which(t) for t in CLI_TOOLS},
        "common_locations": {},
    }

    import glob

    for pattern in COMMON_TOOL_GLOBS:
        try:
            matches = glob.glob(pattern)
            if matches:
                report["common_locations"][pattern] = matches
        except Exception as exc:
            report["common_locations"][pattern] = [f"error: {exc}"]

    out_path = Path(__file__).resolve().parents[2] / "data" / "tools-audit.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Wrote tool audit to: {out_path}")
    print("\n=== Python Environments ===")
    for exe, info in report["python_environments"].items():
        if "packages" in info:
            installed = [k for k, v in info["packages"].items() if v]
            missing = [k for k, v in info["packages"].items() if not v]
            print(f"  {exe} ({info['version']}): installed={installed}")
            print(f"    missing={missing}")
        else:
            print(f"  {exe}: {info}")
    print("\n=== CLI Tools on PATH ===")
    for t, loc in report["cli_on_path"].items():
        if loc:
            print(f"  {t}: {loc}")
    print("\n=== Common Tool Locations ===")
    for pat, matches in report["common_locations"].items():
        print(f"  {pat}: {matches}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

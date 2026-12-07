"""
detect_gpu_and_apis.py
----------------------
Detects the modern Windows host's CPU, RAM, installed GPUs, driver versions,
display resolution / DPI scaling, and available graphics APIs (D3D9, D3D11,
D3D12, Vulkan, OpenGL) to determine optimal graphics capture pipelines
(apitrace, DXVK -> Vulkan -> RenderDoc, dgVoodoo2 -> D3D11 -> RenderDoc).
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def ps_json(cmd: str):
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", cmd],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return json.loads(out) if out else None
    except Exception as exc:
        return {"error": str(exc)}


def check_dlls() -> dict[str, dict]:
    sys32 = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"
    syswow = Path(os.environ.get("WINDIR", r"C:\Windows")) / "SysWOW64"
    dlls = [
        "d3d9.dll",
        "d3d11.dll",
        "d3d12.dll",
        "dxgi.dll",
        "vulkan-1.dll",
        "opengl32.dll",
    ]
    res = {}
    for d in dlls:
        res[d] = {
            "system32_64bit": (sys32 / d).exists(),
            "syswow64_32bit": (syswow / d).exists(),
        }
    return res


def check_vulkan_info() -> dict:
    vk = shutil.which("vulkaninfo")
    if not vk:
        return {"vulkaninfo_on_path": False}
    try:
        out = subprocess.check_output([vk, "--summary"], text=True, stderr=subprocess.STDOUT, timeout=10)
        return {"vulkaninfo_on_path": True, "path": vk, "summary": out[:3000]}
    except Exception as exc:
        return {"vulkaninfo_on_path": True, "path": vk, "error": str(exc)}


def check_display() -> dict:
    try:
        user32 = ctypes.windll.user32
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
        w = user32.GetSystemMetrics(0)
        h = user32.GetSystemMetrics(1)
        dpi = user32.GetDpiForSystem() if hasattr(user32, "GetDpiForSystem") else 96
        return {"primary_resolution": [w, h], "system_dpi": dpi, "scale_percent": round(dpi / 96 * 100)}
    except Exception as exc:
        return {"error": str(exc)}


def get_cpu_and_ram() -> dict:
    import winreg

    info: dict = {"logical_cpus": os.cpu_count()}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            info["cpu_name"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
            info["mhz"] = winreg.QueryValueEx(k, "~MHz")[0]
    except Exception as exc:
        info["cpu_reg_error"] = str(exc)

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    try:
        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(ms)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        info["total_ram_gb"] = round(ms.ullTotalPhys / (1024**3), 2)
        info["avail_ram_gb"] = round(ms.ullAvailPhys / (1024**3), 2)
    except Exception as exc:
        info["ram_error"] = str(exc)
    return info


def main() -> int:
    report = {
        "platform": platform.platform(),
        "hardware": get_cpu_and_ram(),
        "display": check_display(),
        "system_graphics_dlls": check_dlls(),
        "vulkaninfo": check_vulkan_info(),
        "itunes_target_architecture": "x86 (32-bit, PE32) running on WOW64",
        "renderdoc_compatibility_note": (
            "RenderDoc does NOT natively capture Direct3D 9 / 9Ex. "
            "Host supports Vulkan 1.4 (both 64-bit and 32-bit vulkan-1.dll) and Direct3D 11/12. "
            "Recommended capture stack on this host: "
            "(1) Direct 32-bit apitrace on native D3D9/9Ex; "
            "(2) 32-bit DXVK (d3d9.dll -> Vulkan) + RenderDoc, or 32-bit dgVoodoo2 (d3d9.dll -> D3D11) + RenderDoc "
            "in an isolated non-destructive launch setup."
        ),
    }

    out_path = DATA_DIR / "host-gpu-and-apis.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote host hardware & graphics API report to {out_path}")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

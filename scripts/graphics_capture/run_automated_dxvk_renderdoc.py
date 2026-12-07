"""
run_automated_dxvk_renderdoc.py
-------------------------------
Creates a non-destructive isolated launch directory using NTFS junctions/hardlinks
to C:\Program Files (x86)\iTunes\ plus 32-bit DXVK 3.2 d3d9.dll (D3D9 -> Vulkan),
launches iTunes 10.7 under RenderDoc 1.47 (x86 renderdoccmd.exe capture),
activates Cover Flow deterministically via itunes_ui, triggers Vulkan frame captures
(F12 & PrintScreen while Cover Flow is presenting), saves logs and screenshots,
and exits cleanly.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from itunes_ui import (  # noqa: E402
    SW_RESTORE,
    VK_HOME,
    VK_LEFT,
    VK_RIGHT,
    WM_CLOSE,
    activate_coverflow,
    click_hwnd_center,
    find_itunes_window,
    get_rect,
    grab_coverflow_pane,
    send_nav_key,
    u32,
)

ROOT = Path(__file__).resolve().parents[2]
ISO_DIR = ROOT / "private-research" / "isolated-dxvk-run"
DXVK_DLL = ROOT / "private-research" / "tools" / "dxvk" / "dxvk-3.2" / "x32" / "d3d9.dll"
RDOC_CMD = ROOT / "private-research" / "tools" / "renderdoc" / "RenderDoc_1.47_64" / "x86" / "renderdoccmd.exe"
ITUNES_DIR = Path(r"C:\Program Files (x86)\iTunes")
CAP_DIR = ROOT / "private-research" / "captures" / "renderdoc_dxvk"

VK_F12 = 0x7B
VK_SNAPSHOT = 0x2C


def prepare_isolated_dir() -> Path:
    ISO_DIR.mkdir(parents=True, exist_ok=True)
    for item in ITUNES_DIR.iterdir():
        dest = ISO_DIR / item.name
        if dest.exists():
            continue
        if item.is_dir():
            subprocess.run(["cmd", "/c", "mklink", "/J", str(dest), str(item)], check=True, stdout=subprocess.DEVNULL)
        else:
            try:
                os.link(item, dest)
            except OSError:
                shutil.copy2(item, dest)
    shutil.copy2(DXVK_DLL, ISO_DIR / "d3d9.dll")
    (ISO_DIR / "dxvk.conf").write_text("dxvk.hud = none\nd3d9.maxFrameLatency = 1\n", encoding="ascii")
    return ISO_DIR / "iTunes.exe"


def trigger_renderdoc_capture(hwnd: int, threed_hwnd: int) -> None:
    """Trigger RenderDoc capture via both WM_KEYDOWN and keybd_event for F12 + PrintScreen."""
    for vk in (VK_F12, VK_SNAPSHOT):
        send_nav_key(threed_hwnd, vk, hold=0.04)
        send_nav_key(hwnd, vk, hold=0.04)
        u32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.04)
        u32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.06)


def main() -> int:
    CAP_DIR.mkdir(parents=True, exist_ok=True)
    # Clean previous .rdc/.log files in CAP_DIR
    for old in list(CAP_DIR.glob("*.rdc")) + list(CAP_DIR.glob("*.log")):
        old.unlink()

    iso_exe = prepare_isolated_dir()
    prefix = CAP_DIR / "coverflow_dxvk"

    env = os.environ.copy()
    rdoc_x86_dir = str(RDOC_CMD.parent)
    env["DXVK_LOG_PATH"] = str(CAP_DIR)
    env["DXVK_LOG_LEVEL"] = "info"
    # Enable portable RenderDoc Vulkan capture layer without modifying Windows Registry
    env["VK_ADD_LAYER_PATH"] = rdoc_x86_dir
    env["VK_LAYER_PATH"] = rdoc_x86_dir
    env["VK_INSTANCE_LAYERS"] = "VK_LAYER_RENDERDOC_Capture"
    env["ENABLE_VULKAN_RENDERDOC_CAPTURE"] = "1"
    env["RENDERDOC_CAPFILE"] = str(prefix)

    print(f"Launching isolated DXVK (D3D9->Vulkan) under RenderDoc -> {prefix}_*.rdc")
    proc = subprocess.Popen(
        [
            str(RDOC_CMD),
            "capture",
            "--wait-for-exit",
            "--working-dir",
            str(ISO_DIR),
            "--capture-file",
            str(prefix),
            str(iso_exe),
        ],
        env=env,
    )

    report: dict = {}
    try:
        hwnd = find_itunes_window(timeout=40.0)
        if not hwnd:
            raise RuntimeError("Timed out waiting for isolated DXVK+RenderDoc iTunes window")
        print(f"Found DXVK+RenderDoc iTunes hwnd={hex(hwnd)}")
        time.sleep(2.5)
        u32.ShowWindow(hwnd, SW_RESTORE)
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        u32.SetForegroundWindow(hwnd)
        time.sleep(1.0)

        threed = activate_coverflow(hwnd, timeout=20.0)
        print(f"Activated Cover Flow under DXVK+RenderDoc: threed={hex(threed)}")
        time.sleep(2.5)

        rc = get_rect(threed)
        report["threed_rect"] = rc
        click_hwnd_center(threed, parent_hwnd=hwnd)
        time.sleep(0.5)

        # Navigate to CF-12
        send_nav_key(hwnd, VK_HOME)
        time.sleep(0.7)
        for _ in range(12):
            send_nav_key(hwnd, VK_RIGHT, hold=0.02)
            time.sleep(0.07)
        time.sleep(1.5)

        img = grab_coverflow_pane(hwnd, threed)
        img.save(CAP_DIR / "dxvk_coverflow_stationary.png")
        print(f"Saved DXVK screenshot: dxvk_coverflow_stationary.png ({img.size})")

        # Trigger RenderDoc captures while Cover Flow is actively presenting frames
        send_nav_key(hwnd, VK_RIGHT)
        time.sleep(0.06)
        trigger_renderdoc_capture(hwnd, threed)
        time.sleep(1.2)

        send_nav_key(hwnd, VK_LEFT)
        time.sleep(0.08)
        trigger_renderdoc_capture(hwnd, threed)
        time.sleep(1.5)

        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.terminate()
    finally:
        subprocess.run(["taskkill", "/F", "/IM", "iTunes.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    rdcs = sorted(str(p) for p in CAP_DIR.glob("*.rdc"))
    logs = sorted(str(p) for p in CAP_DIR.glob("*.log"))
    report["rdc_captures"] = rdcs
    report["dxvk_logs"] = logs
    (CAP_DIR / "dxvk_renderdoc_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("DXVK + RenderDoc report:", json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

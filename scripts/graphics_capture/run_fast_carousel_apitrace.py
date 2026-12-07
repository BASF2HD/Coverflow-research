"""
run_fast_carousel_apitrace.py
-----------------------------
Captures a comprehensive 32-bit Direct3D 9Ex apitrace over the 145-album
synthetic calibration library covering:
  - Full 17-to-27 slot stationary layout (middle of 145 albums -> full ±8 + ±5 fade zones)
  - Clean isolated single-step Right & Left glides
  - High-speed sustained carousel sweeps (+25 albums right, -25 albums left)
  - High-speed mid-flight direction reversal (15 Right -> 20 Left)
  - Mouse-wheel scrolling (WM_MOUSEWHEEL)
  - Three distinct viewport aspect ratios (1129x400, 809x400, 1009x400)
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from itunes_ui import (  # noqa: E402
    BM_CLICK,
    SW_RESTORE,
    VK_HOME,
    VK_LEFT,
    VK_RIGHT,
    WM_CLOSE,
    activate_coverflow,
    click_hwnd_center,
    find_child,
    find_itunes_window,
    get_rect,
    send_nav_key,
    u32,
)

ROOT = Path(__file__).resolve().parents[2]
APITRACE = ROOT / "private-research" / "tools" / "apitrace-win32" / "apitrace-14.0-win32" / "bin" / "apitrace.exe"
ITUNES = Path(r"C:\Program Files (x86)\iTunes\iTunes.exe")
CAP_DIR = ROOT / "private-research" / "captures"
TRACE_OUT = CAP_DIR / "coverflow_d3d9_carousel120.trace"

WM_MOUSEWHEEL = 0x020A


def send_wheel(threed_hwnd: int, notches: int) -> None:
    """Send WM_MOUSEWHEEL to iTunesThreeDWindow (negative = scroll right, positive = scroll left)."""
    rc = get_rect(threed_hwnd)
    cx = (rc[0] + rc[2]) // 2
    cy = (rc[1] + rc[3]) // 2
    delta = (notches * 120) & 0xFFFF
    wparam = (delta << 16)
    lparam = ((cy & 0xFFFF) << 16) | (cx & 0xFFFF)
    u32.PostMessageW(threed_hwnd, WM_MOUSEWHEEL, wparam, lparam)


def main() -> int:
    CAP_DIR.mkdir(parents=True, exist_ok=True)
    if TRACE_OUT.exists():
        TRACE_OUT.unlink()

    print(f"Launching 32-bit apitrace fast-carousel capture -> {TRACE_OUT}")
    proc = subprocess.Popen(
        [str(APITRACE), "trace", "--api", "d3d9", "--output", str(TRACE_OUT), str(ITUNES)]
    )

    meta: dict = {"events": [], "viewports": []}
    try:
        hwnd = find_itunes_window(timeout=35.0)
        if not hwnd:
            raise RuntimeError("Timed out waiting for iTunes main window")
        time.sleep(2.5)

        u32.ShowWindow(hwnd, SW_RESTORE)
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        u32.SetForegroundWindow(hwnd)
        time.sleep(0.8)

        threed = activate_coverflow(hwnd, timeout=20.0)
        print(f"Activated Cover Flow: threed={hex(threed)}")
        time.sleep(2.0)

        rc1 = get_rect(threed)
        meta["viewports"].append({"stage": "initial", "rect": rc1, "size": [rc1[2] - rc1[0], rc1[3] - rc1[1]]})
        print(f"Initial ThreeD size: {rc1[2]-rc1[0]}x{rc1[3]-rc1[1]}")

        # Focus the track list below Cover Flow and drive Cover Flow via VK_DOWN / VK_UP
        # (in our 145-album synthetic library each album has 1 track, so 1 VK_DOWN = +1 album!)
        VK_UP = 0x26
        VK_DOWN = 0x28
        tracklist = find_child(hwnd, cls="iTunesTrackList")
        nav_target = tracklist["hwnd"] if tracklist else hwnd
        print(f"TrackList hwnd={hex(nav_target)} (using VK_DOWN/VK_UP to drive 145-album Cover Flow)")
        if tracklist:
            # Click first row inside tracklist (offset x=120, y=45 below header)
            rc_tl = tracklist["rect"]
            lx, ly = 120, 45
            lp_tl = (ly << 16) | (lx & 0xFFFF)
            u32.PostMessageW(nav_target, 0x0201, 1, lp_tl)  # WM_LBUTTONDOWN
            time.sleep(0.03)
            u32.PostMessageW(nav_target, 0x0202, 0, lp_tl)  # WM_LBUTTONUP
            # Also click in parent client coords
            pt_x, pt_y = rc_tl[0] + lx, rc_tl[1] + ly
            u32.SetCursorPos(pt_x, pt_y)
            time.sleep(0.03)
            u32.mouse_event(0x0002, 0, 0, 0, 0)
            time.sleep(0.03)
            u32.mouse_event(0x0004, 0, 0, 0, 0)
            time.sleep(0.4)

        # Jump to album ~50 deep in the 145-album library so all 27 slots (-13..+13) are populated
        for _ in range(50):
            send_nav_key(nav_target, VK_DOWN, hold=0.012)
            time.sleep(0.028)
        time.sleep(1.5)

        t0 = time.perf_counter()

        # 1. Clean isolated single-step Right (fully settled start & end)
        meta["events"].append({"name": "single_right", "t": round(time.perf_counter() - t0, 4)})
        send_nav_key(nav_target, VK_DOWN)
        time.sleep(1.3)

        # 2. Clean isolated single-step Left
        meta["events"].append({"name": "single_left", "t": round(time.perf_counter() - t0, 4)})
        send_nav_key(nav_target, VK_UP)
        time.sleep(1.3)

        # 3. Fast sustained carousel sweep Right (+25 albums)
        meta["events"].append({"name": "fast_sweep_right_25", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(25):
            send_nav_key(nav_target, VK_DOWN, hold=0.012)
            time.sleep(0.028)
        time.sleep(1.4)

        # 4. Fast sustained carousel sweep Left (-25 albums)
        meta["events"].append({"name": "fast_sweep_left_25", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(25):
            send_nav_key(nav_target, VK_UP, hold=0.012)
            time.sleep(0.028)
        time.sleep(1.4)

        # 5. High-speed mid-flight direction reversal (15 Right -> 120ms -> 20 Left)
        meta["events"].append({"name": "reversal_15R_20L", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(15):
            send_nav_key(nav_target, VK_DOWN, hold=0.012)
            time.sleep(0.025)
        time.sleep(0.12)
        for _ in range(20):
            send_nav_key(nav_target, VK_UP, hold=0.012)
            time.sleep(0.025)
        time.sleep(1.4)

        # 6. Held-out resize #1 (960x640 -> 809x400) while deep in middle (17 covers visible!)
        u32.MoveWindow(hwnd, 80, 40, 960, 640, True)
        time.sleep(1.2)
        rc2 = get_rect(threed)
        meta["viewports"].append({"stage": "resize_narrow", "rect": rc2, "size": [rc2[2] - rc2[0], rc2[3] - rc2[1]]})
        print(f"Resize #1 ThreeD size: {rc2[2]-rc2[0]}x{rc2[3]-rc2[1]}")

        # 7. Held-out resize #2 (1160x760 -> 1009x400) while deep in middle (17 covers visible!)
        u32.MoveWindow(hwnd, 80, 40, 1160, 760, True)
        time.sleep(1.2)
        rc3 = get_rect(threed)
        meta["viewports"].append({"stage": "resize_mid", "rect": rc3, "size": [rc3[2] - rc3[0], rc3[3] - rc3[1]]})
        print(f"Resize #2 ThreeD size: {rc3[2]-rc3[0]}x{rc3[3]-rc3[1]}")

        # Close cleanly
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
    finally:
        if proc.poll() is None:
            proc.terminate()
        (CAP_DIR / "carousel120_apitrace_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if TRACE_OUT.exists() and TRACE_OUT.stat().st_size > 1000:
        print(f"SUCCESS: Captured {TRACE_OUT} ({TRACE_OUT.stat().st_size:,} bytes)")
        return 0
    print("ERROR: Carousel trace missing or empty")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

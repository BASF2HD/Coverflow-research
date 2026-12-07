"""
run_automated_apitrace.py
-------------------------
Autonomously launches unmodified 32-bit Apple iTunes 10.7 under 32-bit apitrace
(Direct3D 9 / 9Ex), activates Cover Flow via the 'cover flow view' child button,
detects the exact keyboard target HWND, performs stationary, single-step, multi-step,
direction-reversal, and window-resize navigations over the synthetic 25-album
calibration library, saves DWM screenshots, and flushes `coverflow_d3d9.trace`.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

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
    grab_hwnd_image,
    send_nav_key,
    u32,
)

ROOT = Path(__file__).resolve().parents[2]
APITRACE = ROOT / "private-research" / "tools" / "apitrace-win32" / "apitrace-14.0-win32" / "bin" / "apitrace.exe"
ITUNES = Path(r"C:\Program Files (x86)\iTunes\iTunes.exe")
CAP_DIR = ROOT / "private-research" / "captures"
TRACE_OUT = CAP_DIR / "coverflow_d3d9.trace"


def detect_nav_target(main_hwnd: int, threed_hwnd: int) -> int:
    """Test whether main_hwnd or threed_hwnd responds to WM_KEYDOWN(VK_RIGHT)."""
    before = np.asarray(grab_coverflow_pane(main_hwnd, threed_hwnd), dtype=np.int16)
    for candidate_name, candidate in [("main_hwnd", main_hwnd), ("threed_hwnd", threed_hwnd)]:
        send_nav_key(candidate, VK_RIGHT)
        time.sleep(0.55)
        after = np.asarray(grab_coverflow_pane(main_hwnd, threed_hwnd), dtype=np.int16)
        diff = float(np.mean(np.abs(after - before)))
        print(f"  Nav probe on {candidate_name}: mean_abs_diff={diff:.2f}")
        if diff > 1.5:
            # Step back to original
            send_nav_key(candidate, VK_LEFT)
            time.sleep(0.55)
            return candidate
    return main_hwnd


def main() -> int:
    CAP_DIR.mkdir(parents=True, exist_ok=True)
    if TRACE_OUT.exists():
        TRACE_OUT.unlink()

    print(f"Launching 32-bit apitrace D3D9 capture -> {TRACE_OUT}")
    proc = subprocess.Popen(
        [str(APITRACE), "trace", "--api", "d3d9", "--output", str(TRACE_OUT), str(ITUNES)]
    )

    meta: dict = {"events": []}
    try:
        hwnd = find_itunes_window(timeout=35.0)
        if not hwnd:
            raise RuntimeError("Timed out waiting for iTunes main window")
        print(f"Found iTunes window hwnd={hex(hwnd)}")
        time.sleep(2.5)

        u32.ShowWindow(hwnd, SW_RESTORE)
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        u32.SetForegroundWindow(hwnd)
        time.sleep(1.0)

        threed_hwnd = activate_coverflow(hwnd, timeout=20.0)
        print(f"Activated Cover Flow: iTunesThreeDWindow hwnd={hex(threed_hwnd)}")
        time.sleep(2.5)  # allow all 25 synthetic textures to upload

        rc_main = get_rect(hwnd)
        rc_3d = get_rect(threed_hwnd)
        print(f"Main rect={rc_main}, ThreeD rect={rc_3d} (size={rc_3d[2]-rc_3d[0]}x{rc_3d[3]-rc_3d[1]})")
        meta["main_rect_1"] = rc_main
        meta["threed_rect_1"] = rc_3d

        # Save initial full-window screenshot for visual confirmation
        grab_hwnd_image(hwnd).save(CAP_DIR / "apitrace_fullwindow_initial.png")

        # Click Cover Flow pane to focus it
        click_hwnd_center(threed_hwnd, parent_hwnd=hwnd)
        time.sleep(0.6)

        nav_hwnd = detect_nav_target(hwnd, threed_hwnd)
        meta["nav_hwnd_is_main"] = nav_hwnd == hwnd
        print(f"Selected navigation target: {'main_hwnd' if nav_hwnd == hwnd else 'threed_hwnd'}")

        # Navigate deterministically to album 0 (Home), then right 12 times -> CF_Album_12
        send_nav_key(nav_hwnd, VK_HOME)
        time.sleep(0.9)
        for _ in range(12):
            send_nav_key(nav_hwnd, VK_RIGHT, hold=0.02)
            time.sleep(0.09)
        time.sleep(1.5)

        # Stationary screenshot @ CF-12
        img1 = grab_coverflow_pane(hwnd, threed_hwnd)
        img1.save(CAP_DIR / "apitrace_stationary_cf12.png")
        print(f"Saved stationary screenshot: apitrace_stationary_cf12.png ({img1.size})")

        # 1. Single step right (CF-12 -> CF-13)
        t0 = time.perf_counter()
        send_nav_key(nav_hwnd, VK_RIGHT)
        meta["events"].append({"type": "step_right_1", "t": time.perf_counter() - t0})
        time.sleep(1.0)

        # 2. Single step left (CF-13 -> CF-12)
        send_nav_key(nav_hwnd, VK_LEFT)
        meta["events"].append({"type": "step_left_1", "t": time.perf_counter() - t0})
        time.sleep(1.0)

        # 3. Multi-step right (5 albums: CF-12 -> CF-17)
        for _ in range(5):
            send_nav_key(nav_hwnd, VK_RIGHT, hold=0.02)
            time.sleep(0.04)
        meta["events"].append({"type": "multi_right_5", "t": time.perf_counter() - t0})
        time.sleep(1.2)

        # 4. Mid-flight direction reversal (4 left, wait 150ms, 3 right)
        for _ in range(4):
            send_nav_key(nav_hwnd, VK_LEFT, hold=0.02)
            time.sleep(0.03)
        time.sleep(0.15)
        for _ in range(3):
            send_nav_key(nav_hwnd, VK_RIGHT, hold=0.02)
            time.sleep(0.03)
        meta["events"].append({"type": "reversal_4L_3R", "t": time.perf_counter() - t0})
        time.sleep(1.2)

        # 5. Window resize aspect-ratio check (960x640)
        u32.MoveWindow(hwnd, 80, 40, 960, 640, True)
        time.sleep(1.2)
        rc_3d_2 = get_rect(threed_hwnd)
        meta["threed_rect_2"] = rc_3d_2
        print(f"Resized ThreeD rect={rc_3d_2} (size={rc_3d_2[2]-rc_3d_2[0]}x{rc_3d_2[3]-rc_3d_2[1]})")
        img2 = grab_coverflow_pane(hwnd, threed_hwnd)
        img2.save(CAP_DIR / "apitrace_resized.png")

        # Restore original size before exit so iTunes preferences stay tidy
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        time.sleep(0.5)

        print("Closing iTunes cleanly to flush apitrace...")
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        proc.wait(timeout=25)
    finally:
        if proc.poll() is None:
            proc.terminate()
        (CAP_DIR / "apitrace_session_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if TRACE_OUT.exists() and TRACE_OUT.stat().st_size > 1000:
        print(f"SUCCESS: Captured {TRACE_OUT} ({TRACE_OUT.stat().st_size:,} bytes)")
        return 0
    print(f"ERROR: Trace file missing or tiny ({TRACE_OUT.stat().st_size if TRACE_OUT.exists() else 0} bytes)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

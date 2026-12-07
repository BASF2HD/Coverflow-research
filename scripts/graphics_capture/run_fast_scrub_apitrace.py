"""
run_fast_scrub_apitrace.py
--------------------------
Captures live 32-bit Direct3D 9Ex apitrace frames from unmodified Apple iTunes 10.7
over the 145-album synthetic calibration library specifically exercising FAST SCROLLING:
  1. Single-step baseline (+1 Right / -1 Left)
  2. Instant far jump (VK_HOME -> VK_END -> VK_HOME, +144 / -144 albums)
  3. Page jumps (VK_NEXT / VK_PRIOR -> +-17 albums)
  4. Rapid sustained arrow-key carousel sweep (+35 Right) & mid-flight reversal (-35 Left)
  5. Direct mouse drag across the Cover Flow horizontal scrollbar ('cfsb') thumb
  6. Direct mouse click on outer side cover (+7/+8 jump)
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from itunes_ui import (  # noqa: E402
    SW_RESTORE,
    VK_END,
    VK_HOME,
    VK_LEFT,
    VK_RIGHT,
    WM_CLOSE,
    WM_LBUTTONDOWN,
    WM_LBUTTONUP,
    activate_coverflow,
    click_hwnd_center,
    find_itunes_window,
    get_rect,
    send_nav_key,
    u32,
)

ROOT = Path(__file__).resolve().parents[2]
APITRACE = ROOT / "private-research" / "tools" / "apitrace-win32" / "apitrace-14.0-win32" / "bin" / "apitrace.exe"
ITUNES = Path(r"C:\Program Files (x86)\iTunes\iTunes.exe")
CAP_DIR = ROOT / "private-research" / "captures"
TRACE_OUT = CAP_DIR / "coverflow_d3d9_fastscrub.trace"

WM_MOUSEMOVE = 0x0200
MK_LBUTTON = 0x0001
VK_PRIOR = 0x21  # PageUp
VK_NEXT = 0x22   # PageDown


def post_mouse(hwnd: int, msg: int, wparam: int, lx: int, ly: int) -> None:
    lp = ((ly & 0xFFFF) << 16) | (lx & 0xFFFF)
    u32.PostMessageW(hwnd, msg, wparam, lp)


def drag_scrollbar(main_hwnd: int, threed_hwnd: int, x0_frac: float, x1_frac: float, steps: int = 30, step_dt: float = 0.016) -> None:
    """Drag across the Cover Flow horizontal scrollbar ('cfsb') near the bottom of iTunesThreeDWindow."""
    rc = get_rect(threed_hwnd)
    w = rc[2] - rc[0]
    h = rc[3] - rc[1]
    # From iTunes.dll @ 0x105ca260: horizontal scrollbar spans ~[110 .. w-110], centered near y = h - 14
    x_min = 120
    x_max = max(x_min + 40, w - 120)
    y_local = max(10, h - 14)

    sx0 = int(x_min + (x_max - x_min) * x0_frac)
    sx1 = int(x_min + (x_max - x_min) * x1_frac)

    # Use real cursor + hardware mouse events (reliable with iTunes custom capture tracking)
    u32.SetCursorPos(rc[0] + sx0, rc[1] + y_local)
    time.sleep(0.03)
    u32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(0.04)
    for i in range(1, steps + 1):
        t = i / steps
        x_cur = int(sx0 + (sx1 - sx0) * t)
        u32.SetCursorPos(rc[0] + x_cur, rc[1] + y_local)
        time.sleep(step_dt)
    time.sleep(0.03)
    u32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP


def click_local(threed_hwnd: int, lx: int, ly: int) -> None:
    rc = get_rect(threed_hwnd)
    u32.SetCursorPos(rc[0] + lx, rc[1] + ly)
    time.sleep(0.03)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.03)
    u32.mouse_event(0x0004, 0, 0, 0, 0)


def main() -> int:
    CAP_DIR.mkdir(parents=True, exist_ok=True)
    if TRACE_OUT.exists():
        TRACE_OUT.unlink()

    print(f"Launching 32-bit apitrace fast-scrub capture -> {TRACE_OUT}")
    proc = subprocess.Popen(
        [str(APITRACE), "trace", "--api", "d3d9", "--output", str(TRACE_OUT), str(ITUNES)]
    )

    meta: dict = {"events": []}
    try:
        hwnd = find_itunes_window(timeout=35.0)
        if not hwnd:
            raise RuntimeError("Timed out waiting for iTunes main window")
        print(f"Found iTunes hwnd={hex(hwnd)}")
        time.sleep(2.5)

        u32.ShowWindow(hwnd, SW_RESTORE)
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        u32.SetForegroundWindow(hwnd)
        time.sleep(1.0)

        threed_hwnd = activate_coverflow(hwnd, timeout=20.0)
        rc3d = get_rect(threed_hwnd)
        w3d, h3d = rc3d[2] - rc3d[0], rc3d[3] - rc3d[1]
        print(f"Activated Cover Flow: threed={hex(threed_hwnd)} size={w3d}x{h3d}")
        meta["threed_rect"] = rc3d
        time.sleep(2.5)

        # Focus Cover Flow pane directly (proven in run_automated_apitrace.py)
        click_hwnd_center(threed_hwnd, parent_hwnd=hwnd)
        time.sleep(0.6)

        t0 = time.perf_counter()
        def mark(name: str) -> None:
            t = round(time.perf_counter() - t0, 4)
            meta["events"].append({"name": name, "t": t})
            print(f"  [{t:6.2f}s] {name}")

        # Go to album 0 first
        mark("goto_home_init")
        send_nav_key(hwnd, VK_HOME)
        time.sleep(1.2)

        # 1. Single-step baseline (+1 right, -1 left)
        mark("single_right")
        send_nav_key(hwnd, VK_RIGHT)
        time.sleep(1.1)

        # 2. Instant far jump: Click outer right cover (+7/+8) twice -> deep into stack
        mark("outer_click_jump_1")
        click_local(threed_hwnd, int(w3d * 0.88), int(h3d * 0.45))
        time.sleep(1.4)

        mark("outer_click_jump_2")
        click_local(threed_hwnd, int(w3d * 0.88), int(h3d * 0.45))
        time.sleep(1.4)

        # 3. Rapid sustained keyboard sweep Right (+30 albums at ~33 keys/sec)
        mark("rapid_right_30")
        for _ in range(30):
            send_nav_key(hwnd, VK_RIGHT, hold=0.012)
            time.sleep(0.018)
        time.sleep(1.4)

        # 4. Instant far jump to END (VK_END) and back to HOME (VK_HOME)
        mark("jump_vk_end")
        send_nav_key(hwnd, VK_END)
        time.sleep(1.6)

        mark("jump_vk_home")
        send_nav_key(hwnd, VK_HOME)
        time.sleep(1.6)

        # 5. Direct scrollbar thumb drag from left (0.02) -> right (0.85) in 450ms, then immediate reversal back to 0.15
        mark("scrollbar_drag_right_fast")
        drag_scrollbar(hwnd, threed_hwnd, 0.02, 0.85, steps=28, step_dt=0.016)
        time.sleep(1.4)

        mark("scrollbar_drag_left_fast")
        drag_scrollbar(hwnd, threed_hwnd, 0.85, 0.15, steps=28, step_dt=0.016)
        time.sleep(1.4)

        # 6. Click scrollbar track far right (instant page/thumb jump)
        mark("scrollbar_track_jump")
        click_local(threed_hwnd, int(w3d * 0.72), max(10, h3d - 14))
        time.sleep(1.4)

        # 7. Rapid mid-flight reversal (+15 right -> 100ms -> -20 left)
        mark("reversal_15R_20L")
        for _ in range(15):
            send_nav_key(hwnd, VK_RIGHT, hold=0.012)
            time.sleep(0.016)
        time.sleep(0.10)
        for _ in range(20):
            send_nav_key(hwnd, VK_LEFT, hold=0.012)
            time.sleep(0.016)
        time.sleep(1.4)

        print("Closing iTunes cleanly to flush apitrace...")
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        try:
            proc.wait(timeout=25)
        except subprocess.TimeoutExpired:
            pass
    finally:
        if proc.poll() is None:
            proc.terminate()
        (CAP_DIR / "fastscrub_apitrace_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if TRACE_OUT.exists() and TRACE_OUT.stat().st_size > 1000:
        print(f"SUCCESS: Captured {TRACE_OUT} ({TRACE_OUT.stat().st_size:,} bytes)")
        return 0
    print("ERROR: Fast-scrub trace missing or empty")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

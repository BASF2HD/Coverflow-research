"""
run_uninstrumented_capture.py
-----------------------------
Launches UNMODIFIED, UNINSTRUMENTED Apple iTunes 10.7 (zero hooks, zero tracers,
zero translation layers) over the 120+ album synthetic calibration library,
captures native stationary high-res screenshots (for pixel RMSE geometry &
reflection validation) and a 60 fps lossless FFmpeg gdigrab recording during:
  1. Single album step Right
  2. Single album step Left
  3. Fast sustained carousel sweep (+25 albums)
  4. Fast sustained carousel sweep (-25 albums)
  5. High-speed mid-flight direction reversal (15 Right -> 20 Left)
  6. Held-out resized viewport screenshot
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import ImageGrab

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
    send_nav_key,
    u32,
)

ROOT = Path(__file__).resolve().parents[2]
ITUNES = Path(r"C:\Program Files (x86)\iTunes\iTunes.exe")
CAP_DIR = ROOT / "private-research" / "captures" / "uninstrumented"


def try_screen_grab(bbox: tuple[int, int, int, int], out_path: Path) -> bool:
    try:
        img = ImageGrab.grab(bbox=bbox)
        img.save(out_path)
        print(f"  Saved screen grab: {out_path.name} ({img.size})")
        return True
    except Exception as e:
        print(f"  Screen grab unavailable ({e})")
        return False


def main() -> int:
    CAP_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([str(ITUNES)])
    meta: dict = {"key_events": [], "screen_grab_ok": False, "video_ok": False}

    try:
        hwnd = find_itunes_window(timeout=30.0)
        if not hwnd:
            raise RuntimeError("iTunes window not found")
        time.sleep(2.5)
        u32.ShowWindow(hwnd, SW_RESTORE)
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        u32.SetForegroundWindow(hwnd)
        time.sleep(1.0)

        threed = activate_coverflow(hwnd, timeout=20.0)
        time.sleep(2.5)
        rc = get_rect(threed)
        w = (rc[2] - rc[0]) & ~1
        h = (rc[3] - rc[1]) & ~1
        meta["threed_rect"] = [rc[0], rc[1], rc[0] + w, rc[1] + h]
        meta["threed_size"] = [w, h]
        print(f"Uninstrumented ThreeD rect={meta['threed_rect']} ({w}x{h})")

        click_hwnd_center(threed, parent_hwnd=hwnd)
        time.sleep(0.5)

        # Position deep in the middle of the 120+ album library (album ~60)
        send_nav_key(hwnd, VK_HOME)
        time.sleep(0.8)
        for _ in range(60):
            send_nav_key(hwnd, VK_RIGHT, hold=0.012)
            time.sleep(0.022)
        time.sleep(1.8)

        # Stationary screenshot (unmodified native D3D9!)
        meta["screen_grab_ok"] = try_screen_grab((rc[0], rc[1], rc[0] + w, rc[1] + h), CAP_DIR / "native_stationary_center.png")

        # Record uninstrumented 60 fps lossless video of exact Cover Flow ROI
        vid_path = CAP_DIR / "uninstrumented_60fps_carousel.mkv"
        ff = subprocess.Popen(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "gdigrab",
                "-framerate",
                "60",
                "-offset_x",
                str(rc[0]),
                "-offset_y",
                str(rc[1]),
                "-video_size",
                f"{w}x{h}",
                "-t",
                "13",
                "-i",
                "desktop",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "0",
                "-pix_fmt",
                "yuv444p",
                str(vid_path),
            ]
        )
        t0 = time.perf_counter()
        time.sleep(0.8)

        # 1. Single step right
        meta["key_events"].append({"event": "single_right", "t": round(time.perf_counter() - t0, 4)})
        send_nav_key(hwnd, VK_RIGHT)
        time.sleep(1.5)

        # 2. Single step left
        meta["key_events"].append({"event": "single_left", "t": round(time.perf_counter() - t0, 4)})
        send_nav_key(hwnd, VK_LEFT)
        time.sleep(1.5)

        # 3. Fast sustained carousel sweep Right (+25 albums)
        meta["key_events"].append({"event": "fast_sweep_right_25", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(25):
            send_nav_key(hwnd, VK_RIGHT, hold=0.015)
            time.sleep(0.030)
        time.sleep(1.8)

        # 4. Fast sustained carousel sweep Left (-25 albums)
        meta["key_events"].append({"event": "fast_sweep_left_25", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(25):
            send_nav_key(hwnd, VK_LEFT, hold=0.015)
            time.sleep(0.030)
        time.sleep(1.8)

        # 5. Mid-flight direction reversal (15 Right, pause 120ms, 20 Left)
        meta["key_events"].append({"event": "reversal_15R", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(15):
            send_nav_key(hwnd, VK_RIGHT, hold=0.015)
            time.sleep(0.025)
        time.sleep(0.12)
        meta["key_events"].append({"event": "reversal_20L", "t": round(time.perf_counter() - t0, 4)})
        for _ in range(20):
            send_nav_key(hwnd, VK_LEFT, hold=0.015)
            time.sleep(0.025)

        ff.wait(timeout=20)
        if vid_path.exists() and vid_path.stat().st_size > 10_000:
            meta["video_ok"] = True
            meta["video_bytes"] = vid_path.stat().st_size
            print(f"Saved uninstrumented 60fps video: {vid_path} ({vid_path.stat().st_size:,} bytes)")
        else:
            print("FFmpeg gdigrab did not capture video (desktop likely locked/non-interactive)")

        # Held-out resized viewport screenshot (960x640 -> ~809x400)
        u32.MoveWindow(hwnd, 80, 40, 960, 640, True)
        time.sleep(1.2)
        rc2 = get_rect(threed)
        w2, h2 = (rc2[2] - rc2[0]) & ~1, (rc2[3] - rc2[1]) & ~1
        meta["threed_rect_resized"] = [rc2[0], rc2[1], rc2[0] + w2, rc2[1] + h2]
        meta["threed_size_resized"] = [w2, h2]
        try_screen_grab((rc2[0], rc2[1], rc2[0] + w2, rc2[1] + h2), CAP_DIR / "native_stationary_resized.png")

        # Restore original size
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        time.sleep(0.5)
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        proc.wait(timeout=20)
    finally:
        if proc.poll() is None:
            proc.terminate()
        (CAP_DIR / "uninstrumented_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

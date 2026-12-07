"""Diagnostic script to inspect iTunes 10.7 UI state, menus, children, and capture window via PrintWindow/ImageGrab."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageGrab

ROOT = Path(__file__).resolve().parents[2]
ITUNES = Path(r"C:\Program Files (x86)\iTunes\iTunes.exe")
CAP_DIR = ROOT / "private-research" / "captures"
CAP_DIR.mkdir(parents=True, exist_ok=True)

u32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
u32.SetProcessDPIAware()


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD),
        ("biWidth", wt.LONG),
        ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


def grab_window(hwnd: int, out_path: Path) -> bool:
    rc = wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(rc))
    w, h = rc.right - rc.left, rc.bottom - rc.top
    try:
        img = ImageGrab.grab(bbox=(rc.left, rc.top, rc.right, rc.bottom))
        img.save(out_path)
        print(f"  Captured via ImageGrab: {out_path.name} ({w}x{h})")
        return True
    except Exception as e:
        print(f"  ImageGrab failed ({e}); trying PrintWindow...")

    hdc = u32.GetWindowDC(hwnd)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    old = gdi32.SelectObject(memdc, bmp)
    ok = u32.PrintWindow(hwnd, memdc, 2)  # PW_RENDERFULLCONTENT
    if not ok:
        ok = u32.PrintWindow(hwnd, memdc, 0)
    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(memdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    gdi32.SelectObject(memdc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(memdc)
    u32.ReleaseDC(hwnd, hdc)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    img.save(out_path)
    print(f"  Captured via PrintWindow(ok={ok}): {out_path.name} ({w}x{h})")
    return bool(ok)


def list_children(parent: int) -> list[tuple[int, str, str, bool, tuple[int, int, int, int]]]:
    kids = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        cls = ctypes.create_unicode_buffer(128)
        title = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(hwnd, cls, 128)
        u32.GetWindowTextW(hwnd, title, 256)
        rc = wt.RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(rc))
        kids.append((int(hwnd), cls.value, title.value, bool(u32.IsWindowVisible(hwnd)), (rc.left, rc.top, rc.right, rc.bottom)))
        return True

    u32.EnumChildWindows(parent, cb, 0)
    return kids


def send_combo(*vks: int) -> None:
    for vk in vks:
        u32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.02)
    time.sleep(0.05)
    for vk in reversed(vks):
        u32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.02)


def dump_menus(hwnd: int) -> list[str]:
    hmenu = u32.GetMenu(hwnd)
    if not hmenu:
        return []
    out = []

    def walk(menu, depth=0):
        cnt = u32.GetMenuItemCount(menu)
        for i in range(max(0, cnt)):
            buf = ctypes.create_unicode_buffer(256)
            u32.GetMenuStringW(menu, i, buf, 256, 0x0400)
            mid = u32.GetMenuItemID(menu, i)
            t = buf.value.replace("&", "").strip()
            if t:
                out.append(f"{'  '*depth}{t} (id={mid})")
            sub = u32.GetSubMenu(menu, i)
            if sub:
                walk(sub, depth + 1)

    walk(hmenu)
    return out


def main() -> None:
    proc = subprocess.Popen([str(ITUNES)])
    try:
        hwnd = None
        for _ in range(40):
            hwnd = u32.FindWindowW("iTunes", None)
            if hwnd and u32.IsWindowVisible(hwnd):
                break
            time.sleep(0.25)
        if not hwnd:
            raise RuntimeError("No iTunes window")
        time.sleep(2.0)
        u32.ShowWindow(hwnd, 9)
        u32.MoveWindow(hwnd, 80, 40, 1280, 760, True)
        u32.SetForegroundWindow(hwnd)
        time.sleep(1.0)

        grab_window(hwnd, CAP_DIR / "debug_itunes_ui_before.png")
        print("Menus before Ctrl+B:", len(dump_menus(hwnd)))
        print("Children before:")
        for c in list_children(hwnd):
            print(" ", c)

        # Toggle menu bar with Ctrl+B
        send_combo(0x11, 0x42)  # Ctrl+B
        time.sleep(0.8)
        menus = dump_menus(hwnd)
        print("Menus after Ctrl+B:", len(menus))
        for m in menus:
            if any(k in m.lower() for k in ("view", "cover", "list", "grid", "music", "menu", "album", "flow")):
                print("  MENU:", m)

        # Also check Ctrl+Alt+5 vs Ctrl+Alt+3 vs Ctrl+Alt+4 vs Ctrl+Shift+...
        grab_window(hwnd, CAP_DIR / "debug_itunes_ui_after_ctrlb.png")
        u32.PostMessageW(hwnd, 0x0010, 0, 0)
        proc.wait(timeout=15)
    finally:
        if proc.poll() is None:
            proc.terminate()


if __name__ == "__main__":
    main()

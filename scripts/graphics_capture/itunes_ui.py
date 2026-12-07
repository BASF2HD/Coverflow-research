"""
itunes_ui.py
------------
Deterministic Win32 UI automation and DWM window capture helpers for
Apple iTunes 10.7 (32-bit) Cover Flow research captures.
Works reliably even when desktop BitBlt (ImageGrab) is unavailable by using
child-window discovery, WM_LBUTTONDOWN/UP & WM_KEYDOWN/UP messaging, and
PrintWindow(PW_RENDERFULLCONTENT).
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageGrab

u32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
u32.SetProcessDPIAware()

WM_CLOSE = 0x0010
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
BM_CLICK = 0x00F5
SW_RESTORE = 9

VK_LEFT = 0x25
VK_RIGHT = 0x27
VK_HOME = 0x24
VK_END = 0x23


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


def get_rect(hwnd: int) -> tuple[int, int, int, int]:
    rc = wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(rc))
    return (rc.left, rc.top, rc.right, rc.bottom)


def find_itunes_window(timeout: float = 30.0) -> int | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        hwnd = u32.FindWindowW("iTunes", None)
        if hwnd and u32.IsWindowVisible(hwnd):
            return int(hwnd)
        time.sleep(0.25)
    return None


def list_children(parent: int) -> list[dict]:
    kids: list[dict] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        cls = ctypes.create_unicode_buffer(128)
        title = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(hwnd, cls, 128)
        u32.GetWindowTextW(hwnd, title, 256)
        rc = get_rect(int(hwnd))
        kids.append(
            {
                "hwnd": int(hwnd),
                "class": cls.value,
                "text": title.value,
                "visible": bool(u32.IsWindowVisible(hwnd)),
                "rect": rc,
            }
        )
        return True

    u32.EnumChildWindows(parent, cb, 0)
    return kids


def find_child(parent: int, *, cls: str | None = None, text: str | None = None) -> dict | None:
    for c in list_children(parent):
        if cls is not None and c["class"].lower() != cls.lower():
            continue
        if text is not None and c["text"].lower() != text.lower():
            continue
        return c
    return None


def click_hwnd_center(child_hwnd: int, parent_hwnd: int | None = None) -> None:
    rc = get_rect(child_hwnd)
    cx = (rc[0] + rc[2]) // 2
    cy = (rc[1] + rc[3]) // 2
    # Local coordinates relative to child
    lx = (rc[2] - rc[0]) // 2
    ly = (rc[3] - rc[1]) // 2
    lparam_child = (ly << 16) | (lx & 0xFFFF)

    # 1. Direct message to child button
    u32.PostMessageW(child_hwnd, WM_LBUTTONDOWN, 1, lparam_child)
    time.sleep(0.03)
    u32.PostMessageW(child_hwnd, WM_LBUTTONUP, 0, lparam_child)
    time.sleep(0.05)

    # 2. If parent is given, also click at parent client coordinates (iTunes custom hit-test handles mouse in parent)
    if parent_hwnd is not None:
        pt = wt.POINT(cx, cy)
        u32.ScreenToClient(parent_hwnd, ctypes.byref(pt))
        lparam_parent = (pt.y << 16) | (pt.x & 0xFFFF)
        u32.PostMessageW(parent_hwnd, WM_LBUTTONDOWN, 1, lparam_parent)
        time.sleep(0.03)
        u32.PostMessageW(parent_hwnd, WM_LBUTTONUP, 0, lparam_parent)
        time.sleep(0.05)

    # 3. Also move hardware cursor and click (works when desktop is interactive)
    u32.SetCursorPos(cx, cy)
    time.sleep(0.03)
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.03)
    u32.mouse_event(0x0004, 0, 0, 0, 0)


def activate_coverflow(hwnd: int, timeout: float = 15.0) -> int:
    """Activate Cover Flow view in iTunes 10.7 and return the iTunesThreeDWindow HWND."""
    # Check if already active
    td = find_child(hwnd, cls="iTunesThreeDWindow")
    if td and td["visible"]:
        return td["hwnd"]

    btn = find_child(hwnd, cls="Button", text="cover flow view")
    if not btn:
        raise RuntimeError("Could not find 'cover flow view' button child window")

    # Send BM_CLICK first, then client/screen click if needed
    u32.SendMessageW(btn["hwnd"], BM_CLICK, 0, 0)
    time.sleep(0.5)

    td = find_child(hwnd, cls="iTunesThreeDWindow")
    if not (td and td["visible"]):
        click_hwnd_center(btn["hwnd"], parent_hwnd=hwnd)

    deadline = time.time() + timeout
    while time.time() < deadline:
        td = find_child(hwnd, cls="iTunesThreeDWindow")
        if td and td["visible"]:
            rc = td["rect"]
            if (rc[2] - rc[0]) > 50 and (rc[3] - rc[1]) > 50:
                return td["hwnd"]
        time.sleep(0.2)

    raise RuntimeError("iTunesThreeDWindow did not become visible after clicking 'cover flow view'")


def send_nav_key(hwnd: int, vk: int, hold: float = 0.025) -> None:
    """Send navigation key (VK_LEFT / VK_RIGHT / VK_HOME) via WM_KEYDOWN/UP (works even on locked desktop)."""
    scan = u32.MapVirtualKeyW(vk, 0)
    ext = 1 if vk in (VK_LEFT, VK_RIGHT, VK_HOME, VK_END) else 0
    lp_down = 1 | (scan << 16) | (ext << 24)
    lp_up = 1 | (scan << 16) | (ext << 24) | (1 << 30) | (1 << 31)
    u32.PostMessageW(hwnd, WM_KEYDOWN, vk, lp_down)
    time.sleep(hold)
    u32.PostMessageW(hwnd, WM_KEYUP, vk, lp_up)


def grab_hwnd_image(hwnd: int) -> Image.Image:
    """Capture a window using PrintWindow(PW_RENDERFULLCONTENT), falling back to ImageGrab."""
    rc = get_rect(hwnd)
    w, h = rc[2] - rc[0], rc[3] - rc[1]
    if w <= 0 or h <= 0:
        raise RuntimeError(f"Invalid window size {w}x{h} for hwnd {hex(hwnd)}")

    # Try PrintWindow(PW_RENDERFULLCONTENT = 2)
    hdc = u32.GetWindowDC(hwnd)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    old = gdi32.SelectObject(memdc, bmp)
    ok = u32.PrintWindow(hwnd, memdc, 2)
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
    if ok and np.asarray(img).max() > 0:
        return img

    # Fallback to screen grab
    try:
        return ImageGrab.grab(bbox=rc)
    except Exception:
        return img


def grab_coverflow_pane(main_hwnd: int, threed_hwnd: int) -> Image.Image:
    """Capture the exact Cover Flow 3D pane pixels (crops main window PrintWindow if needed)."""
    img_td = grab_hwnd_image(threed_hwnd)
    if np.asarray(img_td).max() > 0:
        return img_td
    # DWM sometimes renders child swapchain onto the top-level window composition surface
    img_main = grab_hwnd_image(main_hwnd)
    rm = get_rect(main_hwnd)
    rt = get_rect(threed_hwnd)
    box = (rt[0] - rm[0], rt[1] - rm[1], rt[2] - rm[0], rt[3] - rm[1])
    return img_main.crop(box)

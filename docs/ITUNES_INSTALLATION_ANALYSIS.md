# iTunes 10.7 Installation Analysis

**Evidence classification:** Directly extracted from local Windows installation on 2026-12-02 via [discover_itunes.py](../scripts/discovery/discover_itunes.py) and [inspect_graphics_modules.py](../scripts/binary_analysis/inspect_graphics_modules.py).  
Full raw inventory (231 binaries with SHA-256 hashes, PE headers, imports, and version info): [itunes-installation-inventory.json](../data/itunes-installation-inventory.json).

## 1. Installed Application Summary

| Field | Value | Evidence |
|---|---|---|
| Product | Apple iTunes | Directly extracted (`VS_FIXEDFILEINFO` / `StringFileInfo`) |
| Exact Version / Build | `10.7.0.21` | Directly extracted (`iTunes.exe`, `iTunes.dll`) |
| Main Executable | `C:\Program Files (x86)\iTunes\iTunes.exe` | Directly extracted (`App Paths` registry & filesystem) |
| Main Application DLL | `C:\Program Files (x86)\iTunes\iTunes.dll` | Directly extracted (21,131,152 bytes) |
| Architecture | **x86 (32-bit, PE32, Machine `0x014C`)** | Directly extracted (PE COFF header) |
| Apple Application Support | `2.2.2` (`C:\Program Files (x86)\Common Files\Apple\Apple Application Support\`) | Directly extracted (WOW6432Node registry) |
| 64-bit Companion Folder | `C:\Program Files\iTunes\` (contains 64-bit shell extensions `iTunesMiniPlayer.dll`, `iPodUpdaterExt.dll`) | Directly extracted |

> [!IMPORTANT]
> Because `iTunes.exe` and `iTunes.dll` are **32-bit x86 (PE32)** binaries running under WOW64 on 64-bit Windows, **all runtime tracing, hooking, and debugging tools (such as `apitrace`'s `d3d9.dll` wrapper, `x32dbg`, or `WinDbg (x86)`) MUST be 32-bit x86 builds.**

## 2. Core Binaries & SHA-256 Inventory

*(Extracted directly from [itunes-installation-inventory.json](../data/itunes-installation-inventory.json))*

Key application and graphics-related binaries:

- `C:\Program Files (x86)\iTunes\iTunes.exe` — x86 (32-bit), v`10.7.0.21`, `9,777,040` bytes (thin launcher; loads `iTunes.dll` and Apple Application Support)
- `C:\Program Files (x86)\iTunes\iTunes.dll` — x86 (32-bit), v`10.7.0.21`, `21,131,152` bytes, `ImageBase = 0x10000000`, sections: `.text`, `.rdata`, `.data`, `.rsrc`, `.reloc`
- `C:\Program Files (x86)\iTunes\iTunes.Resources\iTunes.dll` — x86 (32-bit), v`10.7.0.21`, `9,865,616` bytes (localized UI resources DLL)
- `C:\Program Files (x86)\Common Files\Apple\Apple Application Support\QuartzCore.dll` — x86 (32-bit), v`1.0.227.39`, `1,320,848` bytes (Core Animation Windows port using Direct3D 9 / D3DX9 shader assembler)
- `C:\Program Files (x86)\Common Files\Apple\Apple Application Support\CoreGraphics.dll` — x86 (32-bit), v`1.88.0.0`, `3,889,040` bytes
- `C:\Program Files (x86)\Common Files\Apple\Apple Application Support\CoreVideo.dll` — x86 (32-bit), v`75.7.0.2`, `1,292,176` bytes (delay-imports `d3d9.dll`)
- `C:\Program Files (x86)\Common Files\Apple\Apple Application Support\WebKit.dll` — x86 (32-bit), v`7536.26.9.6`, `10,000,272` bytes (imports `d3d9.dll`, `QuartzCore.dll`)
- `C:\Program Files (x86)\Common Files\Apple\Apple Application Support\WebKitQuartzCoreAdditions.dll` — x86 (32-bit), v`7536.26.7.1`, `863,632` bytes (imports `d3d9.dll`, `QuartzCore.dll`)

Full SHA-256 hashes for all 231 discovered binaries are recorded verbatim in [itunes-installation-inventory.json](../data/itunes-installation-inventory.json).

## 3. Registry Discovery

- `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\iTunes.exe` → `C:\Program Files (x86)\iTunes\iTunes.exe`
- `HKLM\SOFTWARE\WOW6432Node\Apple Inc.\Apple Application Support` → `InstallDir = C:\Program Files (x86)\Common Files\Apple\Apple Application Support\`, `Version = 2.2.2`
- `HKLM\SOFTWARE\WOW6432Node\Apple Computer, Inc.\iTunes` → `Installed64Bit = 1`, `InstalledOnVista = 1`, `InstalledLangID = 2057`

## 4. Tooling Environment Audit

From [tools-audit.json](../data/tools-audit.json):
- **Available on PATH:** `python` (`3.14.3` at `C:\Python314\python.exe`, plus `3.11.9`), `ffmpeg` (`9.0.1`), `ffprobe`, `git`, `node`, `npm`.
- **Currently installed Python packages:** `PIL` (Pillow) only in Python 3.14.
- **Not yet installed:** `capstone`, `numpy`, `scipy`, `opencv-python`, `matplotlib`, `sympy`, `apitrace` (32-bit Win32 build), `Ghidra`, `x32dbg`.

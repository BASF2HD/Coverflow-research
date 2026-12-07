"""
discover_itunes.py
------------------
Non-invasive discovery script for locally installed Apple iTunes 10.7 on Windows.
Inspects installation directories, registry metadata, PE headers, imported DLLs,
Windows file versions, SHA-256 hashes, and running iTunes processes without
modifying any application file or touching personal music libraries.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import struct
import subprocess
import sys
import winreg
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CANDIDATE_DIRS = [
    Path(r"C:\Program Files\iTunes"),
    Path(r"C:\Program Files (x86)\iTunes"),
    Path(r"C:\Program Files\Common Files\Apple"),
    Path(r"C:\Program Files (x86)\Common Files\Apple"),
]

PE_MACHINES = {
    0x014C: "x86 (32-bit)",
    0x8664: "x64 (64-bit)",
    0x01C0: "ARM",
    0xAA64: "ARM64",
}

GRAPHICS_DLL_HINTS = {
    "d3d8.dll",
    "d3d9.dll",
    "d3d10.dll",
    "d3d10_1.dll",
    "d3d11.dll",
    "dxgi.dll",
    "ddraw.dll",
    "d2d1.dll",
    "dwrite.dll",
    "opengl32.dll",
    "glu32.dll",
    "gdi32.dll",
    "gdiplus.dll",
    "dwmapi.dll",
    "quartzcore.dll",
    "coregraphics.dll",
    "corevideo.dll",
    "coremedia.dll",
    "coreanimation.dll",
    "cfnetwork.dll",
    "webkit.dll",
    "cairo.dll",
    "quicktime.qts",
    "qtmlclient.dll",
    "objc.dll",
    "corefoundation.dll",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_file_version_info(path: Path) -> dict[str, Any]:
    """Query Windows VS_FIXEDFILEINFO and StringFileInfo using version.dll."""
    info: dict[str, Any] = {}
    try:
        version = ctypes.windll.version
        p_str = str(path)
        dummy = ctypes.c_ulong(0)
        size = version.GetFileVersionInfoSizeW(p_str, ctypes.byref(dummy))
        if not size:
            return info
        buf = ctypes.create_string_buffer(size)
        if not version.GetFileVersionInfoW(p_str, 0, size, buf):
            return info

        # Query root VS_FIXEDFILEINFO
        lptr = ctypes.c_void_p()
        u_len = ctypes.c_uint(0)
        if version.VerQueryValueW(buf, "\\", ctypes.byref(lptr), ctypes.byref(u_len)) and u_len.value >= 52:
            raw = ctypes.string_at(lptr.value, 52)
            (
                sig,
                _struc_ver,
                file_ver_ms,
                file_ver_ls,
                prod_ver_ms,
                prod_ver_ls,
            ) = struct.unpack_from("<IIIIII", raw, 0)
            if sig == 0xFEEF04BD:
                info["file_version"] = (
                    f"{(file_ver_ms >> 16) & 0xFFFF}.{file_ver_ms & 0xFFFF}."
                    f"{(file_ver_ls >> 16) & 0xFFFF}.{file_ver_ls & 0xFFFF}"
                )
                info["product_version"] = (
                    f"{(prod_ver_ms >> 16) & 0xFFFF}.{prod_ver_ms & 0xFFFF}."
                    f"{(prod_ver_ls >> 16) & 0xFFFF}.{prod_ver_ls & 0xFFFF}"
                )

        # Query translation table for StringFileInfo
        if version.VerQueryValueW(buf, r"\VarFileInfo\Translation", ctypes.byref(lptr), ctypes.byref(u_len)) and u_len.value >= 4:
            lang, codepage = struct.unpack("<HH", ctypes.string_at(lptr.value, 4))
            for key in ("FileDescription", "ProductName", "CompanyName", "OriginalFilename", "InternalName", "FileVersion", "ProductVersion"):
                sub = f"\\StringFileInfo\\{lang:04x}{codepage:04x}\\{key}"
                sptr = ctypes.c_void_p()
                slen = ctypes.c_uint(0)
                if version.VerQueryValueW(buf, sub, ctypes.byref(sptr), ctypes.byref(slen)) and slen.value > 0:
                    val = ctypes.wstring_at(sptr.value).strip("\x00").strip()
                    if val:
                        info[key] = val
    except Exception as exc:
        info["version_error"] = str(exc)
    return info


def rva_to_offset(rva: int, sections: list[tuple[int, int, int, int]]) -> int | None:
    for vaddr, vsize, raw_ptr, raw_size in sections:
        span = max(vsize, raw_size)
        if vaddr <= rva < vaddr + span:
            return raw_ptr + (rva - vaddr)
    return None


def read_c_string(data: bytes, offset: int) -> str:
    if offset is None or offset < 0 or offset >= len(data):
        return ""
    end = data.find(b"\x00", offset)
    if end == -1:
        end = min(offset + 256, len(data))
    return data[offset:end].decode("ascii", errors="replace")


def parse_pe(path: Path) -> dict[str, Any]:
    """Minimal pure-Python PE parser extracting arch, timestamp, imports, delay-imports, and export count."""
    result: dict[str, Any] = {}
    try:
        data = path.read_bytes()
        if len(data) < 0x100 or data[:2] != b"MZ":
            return {"error": "Not an MZ/PE binary"}
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if e_lfanew + 24 > len(data) or data[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
            return {"error": "Missing PE signature"}

        coff_off = e_lfanew + 4
        machine, num_sections, timestamp, _, _, opt_size, characteristics = struct.unpack_from("<HHIIIHH", data, coff_off)
        opt_off = coff_off + 20
        magic = struct.unpack_from("<H", data, opt_off)[0]
        is_pe32_plus = magic == 0x20B

        result["machine_hex"] = hex(machine)
        result["architecture"] = PE_MACHINES.get(machine, f"Unknown ({hex(machine)})")
        result["pe_format"] = "PE32+ (64-bit)" if is_pe32_plus else ("PE32 (32-bit)" if magic == 0x10B else hex(magic))
        result["timestamp_utc"] = datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()
        result["is_dll"] = bool(characteristics & 0x2000)

        # Data directories offset
        dd_off = opt_off + (112 if is_pe32_plus else 96)
        num_rvas = struct.unpack_from("<I", data, dd_off - 4)[0]

        def get_dd(idx: int) -> tuple[int, int]:
            if idx >= num_rvas or dd_off + (idx + 1) * 8 > len(data):
                return (0, 0)
            return struct.unpack_from("<II", data, dd_off + idx * 8)

        # Parse sections
        sec_off = opt_off + opt_size
        sections: list[tuple[int, int, int, int]] = []
        section_names: list[str] = []
        for i in range(num_sections):
            soff = sec_off + i * 40
            if soff + 40 > len(data):
                break
            sname = data[soff : soff + 8].rstrip(b"\x00").decode("ascii", errors="replace")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, soff + 8)
            sections.append((vaddr, vsize, raw_ptr, raw_size))
            section_names.append(sname)
        result["sections"] = section_names

        # Standard Import Directory (index 1)
        imp_rva, imp_size = get_dd(1)
        imported_dlls: list[str] = []
        if imp_rva:
            imp_off = rva_to_offset(imp_rva, sections)
            if imp_off is not None:
                pos = imp_off
                while pos + 20 <= len(data):
                    orig_ft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", data, pos)
                    if orig_ft == 0 and name_rva == 0 and ft == 0:
                        break
                    name_off = rva_to_offset(name_rva, sections)
                    if name_off is not None:
                        dll_name = read_c_string(data, name_off)
                        if dll_name:
                            imported_dlls.append(dll_name)
                    pos += 20
        result["imported_dlls"] = imported_dlls

        # Delay-Load Import Directory (index 13)
        dimp_rva, _ = get_dd(13)
        delay_dlls: list[str] = []
        if dimp_rva:
            dimp_off = rva_to_offset(dimp_rva, sections)
            if dimp_off is not None:
                pos = dimp_off
                while pos + 32 <= len(data):
                    attrs, name_rva = struct.unpack_from("<II", data, pos)
                    if attrs == 0 and name_rva == 0:
                        break
                    # attrs bit 0 == 1 means RVA; 0 means VA (handle RVA primarily)
                    name_off = rva_to_offset(name_rva, sections)
                    if name_off is not None:
                        dll_name = read_c_string(data, name_off)
                        if dll_name:
                            delay_dlls.append(dll_name)
                    pos += 32
        result["delay_imported_dlls"] = delay_dlls

        # Graphics-related DLLs among imports
        all_imps = imported_dlls + delay_dlls
        result["graphics_related_imports"] = [d for d in all_imps if d.lower() in GRAPHICS_DLL_HINTS]

        # Export Directory (index 0)
        exp_rva, _ = get_dd(0)
        if exp_rva:
            exp_off = rva_to_offset(exp_rva, sections)
            if exp_off is not None and exp_off + 40 <= len(data):
                _, _, _, _, exp_name_rva, base, num_funcs, num_names = struct.unpack_from("<IIIIIIII", data, exp_off)
                result["export_count"] = num_funcs
                result["named_export_count"] = num_names

    except Exception as exc:
        result["parse_error"] = str(exc)
    return result


def scan_registry() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    targets = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Apple Computer, Inc.\iTunes"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Apple Computer, Inc.\iTunes"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Apple Inc.\Apple Application Support"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Apple Inc.\Apple Application Support"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\iTunes.exe"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Apple Computer, Inc.\iTunes"),
    ]
    for root, subkey in targets:
        try:
            with winreg.OpenKey(root, subkey) as k:
                vals: dict[str, Any] = {}
                idx = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(k, idx)
                        vals[name or "(Default)"] = val
                        idx += 1
                    except OSError:
                        break
                entries.append({"key": subkey, "values": vals})
        except FileNotFoundError:
            pass
        except PermissionError:
            entries.append({"key": subkey, "error": "PermissionError"})
        except Exception as exc:
            entries.append({"key": subkey, "error": str(exc)})
    return entries


def check_running_itunes() -> list[dict[str, Any]]:
    procs: list[dict[str, Any]] = []
    try:
        cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-Process -Name '*iTunes*' -ErrorAction SilentlyContinue | Select-Object Id, ProcessName, Path, MainWindowTitle | ConvertTo-Json -Compress",
        ]
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
        if out:
            parsed = json.loads(out)
            if isinstance(parsed, dict):
                procs.append(parsed)
            elif isinstance(parsed, list):
                procs.extend(parsed)
    except Exception as exc:
        procs.append({"error": str(exc)})
    return procs


def main() -> int:
    report: dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_directories": [],
        "registry": scan_registry(),
        "running_processes": check_running_itunes(),
        "binaries": [],
        "resource_summary": {},
    }

    binary_exts = {".exe", ".dll", ".qts", ".qtx", ".ax"}
    found_dirs: list[Path] = []

    for d in CANDIDATE_DIRS:
        exists = False
        access_err = None
        try:
            exists = d.exists() and d.is_dir()
        except Exception as exc:
            access_err = str(exc)
        report["candidate_directories"].append(
            {"path": str(d), "exists": exists, "error": access_err}
        )
        if exists:
            found_dirs.append(d)

    for root_dir in found_dirs:
        res_counts: dict[str, int] = {}
        try:
            for dirpath, _dirnames, filenames in os.walk(root_dir):
                for fname in filenames:
                    fpath = Path(dirpath) / fname
                    ext = fpath.suffix.lower()
                    if ext in binary_exts:
                        entry: dict[str, Any] = {
                            "path": str(fpath),
                            "relative_root": str(root_dir),
                            "name": fname,
                            "size_bytes": fpath.stat().st_size,
                            "sha256": sha256_file(fpath),
                            "version_info": get_file_version_info(fpath),
                            "pe": parse_pe(fpath),
                        }
                        report["binaries"].append(entry)
                    else:
                        res_counts[ext or "(no_ext)"] = res_counts.get(ext or "(no_ext)", 0) + 1
        except Exception as exc:
            report["resource_summary"][str(root_dir)] = {"error": str(exc)}
            continue
        report["resource_summary"][str(root_dir)] = res_counts

    out_path = Path(__file__).resolve().parents[2] / "data" / "itunes-installation-inventory.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Print concise summary
    print(f"Wrote inventory to: {out_path}")
    print("\n=== Candidate Directories ===")
    for item in report["candidate_directories"]:
        print(f"  {item['path']}: exists={item['exists']} err={item['error']}")
    print(f"\n=== Registry Keys Found: {len(report['registry'])} ===")
    for reg in report["registry"]:
        print(f"  {reg['key']}: {reg.get('values', reg.get('error'))}")
    print(f"\n=== Running iTunes Processes: {len(report['running_processes'])} ===")
    for p in report["running_processes"]:
        print(f"  {p}")
    print(f"\n=== Total Binaries Discovered: {len(report['binaries'])} ===")
    for b in report["binaries"]:
        pe = b["pe"]
        vi = b["version_info"]
        gfx = pe.get("graphics_related_imports", [])
        if b["name"].lower() in {"itunes.exe", "itunes.dll", "itunescore.dll", "quartzcore.dll", "coregraphics.dll", "webkit.dll", "coreanimation.dll", "corevideo.dll", "cairo.dll", "qtmlclient.dll"} or gfx:
            print(
                f"  {b['name']} | {pe.get('architecture')} | ver={vi.get('file_version', '?')} "
                f"| gfx_imports={gfx} | path={b['path']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

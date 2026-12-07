"""
inspect_graphics_modules.py
---------------------------
Detailed pure-Python PE import/export/string inspector for iTunes 10.7 and
Apple Application Support binaries to identify the exact Cover Flow rendering
engine, graphics APIs, and responsible modules.
"""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path
from typing import Any


def parse_pe_detailed(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    coff_off = e_lfanew + 4
    machine, num_sections, timestamp, _, _, opt_size, characteristics = struct.unpack_from("<HHIIIHH", data, coff_off)
    opt_off = coff_off + 20
    magic = struct.unpack_from("<H", data, opt_off)[0]
    is_pe32_plus = magic == 0x20B
    image_base = struct.unpack_from("<Q" if is_pe32_plus else "<I", data, opt_off + (24 if is_pe32_plus else 28))[0]
    dd_off = opt_off + (112 if is_pe32_plus else 96)
    num_rvas = struct.unpack_from("<I", data, dd_off - 4)[0]

    def get_dd(idx: int) -> tuple[int, int]:
        if idx >= num_rvas:
            return (0, 0)
        return struct.unpack_from("<II", data, dd_off + idx * 8)

    sec_off = opt_off + opt_size
    sections = []
    for i in range(num_sections):
        soff = sec_off + i * 40
        sname = data[soff : soff + 8].rstrip(b"\x00").decode("ascii", errors="replace")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, soff + 8)
        sections.append((sname, vaddr, vsize, raw_ptr, raw_size))

    def rva_to_off(rva: int) -> int | None:
        for _, vaddr, vsize, raw_ptr, raw_size in sections:
            if vaddr <= rva < vaddr + max(vsize, raw_size):
                return raw_ptr + (rva - vaddr)
        return None

    def read_cstr(off: int | None) -> str:
        if off is None or off < 0 or off >= len(data):
            return ""
        end = data.find(b"\x00", off)
        return data[off : (end if end != -1 else off + 256)].decode("ascii", errors="replace")

    # Imports with function names
    imports: dict[str, list[str]] = {}
    imp_rva, _ = get_dd(1)
    if imp_rva:
        pos = rva_to_off(imp_rva)
        while pos is not None and pos + 20 <= len(data):
            orig_ft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", data, pos)
            if orig_ft == 0 and name_rva == 0 and ft == 0:
                break
            dll_name = read_cstr(rva_to_off(name_rva))
            funcs: list[str] = []
            thunk_rva = orig_ft or ft
            tpos = rva_to_off(thunk_rva)
            step = 8 if is_pe32_plus else 4
            fmt = "<Q" if is_pe32_plus else "<I"
            ord_flag = (1 << 63) if is_pe32_plus else (1 << 31)
            while tpos is not None and tpos + step <= len(data):
                val = struct.unpack_from(fmt, data, tpos)[0]
                if val == 0:
                    break
                if val & ord_flag:
                    funcs.append(f"Ordinal#{val & 0xFFFF}")
                else:
                    name_off = rva_to_off(val & 0x7FFFFFFF)
                    if name_off is not None:
                        funcs.append(read_cstr(name_off + 2))
                tpos += step
            imports[dll_name] = funcs
            pos += 20

    # Delay imports
    delay_imports: dict[str, list[str]] = {}
    dimp_rva, _ = get_dd(13)
    if dimp_rva:
        pos = rva_to_off(dimp_rva)
        while pos is not None and pos + 32 <= len(data):
            attrs, name_rva, hmod, iat, int_rva, biat, uiat, ts = struct.unpack_from("<IIIIIIII", data, pos)
            if attrs == 0 and name_rva == 0:
                break
            is_rva = bool(attrs & 1)
            nrva = name_rva if is_rva else (name_rva - image_base)
            dll_name = read_cstr(rva_to_off(nrva))
            funcs = []
            irva = int_rva if is_rva else (int_rva - image_base)
            tpos = rva_to_off(irva)
            step = 8 if is_pe32_plus else 4
            fmt = "<Q" if is_pe32_plus else "<I"
            ord_flag = (1 << 63) if is_pe32_plus else (1 << 31)
            while tpos is not None and tpos + step <= len(data):
                val = struct.unpack_from(fmt, data, tpos)[0]
                if val == 0:
                    break
                if val & ord_flag:
                    funcs.append(f"Ordinal#{val & 0xFFFF}")
                else:
                    vrva = val if is_rva else (val - image_base)
                    name_off = rva_to_off(vrva)
                    if name_off is not None:
                        funcs.append(read_cstr(name_off + 2))
                tpos += step
            delay_imports[dll_name] = funcs
            pos += 32

    # Exports
    exports: list[str] = []
    exp_rva, _ = get_dd(0)
    if exp_rva:
        eoff = rva_to_off(exp_rva)
        if eoff is not None and eoff + 40 <= len(data):
            _, _, _, _, _, _, num_funcs, num_names, addr_funcs, addr_names, addr_ords = struct.unpack_from("<IIIIIIIIIII", data, eoff)
            npos = rva_to_off(addr_names)
            if npos is not None:
                for i in range(min(num_names, 100000)):
                    if npos + i * 4 + 4 > len(data):
                        break
                    nrva = struct.unpack_from("<I", data, npos + i * 4)[0]
                    exports.append(read_cstr(rva_to_off(nrva)))

    return {
        "path": str(path),
        "size_bytes": len(data),
        "image_base": hex(image_base),
        "sections": [(s[0], hex(s[1]), hex(s[2])) for s in sections],
        "imports": imports,
        "delay_imports": delay_imports,
        "exports_count": len(exports),
        "exports": exports,
    }


def search_strings(path: Path, patterns: list[str]) -> dict[str, list[str]]:
    data = path.read_bytes()
    ascii_strings = [m.group(0).decode("ascii", errors="ignore") for m in re.finditer(rb"[\x20-\x7e]{4,}", data)]
    utf16_strings = [
        m.group(0).decode("utf-16le", errors="ignore")
        for m in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", data)
    ]
    all_strs = list(dict.fromkeys(ascii_strings + utf16_strings))
    hits: dict[str, list[str]] = {}
    for pat in patterns:
        rx = re.compile(pat, re.IGNORECASE)
        matched = [s for s in all_strs if rx.search(s)]
        hits[pat] = matched[:120]
    return hits


def main() -> int:
    inv_path = Path(__file__).resolve().parents[2] / "data" / "itunes-installation-inventory.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8"))

    print("=== ALL iTunes & Apple Application Support Graphics-Relevant Binaries ===")
    gfx_dlls = []
    for b in inv["binaries"]:
        p = b["path"]
        if "iTunes\\" in p or "Apple Application Support\\" in p:
            pe = b["pe"]
            imps = pe.get("imported_dlls", []) + pe.get("delay_imported_dlls", [])
            low_imps = [i.lower() for i in imps]
            interesting = any(
                x in low_imps
                for x in (
                    "d3d9.dll",
                    "d3d8.dll",
                    "d3d10.dll",
                    "d3d11.dll",
                    "opengl32.dll",
                    "glu32.dll",
                    "ddraw.dll",
                    "quartzcore.dll",
                    "corevideo.dll",
                    "dxgi.dll",
                )
            ) or b["name"].lower() in {"itunes.exe", "itunes.dll", "quartzcore.dll", "coregraphics.dll"}
            if interesting:
                gfx_dlls.append(b)
                print(
                    f"  {b['name']:24s} | {b['size_bytes']:10d} B | {pe.get('architecture'):12s} "
                    f"| ver={b['version_info'].get('file_version','?'):12s} "
                    f"| imps={pe.get('imported_dlls')} | delay={pe.get('delay_imported_dlls')}"
                )

    # Deep inspect iTunes.dll and QuartzCore.dll
    targets = [
        Path(r"C:\Program Files (x86)\iTunes\iTunes.dll"),
        Path(r"C:\Program Files (x86)\Common Files\Apple\Apple Application Support\QuartzCore.dll"),
    ]
    out_dir = Path(__file__).resolve().parents[2] / "data"
    for t in targets:
        if not t.exists():
            continue
        detail = parse_pe_detailed(t)
        out_file = out_dir / f"pe-detail-{t.stem.lower()}.json"
        out_file.write_text(json.dumps(detail, indent=2), encoding="utf-8")
        print(f"\n=== Detailed PE: {t.name} (saved to {out_file.name}) ===")
        print(f"  ImageBase: {detail['image_base']} | Sections: {detail['sections']}")
        print(f"  Import DLLs: {list(detail['imports'].keys())}")
        print(f"  Delay Import DLLs: {list(detail['delay_imports'].keys())}")
        for dname, funcs in {**detail["imports"], **detail["delay_imports"]}.items():
            if dname.lower() in {"d3d9.dll", "opengl32.dll", "quartzcore.dll", "coregraphics.dll", "ddraw.dll", "gdi32.dll", "dwmapi.dll", "d3dx9_42.dll", "d3dx9_43.dll"}:
                print(f"    [{dname}] ({len(funcs)} funcs): {funcs[:35]}")
        if t.name.lower() == "quartzcore.dll":
            print(f"  QuartzCore named exports ({detail['exports_count']}): {detail['exports'][:80]}")

    # Search Cover Flow and graphics API strings in iTunes.dll and QuartzCore.dll
    patterns = [
        r"cover\s*flow",
        r"flow",
        r"d3d9|direct3d|directx|d3dx",
        r"opengl|wglCreate|glMatrix|glFrustum|glPerspective|gluPerspective",
        r"reflection|mirror|gradient",
        r"perspective|m34|frustum|fov",
        r"CARender|CAContext|CALayer|CATransform3D|CABasicAnimation|CAMediaTiming",
        r"shader|hlsl|glsl|vs_2_0|ps_2_0|pixelshader|vertexshader",
    ]
    for t in targets:
        if not t.exists():
            continue
        hits = search_strings(t, patterns)
        hit_file = out_dir / f"strings-{t.stem.lower()}.json"
        hit_file.write_text(json.dumps(hits, indent=2), encoding="utf-8")
        print(f"\n=== String Hits in {t.name} (saved to {hit_file.name}) ===")
        for pat, vals in hits.items():
            print(f"  /{pat}/ -> {len(vals)} matches: {vals[:12]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""
scan_rtti_and_imports.py
------------------------
Scans iTunes.dll for MSVC RTTI class descriptors (.?AV*@@ / .?AU*@@),
maps RTTI TypeDescriptors -> CompleteObjectLocators -> vftables,
and inspects QuartzCore/CoreGraphics/D3D9 imports and nearby strings.
"""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

ITUNES_DLL = Path(r"C:\Program Files (x86)\iTunes\iTunes.dll")
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_sections(data: bytes):
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    coff_off = e_lfanew + 4
    _, num_sections, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, coff_off)
    opt_off = coff_off + 20
    image_base = struct.unpack_from("<I", data, opt_off + 28)[0]
    sec_off = opt_off + opt_size
    sections = []
    for i in range(num_sections):
        soff = sec_off + i * 40
        name = data[soff : soff + 8].rstrip(b"\x00").decode("ascii", errors="replace")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, soff + 8)
        sections.append((name, vaddr, vsize, raw_ptr, raw_size))
    return image_base, sections


def off_to_va(off: int, image_base: int, sections) -> int | None:
    for _, vaddr, vsize, raw_ptr, raw_size in sections:
        if raw_ptr <= off < raw_ptr + raw_size:
            return image_base + vaddr + (off - raw_ptr)
    return None


def va_to_off(va: int, image_base: int, sections) -> int | None:
    rva = va - image_base
    for _, vaddr, vsize, raw_ptr, raw_size in sections:
        if vaddr <= rva < vaddr + max(vsize, raw_size):
            off = raw_ptr + (rva - vaddr)
            if off < raw_ptr + raw_size:
                return off
    return None


def main() -> int:
    pe_itunes = json.loads((DATA_DIR / "pe-detail-itunes.json").read_text(encoding="utf-8"))
    print("=== iTunes.dll QuartzCore.dll Imports ===")
    qc_imps = pe_itunes["imports"].get("QuartzCore.dll", [])
    print(f"  Count: {len(qc_imps)}")
    for fn in qc_imps:
        print(f"    {fn}")

    data = ITUNES_DLL.read_bytes()
    image_base, sections = load_sections(data)
    print(f"\nImageBase: {hex(image_base)}, Sections: {[(s[0], hex(s[1]), hex(s[2]), hex(s[3])) for s in sections]}")

    # Scan all MSVC RTTI TypeDescriptors: .?AV...@@ or .?AU...@@
    rtti_rx = re.compile(rb"\.\?A[VU][A-Za-z0-9_@$?]+@@\x00")
    all_rtti = []
    for m in rtti_rx.finditer(data):
        name = m.group(0)[:-1].decode("ascii", errors="replace")
        name_off = m.start()
        td_off = name_off - 8  # TypeDescriptor: pVFTable (4), spare (4), name[]
        td_va = off_to_va(td_off, image_base, sections)
        all_rtti.append((name, td_off, td_va))

    print(f"\nTotal MSVC RTTI classes in iTunes.dll: {len(all_rtti)}")

    keywords = re.compile(
        r"cover|flow|d3d|direct|dx|opengl|gl|render|anim|reflect|camera|scene|3d|shader|"
        r"texture|surface|swap|device|layer|quartz|ca[A-Z]|flip|carousel|shelf|art|grid|"
        r"spring|ease|interp|physics|scroll|view|window|graphics|visual|gfx|mesh|quad|"
        r"matrix|frustum|proj|mirror|glow|shadow",
        re.IGNORECASE,
    )

    interesting_rtti = [r for r in all_rtti if keywords.search(r[0])]
    print(f"Graphics/CoverFlow/Animation/View-related RTTI classes: {len(interesting_rtti)}")

    # Find CompleteObjectLocators & vftables for CoverFlow / D3D / Render / Anim classes
    high_priority = re.compile(
        r"cover|flow|d3d|direct|dx|render|anim|reflect|camera|scene|3d|shader|texture|"
        r"surface|layer|quartz|flip|carousel|shelf|spring|ease|interp|physics|gfx|mesh|"
        r"quad|matrix|mirror|gpu|graphics|visual|album",
        re.IGNORECASE,
    )
    hp_rtti = [r for r in all_rtti if high_priority.search(r[0])]
    print(f"\n=== High-Priority RTTI Classes ({len(hp_rtti)}) ===")

    rdata_sec = next(s for s in sections if s[0] == ".rdata")
    rdata_raw_ptr, rdata_raw_size = rdata_sec[3], rdata_sec[4]
    rdata_bytes = data[rdata_raw_ptr : rdata_raw_ptr + rdata_raw_size]

    text_sec = next(s for s in sections if s[0] == ".text")
    text_va_start = image_base + text_sec[1]
    text_va_end = text_va_start + text_sec[2]

    rtti_results = []
    for name, td_off, td_va in hp_rtti:
        vftables = []
        if td_va is not None:
            td_va_bytes = struct.pack("<I", td_va)
            pos = 0
            while True:
                idx = rdata_bytes.find(td_va_bytes, pos)
                if idx == -1:
                    break
                # CompleteObjectLocator: signature(0), offset(4), cdOffset(8), pTypeDescriptor(12), pClassDescriptor(16)
                col_off_in_rdata = idx - 12
                if col_off_in_rdata >= 0:
                    sig, offset, cd_offset = struct.unpack_from("<III", rdata_bytes, col_off_in_rdata)
                    if sig == 0 and offset < 0x10000 and cd_offset < 0x10000:
                        col_va = off_to_va(rdata_raw_ptr + col_off_in_rdata, image_base, sections)
                        if col_va is not None:
                            col_va_bytes = struct.pack("<I", col_va)
                            vpos = 0
                            while True:
                                vidx = rdata_bytes.find(col_va_bytes, vpos)
                                if vidx == -1:
                                    break
                                vftable_va = off_to_va(rdata_raw_ptr + vidx + 4, image_base, sections)
                                # Read vtable function pointers
                                funcs = []
                                foff = rdata_raw_ptr + vidx + 4
                                while foff + 4 <= len(data) and len(funcs) < 120:
                                    fn_va = struct.unpack_from("<I", data, foff)[0]
                                    if text_va_start <= fn_va < text_va_end:
                                        funcs.append(hex(fn_va))
                                        foff += 4
                                    else:
                                        break
                                if funcs:
                                    vftables.append(
                                        {
                                            "offset": offset,
                                            "vftable_va": hex(vftable_va),
                                            "num_methods": len(funcs),
                                            "methods": funcs,
                                        }
                                    )
                                vpos = vidx + 4
                pos = idx + 4
        entry = {
            "rtti_name": name,
            "td_va": hex(td_va) if td_va else None,
            "vftables": vftables,
        }
        rtti_results.append(entry)
        print(f"  {name:55s} | vftables={[(v['vftable_va'], v['num_methods']) for v in vftables]}")

    out_path = DATA_DIR / "itunes-rtti-graphics.json"
    out_path.write_text(json.dumps(rtti_results, indent=2), encoding="utf-8")
    print(f"\nSaved detailed RTTI & vftable map to {out_path}")

    # Also list ALL unique RTTI names to a file for reference
    (DATA_DIR / "itunes-all-rtti.txt").write_text("\n".join(r[0] for r in all_rtti), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

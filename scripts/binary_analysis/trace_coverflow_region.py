"""
trace_coverflow_region.py
-------------------------
Pure-Python x86-32 call-graph and floating-point constant reference scanner
starting from CoverFlowView (0x105cb700..0x105d4500) and RendererD3D
(0x106ca900..0x106cd400) inside iTunes.dll.
"""

from __future__ import annotations

import json
import struct
from collections import Counter
from pathlib import Path

ITUNES_DLL = Path(r"C:\Program Files (x86)\iTunes\iTunes.dll")
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_pe(path: Path):
    data = path.read_bytes()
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
    return data, image_base, sections


def va_to_off(va: int, image_base: int, sections) -> int | None:
    rva = va - image_base
    for _, vaddr, vsize, raw_ptr, raw_size in sections:
        if vaddr <= rva < vaddr + max(vsize, raw_size):
            off = raw_ptr + (rva - vaddr)
            if off < raw_ptr + raw_size:
                return off
    return None


def scan_region_calls_and_rdata(data: bytes, image_base: int, sections, va_start: int, va_end: int):
    text_sec = next(s for s in sections if s[0] == ".text")
    rdata_sec = next(s for s in sections if s[0] == ".rdata")
    t_va_min = image_base + text_sec[1]
    t_va_max = t_va_min + text_sec[2]
    r_va_min = image_base + rdata_sec[1]
    r_va_max = r_va_min + rdata_sec[2]

    off_start = va_to_off(va_start, image_base, sections)
    off_end = va_to_off(va_end, image_base, sections)
    buf = data[off_start:off_end]

    calls = Counter()
    rdata_refs = Counter()

    # Scan E8 rel32 calls (heuristic: target must land inside .text and at a plausible function prologue)
    for i in range(len(buf) - 5):
        if buf[i] == 0xE8:
            rel = struct.unpack_from("<i", buf, i + 1)[0]
            target = (va_start + i + 5 + rel) & 0xFFFFFFFF
            if t_va_min <= target < t_va_max:
                toff = va_to_off(target, image_base, sections)
                if toff is not None:
                    b0 = data[toff]
                    # Typical x86 prologue bytes: push ebp (55), push reg (53/56/57), sub esp (83/81), mov eax/ecx (8B/A1), fld/movss (D9/F3)
                    if b0 in (0x55, 0x53, 0x56, 0x57, 0x83, 0x81, 0x8B, 0xA1, 0x6A, 0x68, 0x51, 0xB8, 0xE9, 0xF3, 0xD9, 0xDD):
                        calls[target] += 1

    # Scan 32-bit absolute addresses pointing into .rdata (used by fld/movss/movsd/push/lea)
    for i in range(len(buf) - 4):
        val = struct.unpack_from("<I", buf, i)[0]
        if r_va_min <= val < r_va_max:
            # Check preceding opcode for float/double load or SSE load:
            # D9 05 (fld dword), DD 05 (fld qword), F3 0F 10 05..3D (movss), F2 0F 10 (movsd),
            # D8 xx (fadd/fmul/fsub/fdiv/fcomp dword), DC xx (qword), 0F 28/2F/58/59/5C/5E (SSE)
            if i >= 2 and (
                buf[i - 2] in (0xD8, 0xD9, 0xDC, 0xDD, 0x0F)
                or (i >= 4 and buf[i - 4] in (0xF2, 0xF3) and buf[i - 3] == 0x0F)
                or (i >= 3 and buf[i - 3] == 0x66 and buf[i - 2] == 0x0F)
            ):
                rdata_refs[val] += 1

    return calls, rdata_refs


def main() -> int:
    data, image_base, sections = load_pe(ITUNES_DLL)

    # Check UTF-16LE "D3D9.DLL" / "CoverFlow" strings too
    for label, pat in [
        ("UTF16 D3D9.DLL", "D3D9.DLL".encode("utf-16le")),
        ("UTF16 d3d9.dll", "d3d9.dll".encode("utf-16le")),
        ("UTF16 CoverFlow", "CoverFlow".encode("utf-16le")),
    ]:
        pos = 0
        vas = []
        while True:
            idx = data.find(pat, pos)
            if idx == -1:
                break
            # convert to VA
            for _, vaddr, vsize, raw_ptr, raw_size in sections:
                if raw_ptr <= idx < raw_ptr + raw_size:
                    vas.append(hex(image_base + vaddr + (idx - raw_ptr)))
                    break
            pos = idx + 2
        print(f"{label}: {vas}")

    # Find where CoverFlowView region starts/ends by clustering calls
    calls, rdata_refs = scan_region_calls_and_rdata(data, image_base, sections, 0x105CB000, 0x105D4500)
    print(f"\n=== CoverFlowView region (0x105CB000..0x105D4500) ===")
    print(f"Total distinct call targets: {len(calls)}")

    # Group call targets by 64KB address bucket to see which subsystems CoverFlowView calls!
    buckets = Counter()
    for target, cnt in calls.items():
        buckets[target & 0xFFFF0000] += cnt
    print("Call target 64KB buckets (top 15):")
    for b, cnt in buckets.most_common(15):
        sample = sorted([hex(t) for t in calls if (t & 0xFFFF0000) == b])[:8]
        print(f"  {hex(b)}: {cnt:4d} calls | sample={sample}")

    # Print top float/double constants referenced by CoverFlowView!
    print(f"\nFloating-point .rdata references in CoverFlowView region: {len(rdata_refs)}")
    fp_list = []
    for va, cnt in sorted(rdata_refs.items()):
        off = va_to_off(va, image_base, sections)
        if off is not None and off + 8 <= len(data):
            f32 = struct.unpack_from("<f", data, off)[0]
            f64 = struct.unpack_from("<d", data, off)[0]
            fp_list.append({"va": hex(va), "count": cnt, "f32": f32, "f64": f64})
            print(f"  {hex(va)} (x{cnt:2d}): f32={f32!r:20s} | f64={f64!r}")

    # Also check if there is a CoverFlow engine cluster called heavily from CoverFlowView
    # Look at any non-CoverFlowView bucket in 0x106C0000 (RendererD3D) or 0x106D0000 or 0x10890000 (IT3DHelperView)
    print("\n=== RendererD3D region (0x106CA900..0x106CD400) ===")
    d3d_calls, d3d_rdata = scan_region_calls_and_rdata(data, image_base, sections, 0x106CA900, 0x106CD400)
    d3d_buckets = Counter()
    for target, cnt in d3d_calls.items():
        d3d_buckets[target & 0xFFFF0000] += cnt
    print("RendererD3D call target 64KB buckets (top 10):")
    for b, cnt in d3d_buckets.most_common(10):
        print(f"  {hex(b)}: {cnt:4d} calls")
    print(f"RendererD3D float .rdata refs ({len(d3d_rdata)}):")
    for va, cnt in sorted(d3d_rdata.items()):
        off = va_to_off(va, image_base, sections)
        if off is not None and off + 8 <= len(data):
            f32 = struct.unpack_from("<f", data, off)[0]
            f64 = struct.unpack_from("<d", data, off)[0]
            print(f"  {hex(va)} (x{cnt:2d}): f32={f32!r:20s} | f64={f64!r}")

    out_path = DATA_DIR / "coverflow-initial-fp-scan.json"
    out_path.write_text(json.dumps({"coverflow_fp": fp_list}, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

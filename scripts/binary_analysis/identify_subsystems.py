"""
identify_subsystems.py
----------------------
Traces the exact call graph from CoverFlowView (and CoverFlowViewController),
identifies what lives in 0x105C7000..0x105D4500, 0x106C0000..0x106DF000, and
0x10075000..0x10079000, and checks who creates RendererD3D.
"""

from __future__ import annotations

import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

from trace_coverflow_region import load_pe, va_to_off

ITUNES_DLL = Path(r"C:\Program Files (x86)\iTunes\iTunes.dll")
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def find_callers(data: bytes, base: int, secs, target_range: tuple[int, int]) -> list[tuple[int, int]]:
    text_sec = next(s for s in secs if s[0] == ".text")
    tvaddr, tvsize, traw, trsize = text_sec[1], text_sec[2], text_sec[3], text_sec[4]
    buf = data[traw : traw + trsize]
    t_start = base + tvaddr
    hits = []
    lo, hi = target_range
    for i in range(len(buf) - 5):
        if buf[i] == 0xE8:
            rel = struct.unpack_from("<i", buf, i + 1)[0]
            tgt = (t_start + i + 5 + rel) & 0xFFFFFFFF
            if lo <= tgt < hi:
                hits.append((t_start + i, tgt))
    return hits


def find_referenced_strings(data: bytes, base: int, secs, va_start: int, va_end: int) -> list[tuple[str, str]]:
    rdata_sec = next(s for s in secs if s[0] == ".rdata")
    r_min = base + rdata_sec[1]
    r_max = r_min + rdata_sec[2]
    off_s = va_to_off(va_start, base, secs)
    off_e = va_to_off(va_end, base, secs)
    buf = data[off_s:off_e]
    found = []
    seen = set()
    for i in range(len(buf) - 4):
        val = struct.unpack_from("<I", buf, i)[0]
        if r_min <= val < r_max and val not in seen:
            off = va_to_off(val, base, secs)
            if off is not None:
                # Try ASCII string
                end = data.find(b"\x00", off, off + 120)
                if end != -1 and end - off >= 4:
                    raw = data[off:end]
                    if all(32 <= b < 127 for b in raw):
                        seen.add(val)
                        found.append((hex(val), raw.decode("ascii")))
                        continue
                # Try UTF-16LE string
                u = []
                p = off
                while p + 2 <= len(data) and len(u) < 60:
                    ch = struct.unpack_from("<H", data, p)[0]
                    if ch == 0:
                        break
                    if 32 <= ch < 127:
                        u.append(chr(ch))
                    else:
                        u = []
                        break
                    p += 2
                if len(u) >= 4:
                    seen.add(val)
                    found.append((hex(val), "L'" + "".join(u) + "'"))
    return found


def main() -> int:
    data, base, secs = load_pe(ITUNES_DLL)

    print("=== Who calls into RendererD3D (0x106CA900..0x106CD400)? ===")
    callers = find_callers(data, base, secs, (0x106CA900, 0x106CD400))
    by_bucket = Counter(c & 0xFFFF0000 for c, _ in callers)
    for b, cnt in by_bucket.most_common(15):
        sample = [(hex(c), hex(t)) for c, t in callers if (c & 0xFFFF0000) == b][:6]
        print(f"  caller bucket {hex(b)}: {cnt:3d} calls | sample={sample}")

    print("\n=== Who calls into 0x10076900..0x10077F00 (D3D9 / CoverFlow helper)? ===")
    callers2 = find_callers(data, base, secs, (0x10076900, 0x10077F00))
    by_bucket2 = Counter(c & 0xFFFF0000 for c, _ in callers2)
    for b, cnt in by_bucket2.most_common(15):
        sample = [(hex(c), hex(t)) for c, t in callers2 if (c & 0xFFFF0000) == b][:6]
        print(f"  caller bucket {hex(b)}: {cnt:3d} calls | sample={sample}")

    print("\n=== Who calls into 0x106CD400..0x106DA000 (post-RendererD3D math region)? ===")
    callers3 = find_callers(data, base, secs, (0x106CD400, 0x106DA000))
    by_bucket3 = Counter(c & 0xFFFF0000 for c, _ in callers3)
    for b, cnt in by_bucket3.most_common(15):
        sample = [(hex(c), hex(t)) for c, t in callers3 if (c & 0xFFFF0000) == b][:6]
        print(f"  caller bucket {hex(b)}: {cnt:3d} calls | sample={sample}")

    for label, s, e in [
        ("0x105C7000..0x105D4500 (CoverFlowView + helpers)", 0x105C7000, 0x105D4500),
        ("0x106C0000..0x106CA900 (pre-RendererD3D)", 0x106C0000, 0x106CA900),
        ("0x106CA900..0x106CD400 (RendererD3D)", 0x106CA900, 0x106CD400),
        ("0x106CD400..0x106DA000 (post-RendererD3D)", 0x106CD400, 0x106DA000),
        ("0x10076000..0x10079000 (D3D9 helpers)", 0x10076000, 0x10079000),
    ]:
        strs = find_referenced_strings(data, base, secs, s, e)
        print(f"\n=== Strings referenced in {label} ({len(strs)}) ===")
        for va, txt in strs[:40]:
            print(f"  {va}: {txt}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

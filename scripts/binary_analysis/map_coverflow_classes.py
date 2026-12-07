"""
map_coverflow_classes.py
------------------------
Extracts MSVC RTTI base class hierarchies, constructor/destructor xrefs,
unique overridden virtual methods, and string xrefs for CoverFlowView,
CoverFlowViewController, IT3DHelperView, IRenderer, and RendererD3D in iTunes.dll.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

ITUNES_DLL = Path(r"C:\Program Files (x86)\iTunes\iTunes.dll")
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        coff_off = e_lfanew + 4
        _, num_sections, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", self.data, coff_off)
        opt_off = coff_off + 20
        self.image_base = struct.unpack_from("<I", self.data, opt_off + 28)[0]
        sec_off = opt_off + opt_size
        self.sections = []
        for i in range(num_sections):
            soff = sec_off + i * 40
            name = self.data[soff : soff + 8].rstrip(b"\x00").decode("ascii", errors="replace")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, soff + 8)
            self.sections.append((name, vaddr, vsize, raw_ptr, raw_size))
        self.text_sec = next(s for s in self.sections if s[0] == ".text")
        self.rdata_sec = next(s for s in self.sections if s[0] == ".rdata")

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        for _, vaddr, vsize, raw_ptr, raw_size in self.sections:
            if vaddr <= rva < vaddr + max(vsize, raw_size):
                off = raw_ptr + (rva - vaddr)
                if off < raw_ptr + raw_size:
                    return off
        return None

    def off_to_va(self, off: int) -> int | None:
        for _, vaddr, vsize, raw_ptr, raw_size in self.sections:
            if raw_ptr <= off < raw_ptr + raw_size:
                return self.image_base + vaddr + (off - raw_ptr)
        return None

    def read_u32(self, va: int) -> int:
        off = self.va_to_off(va)
        if off is None:
            raise ValueError(f"Invalid VA {hex(va)}")
        return struct.unpack_from("<I", self.data, off)[0]

    def read_cstr(self, va: int) -> str:
        off = self.va_to_off(va)
        if off is None:
            return ""
        end = self.data.find(b"\x00", off)
        return self.data[off : (end if end != -1 else off + 256)].decode("ascii", errors="replace")

    def find_va_xrefs_in_text(self, target_va: int) -> list[int]:
        needle = struct.pack("<I", target_va)
        _, vaddr, vsize, raw_ptr, raw_size = self.text_sec
        chunk = self.data[raw_ptr : raw_ptr + raw_size]
        xrefs = []
        pos = 0
        while True:
            idx = chunk.find(needle, pos)
            if idx == -1:
                break
            xrefs.append(self.image_base + vaddr + idx)
            pos = idx + 1
        return xrefs

    def get_vtable_methods(self, vftable_va: int, max_methods: int = 200) -> list[int]:
        _, tvaddr, tvsize, _, _ = self.text_sec
        t_start = self.image_base + tvaddr
        t_end = t_start + tvsize
        methods = []
        va = vftable_va
        for _ in range(max_methods):
            fn = self.read_u32(va)
            if t_start <= fn < t_end:
                methods.append(fn)
                va += 4
            else:
                break
        return methods

    def get_rtti_hierarchy(self, vftable_va: int) -> dict:
        col_va = self.read_u32(vftable_va - 4)
        sig = self.read_u32(col_va)
        offset = self.read_u32(col_va + 4)
        cd_offset = self.read_u32(col_va + 8)
        td_va = self.read_u32(col_va + 12)
        chd_va = self.read_u32(col_va + 16)
        class_name = self.read_cstr(td_va + 8)

        # ClassHierarchyDescriptor: sig(0), attrs(4), numBaseClasses(8), pBaseClassArray(12)
        num_bases = self.read_u32(chd_va + 8)
        bca_va = self.read_u32(chd_va + 12)
        bases = []
        for i in range(min(num_bases, 40)):
            bcd_va = self.read_u32(bca_va + i * 4)
            b_td_va = self.read_u32(bcd_va)
            b_num_contained = self.read_u32(bcd_va + 4)
            b_mdisp = struct.unpack("<i", struct.pack("<I", self.read_u32(bcd_va + 8)))[0]
            bases.append(
                {
                    "name": self.read_cstr(b_td_va + 8),
                    "num_contained_bases": b_num_contained,
                    "mdisp": b_mdisp,
                }
            )
        return {
            "vftable_va": hex(vftable_va),
            "class_name": class_name,
            "offset": offset,
            "base_classes": bases,
        }


def main() -> int:
    pe = PEImage(ITUNES_DLL)

    targets = {
        "CoverFlowView_main": 0x1111DDA4,
        "CoverFlowView_sub": 0x1111E16C,
        "CoverFlowViewController_main": 0x1111E18C,
        "CoverFlowViewSavedState": 0x1111E3D4,
        "IT3DHelperView": 0x111413A4,
        "IRenderer": 0x1112B594,
        "RendererD3D": 0x1112B634,
        "IT3DRendererDelegate": 0x1113AB64,
        "IT3DRenderingPostEffect": 0x1113B6D8,
        "ITAnimation": 0x1113AF78,
        "InterpAnimation_float": 0x1113AF90,
    }

    report = {"classes": {}, "string_xrefs": {}}

    for label, vft in targets.items():
        hier = pe.get_rtti_hierarchy(vft)
        methods = pe.get_vtable_methods(vft)
        xrefs = pe.find_va_xrefs_in_text(vft)
        report["classes"][label] = {
            "hierarchy": hier,
            "method_count": len(methods),
            "methods": [hex(m) for m in methods],
            "vftable_text_xrefs": [hex(x) for x in xrefs],
        }
        base_names = [f"{b['name']}(+{b['mdisp']})" for b in hier["base_classes"]]
        print(f"\n=== {label} @ {hex(vft)} ({len(methods)} vmethods, {len(xrefs)} xrefs) ===")
        print(f"  Hierarchy: {' -> '.join(base_names)}")
        print(f"  VTable xrefs in .text: {[hex(x) for x in xrefs[:10]]}")

    # Diff CoverFlowView vs IT3DHelperView vtable slots
    cf_methods = pe.get_vtable_methods(0x1111DDA4)
    h3d_methods = pe.get_vtable_methods(0x111413A4)
    cf_unique = []
    for idx, m in enumerate(cf_methods):
        base_m = h3d_methods[idx] if idx < len(h3d_methods) else None
        if m != base_m:
            cf_unique.append((idx, hex(idx * 4), hex(m), hex(base_m) if base_m else "NEW"))

    print(f"\n=== CoverFlowView unique/overridden vtable methods vs IT3DHelperView ({len(cf_unique)}/{len(cf_methods)}) ===")
    for idx, off, m, bm in cf_unique:
        print(f"  slot {idx:3d} (+{off:5s}): {m}  (IT3DHelperView: {bm})")

    # Diff RendererD3D vs IRenderer
    ir_methods = pe.get_vtable_methods(0x1112B594)
    d3d_methods = pe.get_vtable_methods(0x1112B634)
    print(f"\n=== RendererD3D vtable methods ({len(d3d_methods)}) ===")
    for idx, m in enumerate(d3d_methods):
        bm = ir_methods[idx] if idx < len(ir_methods) else None
        print(f"  slot {idx:2d} (+{hex(idx*4):4s}): {hex(m)}  (IRenderer: {hex(bm) if bm else 'NEW'})")

    # Find string xrefs
    search_strs = [
        b"no-coverflow-multisampling\x00",
        b"Direct3DCreate9Ex\x00",
        b"Direct3DCreate9\x00",
        b"D3D9.DLL\x00",
        b"d3d9.dll\x00",
        b"isCoverFlowAvailable\x00",
        b"CoverFlowView\x00",
        b"kCARenderDX9Callbacks\x00",
    ]
    print("\n=== Key String Xrefs in .text ===")
    for s in search_strs:
        pos = 0
        hits = []
        while True:
            idx = pe.data.find(s, pos)
            if idx == -1:
                break
            va = pe.off_to_va(idx)
            if va is not None:
                xrefs = pe.find_va_xrefs_in_text(va)
                hits.append({"str_va": hex(va), "text_xrefs": [hex(x) for x in xrefs]})
            pos = idx + 1
        label = s[:-1].decode("ascii")
        report["string_xrefs"][label] = hits
        print(f"  {label:30s}: {hits}")

    out_path = DATA_DIR / "coverflow-class-map.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved class map to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""
disassemble_coverflow.py
------------------------
Annotated x86-32 Capstone disassembler for iTunes.dll's Cover Flow region
(0x105c7000..0x105d4900) and native Direct3D 9 / 9Ex wrapper
(0x10076900..0x10078000).

Outputs annotated disassembly strictly into `private-research/disasm/`
(gitignored) and emits a clean structural summary of functions, IEEE-754
constants, IAT imports, and D3D9 COM method calls.
"""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

ITUNES_DLL = Path(r"C:\Program Files (x86)\iTunes\iTunes.dll")
ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "private-research" / "disasm"

# Standard IDirect3DDevice9 COM vtable offsets (32-bit x86, 4 bytes per slot)
D3D9_DEVICE_VTABLE = {
    0x00: "IUnknown::QueryInterface",
    0x04: "IUnknown::AddRef",
    0x08: "IUnknown::Release",
    0x0C: "TestCooperativeLevel",
    0x10: "GetAvailableTextureMem",
    0x14: "EvictManagedResources",
    0x18: "GetDirect3D",
    0x1C: "GetDeviceCaps",
    0x20: "GetDisplayMode",
    0x24: "GetCreationParameters",
    0x38: "CreateAdditionalSwapChain",
    0x3C: "GetSwapChain",
    0x40: "Reset",
    0x44: "Present",
    0x48: "GetBackBuffer",
    0x5C: "CreateTexture",
    0x68: "CreateVertexBuffer",
    0x6C: "CreateIndexBuffer",
    0x70: "CreateRenderTarget",
    0x74: "CreateDepthStencilSurface",
    0x78: "UpdateSurface",
    0x7C: "UpdateTexture",
    0x80: "GetRenderTargetData",
    0x8C: "StretchRect",
    0x90: "ColorFill",
    0x94: "CreateOffscreenPlainSurface",
    0x98: "SetRenderTarget",
    0x9C: "GetRenderTarget",
    0xA0: "SetDepthStencilSurface",
    0xA4: "BeginScene",
    0xA8: "EndScene",
    0xAC: "Clear",
    0xB0: "SetTransform",
    0xB4: "GetTransform",
    0xB8: "MultiplyTransform",
    0xBC: "SetViewport",
    0xC0: "GetViewport",
    0xC4: "SetMaterial",
    0xCC: "SetLight",
    0xD4: "LightEnable",
    0xE4: "SetRenderState",
    0xE8: "GetRenderState",
    0x100: "GetTexture",
    0x104: "SetTexture",
    0x10C: "SetTextureStageState",
    0x114: "SetSamplerState",
    0x144: "DrawPrimitive",
    0x148: "DrawIndexedPrimitive",
    0x14C: "DrawPrimitiveUP",
    0x150: "DrawIndexedPrimitiveUP",
    0x15C: "SetVertexDeclaration",
    0x164: "SetFVF",
    0x170: "SetVertexShader",
    0x178: "SetVertexShaderConstantF",
    0x190: "SetStreamSource",
    0x1A0: "SetIndices",
    0x1AC: "SetPixelShader",
    0x1B4: "SetPixelShaderConstantF",
    0x1DC: "IDirect3DDevice9Ex::PresentEx",
    0x1FC: "IDirect3DDevice9Ex::ResetEx",
}


class PEContext:
    def __init__(self, path: Path):
        self.data = path.read_bytes()
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        coff = e_lfanew + 4
        _, num_secs, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", self.data, coff)
        opt = coff + 20
        self.image_base = struct.unpack_from("<I", self.data, opt + 28)[0]
        dd_off = opt + 96
        sec_off = opt + opt_size
        self.sections = []
        for i in range(num_secs):
            soff = sec_off + i * 40
            name = self.data[soff : soff + 8].rstrip(b"\x00").decode("ascii", errors="replace")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, soff + 8)
            self.sections.append((name, vaddr, vsize, raw_ptr, raw_size))
        self.rdata = next(s for s in self.sections if s[0] == ".rdata")
        self.rdata_va0 = self.image_base + self.rdata[1]
        self.rdata_va1 = self.rdata_va0 + self.rdata[2]
        self.iat_map = self._parse_iat(dd_off)

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        for _, vaddr, vsize, raw_ptr, raw_size in self.sections:
            if vaddr <= rva < vaddr + max(vsize, raw_size):
                off = raw_ptr + (rva - vaddr)
                if off < raw_ptr + raw_size:
                    return off
        return None

    def _read_cstr_off(self, off: int | None) -> str:
        if off is None or off < 0 or off >= len(self.data):
            return ""
        end = self.data.find(b"\x00", off)
        return self.data[off : (end if end != -1 else off + 128)].decode("ascii", errors="replace")

    def _parse_iat(self, dd_off: int) -> dict[int, str]:
        imp_rva, _ = struct.unpack_from("<II", self.data, dd_off + 8)
        iat: dict[int, str] = {}
        pos = self.va_to_off(self.image_base + imp_rva)
        while pos is not None and pos + 20 <= len(self.data):
            orig_ft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", self.data, pos)
            if orig_ft == 0 and name_rva == 0 and ft == 0:
                break
            dll = self._read_cstr_off(self.va_to_off(self.image_base + name_rva))
            int_off = self.va_to_off(self.image_base + (orig_ft or ft))
            idx = 0
            while int_off is not None and int_off + 4 <= len(self.data):
                val = struct.unpack_from("<I", self.data, int_off)[0]
                if val == 0:
                    break
                if val & 0x80000000:
                    fn = f"Ord#{val & 0xFFFF}"
                else:
                    fn = self._read_cstr_off(self.va_to_off(self.image_base + val + 2))
                iat[self.image_base + ft + idx * 4] = f"{dll}!{fn}"
                int_off += 4
                idx += 1
            pos += 20
        return iat

    def describe_rdata(self, va: int, op_hint: str) -> str | None:
        if va in self.iat_map:
            return f"IAT:{self.iat_map[va]}"
        if not (self.rdata_va0 <= va < self.rdata_va1):
            return None
        off = self.va_to_off(va)
        if off is None or off + 4 > len(self.data):
            return None
        # Float / double hints
        if "qword" in op_hint or op_hint.startswith(("movsd", "addsd", "mulsd", "subsd", "divsd", "comisd", "ucomisd")):
            if off + 8 <= len(self.data):
                val = struct.unpack_from("<d", self.data, off)[0]
                return f"f64={val!r}"
        if "dword" in op_hint or op_hint.startswith(("fld", "fmul", "fadd", "fsub", "fdiv", "fcomp", "movss", "addss", "mulss", "subss", "divss", "comiss", "ucomiss")):
            val = struct.unpack_from("<f", self.data, off)[0]
            if off + 8 <= len(self.data):
                dval = struct.unpack_from("<d", self.data, off)[0]
                if abs(val) < 1e-12 and 1e-6 < abs(dval) < 1e9:
                    return f"f32={val!r} (f64={dval!r})"
            return f"f32={val!r}"
        # Try ASCII string
        end = self.data.find(b"\x00", off, off + 96)
        if end != -1 and end - off >= 4:
            raw = self.data[off:end]
            if all(32 <= b < 127 for b in raw):
                return f'"{raw.decode("ascii")}"'
        # Try UTF-16LE string
        u = []
        p = off
        while p + 2 <= len(self.data) and len(u) < 48:
            ch = struct.unpack_from("<H", self.data, p)[0]
            if ch == 0:
                break
            if 32 <= ch < 127:
                u.append(chr(ch))
            else:
                u = []
                break
            p += 2
        if len(u) >= 4:
            return f'L"{"".join(u)}"'
        return None


HEX_RX = re.compile(r"0x([0-9a-fA-F]{7,8})")


def disassemble_range(pe: PEContext, va_start: int, va_end: int, out_file: Path) -> list[dict]:
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    off_s = pe.va_to_off(va_start)
    off_e = pe.va_to_off(va_end)
    code = pe.data[off_s:off_e]

    lines = []
    funcs = []
    cur_func = None
    prev_was_pad_or_ret = True

    for insn in md.disasm(code, va_start):
        mnem = insn.mnemonic
        op = insn.op_str

        if mnem == "int3":
            prev_was_pad_or_ret = True
            continue

        if prev_was_pad_or_ret and mnem != "nop":
            if cur_func is not None:
                funcs.append(cur_func)
            cur_func = {
                "start": hex(insn.address),
                "insns": 0,
                "floats": [],
                "strings": [],
                "iat_calls": [],
                "direct_calls": [],
                "vcall_offsets": [],
            }
            lines.append(f"\n; ==================== FUNC {hex(insn.address)} ====================")
            prev_was_pad_or_ret = False

        if cur_func is not None:
            cur_func["insns"] += 1

        notes = []
        for m in HEX_RX.finditer(op):
            val = int(m.group(1), 16)
            desc = pe.describe_rdata(val, f"{mnem} {op}")
            if desc:
                notes.append(desc)
                if cur_func is not None:
                    if desc.startswith("IAT:"):
                        cur_func["iat_calls"].append(desc[4:])
                    elif desc.startswith(("f32=", "f64=")):
                        cur_func["floats"].append(f"{hex(val)}:{desc}")
                    elif desc.startswith(('"', 'L"')):
                        cur_func["strings"].append(desc)

        if mnem == "call":
            if op.startswith("0x"):
                if cur_func is not None:
                    cur_func["direct_calls"].append(op)
            else:
                # Check for [reg + 0xNN] vtable offset
                vm = re.search(r"\+\s*0x([0-9a-fA-F]+)\]", op)
                if vm:
                    off_v = int(vm.group(1), 16)
                    if off_v in D3D9_DEVICE_VTABLE:
                        notes.append(f"D3D9? {D3D9_DEVICE_VTABLE[off_v]}")
                    if cur_func is not None:
                        cur_func["vcall_offsets"].append(hex(off_v))
        elif mnem == "mov" and "+" in op and "]" in op:
            vm = re.search(r"\+\s*0x([0-9a-fA-F]+)\]", op)
            if vm:
                off_v = int(vm.group(1), 16)
                if off_v in D3D9_DEVICE_VTABLE and off_v >= 0x40:
                    notes.append(f"vslot? {D3D9_DEVICE_VTABLE[off_v]}")

        note_str = f"  ; {' | '.join(notes)}" if notes else ""
        lines.append(f"{insn.address:08x}:  {mnem:8s} {op}{note_str}")

        if mnem in ("ret", "retn"):
            # Function may end here if followed by int3/nop/align
            pass

    if cur_func is not None:
        funcs.append(cur_func)

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n".join(lines), encoding="utf-8")
    return funcs


def main() -> int:
    pe = PEContext(ITUNES_DLL)

    targets = [
        ("d3d9_wrapper", 0x10076900, 0x10078000),
        ("coverflow_engine_and_view", 0x105C7000, 0x105D4900),
    ]

    summary = {}
    for name, s, e in targets:
        out_asm = OUT_DIR / f"{name}.asm"
        funcs = disassemble_range(pe, s, e, out_asm)
        summary[name] = {
            "range": [hex(s), hex(e)],
            "func_count": len(funcs),
            "funcs_with_floats": [
                {
                    "start": f["start"],
                    "insns": f["insns"],
                    "floats": sorted(set(f["floats"])),
                    "strings": sorted(set(f["strings"])),
                    "iat_calls": sorted(set(f["iat_calls"])),
                }
                for f in funcs
                if f["floats"] or f["strings"] or f["insns"] >= 80
            ],
        }
        print(f"\n=== {name} ({hex(s)}..{hex(e)}) -> {len(funcs)} functions (saved to {out_asm.name}) ===")
        for f in summary[name]["funcs_with_floats"]:
            print(f"  {f['start']} ({f['insns']:4d} insns) | floats={f['floats'][:6]} | strs={f['strings'][:3]} | iat={f['iat_calls'][:3]}")

    (OUT_DIR / "disasm_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

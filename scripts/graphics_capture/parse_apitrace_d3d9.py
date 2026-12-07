"""
parse_apitrace_d3d9.py
----------------------
Parses a 32-bit apitrace Direct3D 9 / 9Ex trace (.trace) captured from
Apple iTunes 10.7 Cover Flow and extracts structured GPU pipeline evidence:
  - Device creation & ResetEx parameters (Direct3DCreate9Ex, BackBufferWidth/Height, MSAA, VSync)
  - Projection, View, and World 4x4 transformation matrices (SetTransform)
  - Render states, texture stage states, sampler states, FVF, texture dimensions, draw-call ordering
  - Outputs:
      1) Main summary + representative frames (`data/runtime-d3d9-extract.json`)
      2) Unique Projection & View matrices (`data/projection-matrices.json`)
      3) Per-frame Cover World transforms & decoded rotation/translation (`data/cover-transforms.json`)
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
APITRACE_EXE = ROOT / "private-research" / "tools" / "apitrace-win32" / "apitrace-14.0-win32" / "bin" / "apitrace.exe"

MAT_RE = re.compile(r"m\s*=\s*\{\{([^}]+)\},\s*\{([^}]+)\},\s*\{([^}]+)\},\s*\{([^}]+)\}\}")
NUM_RE = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")
BB_RE = re.compile(r"BackBufferWidth\s*=\s*(\d+),\s*BackBufferHeight\s*=\s*(\d+)")
TEX_RE = re.compile(r"CreateTexture\(.*Width\s*=\s*(\d+),\s*Height\s*=\s*(\d+),\s*Levels\s*=\s*(\d+),\s*Usage\s*=\s*([^,]+),\s*Format\s*=\s*([^,]+),\s*Pool\s*=\s*([^,]+),\s*ppTexture\s*=\s*&(0x[0-9a-fA-F]+)")
SETTEX_RE = re.compile(r"pTexture\s*=\s*(0x[0-9a-fA-F]+|NULL)")
RS_RE = re.compile(r"State\s*=\s*([^,]+),\s*Value\s*=\s*([^)]+)\)")


def parse_matrix_4x4(text: str) -> list[list[float]] | None:
    m = MAT_RE.search(text)
    if not m:
        return None
    rows: list[list[float]] = []
    for g in m.groups():
        vals = [float(x) for x in NUM_RE.findall(g)]
        if len(vals) != 4:
            return None
        rows.append(vals)
    return rows


def decode_world_transform(w: list[list[float]] | None) -> dict[str, float] | None:
    if not w:
        return None
    # D3DXMatrixRotationY(theta) in LH row-vector convention:
    # row 0 = [cos, 0, -sin, 0], row 2 = [sin, 0, cos, 0], row 3 = [tx, ty, tz, 1]
    cos_t = w[0][0]
    sin_t = w[2][0]
    angle_deg = math.degrees(math.atan2(sin_t, cos_t))
    return {
        "angle_deg": round(angle_deg, 5),
        "tx": round(w[3][0], 7),
        "ty": round(w[3][1], 7),
        "tz": round(w[3][2], 7),
    }


def parse_trace(trace_path: Path, out_json: Path) -> dict[str, Any]:
    cmd = [str(APITRACE_EXE), "dump", "--color=never", str(trace_path)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")

    device_events: list[str] = []
    viewport_history: list[dict[str, Any]] = []
    texture_catalog: dict[str, dict[str, Any]] = {}
    unique_projections: dict[str, dict[str, Any]] = {}
    unique_views: dict[str, dict[str, Any]] = {}

    frames: list[dict[str, Any]] = []
    cur_viewport = [0, 0]
    cur_fvf = ""
    cur_world = None
    cur_view = None
    cur_proj = None
    cur_tex = None
    cur_rs: dict[str, str] = {}
    cur_sampler: dict[str, str] = {}
    cur_tss: dict[str, str] = {}
    vb_lock_sizes: set[int] = set()

    def new_frame(idx: int) -> dict[str, Any]:
        return {
            "frame_index": idx,
            "viewport": list(cur_viewport),
            "projection_perspective": None,
            "projection_ortho_count": 0,
            "view_camera": None,
            "draw_calls": [],
            "clear_calls": [],
            "present_call": None,
        }

    cur_frame = new_frame(0)

    assert proc.stdout is not None
    for line in proc.stdout:
        s = line.strip()
        if not s:
            continue

        if any(k in s for k in ("Direct3DCreate9", "CreateDevice", "Reset(", "ResetEx(")):
            device_events.append(s[:600])
            bm = BB_RE.search(s)
            if bm:
                w, h = int(bm.group(1)), int(bm.group(2))
                cur_viewport = [w, h]
                cur_frame["viewport"] = [w, h]
                viewport_history.append({"frame_index": len(frames), "width": w, "height": h})

        elif "::CreateTexture(" in s:
            tm = TEX_RE.search(s)
            if tm:
                w, h, lvls, usage, fmt, pool, ptr = tm.groups()
                texture_catalog[ptr] = {
                    "width": int(w),
                    "height": int(h),
                    "levels": int(lvls),
                    "usage": usage.strip(),
                    "format": fmt.strip(),
                    "pool": pool.strip(),
                }

        elif "::SetTexture(" in s:
            sm = SETTEX_RE.search(s)
            if sm:
                cur_tex = sm.group(1)

        elif "::SetTransform(" in s:
            mat = parse_matrix_4x4(s)
            if not mat:
                continue
            if "D3DTS_PROJECTION" in s:
                cur_proj = mat
                # Distinguish perspective (m[2][3] == 1.0) vs ortho UI overlay (m[2][3] == 0.0)
                if abs(mat[2][3] - 1.0) < 1e-4:
                    cur_frame["projection_perspective"] = mat
                else:
                    cur_frame["projection_ortho_count"] += 1
                key = json.dumps([[round(v, 6) for v in r] for r in mat])
                if key not in unique_projections:
                    unique_projections[key] = {
                        "kind": "perspective" if abs(mat[2][3] - 1.0) < 1e-4 else "orthographic_ui",
                        "viewport": list(cur_viewport),
                        "first_frame": len(frames),
                        "matrix": mat,
                    }
            elif "D3DTS_VIEW" in s:
                cur_view = mat
                if abs(mat[3][1]) > 1e-4:  # elevated Cover Flow camera (non-zero eye_y)
                    cur_frame["view_camera"] = mat
                key = json.dumps([[round(v, 6) for v in r] for r in mat])
                if key not in unique_views:
                    unique_views[key] = {
                        "viewport": list(cur_viewport),
                        "first_frame": len(frames),
                        "matrix": mat,
                    }
            elif "D3DTS_WORLD" in s:
                cur_world = mat

        elif "::SetFVF(" in s:
            m = re.search(r"FVF\s*=\s*([^)]+)\)", s)
            if m:
                cur_fvf = m.group(1).strip()

        elif "IDirect3DVertexBuffer9::Lock(" in s:
            m = re.search(r"SizeToLock\s*=\s*(\d+)", s)
            if m:
                vb_lock_sizes.add(int(m.group(1)))

        elif "::SetRenderState(" in s:
            rm = RS_RE.search(s)
            if rm:
                cur_rs[rm.group(1).strip()] = rm.group(2).strip()

        elif "::SetSamplerState(" in s:
            m = re.search(r"Type\s*=\s*([^,]+),\s*Value\s*=\s*([^)]+)\)", s)
            if m:
                cur_sampler[m.group(1).strip()] = m.group(2).strip()

        elif "::SetTextureStageState(" in s:
            m = re.search(r"Type\s*=\s*([^,]+),\s*Value\s*=\s*([^)]+)\)", s)
            if m:
                cur_tss[m.group(1).strip()] = m.group(2).strip()

        elif "::Clear(" in s:
            cur_frame["clear_calls"].append(s[:240])

        elif "::DrawPrimitive(" in s:
            is_persp = cur_proj is not None and abs(cur_proj[2][3] - 1.0) < 1e-4
            tex_info = texture_catalog.get(cur_tex or "", None)
            entry = {
                "draw_idx": len(cur_frame["draw_calls"]),
                "is_perspective_3d": is_persp,
                "fvf": cur_fvf,
                "texture_ptr": cur_tex,
                "texture_size": [tex_info["width"], tex_info["height"]] if tex_info else None,
                "alpha_blend": cur_rs.get("D3DRS_ALPHABLENDENABLE"),
                "zfunc": cur_rs.get("D3DRS_ZFUNC"),
                "world": cur_world if is_persp else None,
                "decoded": decode_world_transform(cur_world) if is_persp else None,
            }
            cur_frame["draw_calls"].append(entry)

        elif "::Present(" in s or "::PresentEx(" in s:
            cur_frame["present_call"] = s[:220]
            if cur_frame["draw_calls"]:
                frames.append(cur_frame)
            cur_frame = new_frame(len(frames))

    proc.wait()

    # Build concise frame-level summary across ALL rendered frames
    frame_summaries = []
    for f in frames:
        d3 = [d for d in f["draw_calls"] if d["is_perspective_3d"]]
        d2 = [d for d in f["draw_calls"] if not d["is_perspective_3d"]]
        # Unique cover transforms (each cover draws twice: main + reflection with identical world matrix!)
        unique_world_in_frame = []
        seen_t = set()
        for d in d3:
            dec = d["decoded"]
            if not dec:
                continue
            k = (dec["angle_deg"], dec["tx"], dec["tz"])
            if k not in seen_t:
                seen_t.add(k)
                unique_world_in_frame.append(dec)
        frame_summaries.append(
            {
                "frame_index": f["frame_index"],
                "viewport": f["viewport"],
                "draw_calls_total": len(f["draw_calls"]),
                "draw_calls_3d": len(d3),
                "draw_calls_2d_ui": len(d2),
                "unique_cover_transforms": len(unique_world_in_frame),
                "covers": unique_world_in_frame,
            }
        )

    # Pick representative detailed frames (first, middle, stationary, resized, last)
    rep_indices = sorted({0, 1, min(10, len(frames) - 1), len(frames) // 2, max(0, len(frames) - 2), max(0, len(frames) - 1)}) if frames else []
    # Also include first frame after each viewport change
    for vh in viewport_history:
        if 0 <= vh["frame_index"] < len(frames):
            rep_indices.append(vh["frame_index"])
    rep_indices = sorted(set(rep_indices))

    report = {
        "evidence_classification": "directly_measured",
        "trace_file": str(trace_path),
        "rendered_frame_count": len(frames),
        "viewport_history": viewport_history,
        "device_events": device_events,
        "vb_lock_sizes_observed_bytes": sorted(vb_lock_sizes),
        "final_render_states": cur_rs,
        "final_sampler_states": cur_sampler,
        "final_texture_stage_states": cur_tss,
        "texture_summary": {
            "total_created": len(texture_catalog),
            "unique_sizes": sorted({f"{v['width']}x{v['height']}:{v['format']}:L{v['levels']}" for v in texture_catalog.values()}),
        },
        "representative_frames": [frames[i] for i in rep_indices],
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Export data/projection-matrices.json
    proj_out = ROOT / "data" / "projection-matrices.json"
    proj_out.write_text(
        json.dumps(
            {
                "evidence_classification": "directly_measured",
                "source": "Live 32-bit apitrace Direct3D 9Ex capture of unmodified Apple iTunes 10.7.0.21",
                "unique_projection_matrices": list(unique_projections.values()),
                "unique_view_matrices": list(unique_views.values()),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Export data/cover-transforms.json
    cov_out = ROOT / "data" / "cover-transforms.json"
    cov_out.write_text(
        json.dumps(
            {
                "evidence_classification": "directly_measured",
                "source": "Live 32-bit apitrace Direct3D 9Ex capture of unmodified Apple iTunes 10.7.0.21",
                "rendered_frame_count": len(frames),
                "frames": frame_summaries,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"Parsed {len(frames)} rendered D3D9 frames -> {out_json}")
    print(f"  Unique projection matrices: {len(unique_projections)} -> {proj_out}")
    print(f"  Unique view matrices:       {len(unique_views)}")
    print(f"  Cover transforms exported:  {len(frame_summaries)} frames -> {cov_out}")
    print(f"  VB Lock sizes observed:     {sorted(vb_lock_sizes)}")
    return report


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: parse_apitrace_d3d9.py <trace_file> [out_json]")
        return 2
    trace_path = Path(sys.argv[1])
    out_json = Path(sys.argv[2]) if len(sys.argv) > 2 else (ROOT / "data" / "runtime-d3d9-extract.json")
    parse_trace(trace_path, out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""
verify_d3d9_trace_vs_model.py
-----------------------------
Directly compares the live 32-bit Direct3D 9Ex GPU matrices extracted via
apitrace from unmodified Apple iTunes 10.7.0.21 against our clean-room
`reference/python/coverflow_model.py` across:
  1. Perspective projection matrices (initial 1129x400 + resized 809x400)
  2. Camera view matrices (initial 1129x400 + resized 809x400)
  3. Stationary cover world transformation matrices (rotation Y, world pivot tx/tz)
  4. Exact `avail_h` measurement from live `tx` values (checks bottom UI chrome height)
  5. Animated frame-by-frame cover motion analysis
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "reference" / "python"))
import coverflow_model as cf  # noqa: E402


def main() -> int:
    proj_data = json.loads((ROOT / "data" / "projection-matrices.json").read_text(encoding="utf-8"))
    cov_data = json.loads((ROOT / "data" / "cover-transforms.json").read_text(encoding="utf-8"))
    frames = cov_data["frames"]

    print(f"=== Live D3D9 Trace vs Clean-Room Model ({len(frames)} frames) ===\n")

    # 1. Verify Projection & View matrices for 1129x400 and 809x400
    viewports = [(1129, 400, 0, 1), (809, 400, 2, 2)]
    proj_checks = []
    for w, h, p_idx, v_idx in viewports:
        layout = cf.compute_layout(w, h)
        p_live = np.array(proj_data["unique_projection_matrices"][p_idx]["matrix"], dtype=np.float64)
        v_live = np.array(proj_data["unique_view_matrices"][v_idx]["matrix"], dtype=np.float64)
        p_ref = np.array(cf.build_projection_matrix(layout), dtype=np.float64)
        v_ref = np.array(cf.build_view_matrix(layout), dtype=np.float64)
        p_err = float(np.max(np.abs(p_live - p_ref)))
        v_err = float(np.max(np.abs(v_live - v_ref)))
        print(f"Viewport {w}x{h}:")
        print(f"  Projection max abs error: {p_err:.3e}")
        print(f"  View       max abs error: {v_err:.3e}")
        proj_checks.append(
            {
                "viewport": [w, h],
                "projection_max_abs_err": p_err,
                "view_max_abs_err": v_err,
            }
        )

    # 2. Scan frame-by-frame activity
    moving_frames = []
    for f in frames:
        angs = [c["angle_deg"] for c in f["covers"]]
        non_stat = [a for a in angs if abs(a) > 0.05 and abs(abs(a) - 60.0) > 0.05]
        if non_stat:
            moving_frames.append((f["frame_index"], len(f["covers"]), non_stat))
    print(f"\nFrame activity: total={len(frames)}, mid-flight animated frames={len(moving_frames)}")
    if moving_frames:
        for fi, nc, ns in moving_frames[:10]:
            print(f"  Frame {fi:3d}: {nc:2d} covers, intermediate angles={[round(x, 2) for x in ns]}")

    print("\nRepresentative frames:")
    for fi in [0, 1, 10, 50, 100, 200, 300, 399, 400, 401, 450, len(frames) - 1]:
        if fi < len(frames):
            f = frames[fi]
            angs = [round(c["angle_deg"], 1) for c in f["covers"]]
            print(f"  F{fi:3d}: draws3d={f['draw_calls_3d']:2d} ui={f['draw_calls_2d_ui']:2d} ncov={len(f['covers']):2d} angles={angs}")

    # 3. Stationary world-transform verification & exact avail_h check (strictly settled: |ang| < 0.001 or ||ang|-60| < 0.001)
    def is_settled(f: dict) -> bool:
        return bool(f["covers"]) and all(
            (abs(c["angle_deg"]) < 0.001 or abs(abs(c["angle_deg"]) - 60.0) < 0.001)
            for c in f["covers"]
        )

    stat_1129 = [f for f in frames if f["frame_index"] < 401 and is_settled(f)]
    stat_809 = [f for f in frames if 405 <= f["frame_index"] < 495 and is_settled(f)]

    def compare_stationary(frame: dict, w: int, h: int, label: str) -> dict:
        live_covs = frame["covers"]
        print(f"\nStationary comparison [{label}] Frame {frame['frame_index']} ({w}x{h}): {len(live_covs)} covers")

        # Sweep avail_h in [h-100 .. h] to find exact chrome height offset if any
        best = None
        for ah in range(h - 100, h + 1):
            layout = cf.compute_layout(w, h, avail_h=ah)
            model_by_slot = []
            for rel in range(-13, 14):
                ang, x_left, z_u = cf.slot_targets(rel, layout)
                wm = cf.build_cover_world_matrix(x_left, layout.y_top, z_u, ang, layout)
                cos_t, sin_t = wm[0][0], wm[2][0]
                model_by_slot.append(
                    {
                        "slot": rel,
                        "angle_deg": math.degrees(math.atan2(sin_t, cos_t)),
                        "tx": wm[3][0],
                        "tz": wm[3][2],
                    }
                )
            matched = []
            for lc in live_covs:
                bm = min(
                    model_by_slot,
                    key=lambda m: abs(m["angle_deg"] - lc["angle_deg"]) * 0.01 + abs(m["tx"] - lc["tx"]) + abs(m["tz"] - lc["tz"]),
                )
                matched.append((lc, bm, abs(bm["angle_deg"] - lc["angle_deg"]), abs(bm["tx"] - lc["tx"]), abs(bm["tz"] - lc["tz"])))
            max_da = max(x[2] for x in matched)
            max_tx = max(x[3] for x in matched)
            max_tz = max(x[4] for x in matched)
            score = max_tx + max_tz + max_da * 1e-3
            if best is None or score < best[0]:
                best = (score, ah, max_da, max_tx, max_tz, matched)

        assert best is not None
        _, ah, max_da, max_tx, max_tz, matched = best
        print(f"  Best avail_h={ah} (chrome_bottom_offset={h - ah} px):")
        print(f"  Max |dAngle|={max_da:.6f} deg, Max |dTx|={max_tx:.7f}, Max |dTz|={max_tz:.7f}")
        for lc, bm, da, dtx, dtz in matched:
            print(
                f"    slot={bm['slot']:+3d}  live(ang={lc['angle_deg']:+6.1f}, tx={lc['tx']:+.6f}, tz={lc['tz']:+.6f})"
                f"  model(ang={bm['angle_deg']:+6.1f}, tx={bm['tx']:+.6f}, tz={bm['tz']:+.6f})"
                f"  err=({da:.4f}d, {dtx:.6f}, {dtz:.6f})"
            )
        return {
            "label": label,
            "frame_index": frame["frame_index"],
            "viewport": [w, h],
            "best_avail_h": ah,
            "chrome_bottom_offset_px": h - ah,
            "live_cover_count": len(live_covs),
            "max_angle_err_deg": max_da,
            "max_tx_err_world": max_tx,
            "max_tz_err_world": max_tz,
        }

    stat_results = []
    # Check strictly settled frames: Frame 0 (initial), Frame 100 (1129x400), Frame 450 (809x400 resized)
    for fi, w, h, lbl in [(0, 1129, 400, "1129x400_frame0"), (100, 1129, 400, "1129x400_frame100"), (450, 809, 400, "809x400_frame450")]:
        if fi < len(frames):
            stat_results.append(compare_stationary(frames[fi], w, h, lbl))

    out = {
        "evidence_classification": "directly_measured",
        "projection_view_checks": proj_checks,
        "stationary_world_transform_checks": stat_results,
        "total_frames_parsed": len(frames),
        "animated_midflight_frames": len(moving_frames),
    }
    (ROOT / "data" / "d3d9-model-comparison.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\nWrote comparison report -> data/d3d9-model-comparison.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

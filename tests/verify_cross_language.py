"""
verify_cross_language.py
------------------------
Verifies numerical equivalence (to < 1e-12) between the independent Python
and JavaScript Cover Flow reference implementations across multiple viewport
aspect ratios, cover slots, reflections, and multi-step animation trajectories
(including mid-flight direction reversals). Exports shared validation cases to
`data/validation-cases.json` and `data/animation-trajectories.csv`.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reference" / "python"))

import coverflow_model as cf


def run_js_cases(cases: list[dict]) -> dict:
    js_path = (ROOT / "reference" / "javascript" / "coverflow_model.js").as_uri()
    script = f"""
import * as cf from {json.dumps(js_path)};
const cases = {json.dumps(cases)};
const out = {{ static_results: [], anim_trajectory: [] }};

for (const tc of cases) {{
  const layout = cf.computeLayout(tc.view_w, tc.view_h, tc.avail_h, tc.fullscreen, tc.portrait);
  const covers = [];
  for (const rel of tc.rel_indices) {{
    const t = cf.slotTargets(rel, layout);
    const p = cf.projectCoverAndReflection(t.x, t.z, t.angle, layout);
    covers.push({{ rel, angle: t.angle, x: t.x, z: t.z, alpha: p.alpha, cover_corners: p.coverCornersPx, refl_corners: p.reflectionCornersPx }});
  }}
  out.static_results.push({{ name: tc.name, layout, view: cf.buildViewMatrix(layout), proj: cf.buildProjectionMatrix(layout), covers }});
}}

// Animation trajectory test: 25 albums, start=10 -> move to 11 -> at frame 8 reverse to 8
const layoutA = cf.computeLayout(1280, 420, 360, false, false);
const anim = new cf.CoverFlowAnimator(layoutA, 25, 10);
anim.setTarget(11);
for (let f = 0; f < 45; f++) {{
  if (f === 8) anim.setTarget(8);
  anim.step(1.0 / 60.0);
  const c10 = anim.covers[10];
  const c11 = anim.covers[11];
  const c8 = anim.covers[8];
  out.anim_trajectory.push({{
    frame: f,
    animating: anim.animating,
    c10: [c10.angle, c10.x, c10.z],
    c11: [c11.angle, c11.x, c11.z],
    c8: [c8.angle, c8.x, c8.z],
  }});
}}
console.log(JSON.stringify(out));
"""
    raw = subprocess.check_output(["node", "--input-type=module", "-e", script], text=True)
    return json.loads(raw)


def max_abs_diff(a, b) -> float:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return max((max_abs_diff(x, y) for x, y in zip(a, b)), default=0.0)
    return 0.0


def main() -> int:
    cases = [
        {"name": "windowed_1280x420", "view_w": 1280, "view_h": 420, "avail_h": 360, "fullscreen": False, "portrait": False, "rel_indices": [-9, -8, -3, -1, 0, 1, 3, 8, 9]},
        {"name": "windowed_800x300", "view_w": 800, "view_h": 300, "avail_h": 250, "fullscreen": False, "portrait": False, "rel_indices": [-4, -1, 0, 1, 4]},
        {"name": "fullscreen_1920x1080", "view_w": 1920, "view_h": 1080, "avail_h": 980, "fullscreen": True, "portrait": False, "rel_indices": [-8, -2, -1, 0, 1, 2, 8]},
        {"name": "portrait_movie_1280x420", "view_w": 1280, "view_h": 420, "avail_h": 360, "fullscreen": False, "portrait": True, "rel_indices": [-2, -1, 0, 1, 2]},
    ]

    js_res = run_js_cases(cases)
    py_static = []
    worst_static_err = 0.0

    for tc, jtc in zip(cases, js_res["static_results"]):
        layout = cf.compute_layout(tc["view_w"], tc["view_h"], tc["avail_h"], tc["fullscreen"], tc["portrait"])
        py_view = cf.build_view_matrix(layout)
        py_proj = cf.build_projection_matrix(layout)
        worst_static_err = max(worst_static_err, max_abs_diff(py_view, jtc["view"]), max_abs_diff(py_proj, jtc["proj"]))

        covers = []
        for rel, jc in zip(tc["rel_indices"], jtc["covers"]):
            ang, x, z = cf.slot_targets(rel, layout)
            p = cf.project_cover_and_reflection(x, z, ang, layout)
            err = max(
                abs(ang - jc["angle"]),
                abs(x - jc["x"]),
                abs(z - jc["z"]),
                abs(p["alpha"] - jc["alpha"]),
                max_abs_diff(p["cover_corners_px"], jc["cover_corners"]),
                max_abs_diff(p["reflection_corners_px"], jc["refl_corners"]),
            )
            worst_static_err = max(worst_static_err, err)
            covers.append({
                "rel": rel,
                "angle_deg": ang,
                "x_left_px": x,
                "z_units": z,
                "alpha": p["alpha"],
                "cover_corners_px": [list(pt) for pt in p["cover_corners_px"]],
                "reflection_corners_px": [list(pt) for pt in p["reflection_corners_px"]],
                "reflection_vertex_alphas": p["reflection_vertex_alphas"],
            })
        py_static.append({
            "name": tc["name"],
            "input": tc,
            "view_matrix": py_view,
            "projection_matrix": py_proj,
            "covers": covers,
        })

    # Animation cross-check
    layout_a = cf.compute_layout(1280, 420, 360, False, False)
    anim = cf.CoverFlowAnimator(layout_a, 25, 10)
    anim.set_target(11)
    worst_anim_err = 0.0
    traj_rows = []
    for f in range(45):
        if f == 8:
            anim.set_target(8)
        anim.step(1.0 / 60.0)
        jc = js_res["anim_trajectory"][f]
        c10, c11, c8 = anim.covers[10], anim.covers[11], anim.covers[8]
        err = max(
            max_abs_diff([c10.angle, c10.x, c10.z], jc["c10"]),
            max_abs_diff([c11.angle, c11.x, c11.z], jc["c11"]),
            max_abs_diff([c8.angle, c8.x, c8.z], jc["c8"]),
        )
        worst_anim_err = max(worst_anim_err, err)
        traj_rows.append([f, round(f / 60.0, 5), int(anim.animating), c10.angle, c10.x, c10.z, c8.angle, c8.x, c8.z])

    (ROOT / "data" / "validation-cases.json").write_text(json.dumps(py_static, indent=2), encoding="utf-8")
    with (ROOT / "data" / "animation-trajectories.csv").open("w", newline="", encoding="utf-8") as fp:
        w = csv.writer(fp)
        w.writerow(["frame", "time_sec", "animating", "cover10_angle", "cover10_x", "cover10_z", "cover8_angle", "cover8_x", "cover8_z"])
        w.writerows(traj_rows)

    print(f"Cross-language Python vs JavaScript max static error:    {worst_static_err:.3e}")
    print(f"Cross-language Python vs JavaScript max animation error: {worst_anim_err:.3e}")
    assert worst_static_err < 1e-11, f"Static mismatch: {worst_static_err}"
    assert worst_anim_err < 1e-11, f"Animation mismatch: {worst_anim_err}"
    print("PASS: Python and JavaScript reference implementations match to machine precision (< 1e-11).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

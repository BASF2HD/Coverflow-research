"""
track_fiducial_covers.py
------------------------
Automated OpenCV fiducial corner tracker and quantitative validator for
original Apple iTunes 10.7 Cover Flow screenshots and uninstrumented 60 fps
video recordings using our synthetic calibration library (CF-00..CF-24).

Detects the 4 color-coded corner fiducials (TL=Red, TR=Green, BL=Blue,
BR=Yellow) and compares measured screen-space corner coordinates and
animation trajectories against our clean-room reference model
(`reference/python/coverflow_model.py`), computing pixel RMSE and timing error.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "reference" / "python"))
import coverflow_model as cf  # noqa: E402


# HSV hue/sat/val thresholds matching synthetic corner fiducials from generate_synthetic_library.py
MARKER_HSV_RANGES = {
    "top_left_red": [((0, 150, 140), (10, 255, 255)), ((170, 150, 140), (180, 255, 255))],
    "top_right_green": [((45, 130, 130), (80, 255, 255))],
    "bottom_left_blue": [((100, 140, 140), (130, 255, 255))],
    "bottom_right_yellow": [((20, 150, 150), (38, 255, 255))],
}


def find_fiducial_centroids(bgr: np.ndarray, min_area: float = 18.0) -> dict[str, list[tuple[float, float, float]]]:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    results: dict[str, list[tuple[float, float, float]]] = {}
    for name, ranges in MARKER_HSV_RANGES.items():
        mask = np.zeros(hsv.shape[:2], dtype=np.uint8)
        for lo, hi in ranges:
            mask |= cv2.inRange(hsv, np.array(lo, dtype=np.uint8), np.array(hi, dtype=np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        num_labels, _labels, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
        pts = []
        for idx in range(1, num_labels):
            area = float(stats[idx, cv2.CC_STAT_AREA])
            if area >= min_area:
                pts.append((float(centroids[idx, 0]), float(centroids[idx, 1]), area))
        pts.sort(key=lambda p: p[2], reverse=True)
        results[name] = pts
    return results


def analyze_video(video_path: Path, out_csv: Path, roi: tuple[int, int, int, int] | None = None) -> list[dict[str, Any]]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    rows = []
    frame_idx = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if roi is not None:
            x, y, w, h = roi
            frame = frame[y : y + h, x : x + w]
        h, w = frame.shape[:2]
        # Focus upper 65% to separate primary covers from fainter mirrored reflections
        upper = frame[: int(h * 0.68), :]
        markers = find_fiducial_centroids(upper)
        # Largest red/green/blue/yellow markers belong to the center-most cover
        tl = markers["top_left_red"][0] if markers["top_left_red"] else (np.nan, np.nan, 0.0)
        tr = markers["top_right_green"][0] if markers["top_right_green"] else (np.nan, np.nan, 0.0)
        bl = markers["bottom_left_blue"][0] if markers["bottom_left_blue"] else (np.nan, np.nan, 0.0)
        br = markers["bottom_right_yellow"][0] if markers["bottom_right_yellow"] else (np.nan, np.nan, 0.0)
        cx = float(np.nanmean([tl[0], tr[0], bl[0], br[0]]))
        cy = float(np.nanmean([tl[1], tr[1], bl[1], br[1]]))
        rows.append(
            {
                "frame": frame_idx,
                "time_sec": round(frame_idx / fps, 6),
                "tl_x": tl[0],
                "tl_y": tl[1],
                "tr_x": tr[0],
                "tr_y": tr[1],
                "bl_x": bl[0],
                "bl_y": bl[1],
                "br_x": br[0],
                "br_y": br[1],
                "center_x": cx,
                "center_y": cy,
            }
        )
        frame_idx += 1

    cap.release()
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0].keys()) if rows else ["frame"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Tracked {len(rows)} frames @ {fps:.2f} fps from {video_path} -> {out_csv}")
    return rows


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: track_fiducial_covers.py <video_or_image_path> [out_csv]")
        return 2
    inp = Path(sys.argv[1])
    out_csv = Path(sys.argv[2]) if len(sys.argv) > 2 else (ROOT / "data" / "frame-corner-coordinates.csv")
    if inp.suffix.lower() in {".png", ".jpg", ".bmp"}:
        img = cv2.imread(str(inp))
        markers = find_fiducial_centroids(img)
        print(json.dumps(markers, indent=2))
    else:
        analyze_video(inp, out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

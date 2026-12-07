"""
generate_synthetic_library.py
-----------------------------
Generates a controlled 120-album synthetic calibration music library for
Cover Flow research in `private-research/test-library/` without touching any
personal music library.

120 albums provide ample runway for fast carousel scrolling, sustained multi-album
sweeps, rapid consecutive navigation, mid-flight reversals, and scrollbar scrubbing
without hitting library endpoints.

Each synthetic album (CF_Album_000 .. CF_Album_119) has:
  - A 512x512 high-contrast fiducial PNG cover with exact known corner marker
    coordinates, 8x8 calibration grid, center crosshair, asymmetric orientation
    markers (for unmistakable reflection detection), and unique 3-digit ID.
  - A 2-second silent MP3 with embedded ID3v2.3 album metadata and APIC artwork
    (generated in parallel via ffmpeg).
"""

from __future__ import annotations

import colorsys
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
LIB_DIR = ROOT / "private-research" / "test-library"
ART_DIR = LIB_DIR / "artwork"
AUDIO_DIR = LIB_DIR / "audio"
MANIFEST_PATH = ROOT / "data" / "synthetic-library-manifest.json"

NUM_ALBUMS = 120
SIZE = 512
MARKER_OFFSET = 28
MARKER_RADIUS = 16

CORNER_MARKERS = {
    "top_left": ((MARKER_OFFSET, MARKER_OFFSET), (255, 40, 40)),
    "top_right": ((SIZE - MARKER_OFFSET, MARKER_OFFSET), (40, 235, 40)),
    "bottom_left": ((MARKER_OFFSET, SIZE - MARKER_OFFSET), (40, 120, 255)),
    "bottom_right": ((SIZE - MARKER_OFFSET, SIZE - MARKER_OFFSET), (255, 230, 30)),
}


def load_font(size: int):
    for candidate in (
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def generate_cover(index: int, out_png: Path) -> dict:
    hue = (index * 0.61803398875) % 1.0
    sat = 0.62 + 0.16 * ((index % 3) / 2.0)
    val = 0.36 + 0.14 * (((index // 3) % 3) / 2.0)
    r, g, b = colorsys.hsv_to_rgb(hue, sat, val)
    bg = (int(r * 255), int(g * 255), int(b * 255))

    img = Image.new("RGB", (SIZE, SIZE), bg)
    draw = ImageDraw.Draw(img)

    # Outer high-contrast calibration border
    draw.rectangle([0, 0, SIZE - 1, SIZE - 1], outline=(255, 255, 255), width=4)
    draw.rectangle([4, 4, SIZE - 5, SIZE - 5], outline=(0, 0, 0), width=4)

    # 8x8 calibration grid
    step = SIZE // 8
    for i in range(1, 8):
        pos = i * step
        color = (230, 230, 230) if i == 4 else (175, 175, 175)
        width = 3 if i == 4 else 1
        draw.line([(pos, 8), (pos, SIZE - 9)], fill=color, width=width)
        draw.line([(8, pos), (SIZE - 9, pos)], fill=color, width=width)

    # Center crosshair target at (256, 256)
    cx, cy = SIZE // 2, SIZE // 2
    draw.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], outline=(255, 255, 255), width=3)
    draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(255, 255, 255))

    # Asymmetric orientation bar at top
    draw.rectangle([64, 14, SIZE - 64, 44], fill=(255, 255, 255))
    draw.polygon([(80, 56), (120, 56), (100, 96)], fill=(255, 255, 255))
    font_sm = load_font(22)
    draw.text((185, 17), f"TOP  CF-{index:03d}", fill=(0, 0, 0), font=font_sm)

    # Bottom asymmetric marker bar
    draw.rectangle([64, SIZE - 44, SIZE - 64, SIZE - 14], fill=(20, 20, 20), outline=(255, 255, 255), width=2)
    draw.text((170, SIZE - 41), f"BOTTOM  #{index:03d}", fill=(255, 255, 255), font=font_sm)

    # Large central album identifier box
    font_lg = load_font(104)
    label = f"{index:03d}"
    bbox = draw.textbbox((0, 0), label, font=font_lg)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (SIZE - tw) // 2
    ty = (SIZE - th) // 2 - 12
    draw.rectangle([tx - 18, ty - 6, tx + tw + 18, ty + th + 20], fill=(0, 0, 0), outline=(255, 255, 255), width=3)
    draw.text((tx, ty), label, fill=(255, 255, 255), font=font_lg)

    # Four uniquely colored corner fiducial targets
    for _cname, ((mx, my), col) in CORNER_MARKERS.items():
        r_out = MARKER_RADIUS + 4
        draw.rectangle([mx - r_out, my - r_out, mx + r_out, my + r_out], fill=(0, 0, 0), outline=(255, 255, 255), width=2)
        draw.ellipse([mx - MARKER_RADIUS, my - MARKER_RADIUS, mx + MARKER_RADIUS, my + MARKER_RADIUS], fill=col)
        draw.rectangle([mx - 2, my - 2, mx + 2, my + 2], fill=(0, 0, 0))

    img.save(out_png, format="PNG")
    return {
        "index": index,
        "album_id": f"CF-{index:03d}",
        "album_name": f"CF_Album_{index:03d}",
        "artist_name": f"CF_Artist_{index:03d}",
        "bg_rgb": list(bg),
        "artwork_size": [SIZE, SIZE],
    }


def generate_mp3(index: int, cover_png: Path, out_mp3: Path) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=r=44100:cl=stereo:d=2",
        "-i",
        str(cover_png),
        "-map",
        "0:a",
        "-map",
        "1:v",
        "-t",
        "2",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "128k",
        "-c:v",
        "copy",
        "-disposition:v",
        "attached_pic",
        "-id3v2_version",
        "3",
        "-metadata",
        f"title=CF_Track_{index:03d}",
        "-metadata",
        f"album=CF_Album_{index:03d}",
        "-metadata",
        f"artist=CF_Artist_{index:03d}",
        "-metadata",
        f"album_artist=CF_Artist_{index:03d}",
        "-metadata",
        f"track={index + 1}/{NUM_ALBUMS}",
        "-metadata:s:v",
        "title=Album cover",
        "-metadata:s:v",
        "comment=Cover (front)",
        str(out_mp3),
    ]
    subprocess.run(cmd, check=True)


def build_one(i: int) -> dict:
    png_path = ART_DIR / f"CF_{i:03d}.png"
    mp3_path = AUDIO_DIR / f"CF_Album_{i:03d}.mp3"
    meta = generate_cover(i, png_path)
    generate_mp3(i, png_path, mp3_path)
    meta["png_rel"] = str(png_path.relative_to(ROOT))
    meta["mp3_rel"] = str(mp3_path.relative_to(ROOT))
    return meta


def main() -> int:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any prior 2-digit or stale synthetic files
    for old in list(ART_DIR.glob("CF_*.png")) + list(AUDIO_DIR.glob("CF_Album_*.mp3")):
        old.unlink()

    with ThreadPoolExecutor(max_workers=8) as ex:
        albums = list(ex.map(build_one, range(NUM_ALBUMS)))

    manifest = {
        "num_albums": NUM_ALBUMS,
        "artwork_dimensions_px": [SIZE, SIZE],
        "corner_fiducials_px": {
            k: {"center_xy": list(v[0]), "rgb": list(v[1])} for k, v in CORNER_MARKERS.items()
        },
        "center_crosshair_px": [SIZE // 2, SIZE // 2],
        "albums": albums,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Generated {NUM_ALBUMS} synthetic fiducial covers and MP3s in {LIB_DIR}")
    print(f"Wrote manifest to {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

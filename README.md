# Apple iTunes 10.7 Cover Flow — Independent Reverse-Engineering & Mathematical Reconstruction

> **Live Interactive Demo & Research Site:** https://basf2hd.github.io/Coverflow-research/

An independent technical reverse-engineering, live GPU measurement, and clean-room mathematical reconstruction of the original **Apple iTunes 10.7.0.21 Cover Flow** geometry, perspective projection, camera model, reflections, hardware Z-buffer rules, and dual-rate animation physics.

---

## Key Validated Results

| Metric | Measured Result | Verification Source |
|---|---|---|
| **Projection & View Matrices** (`1129×400`, `809×400`, `1009×400`) | Max error **`≤ 5.23 × 10⁻⁷`** | 1,275 live Direct3D 9Ex GPU frames (`apitrace`) |
| **17-Cover 4-Corner Projected Screen Geometry** | **`0.000078 – 0.000114 px` RMSE** (`0.000000°`) | 3 live viewport aspect ratios |
| **Dual-Rate Animation Law** (`0.4^(15·dt)` angle vs `0.7^(15·dt)` X/Z) | **`0.00000`** ratio error (`Z RMSE = 0.0103`) | Live animated GPU trajectories |
| **Per-Cover Hardware Z-Buffer (`D3DRS_ZFUNC`)** | **`2,666 / 2,666` (`100.0%`)** exact match | 171 live animated GPU frames |
| **Cross-Language Reference Parity (Python vs JS)** | **`0.000e+00`** max diff | Automated numerical test suite |
| **Rendering Cost** | **`68` triangles / frame**, zero shaders, `0` idle draws | Live D3D9 pipeline inspection |

---

## Clean-Room Reference Implementations

Platform-independent, zero-dependency implementations ready for **PiTunes**, **PiTunes-Native (C++/Qt)**, **NaviGlassPlayer (JS/Three.js)**, **NaviGlass-Mobile (WebView/Three.js)**, or any 2D/3D engine:

- **JavaScript (ES Module):** [`reference/javascript/coverflow_model.js`](reference/javascript/coverflow_model.js)
- **Python 3:** [`reference/python/coverflow_model.py`](reference/python/coverflow_model.py)
- **C++17 (Header-Only):** [`reference/cpp/coverflow_model.hpp`](reference/cpp/coverflow_model.hpp)
- **Standalone Engineering Spec:** [`exports/COVERFLOW_IMPLEMENTATION_SPEC.md`](exports/COVERFLOW_IMPLEMENTATION_SPEC.md)
- **Interactive Reconstruction Viewer:** [`demo/index.html`](demo/index.html) (live on [GitHub Pages](https://basf2hd.github.io/Coverflow-research/demo/))

---

## Validation Plots

| Geometry & 3-Viewport Accuracy | Single-Step Dual-Rate Glide |
|---|---|
| ![Geometry 3-Viewport Comparison](docs/validation_plots/01_geometry_3_aspect_ratios.png) | ![Single-Step Dual-Rate Glide](docs/validation_plots/02_single_step_and_coupling.png) |

| Rapid Carousel & Mid-Flight Reversal | Opacity & Reflection Profiles |
|---|---|
| ![Carousel and Reversal](docs/validation_plots/03_animated_session_timeline.png) | ![Opacity and Reflection](docs/validation_plots/04_opacity_reflection_profile.png) |

---

## Evidence Discipline

Every documented parameter and equation is explicitly labeled with its provenance:
- **`directly_extracted`** — read from binary constants, runtime API captures, or live matrices.
- **`directly_measured`** — measured from controlled synthetic calibration captures.
- **`mathematically_derived`** — deduced algebraically from extracted/measured values.
- **`experimentally_fitted`** — optimized against measured trajectories or frame geometry.
- **`unverified_hypothesis`** / **`unknown`** — unconfirmed or undetermined behavior.

---

## Repository Structure

- [`index.html`](index.html) — Public GitHub Pages landing page & visual research summary.
- [`demo/index.html`](demo/index.html) — Interactive Cover Flow viewer with pixel-column `D3DCMP_LESS` Z-buffer, telemetry HUD, and trackpad/keyboard/slider controls.
- [`docs/`](docs/) — Full specifications:
  - [Geometry Specification](docs/GEOMETRY_SPECIFICATION.md)
  - [Camera & Projection](docs/CAMERA_AND_PROJECTION.md)
  - [Animation Specification](docs/ANIMATION_SPECIFICATION.md)
  - [Reflection Specification](docs/REFLECTION_SPECIFICATION.md)
  - [Graphics API Analysis](docs/GRAPHICS_API_ANALYSIS.md)
  - [Binary Analysis](docs/BINARY_ANALYSIS.md)
  - [Validation Report](docs/VALIDATION_REPORT.md)
  - [Integration Guide](docs/INTEGRATION_GUIDE.md)
  - [Limitations & Notes](docs/LIMITATIONS.md)
- [`reference/`](reference/) — Clean-room Python, JavaScript, and C++17 reference implementations.
- [`data/`](data/) — Structured JSON/CSV datasets with provenance metadata.
- [`scripts/`](scripts/) — Reproducible static analysis, synthetic calibration, capture, and validation scripts.
- [`tests/`](tests/) — Cross-language numerical parity (`verify_cross_language.py`) and C++ reference tests.
- [`exports/`](exports/) — Portable `COVERFLOW-RESEARCH-PACKAGE` and standalone `COVERFLOW_IMPLEMENTATION_SPEC.md`.

---

## Scope & Clean-Room Boundaries

- Strictly focused on Cover Flow 3D geometry, projection, reflections, animation physics, and rendering efficiency.
- Zero proprietary Apple code, decompiled source, binaries, shaders, or commercial artwork are included.
- Zero authentication, account, DRM, FairPlay, or licensing systems were inspected.
- All experiments used a 100% synthetic, procedurally generated calibration library.

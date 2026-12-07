# AGENTS.md — CoverFlow-Research Continuity & Operating Guide

## 1. Mission & Boundaries

This project investigates and independently reconstructs the original **Apple iTunes 10.7 Cover Flow** graphics, geometry, reflection, animation, and rendering behaviour on Windows.

**Strict Research Boundaries:**
- Focus exclusively on Cover Flow geometry, perspective projection, camera model, album transforms, reflections, animation mathematics, input responsiveness, and rendering efficiency.
- **NEVER** investigate Apple accounts, authentication, payment, FairPlay/DRM, or licensing systems.
- **NEVER** modify original iTunes binaries, bypass Windows security controls, or touch the user's personal music library.
- **NEVER** copy proprietary Apple code, decompiled functions, shaders, binaries, or commercial artwork into the repository or reference implementations.
- **NEVER** modify external repositories (`PiTunes-Native`, `NaviGlassPlayer`, `NaviGlass-Mobile`).
- **NEVER** fabricate parameters or present guesses/estimates as confirmed Apple values.

## 2. Evidence Classification Standard

All documented values must be labeled with one of:
1. `directly_extracted`
2. `directly_measured`
3. `mathematically_derived`
4. `experimentally_fitted`
5. `unverified_hypothesis`
6. `unknown`

## 3. Target Application, Host PC & Confirmed Code Map

- **Target:** Apple iTunes `10.7.0.21` — **32-bit x86 (PE32)** (`C:\Program Files (x86)\iTunes\iTunes.exe` → `iTunes.dll`, `ImageBase = 0x10000000`)
- **Host Research Environment:** Windows 11 (x64), integrated GPU with Direct3D 9/11/12 (32-bit & 64-bit) and Vulkan 1.4 support (`1920x1080 @ 100% DPI`)
- **Graphics API:** **Direct3D 9 / Direct3D 9Ex** fixed-function pipeline (`FVF = 0x142`, zero shaders, 2 triangles/quad), confirmed both statically and via live 32-bit loaded modules (`d3d9.dll` + 32-bit GPU D3D9 user-mode driver).
- **Confirmed `iTunes.dll` Code Map:**
  - Native D3D9/9Ex wrapper (`iTunesThreeDWindow`): `0x10076900..0x10079600`
  - Cover Flow layout, geometry, reflection, animation & UI (`CoverFlowView` vftable `0x1111dda4`): `0x105c7000..0x105d4900`
  - Statically linked D3DX9 matrix math (`LookAtLH`, `PerspectiveFovLH`, `RotationY`, `Translation`): `0x109ee560..0x109ef920`
  - Excluded (Music Visualizer): `IRenderer` / `RendererD3D` (`0x106ca900..0x106cd400`)

## 4. Installed Local Research Tools

- Isolated Python venv: `.venv\Scripts\python.exe` (`capstone 5.0.9`, `numpy 2.5.5`, `scipy 1.18.1`, `opencv-python`, `matplotlib 3.11.2`, `sympy 1.14.0`, `pillow 13.0.0`)
- Graphics capture tools in `private-research/tools/` (all gitignored):
  - **32-bit `apitrace 14.0`**: `private-research/tools/apitrace-win32/apitrace-14.0-win32/bin/apitrace.exe`
  - **32-bit `DXVK 3.2`**: `private-research/tools/dxvk/dxvk-3.2/x32/d3d9.dll`
  - **`RenderDoc 1.47`**: `private-research/tools/renderdoc/RenderDoc_1.47_64/x86/renderdoccmd.exe` & `qrenderdoc.exe`
- Synthetic 120-album calibration library (`145` total synthetic tracks in isolated `CoverFlow-Test` library): `private-research/test-library/` (`CF-000`..`CF-119`, manifest in `data/synthetic-library-manifest.json`)

## 5. Key Scripts, Validation & Portable Deliverables

- Static extraction: `scripts/binary_analysis/disassemble_coverflow.py`
- Live capture & parsing:
  - `scripts/graphics_capture/itunes_ui.py` + `run_automated_apitrace.py` + `run_fast_carousel_apitrace.py` + `parse_apitrace_d3d9.py`
  - `scripts/graphics_capture/run_automated_dxvk_renderdoc.py`
  - `scripts/graphics_capture/run_uninstrumented_capture.py`
- Scientific validation & plotting (`1,275` live D3D9 frames, `0.000078–0.000114 px` 4-corner RMSE across 3 viewports, `0.00000` dual-rate Z-decay ratio error):
  - `scripts/validation/validate_and_plot.py` → `docs/VALIDATION_REPORT.md` + `docs/validation_plots/*.png` + `data/validation-metrics.json`
- Clean-room references (verified `0.000e+00` diff Python vs JS):
  - `reference/python/coverflow_model.py`
  - `reference/javascript/coverflow_model.js`
  - `reference/cpp/coverflow_model.hpp`
  - Cross-language test: `tests/verify_cross_language.py` & `tests/test_cpp_reference.cpp`
- Interactive research viewer & portable downstream exports:
  - `demo/index.html`
  - `exports/COVERFLOW_IMPLEMENTATION_SPEC.md`
  - `exports/COVERFLOW-RESEARCH-PACKAGE/`

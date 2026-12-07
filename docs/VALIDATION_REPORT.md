# CoverFlow-Research — Scientific Validation Report

**Target Application:** Apple iTunes `10.7.0.21` (32-bit x86, Windows 11, Direct3D 9Ex)  
**Structured Metrics Dataset:** [validation-metrics.json](../data/validation-metrics.json)  
**Cross-Language Test Suite:** [verify_cross_language.py](../tests/verify_cross_language.py)

---

## 1. Executive Summary of Quantitative Validation Results

Across **1,275 live rendered Direct3D 9Ex hardware frames** captured via 32-bit `apitrace` directly from unmodified Apple iTunes `10.7.0.21` (over our 145-album synthetic fiducial calibration library across three distinct viewport aspect ratios, plus 130 mid-flight animated frames), our independent clean-room mathematical reconstruction matches original iTunes 10.7 to **IEEE-754 32-bit float precision**:

| Validation Metric | Measured Live Result | Target / Precision Limit | Classification |
|---|---|---|---|
| **Projection Matrix Max Error** (`1129×400`, `809×400`, `1009×400`) | **`5.228 × 10⁻⁷`** | Float32 rounding limit (`~10⁻⁶`) | `directly_measured` |
| **View Matrix Max Error** (`1129×400`, `809×400`, `1009×400`) | **`1.000 × 10⁻⁷`** | Float32 rounding limit (`~10⁻⁶`) | `directly_measured` |
| **Stationary `1129×400` (17 covers `-8..+8`) 4-Corner RMSE** | **`0.000083 px`** (`0.000000°`) | Sub-thousandth of a pixel | `directly_measured` |
| **Held-Out Resized `809×400` (17 covers `-8..+8`) 4-Corner RMSE** | **`0.000078 px`** (`0.000000°`) | Sub-thousandth of a pixel | `directly_measured` |
| **Held-Out Resized `1009×400` (17 covers `-8..+8`) 4-Corner RMSE** | **`0.000114 px`** (`0.000000°`) | Sub-thousandth of a pixel | `directly_measured` |
| **Live Dual-Cover Angle Conservation (`|θ_A| + |θ_B| = 60°`)** | **`0.00748°` RMSE** | Exact shared exponent $15 \cdot \Delta t$ | `directly_measured` |
| **Live Angle Exponential Fit (`0.4^(15·dt)`) RMSE** | **`0.00772°`** | Live ratio $r_\theta = 0.46634$ | `directly_measured` |
| **Live Depth Dual-Rate Verification (`0.7^(15·dt)` vs `0.4^(15·dt)`)** | **`0.74309` live vs `0.74309` pred** | **`diff = 0.00000`**, Z RMSE `0.0103 z` | `directly_measured` |
| **Python vs JavaScript Reference Max Static Error** | **`0.000e+00`** | Bit-exact IEEE-754 float64 | `mathematically_derived` |
| **Python vs JavaScript Reference Max Animation Error** | **`0.000e+00`** | Bit-exact IEEE-754 float64 | `mathematically_derived` |

---

## 2. Two Major Subtleties Uncovered Only Through Live GPU Verification

Live 32-bit Direct3D 9Ex matrix extraction immediately exposed and resolved two subtle implementation details that static inspection alone had initially misread:

1. **Unscaled `base_w` for First-Side Gap Inset (`0x105c821b`):**
   - Initial static reading assumed `gap_inset = trunc(0.25 * cover_w)`. Live D3D9 world matrices at `1129×400` (`x_left(+1) = 815 px`) and `809×400` (`x_left(+1) = 568 px`) revealed `gap_inset = 54 px` at **both** widths (`54 = 0.25 × 216 = 0.25 × base_w`).
   - Re-tracing the x87 FPU stack at `0x105c8213` (`fxch st(2); fmul 0.25`) confirmed `iTunes.dll` multiplies unscaled `base_w` (before multiplying by `W/H`) by `0.25`. Fixing this reduced world-space `tx`/`tz` error across all 17 covers from `~0.04` down to **`≤ 7.0 × 10⁻⁷`** (`< 0.00012 px`!).
2. **Dual-Rate Exponential Animation (`0.4^(15·dt)` Rotation vs `0.7^(15·dt)` Spatial Glide at `0x105c9c21..0x105c9c84`):**
   - Live mid-flight GPU frames `328..331` exhibited a faster per-frame decay on rotation (`r_θ = 0.46634`) than on depth (`r_z = 0.74309`).
   - Solving `0.4^x = 0.46634` gives `x = 15·dt = 0.8325`, and evaluating `0.7^0.8325 = 0.74309` matches the live measured Z-depth decay to **5 significant digits (`diff = 0.00000`)**!
   - Re-inspecting `0x105c9c21` (`push ecx`) revealed the 4-byte stack shift proving **rotation always uses `0.4^(15·dt)` ($\tau_\theta \approx 72.8\text{ ms}$)** while **X-position and Z-depth share `0.7^(15·dt)` ($\tau_{xz} \approx 186.9\text{ ms}$) when `|x - x_target| > 5.0 px`, switching to `0.4^(15·dt)` inside `5.0 px`**. This dual-rate decoupling is the signature physical secret behind original Apple Cover Flow's "snappy cover flip + smooth spatial glide" feel.

---

## 3. Three-Viewport Aspect-Ratio Geometry Validation

All 17 visible covers (`slot -8 .. +8`) were captured and compared simultaneously across three completely distinct viewport sizes (`1129×400`, held-out narrow `809×400`, and held-out medium `1009×400`), all with settled windowed chrome `avail_h = 324 px` (`H - 76 px`):

| Viewport | Frame | Covers Verified | Max `|ΔAngle|` | Max `|Δtx|` | Max `|Δtz|` | 4-Corner Projected RMSE |
|---|---:|---:|---:|---:|---:|---:|
| `1129 × 400` (`aspect = 2.8225`) | F415 | 17 (`-8..+8`) | `0.000000°` | `5.34 × 10⁻⁷` | `6.78 × 10⁻⁷` | **`0.000083 px`** |
| `809 × 400` (`aspect = 2.0225`, held-out) | F452 | 17 (`-8..+8`) | `0.000000°` | `4.31 × 10⁻⁷` | `6.27 × 10⁻⁷` | **`0.000078 px`** |
| `1009 × 400` (`aspect = 2.5225`, held-out) | F769 | 17 (`-8..+8`) | `0.000000°` | `6.13 × 10⁻⁷` | `7.02 × 10⁻⁷` | **`0.000114 px`** |

![Geometry Validation Across 3 Aspect Ratios](validation_plots/01_geometry_3_aspect_ratios.png)

---

## 4. Animation Trajectory, Dual-Rate Coupling & Stress Timeline

![Dual-Rate Exponential Animation Proof](validation_plots/02_single_step_and_coupling.png)

![Live 505-Frame Animated GPU Session Timeline](validation_plots/03_animated_session_timeline.png)

- **Draw-call budget observed live (`directly_measured`):**
  - Stationary 17-cover stack: `34` 3D draw calls (`17` covers × 2 quads [cover + reflection] × 2 triangles = **`68 triangles/frame`**) + `4` orthographic 2D UI overlay quads.
  - Peak animated frames (during rapid multi-step navigation & reversal): `18–19` unique covers drawn (`36–38` 3D draw calls = `72–76 triangles/frame`).
  - Zero programmable shaders (`FVF = D3DFVF_XYZ | D3DFVF_DIFFUSE | D3DFVF_TEX1`), `D3DRS_LIGHTING = FALSE`, `D3DRS_CULLMODE = NONE`, `D3DRS_ZFUNC = D3DCMP_ALWAYS` (strictly outside-in painter's algorithm), `400×400 D3DFMT_A8R8G8B8 Levels=1` bilinear textures.

---

## 5. Opacity & Reflection Model Verification

![Continuous Opacity and Mirrored Reflection Profile](validation_plots/04_opacity_reflection_profile.png)

- **Mirrored reflection geometry (`directly_extracted` + confirmed in live draw-call pairing):** Every cover in every frame issues two consecutive `DrawPrimitive(D3DPT_TRIANGLESTRIP, 0, 2)` calls sharing the identical `D3DTS_WORLD` matrix and `400×400` texture — one for the main cover quad and one for the seamlessly mirrored bottom reflection quad (`gap = 0 px`, `100%` height, linear Gouraud fade from `0.40α` at seam to `0.05α` at bottom edge).

---

## 6. Direct3D 9Ex → Vulkan Translation-Layer Check (DXVK 3.2)

In an isolated non-destructive test directory (`private-research/isolated-dxvk-run/`, leaving `C:\Program Files (x86)\iTunes\` completely untouched), 32-bit **DXVK 3.2** successfully translated iTunes 10.7 Cover Flow from Direct3D 9Ex to Vulkan (`iTunes_d3d9.log`):
- Confirmed `D3D9Ex` mode, `BackBuffer = 1129×400`, `D3DFMT_A8R8G8B8`, `D3DFMT_D16`, translated to `VK_FORMAT_B8G8R8A8_UNORM`, `VK_PRESENT_MODE_FIFO_KHR`, 3 swapchain images.
- See [LIMITATIONS.md](LIMITATIONS.md) for Windows session-isolation notes affecting desktop `gdigrab` / `ImageGrab` and portable RenderDoc layer capture.

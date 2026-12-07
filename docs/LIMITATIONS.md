# Limitations, Residuals & Methodological Notes

Every reverse-engineered value in this project is tagged with its provenance (`directly_extracted`, `directly_measured`, `mathematically_derived`, `experimentally_fitted`, `unverified_hypothesis`, `unknown`). This document records known tool limitations, residual differences, and areas where exact runtime measurement was constrained.

## 1. Known iTunes 10.7 / Capture Tool Quirks

### 1.1 `IDirect3DVertexBuffer9::Lock(SizeToLock = 4)` Quirk in `apitrace`
- **Observation (`directly_measured`):** In our live 32-bit `apitrace` Direct3D 9Ex trace (`coverflow_d3d9.trace`), Apple iTunes 10.7 creates 96-byte dynamic vertex buffers (`4 vertices × 24 bytes`, `FVF = XYZ | DIFFUSE | TEX1`), but calls `IDirect3DVertexBuffer9::Lock(OffsetToLock=0, SizeToLock=4, ...)` — passing vertex count `4` where D3D9 specifies byte count (`96`).
- **Impact:** Native Direct3D 9 drivers and DXVK map the full 96-byte buffer regardless, so iTunes renders normally. However, `apitrace` strictly serializes only `SizeToLock` (`4`) bytes per `Unlock`, preventing `apitrace` from capturing the full 96-byte vertex payload or replaying the quads via `apitrace dump-images`.
- **Mitigation:** All vertex coordinates `(x, y, z)`, diffuse vertex colors (`ARGB`), and texture coordinates `(u, v)` were `directly_extracted` from the exact vertex-buffer fill routines in `iTunes.dll` (`0x10078090`, `0x100783a0`, `0x105cde04..0x105cdfbb`), while all 4×4 `PROJECTION`, `VIEW`, and `WORLD` transformation matrices, render states, sampler states, texture formats (`400×400 A8R8G8B8 Levels=1`), and draw-call sequences were `directly_measured` live via `apitrace` and matched our model to `≤ 6×10⁻⁷` (float32 machine precision).

### 1.2 Portable RenderDoc Vulkan Layer & Desktop Lock Capture Constraint
- **Observation:** 32-bit DXVK 3.2 successfully translated iTunes 10.7 Cover Flow from Direct3D 9Ex to Vulkan (`1129×400`, `VK_FORMAT_B8G8R8A8_UNORM`, `VK_PRESENT_MODE_FIFO_KHR`, 3 swapchain images, logged in `iTunes_d3d9.log`).
- **Constraint:** Portable RenderDoc (`RenderDoc_1.47_64.zip` without MSI system-registry layer installation) and desktop screen-capture APIs (`ImageGrab` / `ffmpeg gdigrab`) return `ERROR_ACCESS_DENIED` (error 5) whenever the Windows desktop session is locked or in a non-interactive desktop state. `PrintWindow(PW_RENDERFULLCONTENT)` captures GDI chrome cleanly (`debug_itunes_ui_before.png`), but does not capture hardware Direct3D 9 or Vulkan child swapchains directly.

### 1.3 Bottom Chrome Height (`avail_h = H - 76 px`)
- **Observation (`directly_measured`):** At `400 px` viewport height (`100%` DPI), live D3D9 GPU world matrices confirm `avail_h = 324 px` (`H - 76 px`) in settled Cover Flow (and `335 px` on initial Frame 0 prior to caption layout).
- **Limitation:** Exact chrome reservation height may vary slightly at non-100% Windows DPI scaling, in fullscreen Cover Flow mode (`mode == 2`, where `base_h = floor(19 * avail_h / 30)`), or if custom system fonts alter the `'cftx'` caption subview height. Implementations should pass `avail_h = viewport_h - actual_chrome_h` dynamically rather than hardcoding `76 px`.

## 2. Behavioral Edge Cases Not Exhaustively Measured Live

- **Portrait Media Mode (`flags & 1 == 1`):** Movies/TV/Books portrait parameters (`base_w = floor(2*base_h/3)`, `overlap = floor(3*cover_w/4)`) are `directly_extracted` from `iTunes.dll` (`0x105c810c`, `0x105c823d`) but were not exercised live in the music-only calibration library.
- **Scrollbar Drag / Inertial Trackpad Gestures:** Keyboard (`Left`/`Right`/`Home`) and multi-step rapid navigation/reversals were captured live; macOS trackpad inertia does not exist in Windows iTunes 10.7, where all input sources converge into the same target-slot retargeting + two-regime exponential damping engine (`0x105c9b80`, `0x105d20d6`).
- **Reflection Non-Black Background Mode:** Both black-background opaque darkening (`A = 1.0`, RGB scaled by `0.40 → 0.05`) and non-black alpha-blended reflection modes are `directly_extracted` from `0x105cde04..0x105cdfbb`; live testing focused on standard iTunes 10.7 black-background Cover Flow.
- **Rapid Multi-Slot Jumps (`|Δindex| ≥ 3`), Per-Cover Hardware Z-Buffer (`D3DRS_ZFUNC`), & Unbounded All-Albums Array (`directly_extracted` + `directly_measured`):**
  - Windows `iTunes.dll @ 0x105cdfd0` sorts visible covers by descending `|x_center - W/2|`, **and** `iTunes.dll @ 0x105cd6c3..0x105cd7cb` dynamically switches the hardware depth comparison function (`D3DRS_ZFUNC`) per cover (verified `2,666 / 2,666` = `100.0%` across 171 live animated D3D9 frames in `coverflow_d3d9.trace`, e.g. Frames 277, 329, 345, 346):
    - **Side stacks (`cover.x <= x_left_1` or `cover.x >= x_right_1`):** `D3DCMP_ALWAYS` (pure outside-in painter's order while writing depth to the Z-buffer).
    - **Center transition zone (`x_left_1 < cover.x < x_right_1`):** `D3DCMP_LESS` (true hardware 3D depth testing).
  - Consequently, even when `0x105cdfd0` draws an outgoing or passing tilted cover (`z = 60` or farther `tz`) *after* the incoming center cover (`z = 30`), hardware `D3DCMP_LESS` rejects every occluded pixel natively without slicing. Pure 2D / depth-disabled renderers (`depthTest: false`) lose this protection unless they either enable the exact center-zone `D3DCMP_LESS` Z-buffer rule or apply the stack-safe comparator in [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) §5.
  - Furthermore, `iTunes.dll @ 0x105c9930` / `0x105c9a10` / `0x105c8560` keeps animation state for all `N` albums (`[this + 0x784] = N`) using unbounded off-screen `x` spacing (`±(|rel| - 8) * (sideStep + outerExtra)`, never clamped at `±13`) and only advances `settledCenter` (`[this + 0x2ea0]`) upon settle (`0x105ce880`), so large jumps stream every intermediate album continuously across the viewport. Downstream engines that clamp newly spawned covers to `±13` skip intermediate covers and compress fast-scroll travel distance.
- **Full-Height / Narrow-Aspect App Viewports vs. Windows iTunes 10.7 Wide Strip (`directly_measured` + `mathematically_derived`):**
  - Windows iTunes 10.7 was measured in wide top-strip viewports (`1129×400` / `aspect = 2.82`, `avail_h/H = 0.81`, `planeW ≈ 1.08`), where immediate side cover `±1` exhibits `~58.9%` visible width (`14.8%` tucked behind center) and its front outer edge projects nearly flush with the center cover (`+3.9%` top delta).
  - In full-height downstream players with additional top/bottom chrome (`avail_h/H ≈ 0.63`, `aspect = 1.3–1.8`), fixed `side_z = 60` (`2.14`) and unscaled `gap_inset = trunc(0.25 * base_w)` push side covers visually farther back (`outerTopDelta ≈ +9.5%`) and hide `19.4%–25.5%` behind center (`visible width = 43.7%–48.5%`).
- **Windows iTunes 10.7 (D3D9) vs. macOS iTunes (Core Animation / OpenGL) Reference Comparison (`directly_measured` from 60 fps macOS iTunes `3424×1420` recordings):**
  - Settled macOS iTunes (`3424×1420`, `aspect = 2.41`) exhibits `side ±1` visible width `59.5%` of center width `S`, inner edge height `67.3%`, outer front edge height `98.0%` (`+0.9%` below center top), and `side ±2` step `14.2%` of `S`.
  - During rapid multi-album scrolling, macOS iTunes keeps visible side covers (`±1..±6`) bright and evenly lit with a gentle fade only at the extreme left/right viewport edges, avoiding the dark trailing-side shading produced when Windows iTunes 10.7's linear `0.8 → 0.1` opaque darkening is combined with fast multi-slot jumps.

## 3. Scope Boundaries Respected

- Zero Apple proprietary code, binaries, shaders, or commercial artwork are included in this repository.
- Zero Apple authentication, DRM, FairPlay, or licensing systems were inspected.
- Original iTunes installation files under `C:\Program Files (x86)\iTunes\` remain completely unmodified.
- External downstream repositories (`PiTunes-Native`, `NaviGlassPlayer`, `NaviGlass-Mobile`) were not modified.

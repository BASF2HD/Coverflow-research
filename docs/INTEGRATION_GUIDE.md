# Integration Guide — Downstream Targets

This guide explains how to integrate the reconstructed **Apple iTunes 10.7 Cover Flow** mathematical specification into downstream projects without relying on Direct3D 9 or Windows APIs.

> **Reference Implementations:**
> - JavaScript (ES module): [coverflow_model.js](../reference/javascript/coverflow_model.js)
> - C++17 (header-only): [coverflow_model.hpp](../reference/cpp/coverflow_model.hpp)
> - Python: [coverflow_model.py](../reference/python/coverflow_model.py)

---

## 1. Coordinate System Conversion (D3D9 Left-Handed → OpenGL / Three.js Right-Handed)

Apple iTunes 10.7 uses **Direct3D 9 Left-Handed row-vector** math (`v' = v · M_world · M_view · M_proj`) with `+X` right, `+Y` up (world), `+Z` into screen, and a double negation (`up = (0,-1,0)` + `fovy = -50°`) that preserves `+Y` down in pixel coordinates.

In **Three.js / WebGL / OpenGL Right-Handed column-vector** space (`v' = M_proj · M_view · M_world · v`, `+X` right, `+Y` up, `-Z` into screen):

| Parameter | iTunes 10.7 D3D9 (LH) | Three.js / OpenGL (RH) |
|---|---|---|
| Vertical FOV | `-50.0°` (`-0.87266463 rad`) with `up=(0,-1,0)` | **`+50.0°`** with standard `up=(0,+1,0)` |
| Aspect | `W / H` | `W / H` |
| Near / Far | `0.999999` / `20.0` | `1.0` / `20.0` |
| Camera Eye | `(0, +0.24, 0)` (38% down from top = 12% above center) | **`(0, +0.24, 0)`** |
| Camera LookAt | `(0, +0.24, +1.0)` (strictly level, **0° pitch**) | **`(0, +0.24, -1.0)`** (strictly level, **0° pitch**) |
| World Width / Height of Square Cover | `S_w = 2 * cover_h / H` (both W & H in world units!) | **`S_w = 2 * cover_h / H`** (square `PlaneGeometry(S_w, S_w)`) |
| Center Cover Z | `z_w = +1.57` (`z_units = 30`) | **`z = -1.57`** |
| Side Cover Z | `z_w = +2.14` (`z_units = 60`) | **`z = -2.14`** |
| Left Stack Rotation Y | `angle_deg = +60°` → D3D9 `RotY(-60°)` (right edge closer) | **`mesh.rotation.y = +60° * π/180`** (right edge closer) |
| Right Stack Rotation Y | `angle_deg = -60°` → D3D9 `RotY(+60°)` (left edge closer) | **`mesh.rotation.y = -60° * π/180`** (left edge closer) |
| Horizontal Pivot X | `px = ((x_left + cover_w/2 - 0.5) / W) * 2 - 1` | **`mesh.position.x = px`** (note: multiply by `aspect` in standard RH world space where `x_ndc = x_world * cot(25°) / (aspect * (-z))`! Specifically: **`x_rh = px * aspect`**!) |
| Vertical Center Y | `py_center = 1 - 2 * ((y_top + cover_h/2 - 0.5) / H)` | **`mesh.position.y = py_center`** |

> **CRITICAL THREE.JS X-SCALE CHECK:**
> In iTunes D3D9, vertices lie in `[-1, +1]` horizontally (`map_x_world`) and `D3DXMatrixPerspectiveFovLH` divides X by `aspect`, so iTunes pre-multiplies `cover_w = base_w * (W / H)` in pixel space. In standard Three.js `PerspectiveCamera(50, W/H, 1, 20)`:
> - `PlaneGeometry(S_w, S_w)` is already `1:1` square in world space (where `S_w = 2 * cover_h / H`).
> - Convert any iTunes pixel-space `x_center_px` to Three.js world X via:
>   ```js
>   const xWorldRH = (((xCenterPx - 0.5) / viewW) * 2.0 - 1.0) * (viewW / viewH);
>   ```
>   Check: when `xCenterPx` moves by `cover_w = base_w * (W / H)`, `xWorldRH` moves by `2 * (base_w / H) = S_w` — exact 1:1 match!
> - Because `gap_inset = trunc(0.25 * base_w)` uses unscaled `base_w`, the distance from center to slot `±1` in Three.js world units is:
>   `dx_1 = S_w - 0.25 * S_w / aspect`, and each subsequent side cover steps by `step_rh ≈ S_w / 7`!

---

## 2. NaviGlassPlayer (JavaScript + Three.js)

1. Import `computeLayout`, `CoverFlowAnimator`, `coverOpacity`, and `COVERFLOW_CONSTANTS` directly from [coverflow_model.js](../reference/javascript/coverflow_model.js).
2. Configure Three.js camera:
   ```js
   const camera = new THREE.PerspectiveCamera(50.0, viewW / viewH, 1.0, 20.0);
   const eyeY = 1.0 - 2.0 * ((viewH * 0.38 - 0.5) / viewH); // ~ +0.2425
   camera.position.set(0, eyeY, 0);
   camera.lookAt(0, eyeY, -1.0); // strictly zero pitch -> strictly vertical cover edges!
   ```
3. Maintain a fixed pool of **27 `THREE.Mesh` pairs** (1 main cover quad + 1 reflection quad sharing the same parent `THREE.Group` at `(xWorldRH, yCenterRH, -zWorld)` with `group.rotation.y = angleRad`).
4. **Reflection quad (zero render-to-texture!):**
   - Attach a second `PlaneGeometry(S_w, S_w)` directly below the cover (`local y = -S_w`, gap = `0`).
   - Flip its UVs vertically (`v: 1 -> 0` top-to-bottom so the bottom edge of the cover touches the top edge of the reflection).
   - Set per-vertex color/alpha attributes: top two vertices `0.40 * alpha`, bottom two vertices `0.05 * alpha` (linear Gouraud interpolation).
   - Render with `depthTest: false`, `depthWrite: false`, `transparent: true`, `blending: THREE.NormalBlending`, sorted **outside-in** (`animator.orderedVisibleCovers()`), matching iTunes `D3DRS_ZFUNC = D3DCMP_ALWAYS` + painter's algorithm.
5. **Idle zero-draw optimization:** Only call `renderer.render(scene, camera)` when `animator.animating === true` or on resize/artwork-load events (`0%` GPU usage while stationary).
6. **Input responsiveness:** On every `ArrowLeft`/`ArrowRight`/wheel/scrub input, call `animator.setSelectedIndex(nextIdx)`. Because the animator retargets all 27 covers in-place without resetting positions, rapid clicks and mid-flight direction reversals feel instantaneously responsive with zero overshoot.

---

## 3. NaviGlass-Mobile (Android WebView + Three.js)

- **Zero shaders / minimal fragment cost:** Use `THREE.MeshBasicMaterial({ map, vertexColors: true, transparent: true })` (no lighting, no shadows, no post-processing, no reflection FBOs). Total scene complexity is **68 triangles per frame** (17 visible covers × 2 quads × 2 tris).
- **Texture sizing & memory:** Resize album artwork to `384×384` or `400×400` (matching iTunes 10.7's `400×400` `D3DFMT_A8R8G8B8`, `Levels=1` bilinear textures) and keep an LRU texture cache of ~40 textures around `selectedIndex`.
- **Touch/fling mapping:** Convert horizontal touch drag delta `dx` to discrete index increments (`Math.round(-dx / stepPx)`) and feed into `animator.setSelectedIndex()`, letting the two-regime exponential damping (`0.7^(15*dt)` far, `0.4^(15*dt)` near) naturally smooth the glide and snap cleanly on release.
- **High-refresh displays (90/120 Hz):** Because `decay = base^(15.0 * dt_smooth)` is frame-rate independent (with 8-sample EMA smoothing), the animation duration and feel remain identical across 60 Hz, 90 Hz, and 120 Hz mobile screens.

---

## 4. PiTunes-Native (C++17 + Qt Widgets)

- Drop in the single zero-dependency header [coverflow_model.hpp](../reference/cpp/coverflow_model.hpp).
- Drive `coverflow::CoverFlowAnimator` from a `17 ms` `QTimer` (started only when `anim.animating()` is true; stopped immediately when settled — matching iTunes' `0.017 s` idle-stop timer).
- **Rendering backend options:**
  - **OpenGL / `QOpenGLWidget` (recommended):** Feed `build_projection_matrix`, `build_view_matrix`, and `build_cover_world_matrix` (or convert to RH as in §1) directly into fixed-function OpenGL 1.5/2.1 or a trivial vertex+fragment shader.
  - **Software `QPainter` fallback (ultra-legacy Atom N280 / GMA 950 or headless Qt):** Use `project_cover_and_reflection()` to obtain exact projected 2D screen corners `[TL, TR, BL, BR]`. Because the elevated zero-pitch camera guarantees strictly vertical left/right cover edges (`TL.x == BL.x`, `TR.x == BR.x`), exact perspective-correct rendering reduces to a fast vertical-strip or `QTransform::quadToQuad` blit with a vertical linear alpha mask (`0.40α → 0.05α`).
- **Texture preparation budget:** Cap artwork decode/upload work per paint tick to **`<= 50 ms`** (`0.05 s`, matching `iTunes.dll @ 0x105ce200`) so scrolling never stutters even when jumping across hundreds of uncached albums.

---

## 5. Downstream Full-Height & Fast-Scroll Recommendations (Optional Deviations from Raw Windows `iTunes.dll`)

The reference files under `reference/` reproduce Windows iTunes `10.7.0.21` verbatim (including `0x105cdfd0`'s `|x_center - W/2|` sort, fixed `side_z = 60`, unscaled `gap_inset = trunc(0.25 * base_w)`, and linear `0.8 → 0.1` brightness falloff). When deploying Cover Flow in **full-height desktop/web/mobile players** that support rapid multi-album scrollbar scrubbing (`|Δindex| ≥ 3`), three clean, verifiable adjustments eliminate visual artifacts while preserving exact stationary and single-step fidelity:

1. **Exact Per-Cover Hardware Z-Buffer Rule (Preferred for 3D WebGL/OpenGL/D3D9 Renderers — `directly_extracted` + `directly_measured`):**
   - Clear both color and depth buffers each frame (`D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER`).
   - Keep `depthWrite = true` for all covers, and switch `depthFunc` per cover matching `iTunes.dll @ 0x105cd6c3..0x105cd7cb` (verified `2,666 / 2,666` on live D3D9 frames):
     - **Side stacks (`cover.x <= x_left_1` or `cover.x >= x_right_1`):** `depthFunc = ALWAYS` (`D3DCMP_ALWAYS`) — pure outside-in painter's order while populating the depth buffer.
     - **Center transition zone (`x_left_1 < cover.x < x_right_1`):** `depthFunc = LESS` (`D3DCMP_LESS`) — true hardware 3D depth test so closer center covers natively occlude farther tilted covers with zero slicing.
   - Maintain unbounded off-screen `x` positions for every album between `settledIndex` and `selectedIndex` (`±(|rel| - numSide) * (sideStep + outerExtra)`, no `±13` spawn clamping) so large scrollbar scrubs and multi-album jumps stream every intermediate cover smoothly across the viewport.
   - *(Fallback for depth-disabled 2D renderers without a Z-buffer: keep an outgoing previous center cover on top only while `c.z < centerZ - 0.5`, and sort remaining covers outside-in by `|albumIndex - selectedIndex|` descending.)*
2. **Scale-Invariant Side-Cover Perspective (`normalizePerspective`):**
   - On viewports where `avail_h / H` is smaller than iTunes's `0.81` strip or `aspect < 2.2`, derive `sideZWorld` from `planeW` and `gapInset` from `coverW`:
     ```js
     const sideZWorld = (centerZWorld / 0.97) + 0.5 * planeW * Math.sin(Math.PI / 3);
     const sideZUnits = ((sideZWorld - 1.0) * 1000.0) / 19.0;
     const gapInset   = Math.trunc(coverW * 0.118);
     ```
   - **Result:** Preserves original iTunes proportions across arbitrary window sizes (`side ±1` visible width `~59.8%` of `S`, inner edge height `~66.8%`, outer front edge height `97.0%`, outer top delta `+2.5%`, side step `14.0%`, matching `3424×1420` macOS iTunes measurements `59.5% / 67.3% / 98.0% / +0.9% / 14.2%`).
3. **Gentle Outer-Edge Shading (No Trailing Black Slabs on Fast Scrolls):**
   - Keep visible side covers (`alpha >= 0.30`, slots `±1..±6`) vivid and fully opaque (`sRGB = 0.78 + 0.22 * (alpha - 0.30) / 0.70`, `opacity = 1.0`), and apply a smoothstep fade (`t = alpha / 0.30`, `smooth = t*t*(3 - 2*t)`) only across the extreme outer fade zone (`alpha < 0.30`, slots `±6..±9`).
   - **Result:** Eliminates opaque dark/black trailing-side shading during rapid left/right scrolling while keeping a soft edge fade at the extreme left and right viewport boundaries.

---

## 6. Large Libraries (5,000+ Albums), Texture Sharpness & Platform Pitfalls

Real-world deployment across large music libraries (5,000+ albums) and Windows HiDPI displays surfaces four practical engineering requirements beyond the core layout equations:

### 6.1 Eliminating Blank Placeholders on 5,000+ Album Fast Scrolls
- **Never parse audio tags during scrolling:** Original iTunes 10.7 pre-extracts artwork on import into a persistent on-disk binary cache (`Album Artwork\Cache\*.itc2`) and streams GPU uploads within a `50 ms` frame budget (`0x105ce7b0`, `directly_extracted`). Re-reading embedded `ID3v2`/`FLAC`/`MP4` artwork on demand via TagLib/Mutagen guarantees empty placeholders whenever the user scrolls faster than 2–4 covers/sec.
- **Two-tier persistent thumbnail cache (recommended for `PiTunes-Native`, `PiTunes OS`, `NaviGlassPlayer`, and `NaviGlass-Mobile`):**
  1. **Tier 1 — Fast-scroll micro-thumbnails (`64×64` or `96×96` JPEG/WebP):** Pre-generated during scan (or server/IndexedDB cache). At `~3 KB` per album, 5,000 albums occupy only `~15 MB` total and can stay warm in RAM/disk so every scrolling cover immediately displays real artwork instead of blank boxes.
  2. **Tier 2 — Display thumbnails (`320×320` or `400×400`):** Decoded asynchronously from disk/HTTP cache without touching audio files, upgrading covers smoothly as scrolling slows.
- **Bounded LRU GPU texture pool (all engines):**
  - Keep a bounded LRU GPU pool (~80–200 textures depending on VRAM) — never an unbounded `Map` (which causes WebGL/WebView memory growth across 5,000 albums), and never discard a completed decode solely because `selectedIndex` shifted while it was in flight.
  - On GPU backends (D3D9 / OpenGL / WebGL), share **one** texture between the cover quad and its mirrored reflection quad rather than allocating separate CPU-mirrored reflection bitmaps.

### 6.2 Eliminating Pixelated Cover Edges & In-Cover Text Smudging
- **Mipmaps + Anisotropic Filtering (`4×–8×`):** Tilted side covers (`60°–70°`) minify horizontally by `3×–5×`. Single-level textures (`Levels = 1` in D3D9, or `generateMipmaps = false` in Three.js) with plain bilinear filtering (`D3DTEXF_LINEAR` / `THREE.LinearFilter`) skip texel columns and break fine text inside album art into smudged horizontal bands. Enable full mipmap chains (`D3DUSAGE_AUTOGENMIPMAP` + `D3DSAMP_MIPFILTER = D3DTEXF_LINEAR` + `D3DSAMP_MINFILTER = D3DTEXF_ANISOTROPIC`, `D3DSAMP_MAXANISOTROPY = 4..8`; or `tex.generateMipmaps = true`, `tex.minFilter = THREE.LinearMipmapLinearFilter`, `tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy())` in Three.js).
- **Anti-aliased slanted edges:** Use **true 3D hardware vertices** (`D3DFVF_XYZ` + `WORLD`/`VIEW`/`PROJECTION`, not screen-space `D3DFVF_XYZRHW` approximations) and enable **MSAA** (`D3DRS_MULTISAMPLEANTIALIAS = TRUE`, `directly_extracted` from iTunes 10.7) or add a 1-px transparent feather border around non-padded textures to eliminate stair-stepped top/bottom edges.

### 6.3 Native Windows HiDPI, Sharp Overlays & Fast-Scroll Input
- **Qt 5 on Windows HiDPI:** Set `Qt::AA_EnableHighDpiScaling`, **`Qt::AA_UseHighDpiPixmaps`**, and `QGuiApplication::setHighDpiScaleFactorRoundingPolicy(Qt::HighDpiScaleFactorRoundingPolicy::PassThrough)` before constructing `QApplication`, and embed a Windows `<dpiAwareness>PerMonitorV2</dpiAwareness>` manifest in `.rc`. Without `AA_UseHighDpiPixmaps` and `PassThrough`, 2× vector icons get downscaled to 1× and fractional (`125%`/`150%`) displays blur text.
- **D3D9 UI/caption overlay compositing:** Any 1:1 screen-aligned UI/caption texture composited on a D3D9 surface must use **`D3DTEXF_POINT`** (not `D3DTEXF_LINEAR`) with integer-snapped pixel coordinates so glyphs and icons never soften.
- **Windows Precision Touchpad fast-scroll axis locking:** Lock the scroll gesture axis (`horizontal` vs `vertical`) on the **first non-zero wheel packet regardless of magnitude** (do not gate axis locking on `|angleDelta| < 120`, because fast flicks exceed `120` and interleaved `WM_MOUSEHWHEEL`/`WM_MOUSEWHEEL` messages have opposite signs, causing left-right-left jumps). Avoid forwarding both `WM_MOUSE*WHEEL` and `WM_POINTER*WHEEL`/`WM_GESTURE` simultaneously.
- **Large-library fast-scroll spawn rebase:** When `|selectedIndex - settledIndex|` exceeds the active streaming cap (e.g. > 64 albums) or scroll direction reverses mid-flight, rebase off-screen spawn anchors from `round(visualPosition)` instead of a stale `settledIndex` so entering covers never spawn on the wrong side of the viewport.

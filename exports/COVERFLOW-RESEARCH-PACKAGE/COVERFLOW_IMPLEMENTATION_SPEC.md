# Apple iTunes 10.7 Cover Flow — Standalone Engineering & Mathematical Implementation Specification

> **Purpose:** Self-contained, platform-independent engineering blueprint for independently reconstructing original **Apple iTunes 10.7.0.21 Cover Flow** in **PiTunes**, **PiTunes-Native (C++/Qt)**, **NaviGlassPlayer (JS/Three.js)**, **NaviGlass-Mobile (Android WebView/Three.js)**, or any 2D/3D engine — with zero reliance on prior research logs or Direct3D 9.
>
> **Verification Summary (`directly_extracted` from `iTunes.dll` v`10.7.0.21` + `directly_measured` across 1,275 live hardware Direct3D 9Ex GPU frames):**
> - Projection & View matrices (`1129×400`, `809×400`, `1009×400`): max error **`≤ 5.23 × 10⁻⁷`** (float32 machine limit)
> - Stationary 17-cover (`-8..+8`) 4-corner projected screen RMSE across all 3 aspect ratios: **`0.000078 – 0.000114 px`** (`0.000000°`)
> - Live dual-rate animation verification: angle decay `r_θ = 0.46634` (`0.4^x`) predicts live depth decay `r_z = 0.74309` (`0.7^x`) with **`diff = 0.00000`** (`Z RMSE = 0.0103 z_units`)
> - Per-cover hardware Z-buffer (`D3DRS_ZFUNC`): **`2,666 / 2,666` (`100.0%`)** exact match across 171 live animated GPU frames
> - Cross-language Python vs JavaScript reference diff: **`0.000e+00`**

---

## 1. Exact Constants Table (With Evidence Provenance)

| Constant | Exact Value | Evidence Class | Source |
|---|---|---|---|
| `FOV_Y` (vertical FOV) | **`50.0°`** (`-0.8726646304130554 rad` LH with `up=(0,-1,0)`) | `directly_extracted` + `directly_measured` | `iTunes.dll @ 0x10077b34` + live `SetTransform(PROJECTION)` |
| `NEAR_PLANE` / `FAR_PLANE` | **`0.9999989867210388`** (`≈ 1.0`) / **`20.0`** | `directly_extracted` + `directly_measured` | `0x10077b11` + live `SetTransform(PROJECTION)` |
| `Z_MAX` / `Z_RANGE` | **`1000.0`** / **`19.0`** (`z_w = 1 + 19*z/1000`) | `directly_extracted` + `directly_measured` | `0x105cce91`, `0x10076c30` |
| `CAMERA_EYE_Y_OFFSET_PCT` | **`12%` above vertical center** (`eye_y = 0.38 * H`, `y_w ≈ +0.2425`) | `directly_extracted` + `directly_measured` | `[edi+0x718]=12` + live `SetTransform(VIEW)` |
| `CAMERA_PITCH` | **`0.0°` (strictly level)** (`at_y = eye_y`, `eye_z_w = 0`, `at_z_w = 1`) | `directly_extracted` + `directly_measured` | `[edi+0x71c]=0` + live `SetTransform(VIEW)` |
| `COVER_HEIGHT_RATIO` | Windowed **`2/3`**, Fullscreen **`19/30`** of `avail_h` | `directly_extracted` + `directly_measured` | `0x105c80d6..0x105c8104` |
| `WINDOWED_CHROME_RESERVE` | **`76 px`** settled (`avail_h = H - 76` at `H=400`, 100% DPI) | `directly_measured` | Live D3D9 frames at `1129×400`, `809×400`, `1009×400` |
| `VISIBLE_SIDE_COVERS` | **`8` per side** (`±1..±8`; optionally expandable up to `24` on ultrawide) | `directly_extracted` + `directly_measured` | `[edi+0x6e4]=8` |
| `OUTER_FADE_COVERS` | **`5` per side** (`±9..±13`, settled active window = **`27`**) | `directly_extracted` | `[edi+0x6e8]=5`, `[edi+0x6ec]=27` |
| `SIDE_ANGLE_DEG` | **`±60.0°`** around cover's vertical centerline | `directly_extracted` + `directly_measured` | `[edi+0x700]=60` + live `SetTransform(WORLD)` |
| `CENTER_Z` / `SIDE_Z` | **`30`** (`z_w = 1.57`) / **`60`** (`z_w = 2.14`) | `directly_extracted` + `directly_measured` | `[edi+0x70c]=30`, `[edi+0x708]=60` |
| `GAP_INSET` | **`floor(0.25 * base_w)`** (unscaled `base_w`, **NOT** `cover_w`!) | `directly_extracted` + `directly_measured` | `0x105c821b` + live D3D9 (`0.00008 px` RMSE) |
| `SIDE_OVERLAP` | Music **`floor(6 * cover_w / 7)`**; Portrait **`floor(3 * cover_w / 4)`** | `directly_extracted` + `directly_measured` | `0x105c823d..0x105c8279` |
| `OUTER_EXTRA_STEP` | **`floor(overlap / 4)`** per slot beyond `±8` (unbounded for fast scroll) | `directly_extracted` | `0x105c82e6`, `0x105c8560` |
| `COVER_OPACITY` | `1.0` center → `0.8` at `±1` → `0.1` at `±8` → `0.0` at `±9` (piecewise linear in `x`) | `directly_extracted` | `0x105c8780` |
| `REFLECTION_GEOMETRY` | Mirrored bottom quad, **`0 px` gap**, **`100%` height**, linear Gouraud **`0.40α → 0.05α`** | `directly_extracted` | `0x105cde04..0x105cdfbb` |
| `PER_COVER_DEPTH_FUNC` | **`D3DCMP_LESS`** in center zone (`x_l1 < x < x_r1`); **`D3DCMP_ALWAYS`** on side stacks | `directly_extracted` + `directly_measured` | `0x105cd6c3..0x105cd7cb` + `2,666/2,666` live GPU calls |
| `ANIM_TIMER_INTERVAL` | **`0.017 s`** (`~58.82 Hz`), idle zero-draw when settled | `directly_extracted` | `0x105cc301` |
| `ANIM_DT_EMA` | `dt_0 = 0.033 s`, then `dt_s = (7 * dt_s + dt_raw) / 8` | `directly_extracted` | `0x105c9f2a..0x105c9f5d` |
| `ANIM_ANGLE_DECAY` | **`0.4 ^ (15.0 * dt_s)`** ALWAYS (τ_θ ≈ 72.8 ms) | `directly_extracted` + `directly_measured` | `0x105c9bba..0x105c9c4e` + live `r_θ = 0.4663` |
| `ANIM_POS_DEPTH_DECAY` | **`0.7 ^ (15.0 * dt_s)`** if `|x - x_t| > 5 px` (τ ≈ 186.9 ms), else **`0.4 ^ (15.0 * dt_s)`** | `directly_extracted` + `directly_measured` | `0x105c9bf1..0x105c9c84` + live `r_z = 0.7431` |
| `ANIM_SETTLE_SNAP` | Snap when `|Δangle| ≤ 0.5`, `|Δx| ≤ 0.5`, and `|Δz| ≤ 0.5` | `directly_extracted` | `0x105c9c9a..0x105c9d0b` |
| `RENDER_BUDGET` | `68 tris/frame` (17 covers × 2 quads × 2 tris), zero shaders/RTT, `400×400` bilinear textures, `50 ms` prep cap | `directly_extracted` + `directly_measured` | Live D3D9 trace + `0x105ce200` |

---

## 2. Exact Layout & Geometry Algorithm

Given viewport `(W, H)` and available height `avail_h` (for windowed iTunes chrome at 100% DPI, `avail_h = H - 76`):

```python
base_h = (int(avail_h) * 19) // 30 if fullscreen else (int(avail_h) * 2) // 3
base_w = (base_h * 2) // 3 if portrait else base_h

cover_w = base_w * (W / H)          # aspect-compensated pixel width (renders 1:1 square on screen!)
cover_h = float(base_h)
w_int = int(cover_w)
half_w = w_int // 2

gap_inset = int(base_w * 0.25)      # Raw Windows iTunes 10.7 uses unscaled base_w
overlap = int(cover_w * 3.0) // 4 if portrait else int(cover_w * 6.0) // 7
step = w_int - overlap              # ~= cover_w / 7 in music mode
outer_extra = overlap // 4

center_x = int(W * 0.5)
baseline_y = (int(avail_h) // 10) - ((int(avail_h) - base_h) // 2) + int(avail_h)
y_top = baseline_y - cover_h - (cover_h / 3.0)
```

For any album offset `rel = album_index - selected_index` (**unbounded** for all `|rel| > numSide` during fast scrolls):

- **`rel == 0` (center):** `angle = 0°`, `x_left = center_x - half_w`, `z = 30`
- **`-numSide <= rel < 0` (left stack, `k = -rel`):** `angle = +60°`, `x_left = center_x - half_w + gap_inset - w_int - (k - 1) * step`, `z = side_z`
- **`0 < rel <= numSide` (right stack, `k = rel`):** `angle = -60°`, `x_left = center_x - half_w - gap_inset + w_int + (k - 1) * step`, `z = side_z`
- **`|rel| > numSide` (outer fade & off-screen stream, `m = |rel| - numSide`):** continues linearly outward by `step + outer_extra` per cover at `±60°`, `z = side_z` (never clamped at `±13`!)

---

## 3. Camera, Projection & Engine-Specific World Mapping

### 3.1 Original Left-Handed Direct3D 9 Pipeline
- Pixel-to-world mapping:
  - `x_w = ((x_px - 0.5) / W) * 2 - 1`
  - `y_w = 1 - ((y_px - 0.5) / H) * 2`
  - `z_w = 1 + 19 * (z / 1000)`
- View: `LookAtLH(eye=(x_w(0.5*W), y_w(0.38*H), 0), at=(x_w(0.5*W), y_w(0.38*H), 1), up=(0, -1, 0))`
- Projection: `PerspectiveFovLH(fovy=-50°, aspect=W/H, near=0.999999, far=20.0)`
- Cover World Pivot: `T(-px, -py, -pz) · RotY_LH(-angle_rad) · T(+px, +py, +pz)` around `(x_left + cover_w/2, y_top + cover_h, z_cover)`.

### 3.2 Direct Conversion to Three.js / WebGL / OpenGL (Right-Handed)
Algebraically identical to D3D9 LH (`< 1e-5 px` across all viewports and covers):
```js
const aspect = W / H;
const camera = new THREE.PerspectiveCamera(50.0, aspect, 0.999999, 20.0);
const eyeX = ((0.5 * W - 0.5) / W) * 2.0 - 1.0;
const eyeY = 1.0 - 2.0 * ((0.38 * H - 0.5) / H);     // ~ +0.2425
camera.position.set(eyeX, eyeY, 0);
camera.lookAt(eyeX, eyeY, -1.0);                     // strictly 0° pitch -> vertical edges!

const planeW = (2.0 * cover_w) / W;                  // equals (2 * base_w) / H
const planeH = (2.0 * cover_h) / H;                  // PlaneGeometry(planeW, planeH) -> 1:1 square on screen
const xCenterPx = x_left + cover_w * 0.5;
const yCenterPx = y_top + cover_h * 0.5;

meshGroup.position.set(
  ((xCenterPx - 0.5) / W) * 2.0 - 1.0,
  1.0 - ((yCenterPx - 0.5) / H) * 2.0,
  -(1.0 + 19.0 * (z_units / 1000.0))                 // center = -1.57, raw side = -2.14
);
meshGroup.rotation.y = (angle_deg * Math.PI) / 180.0; // +60° left stack, -60° right stack
```

---

## 4. Opacity, Reflection, Draw Order & Hardware Z-Buffer

1. **Continuous Opacity `alpha(x_left)`:** Piecewise-linear function of animated `x_left`:
   - `x_center` → `1.0`, `x_±1` → `0.8`, `x_±8` → `0.1` (`0.8 / 8`), `x_±9` and beyond → `0.0` (culled).
2. **Draw Ordering & Per-Cover Hardware Z-Buffer (`iTunes.dll @ 0x105cd6c3..0x105cd7cb`):**
   - Clear both color and depth buffers every frame (`D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER`).
   - Sort visible covers (`alpha > 0`) **outside-in** by descending `|(x_left + half_w) - W/2|`.
   - For each cover (drawing its cover quad and coplanar reflection quad together):
     - **Side stacks (`cover.x <= x_left_1` or `cover.x >= x_right_1`):** `depthFunc = ALWAYS`, `depthWrite = true` (outside-in painter's order while filling the Z-buffer).
     - **Center transition zone (`x_left_1 < cover.x < x_right_1`):** `depthFunc = LESS`, `depthWrite = true` (true hardware 3D depth occlusion so closer covers natively occlude farther tilted covers with zero slicing).
3. **Mirrored Reflection Quad:** Draw directly beneath each cover (`gap = 0`, `height = 100%`, vertically flipped UVs) sharing the exact same world matrix. Multiply vertex brightness/alpha linearly from **`0.40 * alpha`** at the seam edge to **`0.05 * alpha`** at the far bottom edge (opaque RGB darkening on black backgrounds prevents semi-transparent ghosting).

---

## 5. Dual-Rate Frame-Rate-Independent Animation & Unbounded Fast-Scroll Streaming

- **Unbounded Streaming (`iTunes.dll @ 0x105c9930`, `0x105c9a10`, `0x105ce880`):**
  - Keep `settledIndex` anchored at the last settled album until the animation finishes settling (never mid-flight).
  - Lazily spawn any cover entering a jump/scrub path at its **true unbounded** slot `slotTargets(i - settledIndex)` (never clamped to `±13`!), and retarget all active covers in-place to their true unbounded `slotTargets(i - selectedIndex)`.
  - Once all covers settle, update `settledIndex = selectedIndex`, prune off-window covers back to `O(2 * maxWindowRadius + 1)`, and stop rendering (`0` draw calls when idle).
- **Per-Frame Update (`dt_raw` in seconds; native timer = `17 ms`):**
```python
if first_frame_of_move:
    dt_smooth = 0.033
else:
    dt_smooth = (7.0 * dt_smooth + dt_raw) * 0.125

t = 15.0 * dt_smooth
decay_angle = 0.4 ** t          # rotation ALWAYS flips snappily (tau ~= 72.8 ms)
decay_far   = 0.7 ** t          # spatial glide (tau ~= 186.9 ms)
decay_near  = 0.4 ** t          # crisp final snap within 5 px

for cover in active_covers:
    d_xz = decay_near if abs(cover.x - cover.target_x) <= 5.0 else decay_far
    cover.angle = cover.angle * decay_angle + cover.target_angle * (1.0 - decay_angle)
    cover.x     = cover.x     * d_xz        + cover.target_x     * (1.0 - d_xz)
    cover.z     = cover.z     * d_xz        + cover.target_z     * (1.0 - d_xz)

    if abs(cover.angle - cover.target_angle) <= 0.5 and \
       abs(cover.x     - cover.target_x)     <= 0.5 and \
       abs(cover.z     - cover.target_z)     <= 0.5:
        cover.angle, cover.x, cover.z = cover.target_angle, cover.target_x, cover.target_z
```

---

## 6. Optional Full-Height Downstream Adjustments (PiTunes, PiTunes-Native, NaviGlassPlayer, NaviGlass-Mobile)

When deploying in full-height desktop/web/mobile players (`aspect < 2.2` or smaller `avail_h / H` than iTunes's wide top strip), enable `normalizePerspective = true` (implemented in all three clean-room references under `reference/`):
```js
const sideZWorld = (centerZWorld / 0.97) + 0.5 * planeW * Math.sin(Math.PI / 3);
const sideZUnits = ((sideZWorld - 1.0) * 1000.0) / 19.0;
const gapInset   = Math.trunc(coverW * 0.118);
```
This preserves original iTunes wide-strip proportions (`side ±1` visible width `~59.8%` of `S`, outer front edge height `97.0%`, side step `14.0%`) across arbitrary aspect ratios, and automatically expands `numSide` up to `24` per side on ultrawide monitors while keeping the exact fade band at the outer edges. See [docs/INTEGRATION_GUIDE.md](../docs/INTEGRATION_GUIDE.md) for engine-specific notes for **PiTunes**, **PiTunes-Native**, **NaviGlassPlayer**, and **NaviGlass-Mobile**.

---

## 7. Large-Library Artwork Caching (5,000+ Albums), Texture Quality & Native Windows Notes

- **Persistent two-tier thumbnail cache (no blank fast-scroll covers):** Original iTunes 10.7 pre-extracts artwork on import into persistent on-disk cache files (`.itc2`) and budgets GPU uploads to `<= 50 ms/frame` (`0x105ce7b0`, `directly_extracted`), never parsing audio tags during scrolling. Downstream players targeting 5,000+ albums should pre-generate **Tier-1 micro-thumbnails (`64×64`–`96×96`, ~15 MB total for 5,000 albums)** for instant fast-scroll display plus **Tier-2 display thumbnails (`320×320`–`400×400`)** served from disk/HTTP cache into a **bounded LRU GPU texture pool** (sharing one texture between cover and reflection).
- **Sharp tilted edges & in-cover text:** Generate **mipmaps + `4×–8×` anisotropic filtering** on cover textures (eliminates horizontal text smudging/shimmer on 60°–70° foreshortened covers), prefer true 3D `D3DFVF_XYZ` matrices over screen-space `XYZRHW`, and enable **MSAA** (`D3DRS_MULTISAMPLEANTIALIAS = TRUE` in iTunes 10.7) or 1-px transparent texture borders so slanted edges do not stair-step.
- **Native Windows Qt/D3D9 checklist:** Enable `Qt::AA_EnableHighDpiScaling`, `Qt::AA_UseHighDpiPixmaps`, `PassThrough` DPI rounding, and a `PerMonitorV2` manifest; use `D3DTEXF_POINT` for 1:1 UI/caption overlay textures; lock Precision Touchpad wheel axis on the first non-zero packet regardless of `|angleDelta| >= 120`; and rebase off-screen cover spawn anchors from `round(visualPosition)` when scrolling beyond 64 albums or reversing mid-flight.

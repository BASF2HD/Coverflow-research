# Rendering Efficiency Analysis (Modern & Legacy Intel GMA 950 / Atom N280 Principles)

**Evidence source:** `directly_extracted` from `iTunes.dll` v`10.7.0.21` (`0x10076b10..0x100788d4`, `0x105ce030..0x105ce879`).

## Why Original iTunes 10.7 Runs Effortlessly on Legacy Hardware (Intel Atom N280 / GMA 950)

1. **Zero-Work Idle State (`0x105ca0f0` / `0x105ce200`):** Cover Flow only invokes its D3D9 draw pass when the animation queue is non-empty or a window repaint/resize occurs. Stationary CPU & GPU usage drops to effectively **0%**.
2. **Fixed-Function Hardware Pipeline (Zero Shaders):** Uses pure fixed-function `IDirect3DDevice9` / `IDirect3DDevice9Ex` (`D3DRS_LIGHTING = FALSE`, `D3DRS_CULLMODE = NONE`, `FVF = XYZ | DIFFUSE | TEX1`), avoiding programmable pixel/vertex shader overhead on GMA 950's software vertex shader emulation.
3. **Minimal Geometry — 2 Triangles per Cover + 2 Triangles per Reflection:** At most ~17 visible covers (`±8` side + center) = **~34 quads = 68 triangles total per frame** (or up to 27 slots during fast scrolling = 108 triangles).
4. **Zero Offscreen Render Targets / Zero Post-Processing:** Reflections are drawn directly in the single main pass as a mirrored 4-vertex quad with hardware Gouraud per-vertex color/alpha gradient (`0.40` → `0.05`), avoiding FBO switches, blur passes, or extra full-screen fillrate cost.
5. **Opaque Vertex-Darkening on Black Background (`0x105cdd60`, `0x105cdf27`):** On black background, covers and reflections darken vertex RGB directly (`alpha = 1.0`, no alpha blending needed for opaque covers), eliminating blending read-modify-write bandwidth on low-memory-bandwidth GPUs like GMA 950.
6. **Time-Budgeted Async Artwork Texture Loading (`0x105ce7b0`):** Texture preparation during rendering checks `QueryPerformanceCounter` / `timeGetTime` against a **`0.05 s` (50 ms) frame budget**; once exceeded, remaining off-cache covers defer texture upload to subsequent frames instead of stalling the animation loop!
7. **Direct3D 9Ex Support (`0x10076b40` / `0x10078778`):** Prefers `Direct3DCreate9Ex` with `D3DUSAGE_DYNAMIC | D3DUSAGE_WRITEONLY` in `D3DPOOL_DEFAULT` (avoiding redundant system-memory managed copies under WDDM/Vista/Win7+), gracefully falling back to `Direct3DCreate9` + `D3DPOOL_MANAGED` on XP.

## Reusable Principles for `PiTunes-Native` (Qt/C++), `PiTunes OS`, `NaviGlassPlayer` (Three.js), & `NaviGlass-Mobile` (Android WebView)

- **Render on-demand only:** Stop `requestAnimationFrame` / Qt repaint timer as soon as `CoverFlowAnimator.step()` returns `false`.
- **Minimal geometry & single shared texture:** Render at most 17–21 active quads (outside-in sorted, `|rel| <= 9`), each with 1 cover quad + 1 mirrored reflection quad sharing the **same** GPU texture with flipped V coordinates and vertex-color gradient (`0.40 -> 0.05`) instead of render-to-texture reflections, CSS/WebGL blur filters, or duplicate CPU-rendered reflection bitmaps.
- **5,000+ album fast-scroll artwork pipeline (why iTunes 10.7 never flashes blank covers):**
  - Original iTunes 10.7 never opens audio files (`MP3`/`FLAC`/`M4A`) or parses tags during Cover Flow scrolling. On import it extracts and pre-scales artwork **once** into a persistent on-disk binary cache (`Album Artwork\Cache\*.itc2`), then streams textures into GPU memory within the `50 ms` per-frame budget (`0x105ce7b0`).
  - Downstream apps with 5,000+ albums should pre-generate a **two-tier persistent disk thumbnail cache** during library scan (or server/browser cache):
    1. **Fast-scroll micro-thumbnails (`64×64` or `96×96` JPEG/WebP):** `5,000 × ~3 KB ≈ 15 MB` total — fits easily in RAM/LRU so real album art is shown instantaneously while scrubbing at maximum speed.
    2. **Display thumbnails (`320×320` or `400×400`):** Loaded asynchronously from disk/HTTP cache without re-parsing audio tags, upgrading covers cleanly as velocity drops, backed by a **bounded LRU GPU texture pool** (never an unbounded `Map` that grows across 5,000 albums, and never discarding already-decoded bitmaps just because the viewport window moved one slot).
- **Tilted cover edge & in-cover text sharpness:**
  - Use **true 3D hardware-transformed geometry** (`D3DFVF_XYZ` + `WORLD`/`VIEW`/`PROJECTION` matrices in D3D9, or standard 3D meshes in OpenGL/WebGL) rather than pre-transformed 2D screen-space quads (`D3DFVF_XYZRHW`), and enable **mipmaps + anisotropic filtering (`4×–8×`)** so 60°–70° foreshortened covers never smear or band small text inside artwork.
  - Enable **MSAA** (iTunes 10.7 sets `D3DRS_MULTISAMPLEANTIALIAS = TRUE`, `directly_extracted`) or add a 1-px transparent border inside cover textures so slanted top/bottom cover edges remain smooth instead of stair-stepped.
  - For 1:1 screen-space UI/caption overlays composited on a 3D surface, use **point/nearest sampling (`D3DTEXF_POINT`)** on integer-snapped physical pixels rather than bilinear filtering (`D3DTEXF_LINEAR`).

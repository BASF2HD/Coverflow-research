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

## Reusable Principles for `PiTunes-Native` (Qt/C++), `NaviGlassPlayer` (Three.js), & `NaviGlass-Mobile` (Android WebView)

- Render on-demand only (stop `requestAnimationFrame` / Qt repaint timer as soon as `CoverFlowAnimator.step()` returns `false`).
- Render at most 17–21 active quads (outside-in sorted, `|rel| <= 9`), each with 1 cover quad + 1 mirrored reflection quad using vertex-color gradient (`0.40 -> 0.05`) instead of render-to-texture reflections or CSS/WebGL blur filters.
- Pre-scale cover textures to power-of-two / capped resolution (e.g., `256×256` or `512×512`) and budget texture uploads per frame so rapid scrolling never hitches.

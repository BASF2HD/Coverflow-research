# CoverFlow-Research — Technical Research Plan

## Objective

Independently reconstruct the geometry, perspective projection, camera model, reflections, animation mathematics, input responsiveness, and rendering architecture of **Apple iTunes 10.7.0.21** Cover Flow on Windows, backed by direct static and runtime evidence.

## Research Phases

### Phase 1 — Discovery & Rendering Engine Identification (Complete — Static)
1. Locate installed iTunes 10.7 binaries, Apple Application Support DLLs, and registry configuration.
2. Record PE headers, architectures, versions, imports, exports, and SHA-256 hashes.
3. Identify Cover Flow classes (`CoverFlowView`, `CoverFlowViewController`, `CoverFlowViewSavedState`) and native Direct3D 9 / 9Ex rendering subsystem (`iTunesThreeDWindow`, `0x10076900..0x10078000`) inside 32-bit `iTunes.dll`.

### Phase 2 — Tool Setup & Static Disassembly
1. Create an isolated project Python `.venv` with `capstone`, `numpy`, `scipy`, `opencv-python`, `matplotlib`, and `sympy`.
2. Obtain official 32-bit Windows `apitrace` (matching x86 `iTunes.exe`/`iTunes.dll`) into `private-research/tools/`.
3. Disassemble `CoverFlowView` (`0x105c7000..0x105d4900`) and `iTunesThreeDWindow` D3D9 helpers (`0x10076900..0x10078000`) to extract:
   - Exact Direct3D 9 / 9Ex device setup, multisampling, render states, sampler states, depth buffer, and alpha blending.
   - Camera, projection matrix, FOV, near/far planes, and aspect-ratio handling.
   - Per-cover transform formulas `X(d), Y(d), Z(d), rotY(d), scale(d), alpha(d)`.
   - Reflection geometry, mirroring transform, vertical offset, and opacity gradient.
   - Animation state machine, timing source, velocity/acceleration/easing equations, and settling thresholds.

### Phase 3 — Runtime Graphics Tracing & Controlled Synthetic Capture
1. Load the 25-album synthetic fiducial test library (`private-research/test-library/`) into a separate temporary iTunes library (via Shift+Launch → Create Library).
2. Capture live 32-bit `apitrace` Direct3D 9 traces across:
   - Song list / album list vs. stationary Cover Flow vs. animated Cover Flow vs. fullscreen Cover Flow.
   - Single-step right/left, multi-album jumps, rapid consecutive inputs, direction reversals, mouse wheel, slider scrubbing, window resizes, and varying aspect ratios.
3. Extract exact D3D9 API call streams, vertex/index buffers, texture coordinates, transformation matrices, viewports, render states, and draw-call ordering; cross-verify 1-to-1 against Phase 2 static disassembly.
4. Capture **uninstrumented** high-FPS recordings of animations (without `apitrace` overhead) for exact timing and trajectory validation via OpenCV fiducial tracking.

### Phase 4 — Mathematical Specification & Structured Data Export
1. Synthesize a platform-independent specification (`docs/GEOMETRY_SPECIFICATION.md`, `CAMERA_AND_PROJECTION.md`, `REFLECTION_SPECIFICATION.md`, `ANIMATION_SPECIFICATION.md`, `RENDERING_EFFICIENCY.md`).
2. Export structured JSON/CSV datasets under `data/` with provenance, confidence, and uncertainty metadata.

### Phase 5 — Independent Clean-Room Reference Implementations & Validation
1. Implement equivalent standalone mathematical references in Python, JavaScript, and C++ (`reference/python/`, `reference/javascript/`, `reference/cpp/`) with shared cross-language numerical unit tests (`tests/`).
2. Build a minimal research verification viewer (`demo/`) supporting synthetic covers, frame-stepping, parameter inspection, and reference overlay comparison.
3. Quantitatively validate against held-out iTunes 10.7 captures (pixel RMSE, corner coordinate errors, reflection alignment, animation trajectory & timing errors) in `docs/VALIDATION_REPORT.md`.
4. Package `exports/COVERFLOW-RESEARCH-PACKAGE/` and standalone `exports/COVERFLOW_IMPLEMENTATION_SPEC.md`.

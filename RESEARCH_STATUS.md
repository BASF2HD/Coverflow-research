# RESEARCH_STATUS.md — CoverFlow-Research Progress Ledger

**Last Updated:** 2026-12-07  
**Status:** **COMPLETE & QUANTITATIVELY VERIFIED**

## Milestones Completed

- [x] **Phase 1 — Discovery & Environment Audit:** Inventoried 231 iTunes `10.7.0.21` (32-bit x86) binaries with SHA-256 hashes ([data/itunes-installation-inventory.json](data/itunes-installation-inventory.json)), audited Windows D3D9–12 / Vulkan 1.4 capture capabilities ([data/host-gpu-and-apis.json](data/host-gpu-and-apis.json)), and confirmed **Direct3D 9 / Direct3D 9Ex** fixed-function rendering (`FVF = 0x142`, zero shaders) via live loaded 32-bit DLLs.
- [x] **Phase 2 — Static Binary Reverse Engineering (`iTunes.dll`):** Disassembled `iTunesThreeDWindow` (`0x10076900..0x10079600`), `CoverFlowView` (`0x105c7000..0x105d4900`), and statically linked D3DX9 matrix math (`0x109ee560..0x109ef920`). Extracted exact camera, projection, 5-zone layout, reflection Gouraud fade, dual-rate exponential animation, per-cover `D3DRS_ZFUNC` depth rules, and unbounded fast-scroll streaming mechanics.
- [x] **Phase 3 — Synthetic 120+ Album Calibration Library & Live GPU Capture:** Generated 120 high-contrast 3-digit fiducial albums (`145` total synthetic tracks imported into isolated `CoverFlow-Test` library without touching any personal music library). Captured **1,275 live rendered Direct3D 9Ex GPU frames** via 32-bit `apitrace` across 3 aspect ratios (`1129×400`, `809×400`, `1009×400`) and 171 mid-flight animated fast-carousel frames; validated D3D9Ex → Vulkan translation via isolated 32-bit **DXVK 3.2** (`VK_FORMAT_B8G8R8A8_UNORM`, `1129×400`, 3 swapchain images).
- [x] **Phase 4 — Live GPU Cross-Verification & Subtlety Resolution:**
  - Uncovered and verified `gap_inset = trunc(0.25 * base_w)` (unscaled `base_w`) and settled `avail_h = H - 76 px` → reduced stationary 17-cover (`-8..+8`) 4-corner projected screen RMSE to **`0.000078–0.000114 px`** (`0.000000°`) across ALL THREE aspect ratios.
  - Uncovered and verified **dual-rate exponential animation** (`0.4^(15·dt)` rotation always vs `0.7^(15·dt)` spatial X/Z glide > 5px → `0.4^(15·dt)` ≤ 5px) → live GPU Z decay `0.74309` matched `0.7^x` prediction `0.74309` to **`diff = 0.00000`** (`Z RMSE = 0.0103 z_units`, angle fit RMSE `0.0077°`).
  - Uncovered and verified **per-cover hardware `D3DRS_ZFUNC` switching** (`D3DCMP_LESS` in center zone `x_l1 < x < x_r1`, `D3DCMP_ALWAYS` on side stacks) → **`2,666 / 2,666` (`100.0%`)** exact match across 171 live animated GPU frames.
  - Uncovered and verified **unbounded all-albums fast-scroll streaming** (`settledIndex` held during flight, no `±13` off-screen spawn clumping).
- [x] **Phase 5 — Clean-Room References, Interactive Viewer & Portable Export Package:**
  - Independent zero-dependency references: [coverflow_model.py](reference/python/coverflow_model.py), [coverflow_model.js](reference/javascript/coverflow_model.js), [coverflow_model.hpp](reference/cpp/coverflow_model.hpp) — verified `0.000e+00` cross-language diff ([verify_cross_language.py](tests/verify_cross_language.py)).
  - Standalone interactive research viewer: [demo/index.html](demo/index.html) and public GitHub Pages site: [index.html](index.html).
  - Full validation report + 4 scientific plots: [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md), [docs/validation_plots/](docs/validation_plots/).
  - Standalone export specification & portable package: [exports/COVERFLOW_IMPLEMENTATION_SPEC.md](exports/COVERFLOW_IMPLEMENTATION_SPEC.md) and [exports/COVERFLOW-RESEARCH-PACKAGE/](exports/COVERFLOW-RESEARCH-PACKAGE/).

# Static Binary Analysis — Apple iTunes 10.7.0.21 (`iTunes.dll`)

**Target binary:** `C:\Program Files (x86)\iTunes\iTunes.dll` (v`10.7.0.21`, 32-bit x86 PE32, `ImageBase = 0x10000000`, `21,131,152` bytes).  
**Scope:** Strictly Cover Flow UI geometry, camera/projection, reflection, animation, and Direct3D 9 / 9Ex rendering code. No DRM, authentication, licensing, or personal data analyzed. No proprietary Apple code copied into any reference implementation.

## 1. Confirmed Code Architecture Inside `iTunes.dll`

| Subsystem | Address Range | Key Classes / Functions | Evidence |
|---|---|---|---|
| **Native 3D Direct3D 9 / 9Ex Window & Device Wrapper (`iTunesThreeDWindow`)** | `0x10076900`–`0x10079600` | `0x10076b10` (`LoadLibraryW(L"D3D9.DLL")`, `Direct3DCreate9Ex` → `Direct3DCreate9`), `0x10076c30` (`z_world`), `0x10077670` (`SetTransform(VIEW)`), `0x10077850` (`BeginFrame`), `0x10077ac0` (`SetTransform(PROJECTION)`), `0x10077c80` (`SetCamera`), `0x10077cd0` (`EndScene`/`Present`), `0x10077d70` (`SetTransform(WORLD)`), `0x10078090` (`DrawQuad`) | `directly_extracted` |
| **Cover Flow Layout & Math Functions** | `0x105c7ea0`–`0x105c8ca7` | `0x105c7ea0` (layout init), `0x105c8360`/`0x105c83a0` (zone & local index), `0x105c8420`/`0x105c8490` (Y-rotation angle), `0x105c84f0` (Z depth), `0x105c8560`/`0x105c86f0` (X position), `0x105c8780` (continuous piecewise-linear opacity vs X) | `directly_extracted` |
| **Cover Flow Animation Engine** | `0x105c9930`–`0x105ca133`, `0x105cc301`, `0x105d10e0`, `0x105d1e90` | `0x105c9a10` (recompute targets), `0x105c9b80` (two-regime exponential damping), `0x105c9d80` (command queue), `0x105c9ec0` (8-sample `dt_smooth` & command step), `0x105d1e90` (in-flight target retargeting) | `directly_extracted` |
| **Cover Flow Cover + Reflection Rendering** | `0x105cd5d0`–`0x105ce4b0` | `0x105cd5d0` (camera setup, world pivot transform, main cover quad, mirrored reflection quad), `0x105cdfd0`/`0x105ce030` (outside-in `qsort` draw order), `0x105ce200` (frame render pass & color-ID picking) | `directly_extracted` |
| **Cover Flow UI Classes & Input Handlers** | `0x105ccb80`–`0x105d48f0` | `CoverFlowView` (vftable `0x1111dda4`, inherits `IT3DHelperView`), `CoverFlowViewController` (`0x1111e18c`), `CoverFlowViewSavedState` (`0x1111e3d4`), mouse/wheel/keyboard handlers (`0x105d2120`, `0x105d2c00`, `0x105d2df0`, `0x105d2e70`) | `directly_extracted` |
| **Statically Linked D3DX9 Matrix Library** | `0x109ee560`–`0x109ef900` | `0x109ee574` (`D3DXMatrixMultiply`), `0x109eef05` (`D3DXMatrixTranslation`), `0x109eef89`/`0x109ef02b`/`0x109ef0ce` (`RotationX/Y/Z`), `0x109ef616` (`D3DXMatrixLookAtLH`), `0x109ef76e` (`D3DXMatrixPerspectiveFovLH`) | `directly_extracted` |
| **Music Visualizer (Excluded)** | `0x106b8000`–`0x106f7000` | `IRenderer` (`0x1112b594`), `RendererD3D` (`0x1112b634`), `MagnetosphereVisualizer`, `TForceVisualizer` — confirmed separate from Cover Flow | `directly_extracted` |

## 2. Notable Architectural Discovery: GPU Color-ID Picking

In `0x105ce200` (when called with a hit-test point) and `0x105cd645..0x105cd692`, iTunes encodes each cover's `(index + 1)` into a 21-bit RGB color (7 bits per R/G/B channel), renders untextured solid cover quads without reflections (`EndScene` without `Present`), and reads back the single backbuffer pixel via `GetBackBuffer` + `LockRect` (`0x100770b0`) to achieve exact 3D perspective mouse hit-testing!

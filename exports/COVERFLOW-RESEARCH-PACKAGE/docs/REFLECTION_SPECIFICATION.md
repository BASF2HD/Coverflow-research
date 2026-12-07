# Reflection Specification

**Evidence status:** All parameters `directly_extracted` from `iTunes.dll` v`10.7.0.21` (`0x105cde04..0x105cdfbb` and `0x10078090`).  
Structured JSON dataset: [reflection-parameters.json](../data/reflection-parameters.json).

## 1. Rendering Technique

Apple iTunes 10.7 does **NOT** use render-to-texture passes, pixel shaders, or pre-generated reflection bitmaps. Each album reflection is drawn as a **second 4-vertex `D3DPT_TRIANGLESTRIP` quad** (2 triangles, `FVF = D3DFVF_XYZ | D3DFVF_DIFFUSE | D3DFVF_TEX1`) sharing the exact same world transform matrix and album texture as its parent cover.

## 2. Exact Mirroring Geometry (`0x105cde09..0x105cde7b`)

Given parent cover quad vertices $(x_0, y_0)$ (top-left), $(x_1, y_0)$ (top-right), $(x_0, y_1)$ (bottom-left), $(x_1, y_1)$ (bottom-right):
- The reflection mirrors the two top vertices across the bottom edge $y = y_1$:
  $$y_{\text{refl, far}} = 2 y_1 - y_0$$
- **Vertical gap:** **`0.0` pixels** (the top edge of the reflection touches the bottom edge of the cover seamlessly).
- **Reflection height:** **`100%`** of the parent cover's height (clipped naturally by the bottom of the Cover Flow viewport).
- **Texture mirroring:** Because the parent's top vertices `(V = 0)` are moved below the bottom vertices `(V = 1)`, the texture automatically renders vertically inverted without altering UV coordinates (`V = 1` at the shared seam, `V = 0` at the far bottom edge).

## 3. Exact Opacity / Brightness Gradient (`0x105cde7f..0x105cdf55`)

Let $\alpha_c = \text{cover\_opacity}(x_{\text{left}}) \in [0, 1]$:
- **Seam edge (top of reflection, `V = 1`):** $\alpha_{\text{seam}} = \mathbf{0.40} \cdot \alpha_c$ (`0x11163ec0 = 0.4000000059604645`)
- **Far edge (bottom of reflection, `V = 0`):** $\alpha_{\text{far}} = \mathbf{0.05} \cdot \alpha_c$ (`0x11163758 = 0.05000000074505806`)
- **Fade function:** Hardware Gouraud linear interpolation across the 4 quad vertices.
- **Black-background optimization (`0x105cdf27..0x105cdf51` & `0x1007855c`):** When the Cover Flow background color is pure black `(0, 0, 0)`, iTunes negates the vertex alpha scalars (`-0.40`, `-0.05`), instructing `0x10078090` to multiply vertex RGB by $|\alpha|$ with opaque `A = 1.0` instead of alpha-blending — eliminating blending overdraw artifacts between overlapping reflections. When the background is non-black, an opaque background blocker quad is drawn first followed by alpha-blended reflection (`SRCALPHA` / `INVSRCALPHA`).

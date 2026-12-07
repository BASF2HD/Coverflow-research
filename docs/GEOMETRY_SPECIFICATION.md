# Cover Flow Geometry Specification

**Evidence status:** All equations and constants `directly_extracted` from `iTunes.dll` v`10.7.0.21` (`0x105c7ea0..0x105c8ca7`, `0x105cd5d0..0x105ce191`) and `directly_measured` / cross-verified to `<= 6e-7` world-space units (`0.000000°`) against live 32-bit `apitrace` Direct3D 9Ex GPU matrices (`1129×400` and resized `809×400`).  
Structured JSON dataset: [geometry-parameters.json](../data/geometry-parameters.json).

## 1. Viewport-Responsive Cover Sizing (`0x105c7ea0`)

Given viewport dimensions $(W, H)$ and available vertical height $H_{\text{avail}}$ above the caption/scrollbar chrome:
- Base cover height:
  - **Windowed Cover Flow:** $H_{\text{cover}} = \lfloor \frac{2}{3} H_{\text{avail}} \rfloor$
  - **Fullscreen Cover Flow:** $H_{\text{cover}} = \lfloor \frac{19}{30} H_{\text{avail}} \rfloor$
- Base cover width: $W_{\text{base}} = H_{\text{cover}}$ (square music artwork) or $\lfloor \frac{2}{3} H_{\text{cover}} \rfloor$ (portrait movie/book mode).
- Aspect-compensated pixel-space width:
  $$W_{\text{cover}} = W_{\text{base}} \cdot \frac{W}{H}$$
  Because `map_x_world` divides by $W$ and `PerspectiveFovLH` divides X by `aspect = W / H`, this factor cancels exactly so square artwork always renders **1:1 square in screen pixels** across any window aspect ratio. In normalized 3D world space, a square cover has identical width and height $S_w = 2 H_{\text{cover}} / H$.

## 2. Five-Zone Slot Layout (`0x105c8360`, `0x105c8420`, `0x105c84f0`, `0x105c8560`)

Active slot window holds **27 slots** centered on the selected album (`rel = album_index - selected_index`):
- **Zone 2 (`rel == 0`):** Center cover (1 slot)
- **Zones 1 & 3 (`1 <= |rel| <= 8`):** Visible left & right stacks (8 covers per side)
- **Zones 0 & 4 (`9 <= |rel| <= 13`):** Outer fade-out buffer zones (5 covers per side)

Let $w = \lfloor W_{\text{cover}} \rfloor$, $\text{half} = \lfloor w/2 \rfloor$, $\text{inset} = \lfloor 0.25\,W_{\text{base}} \rfloor$ (computed from unscaled $W_{\text{base}}$ prior to aspect scaling, verified at `0x105c821b` and live D3D9 frames 0, 100, and 450), and overlap:
- Square music mode: $\text{overlap} = \lfloor 6 W_{\text{cover}} / 7 \rfloor \implies \text{step} = w - \text{overlap} \approx W_{\text{cover}} / 7 \approx 0.1429\,W_{\text{cover}}$
- Portrait mode: $\text{overlap} = \lfloor 3 W_{\text{cover}} / 4 \rfloor \implies \text{step} \approx 0.25\,W_{\text{cover}}$
- Outer fade extra step: $\text{extra} = \lfloor \text{overlap} / 4 \rfloor$
- Windowed bottom chrome reservation (`'cftx'` caption + scrollbar): $H_{\text{avail}} = H - 76\text{ px}$ settled (`directly_measured` at $H=400\text{ px} \implies H_{\text{avail}}=324\text{ px}$).

| Zone | `rel` | Target Y-Rotation | Target Z (`z_units` → `z_world`) | Target `x_left` (center X relative to `center_x`) |
|---|---|---|---|---|
| Center (2) | `0` | `0°` | `30` → **`1.57`** | `center_x - half` (center at `0`) |
| Left stack (1) | `-k` (`k=1..8`) | **`+60°`** | `60` → **`2.14`** | `center_x - half + inset - w - (k-1)*step` (center at `-(w - inset) - (k-1)*step`) |
| Right stack (3) | `+k` (`k=1..8`) | **`-60°`** | `60` → **`2.14`** | `center_x - half - inset + w + (k-1)*step` (center at `+(w - inset) + (k-1)*step`) |
| Far left (0) | `-(8+m)` | **`+60°`** | `60` → **`2.14`** | continues left by `step + extra` per cover |
| Far right (4) | `+(8+m)` | **`-60°`** | `60` → **`2.14`** | continues right by `step + extra` per cover |

## 3. Pivot Transform & Continuous Opacity (`0x105c8780`, `0x10077d70`)

- **Rotation Pivot:** Each cover rotates around its own **vertical centerline** at $(x_{\text{left}} + 0.5\,W_{\text{cover}},\; y_{\text{top}} + H_{\text{cover}},\; z_{\text{cover}})$ via $M_{\text{world}} = T(-p) \cdot R_y(-\theta_y) \cdot T(+p)$.
- **Continuous Position-Based Brightness/Opacity:** Rather than stepping discretely by slot index, cover brightness `alpha(x_left)` is a **continuous piecewise-linear function of animated `x_left`**:
  - `1.0` at center (`x_center`)
  - `0.8` at immediate neighbors (`x_±1`)
  - Linearly decreases across the 8 side slots from `0.8` down to `0.8 / 8 = 0.1` at `x_±8`
  - Linearly fades from `0.1` down to `0.0` at `x_±9` (invisible beyond)
- **Draw Order (`0x105ce030` + `0x105cdfd0`):** Visible covers (`alpha > 0`) are sorted **outside-in** by descending $|x_{\text{center}} - W/2|$ so outer covers render first and the center cover renders last.

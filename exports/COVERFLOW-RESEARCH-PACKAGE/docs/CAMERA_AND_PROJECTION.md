# Camera & Perspective Projection Specification

**Evidence status:** All parameters `directly_extracted` from `iTunes.dll` v`10.7.0.21` (`0x10076c30`, `0x10077670`, `0x10077ac0`, `0x10077d70`, `0x105cd8e2..0x105cd9fe`); live GPU matrix cross-check via 32-bit `apitrace` and `DXVK + RenderDoc` scheduled next.  
Structured JSON dataset: [camera-parameters.json](../data/camera-parameters.json).

## 1. Coordinate System & Matrix Convention

- **Native pipeline:** Direct3D 9 / 9Ex fixed-function **Left-Handed (LH)** system, **row-vector** convention (`v_clip = v_local * M_world * M_view * M_proj`).
- **Pixel-to-World Mapping** (`0x10077670`, `0x10077d70`, `0x100783a0`):
  $$x_w = \frac{x_{\text{px}} - 0.5}{W_{\text{view}}} \cdot 2 - 1, \qquad y_w = 1 - \frac{y_{\text{px}} - 0.5}{H_{\text{view}}} \cdot 2, \qquad z_w = 1 + \frac{19.0 \cdot z_{\text{units}}}{1000}$$
- **Handedness & Screen Orientation:** Because `LookAtLH` uses `up = (0, -1, 0)` (negating both X and Y camera axes) AND `PerspectiveFovLH` uses `fovy = -50°` (negating `xScale` and `yScale`), the double negation cancels cleanly so **`+X` points right, `+Y` points down (matching top-left 2D UI coordinates), and `+Z` points into the screen**.

## 2. Exact Projection Matrix (`0x10077ac0` → `D3DXMatrixPerspectiveFovLH`)

- Vertical field of view: $\text{fov}_y = -0.8726646304130554\text{ rad}$ ($-50.0^\circ$, magnitude **$50.0^\circ$**)
- Aspect ratio: $a = W_{\text{view}} / H_{\text{view}}$
- Near clipping plane: $z_n = 0.9999989867210388 \approx 1.0 - 10^{-6}$
- Far clipping plane: $z_f = 20.0$
- $y_s = \cot(\text{fov}_y / 2) = -2.1445069205$, $\quad x_s = y_s / a$:

$$M_{\text{proj}} = \begin{bmatrix} x_s & 0 & 0 & 0 \\ 0 & y_s & 0 & 0 \\ 0 & 0 & \frac{z_f}{z_f - z_n} & 1 \\ 0 & 0 & -\frac{z_n z_f}{z_f - z_n} & 0 \end{bmatrix}$$

## 3. Exact Camera Placement (`0x105cd8e2..0x105cd9a0` → `D3DXMatrixLookAtLH`)

- **Eye position:** $\text{eye}_{\text{px}} = (0.5\,W_{\text{view}},\; 0.38\,H_{\text{view}},\; 0) \implies \text{eye}_w \approx (0,\; -0.24,\; 0.0)$
- **Target position:** $\text{at}_{\text{px}} = (0.5\,W_{\text{view}},\; 0.38\,H_{\text{view}},\; 0) \implies \text{at}_w \approx (0,\; -0.24,\; 1.0)$
- **Up vector:** $\text{up} = (0, -1, 0)$
- **Critical visual property:** The camera has **zero pitch** (strictly horizontal optical axis along `+Z`) while elevated **12% of viewport height above vertical center** (`y = 0.38 H`). This keeps all album cover vertical edges **strictly vertical** (zero keystoning) while shifting the perspective vanishing horizon upward so the reflected floor plane is clearly visible below the covers.

## 4. Platform-Independent Right-Handed Equivalent (Three.js / OpenGL / Metal)

In standard right-handed `+X right, +Y up, -Z forward` coordinates (e.g., Three.js `PerspectiveCamera`):
- Use `fov = 50.0` degrees (positive), `aspect = W / H`, `near = 0.999999`, `far = 20.0`.
- Flip Y (`y_rh = -y_w`) and Z (`z_rh = -z_w`), placing the camera at `(0, +0.24, 0)` looking at `(0, +0.24, -1)` with `up = (0, +1, 0)`.
- Center cover sits at `z_rh = -1.57`, side covers sit at `z_rh = -2.14`, and side covers rotate by **`+60°` (left stack)** / **`-60°` (right stack)** around their own vertical centerlines.

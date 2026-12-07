# Animation & Input Specification

**Evidence status:** All equations and constants `directly_extracted` from `iTunes.dll` v`10.7.0.21` (`0x105c9b80`, `0x105c9d80`, `0x105c9ec0`, `0x105cc301`, `0x105d1e90`, `0x105d2df0`, `0x105d2e70`) and `directly_measured` / verified against 130 live mid-flight Direct3D 9Ex GPU frames (`coverflow_d3d9.trace`, angle RMSE `0.0045°`, Z-depth dual-rate decay match `0.0004`).  
Structured JSON dataset: [animation-parameters.json](../data/animation-parameters.json).

## 1. Timing Loop & Frame-Time Smoothing (`0x105cc301`, `0x105c9ec0`)

- **Timer cadence:** Periodic animation tick every **`0.017 s`** ($\approx 58.82\text{ Hz}$).
- **Delta-time smoothing filter (8-sample EMA):**
  - On frame 0 of a new animation: $\Delta t_{\text{smooth}} = \mathbf{0.033\text{ s}}$ (`0x111664c8`).
  - On subsequent frames:
    $$\Delta t_{\text{smooth}} \leftarrow \frac{7 \cdot \Delta t_{\text{smooth}} + \Delta t_{\text{raw}}}{8}$$

## 2. Dual-Rate Frame-Rate-Independent Exponential Damping (`0x105c9b80`)

Rather than a spring, cubic Bézier, or fixed-duration easing curve, Apple iTunes 10.7 uses **dual-rate frame-rate-independent exponential damping** that gives Cover Flow its signature **"snappy cover flip + smooth spatial glide"** feel (`0x105c9bba..0x105c9c84`, cross-verified live in D3D9 frames 328–331):

- **Rotation ($\theta_y$) ALWAYS uses the fast decay factor:**
  $$d_{\theta} = \mathbf{0.4}^{\,\mathbf{15.0} \cdot \Delta t_{\text{smooth}}} \qquad (\tau_\theta = -\frac{1}{15 \ln 0.4} \approx \mathbf{0.0728\text{ s}})$$
- **Horizontal Position ($x$) and Depth ($z$) share a two-regime decay factor switched at $|x - x_{\text{target}}| = 5.0\text{ px}$:**
  $$d_{xz} = \begin{cases} \mathbf{0.4}^{\,\mathbf{15.0} \cdot \Delta t_{\text{smooth}}} & \text{if } |x - x_{\text{target}}| \le \mathbf{5.0\text{ px}} \quad (\tau_{\text{near}} \approx \mathbf{0.0728\text{ s}}) \\ \mathbf{0.7}^{\,\mathbf{15.0} \cdot \Delta t_{\text{smooth}}} & \text{if } |x - x_{\text{target}}| > \mathbf{5.0\text{ px}} \quad (\tau_{\text{far}} \approx \mathbf{0.1869\text{ s}}) \end{cases}$$

$$\begin{aligned}
\theta_y &\leftarrow \theta_y \cdot d_\theta + \theta_{y,\text{target}} \cdot (1 - d_\theta) \\
x &\leftarrow x \cdot d_{xz} + x_{\text{target}} \cdot (1 - d_{xz}) \\
z &\leftarrow z \cdot d_{xz} + z_{\text{target}} \cdot (1 - d_{xz})
\end{aligned}$$

- **Why this feels unmistakably like original iTunes Cover Flow:** The selected cover rotates face-forward **`2.57×` faster** ($\tau_\theta \approx 73\text{ ms}$) than it finishes sliding laterally and gliding forward in depth ($\tau_{xz} \approx 187\text{ ms}$), then snaps crisply once within `5.0 px` of its resting slot. In live D3D9 frames 328–331, live measured per-frame decay ratios were $r_\theta = 0.4646$ vs $r_z = 0.7418$ — matching $0.4^{0.836} = 0.4646$ and $0.7^{0.836} = 0.7422$ to `0.0004`!
- **Settling snap threshold (`0x105c9c9a..0x105c9d0b`):** When **all three** residuals satisfy $|\theta_y - \theta_{y,\text{target}}| \le \mathbf{0.5}$, $|x - x_{\text{target}}| \le \mathbf{0.5}$, and $|z - z_{\text{target}}| \le \mathbf{0.5}$, the cover snaps exactly to its target. The animation terminates when every active cover has settled.

## 3. Input Responsiveness & Direction Reversal (`0x105d1e90`, `0x105d2e70`)

- **Unified navigation path:** Keyboard arrows, clicking side covers (via 3D color-ID picking), scrollbar scrubbing, and mouse wheel all route to `0x105d2120` → `0x105d1e90`.
- **In-flight target retargeting (`0x105d20d6..0x105d2110`):** If a slide animation (queue command type `3`) is already running when new input arrives (rapid keypresses, wheel flick, or sudden direction reversal), iTunes updates all covers' target $(\theta_y, x, z)$ **in-place** while preserving their current animated $(\theta_y, x, z)$ — producing instant, zero-latency redirection with continuous position.
- **Mouse wheel quantization (`0x105d2e70`):** Scroll delta is divided by `5` (clamped to minimum `±1` album step for any non-zero scroll event).

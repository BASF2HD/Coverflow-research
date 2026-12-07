"""
coverflow_model.py
------------------
Independent clean-room Python mathematical reference implementation of the
reconstructed Apple iTunes 10.7 Cover Flow geometry, camera/projection,
reflection, and two-regime exponential animation specification.

Zero rendering-framework dependencies (pure Python + math).
Matches reference/javascript/coverflow_model.js and reference/cpp/coverflow_model.hpp.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

# Directly extracted constants from Apple iTunes 10.7.0.21
FOV_Y_RAD = -0.8726646304130554  # -50.0 degrees (pairs with up=(0,-1,0) in LH D3D9 space)
NEAR_PLANE = 0.9999989867210388
FAR_PLANE = 20.0
Z_MAX = 1000.0
Z_RANGE = 19.0  # FAR_PLANE - 1.0

CAMERA_EYE_Y_OFFSET_PCT = 12.0
CAMERA_TARGET_Y_DELTA_PCT = 0.0
CAMERA_EYE_Z_UNITS = 0.0
CAMERA_TARGET_Z_UNITS = 0.0

NUM_SIDE_COVERS = 8
NUM_FADE_COVERS = 5
SIDE_ANGLE_DEG = 60.0
CENTER_Z_UNITS = 30.0
SIDE_Z_UNITS = 60.0
SIDE_MAX_OPACITY = 0.800000011920929

REFLECTION_SEAM_OPACITY = 0.4000000059604645
REFLECTION_FAR_OPACITY = 0.05000000074505806

ANIM_TIMER_INTERVAL_SEC = 0.017
ANIM_DT_INITIAL_SEC = 0.033
ANIM_RATE_HZ = 15.0
ANIM_DECAY_FAR = 0.699999988079071
ANIM_DECAY_NEAR = 0.4000000059604645
ANIM_REGIME_THRESHOLD_PX = 5.0
ANIM_SETTLE_THRESHOLD = 0.5


def _trunc(v: float) -> int:
    return int(math.trunc(v))


@dataclass(frozen=True)
class CoverFlowLayout:
    view_w: float
    view_h: float
    avail_h: float
    fullscreen: bool = False
    portrait: bool = False
    normalize_perspective: bool = False
    cover_w: float = 0.0
    cover_h: float = 0.0
    overlap: int = 0
    side_step: int = 0
    gap_inset: int = 0
    outer_extra: int = 0
    center_x: int = 0
    baseline_y: int = 0
    y_top: float = 0.0
    side_z_units: float = SIDE_Z_UNITS
    num_side: int = NUM_SIDE_COVERS
    num_fade: int = NUM_FADE_COVERS
    z_max: float = Z_MAX


def compute_layout(
    view_w: float,
    view_h: float,
    avail_h: float | None = None,
    fullscreen: bool = False,
    portrait: bool = False,
    normalize_perspective: bool = False,
) -> CoverFlowLayout:
    """Compute Cover Flow layout parameters for a given viewport size."""
    ah = float(view_h if avail_h is None else avail_h)
    if fullscreen:
        base_h = (int(ah) * 19) // 30
    else:
        base_h = (int(ah) * 2) // 3
    base_w = (base_h * 2) // 3 if portrait else base_h

    # Aspect compensation so covers remain geometrically square in screen pixels
    cover_w = float(base_w) * (float(view_w) / float(view_h))
    cover_h = float(base_h)
    cover_w_int = _trunc(cover_w)

    plane_w = (2.0 * cover_w) / float(view_w)
    plane_h = (2.0 * cover_h) / float(view_h)
    center_z_world = map_z_world(CENTER_Z_UNITS, Z_MAX)

    # Raw Windows iTunes 10.7 uses unscaled gap_inset = trunc(base_w * 0.25) and fixed side_z = 60.
    # Optional normalize_perspective (INTEGRATION_GUIDE.md §5) preserves wide-strip proportions on tall/narrow viewports.
    if normalize_perspective:
        gap_inset = _trunc(cover_w * 0.118)
        side_z_world = center_z_world / 0.97 + 0.5 * plane_w * math.sin(math.radians(SIDE_ANGLE_DEG))
        side_z_units = ((side_z_world - 1.0) * Z_MAX) / Z_RANGE
    else:
        gap_inset = _trunc(float(base_w) * 0.25)
        side_z_units = SIDE_Z_UNITS

    if portrait:
        overlap = _trunc(cover_w * 3.0) // 4
    else:
        overlap = _trunc(cover_w * 6.0) // 7

    side_step = cover_w_int - overlap
    outer_extra = overlap // 4

    num_side = NUM_SIDE_COVERS
    if normalize_perspective and side_step > 0:
        f = 1.0 / math.tan(abs(FOV_Y_RAD) * 0.5)
        center_px = max(1.0, (float(view_h) * 0.5 * plane_h * f) / center_z_world)
        half_viewport_covers = (float(view_w) * 0.5) / center_px
        side_start_norm = 1.0 - gap_inset / max(1.0, cover_w)
        side_step_norm = side_step / max(1.0, cover_w)
        outer_half_w = 0.5 * math.cos(math.radians(SIDE_ANGLE_DEG))
        fit = 1.0 + (half_viewport_covers / 0.97 - side_start_norm - outer_half_w) / max(1e-4, side_step_norm)
        if fit > NUM_SIDE_COVERS:
            num_side = min(24, max(NUM_SIDE_COVERS, int(math.ceil(fit))))

    center_x = _trunc(view_w * 0.5)
    # Baseline Y derived from 0x105c8127..0x105c81a5 and y_top from 0x105cd861..0x105cd889
    h_content = int(ah)
    baseline_y = (h_content // 10) - ((h_content - base_h) // 2) + h_content
    y_top = float(baseline_y) - cover_h - (cover_h / 3.0)

    return CoverFlowLayout(
        view_w=float(view_w),
        view_h=float(view_h),
        avail_h=ah,
        fullscreen=fullscreen,
        portrait=portrait,
        normalize_perspective=normalize_perspective,
        cover_w=cover_w,
        cover_h=cover_h,
        overlap=overlap,
        side_step=side_step,
        gap_inset=gap_inset,
        outer_extra=outer_extra,
        center_x=center_x,
        baseline_y=baseline_y,
        y_top=y_top,
        side_z_units=side_z_units,
        num_side=num_side,
    )


def map_x_world(x_px: float, view_w: float) -> float:
    return ((x_px - 0.5) / view_w) * 2.0 - 1.0


def map_y_world(y_px: float, view_h: float) -> float:
    return 1.0 - ((y_px - 0.5) / view_h) * 2.0


def map_z_world(z_units: float, z_max: float = Z_MAX) -> float:
    return 1.0 + (z_units * Z_RANGE) / z_max


def slot_targets(rel_index: int, layout: CoverFlowLayout) -> tuple[float, float, float]:
    """
    Return target (angle_deg, x_left_px, z_units) for a cover at integer offset
    rel_index = album_index - selected_index (0 = center, <0 = left, >0 = right).
    """
    w_int = _trunc(layout.cover_w)
    half_w = w_int // 2
    step = w_int - layout.overlap
    n_side = layout.num_side
    side_z = layout.side_z_units

    if rel_index == 0:
        angle = 0.0
        x_left = float(layout.center_x - half_w)
        z_units = CENTER_Z_UNITS
    elif -n_side <= rel_index < 0:
        # Left visible stack: k = 1..n_side (1 is immediately left of center)
        k = -rel_index
        angle = SIDE_ANGLE_DEG
        x_left = float(layout.center_x - half_w + layout.gap_inset - w_int - (k - 1) * step)
        z_units = side_z
    elif 0 < rel_index <= n_side:
        # Right visible stack: k = 1..n_side (1 is immediately right of center)
        k = rel_index
        angle = -SIDE_ANGLE_DEG
        x_left = float(layout.center_x - half_w - layout.gap_inset + w_int + (k - 1) * step)
        z_units = side_z
    elif rel_index < -n_side:
        # Far-left outer fade zone
        extra_k = (-rel_index) - n_side
        angle = SIDE_ANGLE_DEG
        x_left = float(
            layout.center_x
            - half_w
            + layout.gap_inset
            - w_int
            - n_side * step
            - extra_k * (step + layout.outer_extra)
        )
        z_units = side_z
    else:
        # Far-right outer fade zone
        extra_k = rel_index - n_side
        angle = -SIDE_ANGLE_DEG
        x_left = float(
            layout.center_x
            - half_w
            - layout.gap_inset
            + w_int
            + n_side * step
            + extra_k * (step + layout.outer_extra)
        )
        z_units = side_z

    return (angle, x_left, z_units)


def cover_depth_test_mode(x_left: float, layout: CoverFlowLayout) -> str:
    """
    Exact per-cover Direct3D 9 depth test function (iTunes.dll @ 0x105cd6c3..0x105cd7cb,
    verified 2,666/2,666 on live animated D3D9 frames):
      - 'LESS' (D3DCMP_LESS) inside center transition zone (x_l1 < x_left < x_r1)
      - 'ALWAYS' (D3DCMP_ALWAYS) on left/right side stacks
    """
    _, x_l1, _ = slot_targets(-1, layout)
    _, x_r1, _ = slot_targets(1, layout)
    return "LESS" if (x_l1 < x_left < x_r1) else "ALWAYS"


def cover_opacity(x_left: float, layout: CoverFlowLayout) -> float:
    """
    Continuous piecewise-linear cover brightness/opacity as a function of
    animated x_left (matching 0x105c8780).
      - 1.0 at center
      - 0.8 at first left/right side cover (±1)
      - Linearly decreases from 0.8 down to 0.8 / N_side across side stack (±1..±8)
      - Linearly fades to 0.0 across outer fade boundary (±9)
    """
    _, x_center, _ = slot_targets(0, layout)
    _, x_l1, _ = slot_targets(-1, layout)
    _, x_r1, _ = slot_targets(1, layout)
    _, x_l_end, _ = slot_targets(-layout.num_side, layout)
    _, x_r_end, _ = slot_targets(layout.num_side, layout)
    _, x_l_out, _ = slot_targets(-(layout.num_side + 1), layout)
    _, x_r_out, _ = slot_targets(layout.num_side + 1, layout)

    extra_slots = max(0, layout.num_side - NUM_SIDE_COVERS)
    min_stack_alpha = SIDE_MAX_OPACITY / float(NUM_SIDE_COVERS)

    if x_left <= x_l_out or x_left >= x_r_out:
        return 0.0
    if x_left < x_l_end:
        t = (x_left - x_l_out) / (x_l_end - x_l_out)
        return max(0.0, min(1.0, t * min_stack_alpha))
    if x_left < x_l1:
        shift_px = extra_slots * layout.side_step
        x_l_fade_start = x_l1 - shift_px
        if x_left >= x_l_fade_start:
            return SIDE_MAX_OPACITY
        t = (x_left - x_l_end) / max(1e-6, x_l_fade_start - x_l_end)
        return min_stack_alpha + t * (SIDE_MAX_OPACITY - min_stack_alpha)
    if x_left <= x_center:
        t = (x_left - x_l1) / (x_center - x_l1)
        return SIDE_MAX_OPACITY + t * (1.0 - SIDE_MAX_OPACITY)
    if x_left <= x_r1:
        t = (x_left - x_center) / (x_r1 - x_center)
        return 1.0 + t * (SIDE_MAX_OPACITY - 1.0)
    if x_left <= x_r_end:
        shift_px = extra_slots * layout.side_step
        x_r_fade_start = x_r1 + shift_px
        if x_left <= x_r_fade_start:
            return SIDE_MAX_OPACITY
        t = (x_left - x_r_fade_start) / max(1e-6, x_r_end - x_r_fade_start)
        return SIDE_MAX_OPACITY + t * (min_stack_alpha - SIDE_MAX_OPACITY)
    t = (x_left - x_r_end) / (x_r_out - x_r_end)
    return max(0.0, min(1.0, min_stack_alpha * (1.0 - t)))


# ---- 4x4 Matrix Math (Direct3D row-vector convention: v' = v * M) ----

Mat4 = list[list[float]]


def mat4_identity() -> Mat4:
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_mul(a: Mat4, b: Mat4) -> Mat4:
    out = [[0.0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            out[i][j] = sum(a[i][k] * b[k][j] for k in range(4))
    return out


def mat4_translation(tx: float, ty: float, tz: float) -> Mat4:
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [tx, ty, tz, 1.0],
    ]


def mat4_rotation_y_lh(angle_rad: float) -> Mat4:
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    return [
        [c, 0.0, -s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [s, 0.0, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _normalize(v: tuple[float, float, float]) -> tuple[float, float, float]:
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / n, v[1] / n, v[2] / n)


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def build_view_matrix(layout: CoverFlowLayout) -> Mat4:
    """Exact D3DXMatrixLookAtLH matching 0x105cd8e2..0x105cd9a0 -> 0x10077670."""
    eye_x_px = layout.view_w * 0.5
    eye_y_px = layout.view_h * (50.0 - CAMERA_EYE_Y_OFFSET_PCT) / 100.0
    at_x_px = eye_x_px
    at_y_px = layout.view_h * (50.0 - CAMERA_EYE_Y_OFFSET_PCT + CAMERA_TARGET_Y_DELTA_PCT) / 100.0

    eye = (
        map_x_world(eye_x_px, layout.view_w),
        map_y_world(eye_y_px, layout.view_h),
        map_z_world(CAMERA_EYE_Z_UNITS, layout.z_max) - 1.0,
    )
    at = (
        map_x_world(at_x_px, layout.view_w),
        map_y_world(at_y_px, layout.view_h),
        map_z_world(CAMERA_TARGET_Z_UNITS, layout.z_max),
    )
    up = (0.0, -1.0, 0.0)

    zaxis = _normalize((at[0] - eye[0], at[1] - eye[1], at[2] - eye[2]))
    xaxis = _normalize(_cross(up, zaxis))
    yaxis = _cross(zaxis, xaxis)

    return [
        [xaxis[0], yaxis[0], zaxis[0], 0.0],
        [xaxis[1], yaxis[1], zaxis[1], 0.0],
        [xaxis[2], yaxis[2], zaxis[2], 0.0],
        [-_dot(xaxis, eye), -_dot(yaxis, eye), -_dot(zaxis, eye), 1.0],
    ]


def build_projection_matrix(layout: CoverFlowLayout) -> Mat4:
    """Exact D3DXMatrixPerspectiveFovLH matching 0x10077ac0 -> 0x109ef76e."""
    aspect = layout.view_w / layout.view_h
    y_scale = math.cos(FOV_Y_RAD * 0.5) / math.sin(FOV_Y_RAD * 0.5)
    x_scale = y_scale / aspect
    zf = FAR_PLANE
    zn = NEAR_PLANE
    return [
        [x_scale, 0.0, 0.0, 0.0],
        [0.0, y_scale, 0.0, 0.0],
        [0.0, 0.0, zf / (zf - zn), 1.0],
        [0.0, 0.0, -zn * zf / (zf - zn), 0.0],
    ]


def build_cover_world_matrix(
    x_left: float, y_top: float, z_units: float, angle_deg: float, layout: CoverFlowLayout
) -> Mat4:
    """Exact pivot rotation around vertical centerline matching 0x105cd9a5 -> 0x10077d70."""
    px = map_x_world(x_left + layout.cover_w * 0.5, layout.view_w)
    py = map_y_world(y_top + layout.cover_h, layout.view_h)
    pz = map_z_world(z_units, layout.z_max)

    if abs(angle_deg) < 1e-9:
        return mat4_identity()

    t_neg = mat4_translation(-px, -py, -pz)
    rot_y = mat4_rotation_y_lh(-angle_deg * math.pi / 180.0)
    t_pos = mat4_translation(px, py, pz)
    return mat4_mul(mat4_mul(t_neg, rot_y), t_pos)


def project_point(xyz_world: tuple[float, float, float], mvp: Mat4, view_w: float, view_h: float) -> tuple[float, float, float]:
    x, y, z = xyz_world
    cx = x * mvp[0][0] + y * mvp[1][0] + z * mvp[2][0] + mvp[3][0]
    cy = x * mvp[0][1] + y * mvp[1][1] + z * mvp[2][1] + mvp[3][1]
    cz = x * mvp[0][2] + y * mvp[1][2] + z * mvp[2][2] + mvp[3][2]
    cw = x * mvp[0][3] + y * mvp[1][3] + z * mvp[2][3] + mvp[3][3]
    ndc_x = cx / cw
    ndc_y = cy / cw
    ndc_z = cz / cw
    # Direct3D viewport transform: x_scr = (ndc_x + 1) * 0.5 * W, y_scr = (1 - ndc_y) * 0.5 * H
    sx = (ndc_x + 1.0) * 0.5 * view_w
    sy = (1.0 - ndc_y) * 0.5 * view_h
    return (sx, sy, ndc_z)


def project_cover_and_reflection(
    x_left: float, z_units: float, angle_deg: float, layout: CoverFlowLayout
) -> dict[str, Any]:
    """Compute world matrices and projected screen corners for cover & mirrored reflection."""
    alpha = cover_opacity(x_left, layout)
    y_top = layout.y_top
    x0, x1 = x_left, x_left + layout.cover_w
    y0, y1 = y_top, y_top + layout.cover_h
    zw = map_z_world(z_units, layout.z_max)

    m_world = build_cover_world_matrix(x_left, y_top, z_units, angle_deg, layout)
    m_view = build_view_matrix(layout)
    m_proj = build_projection_matrix(layout)
    mvp = mat4_mul(mat4_mul(m_world, m_view), m_proj)

    # Cover corners: TL, TR, BL, BR
    cover_local_px = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    cover_screen = [
        project_point((map_x_world(px, layout.view_w), map_y_world(py, layout.view_h), zw), mvp, layout.view_w, layout.view_h)
        for px, py in cover_local_px
    ]

    # Reflection corners: mirrored seamlessly across bottom edge y = y1 (zero gap, 100% height)
    y_refl_bot = 2.0 * y1 - y0
    refl_local_px = [(x0, y1), (x1, y1), (x0, y_refl_bot), (x1, y_refl_bot)]
    refl_screen = [
        project_point((map_x_world(px, layout.view_w), map_y_world(py, layout.view_h), zw), mvp, layout.view_w, layout.view_h)
        for px, py in refl_local_px
    ]

    return {
        "alpha": alpha,
        "depth_test_mode": cover_depth_test_mode(x_left, layout),
        "world_matrix": m_world,
        "cover_corners_px": cover_screen,
        "reflection_corners_px": refl_screen,
        "reflection_vertex_alphas": [
            alpha * REFLECTION_SEAM_OPACITY,
            alpha * REFLECTION_SEAM_OPACITY,
            alpha * REFLECTION_FAR_OPACITY,
            alpha * REFLECTION_FAR_OPACITY,
        ],
    }


@dataclass
class CoverAnimState:
    album_index: int
    angle: float
    x: float
    z: float
    target_angle: float
    target_x: float
    target_z: float


@dataclass
class CoverFlowAnimator:
    layout: CoverFlowLayout
    num_albums: int
    selected_index: int = 0
    dt_smooth: float = ANIM_DT_INITIAL_SEC
    animating: bool = False
    _first_frame: bool = True
    covers: list[CoverAnimState] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.covers = []
        for i in range(self.num_albums):
            ang, x, z = slot_targets(i - self.selected_index, self.layout)
            self.covers.append(CoverAnimState(i, ang, x, z, ang, x, z))

    def set_target(self, new_index: int) -> None:
        """Retarget in-place preserving current animated state (matching 0x105d20d6..0x105d2110)."""
        clamped = max(0, min(self.num_albums - 1, int(new_index)))
        if clamped == self.selected_index and not self.animating:
            return
        self.selected_index = clamped
        for c in self.covers:
            ang, x, z = slot_targets(c.album_index - self.selected_index, self.layout)
            c.target_angle = ang
            c.target_x = x
            c.target_z = z
        if not self.animating:
            self._first_frame = True
        self.animating = True

    def step(self, dt_raw: float) -> bool:
        """Advance all covers by one frame (matching 0x105c9ec0 + 0x105c9b80)."""
        if not self.animating:
            return False
        if self._first_frame:
            self.dt_smooth = ANIM_DT_INITIAL_SEC
            self._first_frame = False
        else:
            self.dt_smooth = (self.dt_smooth * 7.0 + dt_raw) * 0.125

        t_scaled = self.dt_smooth * ANIM_RATE_HZ
        decay_near = math.pow(ANIM_DECAY_NEAR, t_scaled)
        decay_far = math.pow(ANIM_DECAY_FAR, t_scaled)

        still_moving = False
        for c in self.covers:
            # Verified via x87 stack @ 0x105c9c21..0x105c9c84 & live D3D9 GPU trace (F328..331):
            # - Angle ALWAYS uses fast decay 0.4^(15*dt) (snappy flip, tau ~= 72.8 ms)
            # - Position (x) and Depth (z) use smooth decay 0.7^(15*dt) (tau ~= 187 ms) while |x - target_x| > 5 px,
            #   switching to 0.4^(15*dt) once |x - target_x| <= 5 px.
            decay_ang = decay_near
            inv_ang = 1.0 - decay_ang
            decay_pos = decay_near if abs(c.x - c.target_x) <= ANIM_REGIME_THRESHOLD_PX else decay_far
            inv_pos = 1.0 - decay_pos

            c.angle = c.angle * decay_ang + c.target_angle * inv_ang
            c.x = c.x * decay_pos + c.target_x * inv_pos
            c.z = c.z * decay_pos + c.target_z * inv_pos

            if (
                abs(c.angle - c.target_angle) <= ANIM_SETTLE_THRESHOLD
                and abs(c.x - c.target_x) <= ANIM_SETTLE_THRESHOLD
                and abs(c.z - c.target_z) <= ANIM_SETTLE_THRESHOLD
            ):
                c.angle = c.target_angle
                c.x = c.target_x
                c.z = c.target_z
            else:
                still_moving = True

        self.animating = still_moving
        return still_moving

    def visible_covers_draw_order(self) -> list[CoverAnimState]:
        """Return visible covers sorted outside-in by |center_dx| (matching 0x105ce030 + 0x105cdfd0)."""
        half_w = _trunc(self.layout.cover_w) // 2
        cx = self.layout.view_w * 0.5
        vis = [c for c in self.covers if cover_opacity(c.x, self.layout) > 0.0]
        vis.sort(key=lambda c: abs((c.x + half_w) - cx), reverse=True)
        return vis

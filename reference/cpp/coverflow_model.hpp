#pragma once
/**
 * coverflow_model.hpp
 * -------------------
 * Independent clean-room C++17 header-only mathematical reference
 * implementation of the reconstructed Apple iTunes 10.7 Cover Flow geometry,
 * camera/projection, reflection, and two-regime exponential animation model.
 *
 * Zero external dependencies (standard library only). Ready for integration
 * into Qt Widgets / Direct3D / OpenGL / Vulkan / Metal renderers.
 * Numerically equivalent to reference/python/coverflow_model.py and
 * reference/javascript/coverflow_model.js.
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

namespace coverflow {

constexpr double kPi = 3.14159265358979323846;
constexpr double kFovYRad = -0.8726646304130554;  // -50.0 degrees
constexpr double kNearPlane = 0.9999989867210388;
constexpr double kFarPlane = 20.0;
constexpr double kZMax = 1000.0;
constexpr double kZRange = 19.0;

constexpr double kCameraEyeYOffsetPct = 12.0;
constexpr double kCameraTargetYDeltaPct = 0.0;
constexpr double kCameraEyeZUnits = 0.0;
constexpr double kCameraTargetZUnits = 0.0;

constexpr int kNumSideCovers = 8;
constexpr int kNumFadeCovers = 5;
constexpr double kSideAngleDeg = 60.0;
constexpr double kCenterZUnits = 30.0;
constexpr double kSideZUnits = 60.0;
constexpr double kSideMaxOpacity = 0.800000011920929;

constexpr double kReflectionSeamOpacity = 0.4000000059604645;
constexpr double kReflectionFarOpacity = 0.05000000074505806;

constexpr double kAnimTimerIntervalSec = 0.017;
constexpr double kAnimDtInitialSec = 0.033;
constexpr double kAnimRateHz = 15.0;
constexpr double kAnimDecayFar = 0.699999988079071;
constexpr double kAnimDecayNear = 0.4000000059604645;
constexpr double kAnimRegimeThresholdPx = 5.0;
constexpr double kAnimSettleThreshold = 0.5;

using Vec3 = std::array<double, 3>;
using Mat4 = std::array<std::array<double, 4>, 4>;

enum class DepthTestMode { ALWAYS = 8, LESS = 2 };

struct Layout {
    double view_w = 0.0;
    double view_h = 0.0;
    double avail_h = 0.0;
    bool fullscreen = false;
    bool portrait = false;
    bool normalize_perspective = false;
    double cover_w = 0.0;
    double cover_h = 0.0;
    int overlap = 0;
    int side_step = 0;
    int gap_inset = 0;
    int outer_extra = 0;
    int center_x = 0;
    int baseline_y = 0;
    double y_top = 0.0;
    double side_z_units = kSideZUnits;
    int num_side = kNumSideCovers;
    int num_fade = kNumFadeCovers;
    double z_max = kZMax;
};

struct SlotTarget {
    double angle = 0.0;
    double x = 0.0;
    double z = 0.0;
};

struct ProjectedCover {
    double alpha = 0.0;
    DepthTestMode depth_test_mode = DepthTestMode::ALWAYS;
    Mat4 world_matrix{};
    std::array<Vec3, 4> cover_corners_px{};
    std::array<Vec3, 4> reflection_corners_px{};
    std::array<double, 4> reflection_vertex_alphas{};
};

inline double map_x_world(double x_px, double view_w) { return ((x_px - 0.5) / view_w) * 2.0 - 1.0; }
inline double map_y_world(double y_px, double view_h) { return 1.0 - ((y_px - 0.5) / view_h) * 2.0; }
inline double map_z_world(double z_units, double z_max = kZMax) { return 1.0 + (z_units * kZRange) / z_max; }

inline Layout compute_layout(double view_w, double view_h, double avail_h = -1.0,
                             bool fullscreen = false, bool portrait = false,
                             bool normalize_perspective = false) {
    const double ah = (avail_h < 0.0) ? view_h : avail_h;
    const int ah_i = static_cast<int>(std::trunc(ah));
    const int base_h = fullscreen ? (ah_i * 19) / 30 : (ah_i * 2) / 3;
    const int base_w = portrait ? (base_h * 2) / 3 : base_h;

    const double cover_w = static_cast<double>(base_w) * (view_w / view_h);
    const double cover_h = static_cast<double>(base_h);
    const int cover_w_int = static_cast<int>(std::trunc(cover_w));

    const double plane_w = (2.0 * cover_w) / view_w;
    const double plane_h = (2.0 * cover_h) / view_h;
    const double center_z_world = map_z_world(kCenterZUnits, kZMax);

    int gap_inset = static_cast<int>(std::trunc(static_cast<double>(base_w) * 0.25));
    double side_z_units = kSideZUnits;
    if (normalize_perspective) {
        gap_inset = static_cast<int>(std::trunc(cover_w * 0.118));
        const double side_z_world = center_z_world / 0.97 + 0.5 * plane_w * std::sin(kSideAngleDeg * kPi / 180.0);
        side_z_units = ((side_z_world - 1.0) * kZMax) / kZRange;
    }

    const int overlap = portrait ? static_cast<int>(std::trunc(cover_w * 3.0)) / 4
                                 : static_cast<int>(std::trunc(cover_w * 6.0)) / 7;
    const int side_step = cover_w_int - overlap;
    const int outer_extra = overlap / 4;

    int num_side = kNumSideCovers;
    if (normalize_perspective && side_step > 0) {
        const double f = 1.0 / std::tan(std::abs(kFovYRad) * 0.5);
        const double center_px = std::max(1.0, (view_h * 0.5 * plane_h * f) / center_z_world);
        const double half_viewport_covers = (view_w * 0.5) / center_px;
        const double side_start_norm = 1.0 - static_cast<double>(gap_inset) / std::max(1.0, cover_w);
        const double side_step_norm = static_cast<double>(side_step) / std::max(1.0, cover_w);
        const double outer_half_w = 0.5 * std::cos(kSideAngleDeg * kPi / 180.0);
        const double fit =
            1.0 + (half_viewport_covers / 0.97 - side_start_norm - outer_half_w) / std::max(1e-4, side_step_norm);
        if (fit > static_cast<double>(kNumSideCovers)) {
            num_side = std::min(24, std::max(kNumSideCovers, static_cast<int>(std::ceil(fit))));
        }
    }

    const int center_x = static_cast<int>(std::trunc(view_w * 0.5));
    const int baseline_y = (ah_i / 10) - ((ah_i - base_h) / 2) + ah_i;
    const double y_top = static_cast<double>(baseline_y) - cover_h - (cover_h / 3.0);

    Layout l{};
    l.view_w = view_w;
    l.view_h = view_h;
    l.avail_h = ah;
    l.fullscreen = fullscreen;
    l.portrait = portrait;
    l.normalize_perspective = normalize_perspective;
    l.cover_w = cover_w;
    l.cover_h = cover_h;
    l.overlap = overlap;
    l.side_step = side_step;
    l.gap_inset = gap_inset;
    l.outer_extra = outer_extra;
    l.center_x = center_x;
    l.baseline_y = baseline_y;
    l.y_top = y_top;
    l.side_z_units = side_z_units;
    l.num_side = num_side;
    return l;
}

inline SlotTarget slot_targets(int rel_index, const Layout& layout) {
    const int w_int = static_cast<int>(std::trunc(layout.cover_w));
    const int half_w = w_int / 2;
    const int step = w_int - layout.overlap;
    const int n_side = layout.num_side;
    const double side_z = layout.side_z_units;

    if (rel_index == 0) {
        return {0.0, static_cast<double>(layout.center_x - half_w), kCenterZUnits};
    }
    if (rel_index >= -n_side && rel_index < 0) {
        const int k = -rel_index;
        return {kSideAngleDeg,
                static_cast<double>(layout.center_x - half_w + layout.gap_inset - w_int - (k - 1) * step),
                side_z};
    }
    if (rel_index > 0 && rel_index <= n_side) {
        const int k = rel_index;
        return {-kSideAngleDeg,
                static_cast<double>(layout.center_x - half_w - layout.gap_inset + w_int + (k - 1) * step),
                side_z};
    }
    if (rel_index < -n_side) {
        const int extra_k = (-rel_index) - n_side;
        return {kSideAngleDeg,
                static_cast<double>(layout.center_x - half_w + layout.gap_inset - w_int - n_side * step -
                                    extra_k * (step + layout.outer_extra)),
                side_z};
    }
    const int extra_k = rel_index - n_side;
    return {-kSideAngleDeg,
            static_cast<double>(layout.center_x - half_w - layout.gap_inset + w_int + n_side * step +
                                extra_k * (step + layout.outer_extra)),
            side_z};
}

inline DepthTestMode cover_depth_test_mode(double x_left, const Layout& layout) {
    const double x_l1 = slot_targets(-1, layout).x;
    const double x_r1 = slot_targets(1, layout).x;
    return (x_left > x_l1 && x_left < x_r1) ? DepthTestMode::LESS : DepthTestMode::ALWAYS;
}

inline double cover_opacity(double x_left, const Layout& layout) {
    const double x_center = slot_targets(0, layout).x;
    const double x_l1 = slot_targets(-1, layout).x;
    const double x_r1 = slot_targets(1, layout).x;
    const double x_l_end = slot_targets(-layout.num_side, layout).x;
    const double x_r_end = slot_targets(layout.num_side, layout).x;
    const double x_l_out = slot_targets(-(layout.num_side + 1), layout).x;
    const double x_r_out = slot_targets(layout.num_side + 1, layout).x;
    const int extra_slots = std::max(0, layout.num_side - kNumSideCovers);
    const double min_stack = kSideMaxOpacity / static_cast<double>(kNumSideCovers);

    if (x_left <= x_l_out || x_left >= x_r_out) return 0.0;
    if (x_left < x_l_end) {
        return std::clamp(((x_left - x_l_out) / (x_l_end - x_l_out)) * min_stack, 0.0, 1.0);
    }
    if (x_left < x_l1) {
        const double x_l_fade_start = x_l1 - static_cast<double>(extra_slots * layout.side_step);
        if (x_left >= x_l_fade_start) return kSideMaxOpacity;
        return min_stack + ((x_left - x_l_end) / std::max(1e-6, x_l_fade_start - x_l_end)) * (kSideMaxOpacity - min_stack);
    }
    if (x_left <= x_center) {
        return kSideMaxOpacity + ((x_left - x_l1) / (x_center - x_l1)) * (1.0 - kSideMaxOpacity);
    }
    if (x_left <= x_r1) {
        return 1.0 + ((x_left - x_center) / (x_r1 - x_center)) * (kSideMaxOpacity - 1.0);
    }
    if (x_left <= x_r_end) {
        const double x_r_fade_start = x_r1 + static_cast<double>(extra_slots * layout.side_step);
        if (x_left <= x_r_fade_start) return kSideMaxOpacity;
        return kSideMaxOpacity + ((x_left - x_r_fade_start) / std::max(1e-6, x_r_end - x_r_fade_start)) * (min_stack - kSideMaxOpacity);
    }
    return std::clamp(min_stack * (1.0 - (x_left - x_r_end) / (x_r_out - x_r_end)), 0.0, 1.0);
}

inline Mat4 mat4_identity() {
    return {{{1, 0, 0, 0}, {0, 1, 0, 0}, {0, 0, 1, 0}, {0, 0, 0, 1}}};
}

inline Mat4 mat4_mul(const Mat4& a, const Mat4& b) {
    Mat4 out{};
    for (int i = 0; i < 4; ++i)
        for (int j = 0; j < 4; ++j) {
            double s = 0.0;
            for (int k = 0; k < 4; ++k) s += a[i][k] * b[k][j];
            out[i][j] = s;
        }
    return out;
}

inline Mat4 mat4_translation(double tx, double ty, double tz) {
    return {{{1, 0, 0, 0}, {0, 1, 0, 0}, {0, 0, 1, 0}, {tx, ty, tz, 1}}};
}

inline Mat4 mat4_rotation_y_lh(double rad) {
    const double c = std::cos(rad);
    const double s = std::sin(rad);
    return {{{c, 0, -s, 0}, {0, 1, 0, 0}, {s, 0, c, 0}, {0, 0, 0, 1}}};
}

inline Vec3 normalize3(const Vec3& v) {
    const double n = std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
    return {v[0] / n, v[1] / n, v[2] / n};
}

inline Vec3 cross3(const Vec3& a, const Vec3& b) {
    return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
}

inline double dot3(const Vec3& a, const Vec3& b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

inline Mat4 build_view_matrix(const Layout& layout) {
    const double eye_x_px = layout.view_w * 0.5;
    const double eye_y_px = layout.view_h * (50.0 - kCameraEyeYOffsetPct) / 100.0;
    const double at_y_px = layout.view_h * (50.0 - kCameraEyeYOffsetPct + kCameraTargetYDeltaPct) / 100.0;

    const Vec3 eye = {map_x_world(eye_x_px, layout.view_w), map_y_world(eye_y_px, layout.view_h),
                      map_z_world(kCameraEyeZUnits, layout.z_max) - 1.0};
    const Vec3 at = {map_x_world(eye_x_px, layout.view_w), map_y_world(at_y_px, layout.view_h),
                     map_z_world(kCameraTargetZUnits, layout.z_max)};
    const Vec3 up = {0.0, -1.0, 0.0};

    const Vec3 zaxis = normalize3({at[0] - eye[0], at[1] - eye[1], at[2] - eye[2]});
    const Vec3 xaxis = normalize3(cross3(up, zaxis));
    const Vec3 yaxis = cross3(zaxis, xaxis);

    return {{{xaxis[0], yaxis[0], zaxis[0], 0.0},
             {xaxis[1], yaxis[1], zaxis[1], 0.0},
             {xaxis[2], yaxis[2], zaxis[2], 0.0},
             {-dot3(xaxis, eye), -dot3(yaxis, eye), -dot3(zaxis, eye), 1.0}}};
}

inline Mat4 build_projection_matrix(const Layout& layout) {
    const double aspect = layout.view_w / layout.view_h;
    const double y_scale = std::cos(kFovYRad * 0.5) / std::sin(kFovYRad * 0.5);
    const double x_scale = y_scale / aspect;
    return {{{x_scale, 0.0, 0.0, 0.0},
             {0.0, y_scale, 0.0, 0.0},
             {0.0, 0.0, kFarPlane / (kFarPlane - kNearPlane), 1.0},
             {0.0, 0.0, -kNearPlane * kFarPlane / (kFarPlane - kNearPlane), 0.0}}};
}

inline Mat4 build_cover_world_matrix(double x_left, double y_top, double z_units, double angle_deg,
                                     const Layout& layout) {
    if (std::abs(angle_deg) < 1e-9) return mat4_identity();
    const double px = map_x_world(x_left + layout.cover_w * 0.5, layout.view_w);
    const double py = map_y_world(y_top + layout.cover_h, layout.view_h);
    const double pz = map_z_world(z_units, layout.z_max);
    return mat4_mul(mat4_mul(mat4_translation(-px, -py, -pz), mat4_rotation_y_lh(-angle_deg * kPi / 180.0)),
                    mat4_translation(px, py, pz));
}

inline Vec3 project_point(const Vec3& xyz, const Mat4& mvp, double view_w, double view_h) {
    const double cx = xyz[0] * mvp[0][0] + xyz[1] * mvp[1][0] + xyz[2] * mvp[2][0] + mvp[3][0];
    const double cy = xyz[0] * mvp[0][1] + xyz[1] * mvp[1][1] + xyz[2] * mvp[2][1] + mvp[3][1];
    const double cz = xyz[0] * mvp[0][2] + xyz[1] * mvp[1][2] + xyz[2] * mvp[2][2] + mvp[3][2];
    const double cw = xyz[0] * mvp[0][3] + xyz[1] * mvp[1][3] + xyz[2] * mvp[2][3] + mvp[3][3];
    return {((cx / cw) + 1.0) * 0.5 * view_w, (1.0 - (cy / cw)) * 0.5 * view_h, cz / cw};
}

inline ProjectedCover project_cover_and_reflection(double x_left, double z_units, double angle_deg,
                                                   const Layout& layout) {
    ProjectedCover res{};
    res.alpha = cover_opacity(x_left, layout);
    res.depth_test_mode = cover_depth_test_mode(x_left, layout);
    const double y0 = layout.y_top;
    const double y1 = y0 + layout.cover_h;
    const double x0 = x_left;
    const double x1 = x_left + layout.cover_w;
    const double zw = map_z_world(z_units, layout.z_max);

    res.world_matrix = build_cover_world_matrix(x_left, y0, z_units, angle_deg, layout);
    const Mat4 mvp = mat4_mul(mat4_mul(res.world_matrix, build_view_matrix(layout)), build_projection_matrix(layout));

    const std::array<std::array<double, 2>, 4> c_px = {{{x0, y0}, {x1, y0}, {x0, y1}, {x1, y1}}};
    const double y_refl_bot = 2.0 * y1 - y0;
    const std::array<std::array<double, 2>, 4> r_px = {{{x0, y1}, {x1, y1}, {x0, y_refl_bot}, {x1, y_refl_bot}}};

    for (size_t i = 0; i < 4; ++i) {
        res.cover_corners_px[i] =
            project_point({map_x_world(c_px[i][0], layout.view_w), map_y_world(c_px[i][1], layout.view_h), zw}, mvp,
                          layout.view_w, layout.view_h);
        res.reflection_corners_px[i] =
            project_point({map_x_world(r_px[i][0], layout.view_w), map_y_world(r_px[i][1], layout.view_h), zw}, mvp,
                          layout.view_w, layout.view_h);
    }
    res.reflection_vertex_alphas = {res.alpha * kReflectionSeamOpacity, res.alpha * kReflectionSeamOpacity,
                                    res.alpha * kReflectionFarOpacity, res.alpha * kReflectionFarOpacity};
    return res;
}

struct CoverAnimState {
    int album_index = 0;
    double angle = 0.0, x = 0.0, z = 0.0;
    double target_angle = 0.0, target_x = 0.0, target_z = 0.0;
};

class CoverFlowAnimator {
public:
    CoverFlowAnimator(const Layout& layout, int num_albums, int selected_index = 0)
        : layout_(layout), num_albums_(num_albums), selected_index_(selected_index) {
        covers_.reserve(num_albums);
        for (int i = 0; i < num_albums; ++i) {
            const SlotTarget t = slot_targets(i - selected_index_, layout_);
            covers_.push_back({i, t.angle, t.x, t.z, t.angle, t.x, t.z});
        }
    }

    void set_target(int new_index) {
        const int clamped = std::clamp(new_index, 0, num_albums_ - 1);
        if (clamped == selected_index_ && !animating_) return;
        selected_index_ = clamped;
        for (auto& c : covers_) {
            const SlotTarget t = slot_targets(c.album_index - selected_index_, layout_);
            c.target_angle = t.angle;
            c.target_x = t.x;
            c.target_z = t.z;
        }
        if (!animating_) first_frame_ = true;
        animating_ = true;
    }

    bool step(double dt_raw) {
        if (!animating_) return false;
        if (first_frame_) {
            dt_smooth_ = kAnimDtInitialSec;
            first_frame_ = false;
        } else {
            dt_smooth_ = (dt_smooth_ * 7.0 + dt_raw) * 0.125;
        }
        const double t_scaled = dt_smooth_ * kAnimRateHz;
        const double decay_near = std::pow(kAnimDecayNear, t_scaled);
        const double decay_far = std::pow(kAnimDecayFar, t_scaled);

        bool still_moving = false;
        for (auto& c : covers_) {
            // Verified via x87 stack @ 0x105c9c21..0x105c9c84 & live D3D9 GPU trace:
            // angle ALWAYS uses 0.4^(15*dt); x and z use 0.7^(15*dt) when |dx| > 5px else 0.4^(15*dt)
            const double decay_ang = decay_near;
            const double inv_ang = 1.0 - decay_ang;
            const double decay_pos = (std::abs(c.x - c.target_x) <= kAnimRegimeThresholdPx) ? decay_near : decay_far;
            const double inv_pos = 1.0 - decay_pos;
            c.angle = c.angle * decay_ang + c.target_angle * inv_ang;
            c.x = c.x * decay_pos + c.target_x * inv_pos;
            c.z = c.z * decay_pos + c.target_z * inv_pos;

            if (std::abs(c.angle - c.target_angle) <= kAnimSettleThreshold &&
                std::abs(c.x - c.target_x) <= kAnimSettleThreshold &&
                std::abs(c.z - c.target_z) <= kAnimSettleThreshold) {
                c.angle = c.target_angle;
                c.x = c.target_x;
                c.z = c.target_z;
            } else {
                still_moving = true;
            }
        }
        animating_ = still_moving;
        return still_moving;
    }

    const std::vector<CoverAnimState>& covers() const { return covers_; }
    bool is_animating() const { return animating_; }

private:
    Layout layout_;
    int num_albums_ = 0;
    int selected_index_ = 0;
    double dt_smooth_ = kAnimDtInitialSec;
    bool animating_ = false;
    bool first_frame_ = true;
    std::vector<CoverAnimState> covers_;
};

}  // namespace coverflow

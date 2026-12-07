/**
 * coverflow_model.js
 * ------------------
 * Independent clean-room JavaScript mathematical reference implementation of
 * the reconstructed Apple iTunes 10.7 Cover Flow geometry, camera/projection,
 * reflection, and two-regime exponential animation specification.
 *
 * Renderer-agnostic (pure JS math) — ready for Three.js / WebGL integration.
 * Numerically equivalent to reference/python/coverflow_model.py and
 * reference/cpp/coverflow_model.hpp.
 */

export const COVERFLOW_CONSTANTS = Object.freeze({
  FOV_Y_RAD: -0.8726646304130554,
  NEAR_PLANE: 0.9999989867210388,
  FAR_PLANE: 20.0,
  Z_MAX: 1000.0,
  Z_RANGE: 19.0,
  CAMERA_EYE_Y_OFFSET_PCT: 12.0,
  CAMERA_TARGET_Y_DELTA_PCT: 0.0,
  CAMERA_EYE_Z_UNITS: 0.0,
  CAMERA_TARGET_Z_UNITS: 0.0,
  NUM_SIDE_COVERS: 8,
  NUM_FADE_COVERS: 5,
  SIDE_ANGLE_DEG: 60.0,
  CENTER_Z_UNITS: 30.0,
  SIDE_Z_UNITS: 60.0,
  SIDE_MAX_OPACITY: 0.800000011920929,
  REFLECTION_SEAM_OPACITY: 0.4000000059604645,
  REFLECTION_FAR_OPACITY: 0.05000000074505806,
  ANIM_TIMER_INTERVAL_SEC: 0.017,
  ANIM_DT_INITIAL_SEC: 0.033,
  ANIM_RATE_HZ: 15.0,
  ANIM_DECAY_FAR: 0.699999988079071,
  ANIM_DECAY_NEAR: 0.4000000059604645,
  ANIM_REGIME_THRESHOLD_PX: 5.0,
  ANIM_SETTLE_THRESHOLD: 0.5,
});

const C = COVERFLOW_CONSTANTS;
const trunc = (v) => Math.trunc(v);
const idiv = (a, b) => Math.trunc(a / b);

export function computeLayout(
  viewW,
  viewH,
  availH = null,
  fullscreen = false,
  portrait = false,
  normalizePerspective = false
) {
  const ah = availH === null ? Number(viewH) : Number(availH);
  const baseH = fullscreen ? idiv(trunc(ah) * 19, 30) : idiv(trunc(ah) * 2, 3);
  const baseW = portrait ? idiv(baseH * 2, 3) : baseH;

  const coverW = baseW * (viewW / viewH);
  const coverH = baseH;
  const coverWInt = trunc(coverW);

  const planeW = (2.0 * coverW) / Number(viewW);
  const planeH = (2.0 * coverH) / Number(viewH);
  const centerZWorld = mapZWorld(C.CENTER_Z_UNITS, C.Z_MAX);

  // Raw Windows iTunes 10.7 uses unscaled gapInset = trunc(baseW * 0.25) and fixed sideZ = 60.
  // Optional normalizePerspective (INTEGRATION_GUIDE.md §5) preserves wide-strip proportions on tall/narrow viewports.
  const gapInset = normalizePerspective ? trunc(coverW * 0.118) : trunc(baseW * 0.25);
  const sideZWorld = normalizePerspective
    ? centerZWorld / 0.97 + 0.5 * planeW * Math.sin((C.SIDE_ANGLE_DEG * Math.PI) / 180.0)
    : mapZWorld(C.SIDE_Z_UNITS, C.Z_MAX);
  const sideZUnits = normalizePerspective
    ? ((sideZWorld - 1.0) * C.Z_MAX) / C.Z_RANGE
    : C.SIDE_Z_UNITS;

  const overlap = portrait ? idiv(trunc(coverW * 3.0), 4) : idiv(trunc(coverW * 6.0), 7);
  const sideStep = coverWInt - overlap;
  const outerExtra = idiv(overlap, 4);

  let numSide = C.NUM_SIDE_COVERS;
  if (normalizePerspective && sideStep > 0) {
    const f = 1.0 / Math.tan((Math.abs(C.FOV_Y_RAD) * 0.5));
    const centerPx = Math.max(1.0, (Number(viewH) * 0.5 * planeH * f) / centerZWorld);
    const halfViewportCovers = (Number(viewW) * 0.5) / centerPx;
    const sideStartNorm = 1.0 - gapInset / Math.max(1.0, coverW);
    const sideStepNorm = sideStep / Math.max(1.0, coverW);
    const outerHalfW = 0.5 * Math.cos((C.SIDE_ANGLE_DEG * Math.PI) / 180.0);
    const fit = 1.0 + (halfViewportCovers / 0.97 - sideStartNorm - outerHalfW) / Math.max(1e-4, sideStepNorm);
    if (fit > C.NUM_SIDE_COVERS) {
      numSide = Math.min(24, Math.max(C.NUM_SIDE_COVERS, Math.ceil(fit)));
    }
  }

  const centerX = trunc(viewW * 0.5);
  const hContent = trunc(ah);
  const baselineY = idiv(hContent, 10) - idiv(hContent - baseH, 2) + hContent;
  const yTop = baselineY - coverH - coverH / 3.0;

  return {
    viewW: Number(viewW),
    viewH: Number(viewH),
    availH: ah,
    fullscreen,
    portrait,
    normalizePerspective: Boolean(normalizePerspective),
    coverW,
    coverH,
    overlap,
    sideStep,
    gapInset,
    outerExtra,
    centerX,
    baselineY,
    yTop,
    sideZUnits,
    numSide,
    numFade: C.NUM_FADE_COVERS,
    zMax: C.Z_MAX,
  };
}

export const mapXWorld = (xPx, viewW) => ((xPx - 0.5) / viewW) * 2.0 - 1.0;
export const mapYWorld = (yPx, viewH) => 1.0 - ((yPx - 0.5) / viewH) * 2.0;
export const mapZWorld = (zUnits, zMax = C.Z_MAX) => 1.0 + (zUnits * C.Z_RANGE) / zMax;

export function slotTargets(relIndex, layout) {
  const wInt = trunc(layout.coverW);
  const halfW = idiv(wInt, 2);
  const step = wInt - layout.overlap;
  const nSide = layout.numSide;
  const sideZ = layout.sideZUnits ?? C.SIDE_Z_UNITS;

  if (relIndex === 0) {
    return { angle: 0.0, x: layout.centerX - halfW, z: C.CENTER_Z_UNITS };
  }
  if (relIndex >= -nSide && relIndex < 0) {
    const k = -relIndex;
    return {
      angle: C.SIDE_ANGLE_DEG,
      x: layout.centerX - halfW + layout.gapInset - wInt - (k - 1) * step,
      z: sideZ,
    };
  }
  if (relIndex > 0 && relIndex <= nSide) {
    const k = relIndex;
    return {
      angle: -C.SIDE_ANGLE_DEG,
      x: layout.centerX - halfW - layout.gapInset + wInt + (k - 1) * step,
      z: sideZ,
    };
  }
  if (relIndex < -nSide) {
    const extraK = -relIndex - nSide;
    return {
      angle: C.SIDE_ANGLE_DEG,
      x: layout.centerX - halfW + layout.gapInset - wInt - nSide * step - extraK * (step + layout.outerExtra),
      z: sideZ,
    };
  }
  const extraK = relIndex - nSide;
  return {
    angle: -C.SIDE_ANGLE_DEG,
    x: layout.centerX - halfW - layout.gapInset + wInt + nSide * step + extraK * (step + layout.outerExtra),
    z: sideZ,
  };
}

/**
 * Exact per-cover Direct3D 9 depth comparison mode extracted from iTunes.dll @ 0x105cd6c3..0x105cd7cb
 * and verified 2,666/2,666 (100.0%) on live animated D3D9 GPU frames:
 *   - Inside center transition zone (x_left_1 < xLeft < x_right_1): 'LESS' (D3DCMP_LESS, hardware 3D Z-test)
 *   - On left/right side stacks (xLeft <= x_left_1 || xLeft >= x_right_1): 'ALWAYS' (D3DCMP_ALWAYS, painter's order + Z-write)
 */
export function coverDepthTestMode(xLeft, layout) {
  const xL1 = slotTargets(-1, layout).x;
  const xR1 = slotTargets(1, layout).x;
  return xLeft > xL1 && xLeft < xR1 ? 'LESS' : 'ALWAYS';
}

export function coverOpacity(xLeft, layout) {
  const xCenter = slotTargets(0, layout).x;
  const xL1 = slotTargets(-1, layout).x;
  const xR1 = slotTargets(1, layout).x;
  const xLEnd = slotTargets(-layout.numSide, layout).x;
  const xREnd = slotTargets(layout.numSide, layout).x;
  const xLOut = slotTargets(-(layout.numSide + 1), layout).x;
  const xROut = slotTargets(layout.numSide + 1, layout).x;
  const extraSlots = Math.max(0, layout.numSide - C.NUM_SIDE_COVERS);
  const minStackAlpha = C.SIDE_MAX_OPACITY / C.NUM_SIDE_COVERS;

  if (xLeft <= xLOut || xLeft >= xROut) return 0.0;
  if (xLeft < xLEnd) {
    const t = (xLeft - xLOut) / (xLEnd - xLOut);
    return Math.max(0.0, Math.min(1.0, t * minStackAlpha));
  }
  if (xLeft < xL1) {
    const shiftPx = extraSlots * layout.sideStep;
    const xLFadeStart = xL1 - shiftPx;
    if (xLeft >= xLFadeStart) return C.SIDE_MAX_OPACITY;
    const t = (xLeft - xLEnd) / Math.max(1e-6, xLFadeStart - xLEnd);
    return minStackAlpha + t * (C.SIDE_MAX_OPACITY - minStackAlpha);
  }
  if (xLeft <= xCenter) {
    const t = (xLeft - xL1) / (xCenter - xL1);
    return C.SIDE_MAX_OPACITY + t * (1.0 - C.SIDE_MAX_OPACITY);
  }
  if (xLeft <= xR1) {
    const t = (xLeft - xCenter) / (xR1 - xCenter);
    return 1.0 + t * (C.SIDE_MAX_OPACITY - 1.0);
  }
  if (xLeft <= xREnd) {
    const shiftPx = extraSlots * layout.sideStep;
    const xRFadeStart = xR1 + shiftPx;
    if (xLeft <= xRFadeStart) return C.SIDE_MAX_OPACITY;
    const t = (xLeft - xRFadeStart) / Math.max(1e-6, xREnd - xRFadeStart);
    return C.SIDE_MAX_OPACITY + t * (minStackAlpha - C.SIDE_MAX_OPACITY);
  }
  const t = (xLeft - xREnd) / (xROut - xREnd);
  return Math.max(0.0, Math.min(1.0, minStackAlpha * (1.0 - t)));
}

export function mat4Identity() {
  return [
    [1, 0, 0, 0],
    [0, 1, 0, 0],
    [0, 0, 1, 0],
    [0, 0, 0, 1],
  ];
}

export function mat4Mul(a, b) {
  const out = Array.from({ length: 4 }, () => [0, 0, 0, 0]);
  for (let i = 0; i < 4; i++) {
    for (let j = 0; j < 4; j++) {
      out[i][j] = a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] + a[i][3] * b[3][j];
    }
  }
  return out;
}

export function mat4Translation(tx, ty, tz) {
  return [
    [1, 0, 0, 0],
    [0, 1, 0, 0],
    [0, 0, 1, 0],
    [tx, ty, tz, 1],
  ];
}

export function mat4RotationYLH(rad) {
  const c = Math.cos(rad);
  const s = Math.sin(rad);
  return [
    [c, 0, -s, 0],
    [0, 1, 0, 0],
    [s, 0, c, 0],
    [0, 0, 0, 1],
  ];
}

const normalize = (v) => {
  const n = Math.hypot(v[0], v[1], v[2]);
  return [v[0] / n, v[1] / n, v[2] / n];
};
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

export function buildViewMatrix(layout) {
  const eyeXPx = layout.viewW * 0.5;
  const eyeYPx = (layout.viewH * (50.0 - C.CAMERA_EYE_Y_OFFSET_PCT)) / 100.0;
  const atYPx = (layout.viewH * (50.0 - C.CAMERA_EYE_Y_OFFSET_PCT + C.CAMERA_TARGET_Y_DELTA_PCT)) / 100.0;

  const eye = [
    mapXWorld(eyeXPx, layout.viewW),
    mapYWorld(eyeYPx, layout.viewH),
    mapZWorld(C.CAMERA_EYE_Z_UNITS, layout.zMax) - 1.0,
  ];
  const at = [
    mapXWorld(eyeXPx, layout.viewW),
    mapYWorld(atYPx, layout.viewH),
    mapZWorld(C.CAMERA_TARGET_Z_UNITS, layout.zMax),
  ];
  const up = [0, -1, 0];

  const zaxis = normalize([at[0] - eye[0], at[1] - eye[1], at[2] - eye[2]]);
  const xaxis = normalize(cross(up, zaxis));
  const yaxis = cross(zaxis, xaxis);

  return [
    [xaxis[0], yaxis[0], zaxis[0], 0],
    [xaxis[1], yaxis[1], zaxis[1], 0],
    [xaxis[2], yaxis[2], zaxis[2], 0],
    [-dot(xaxis, eye), -dot(yaxis, eye), -dot(zaxis, eye), 1],
  ];
}

export function buildProjectionMatrix(layout) {
  const aspect = layout.viewW / layout.viewH;
  const yScale = Math.cos(C.FOV_Y_RAD * 0.5) / Math.sin(C.FOV_Y_RAD * 0.5);
  const xScale = yScale / aspect;
  const zf = C.FAR_PLANE;
  const zn = C.NEAR_PLANE;
  return [
    [xScale, 0, 0, 0],
    [0, yScale, 0, 0],
    [0, 0, zf / (zf - zn), 1],
    [0, 0, (-zn * zf) / (zf - zn), 0],
  ];
}

export function buildCoverWorldMatrix(xLeft, yTop, zUnits, angleDeg, layout) {
  if (Math.abs(angleDeg) < 1e-9) return mat4Identity();
  const px = mapXWorld(xLeft + layout.coverW * 0.5, layout.viewW);
  const py = mapYWorld(yTop + layout.coverH, layout.viewH);
  const pz = mapZWorld(zUnits, layout.zMax);
  return mat4Mul(
    mat4Mul(mat4Translation(-px, -py, -pz), mat4RotationYLH((-angleDeg * Math.PI) / 180.0)),
    mat4Translation(px, py, pz)
  );
}

export function projectPoint(xyz, mvp, viewW, viewH) {
  const [x, y, z] = xyz;
  const cx = x * mvp[0][0] + y * mvp[1][0] + z * mvp[2][0] + mvp[3][0];
  const cy = x * mvp[0][1] + y * mvp[1][1] + z * mvp[2][1] + mvp[3][1];
  const cz = x * mvp[0][2] + y * mvp[1][2] + z * mvp[2][2] + mvp[3][2];
  const cw = x * mvp[0][3] + y * mvp[1][3] + z * mvp[2][3] + mvp[3][3];
  return [((cx / cw) + 1.0) * 0.5 * viewW, (1.0 - cy / cw) * 0.5 * viewH, cz / cw];
}

export function projectCoverAndReflection(xLeft, zUnits, angleDeg, layout) {
  const alpha = coverOpacity(xLeft, layout);
  const y0 = layout.yTop;
  const y1 = y0 + layout.coverH;
  const x0 = xLeft;
  const x1 = xLeft + layout.coverW;
  const zw = mapZWorld(zUnits, layout.zMax);

  const mWorld = buildCoverWorldMatrix(xLeft, y0, zUnits, angleDeg, layout);
  const mvp = mat4Mul(mat4Mul(mWorld, buildViewMatrix(layout)), buildProjectionMatrix(layout));

  const coverPts = [
    [x0, y0],
    [x1, y0],
    [x0, y1],
    [x1, y1],
  ].map(([px, py]) => projectPoint([mapXWorld(px, layout.viewW), mapYWorld(py, layout.viewH), zw], mvp, layout.viewW, layout.viewH));

  const yReflBot = 2.0 * y1 - y0;
  const reflPts = [
    [x0, y1],
    [x1, y1],
    [x0, yReflBot],
    [x1, yReflBot],
  ].map(([px, py]) => projectPoint([mapXWorld(px, layout.viewW), mapYWorld(py, layout.viewH), zw], mvp, layout.viewW, layout.viewH));

  return {
    alpha,
    depthTestMode: coverDepthTestMode(xLeft, layout),
    worldMatrix: mWorld,
    coverCornersPx: coverPts,
    reflectionCornersPx: reflPts,
    reflectionVertexAlphas: [
      alpha * C.REFLECTION_SEAM_OPACITY,
      alpha * C.REFLECTION_SEAM_OPACITY,
      alpha * C.REFLECTION_FAR_OPACITY,
      alpha * C.REFLECTION_FAR_OPACITY,
    ],
  };
}

export class CoverFlowAnimator {
  constructor(layout, numAlbums, selectedIndex = 0) {
    this.layout = layout;
    this.numAlbums = numAlbums;
    this.selectedIndex = selectedIndex;
    this.dtSmooth = C.ANIM_DT_INITIAL_SEC;
    this.animating = false;
    this._firstFrame = true;
    this.covers = [];
    for (let i = 0; i < numAlbums; i++) {
      const t = slotTargets(i - selectedIndex, layout);
      this.covers.push({
        albumIndex: i,
        angle: t.angle,
        x: t.x,
        z: t.z,
        targetAngle: t.angle,
        targetX: t.x,
        targetZ: t.z,
      });
    }
  }

  setTarget(newIndex) {
    const clamped = Math.max(0, Math.min(this.numAlbums - 1, Math.trunc(newIndex)));
    if (clamped === this.selectedIndex && !this.animating) return;
    this.selectedIndex = clamped;
    for (const c of this.covers) {
      const t = slotTargets(c.albumIndex - this.selectedIndex, this.layout);
      c.targetAngle = t.angle;
      c.targetX = t.x;
      c.targetZ = t.z;
    }
    if (!this.animating) this._firstFrame = true;
    this.animating = true;
  }

  step(dtRaw) {
    if (!this.animating) return false;
    if (this._firstFrame) {
      this.dtSmooth = C.ANIM_DT_INITIAL_SEC;
      this._firstFrame = false;
    } else {
      this.dtSmooth = (this.dtSmooth * 7.0 + dtRaw) * 0.125;
    }
    const tScaled = this.dtSmooth * C.ANIM_RATE_HZ;
    const decayNear = Math.pow(C.ANIM_DECAY_NEAR, tScaled);
    const decayFar = Math.pow(C.ANIM_DECAY_FAR, tScaled);
    let stillMoving = false;

    for (const c of this.covers) {
      // Verified via x87 stack @ 0x105c9c21..0x105c9c84 & live D3D9 GPU trace:
      // angle ALWAYS uses fast decay 0.4^(15*dt); x and z use 0.7^(15*dt) when |dx| > 5px else 0.4^(15*dt)
      const decayAng = decayNear;
      const invAng = 1.0 - decayAng;
      const decayPos = Math.abs(c.x - c.targetX) <= C.ANIM_REGIME_THRESHOLD_PX ? decayNear : decayFar;
      const invPos = 1.0 - decayPos;
      c.angle = c.angle * decayAng + c.targetAngle * invAng;
      c.x = c.x * decayPos + c.targetX * invPos;
      c.z = c.z * decayPos + c.targetZ * invPos;

      if (
        Math.abs(c.angle - c.targetAngle) <= C.ANIM_SETTLE_THRESHOLD &&
        Math.abs(c.x - c.targetX) <= C.ANIM_SETTLE_THRESHOLD &&
        Math.abs(c.z - c.targetZ) <= C.ANIM_SETTLE_THRESHOLD
      ) {
        c.angle = c.targetAngle;
        c.x = c.targetX;
        c.z = c.targetZ;
      } else {
        stillMoving = true;
      }
    }
    this.animating = stillMoving;
    return stillMoving;
  }

  visibleCoversDrawOrder() {
    const halfW = idiv(trunc(this.layout.coverW), 2);
    const cx = this.layout.viewW * 0.5;
    const vis = this.covers.filter((c) => coverOpacity(c.x, this.layout) > 0.0);
    vis.sort((a, b) => Math.abs((b.x + halfW) - cx) - Math.abs((a.x + halfW) - cx));
    return vis;
  }
}

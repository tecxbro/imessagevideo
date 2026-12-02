/**
 * iMessage Video Skill — Deterministic Seekable Motion Core for HyperFrames
 * Every function is a pure function of time `t` (seconds) or native frame index `f`.
 * Zero CSS transitions, zero requestAnimationFrame loops, zero unseeded randomness.
 */

export const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
export const lerp = (a, b, t) => a + (b - a) * t;

export const EASINGS = {
  linear: (t) => t,
  easeOutCubic: (t) => 1 - Math.pow(1 - t, 3),
  easeInCubic: (t) => t * t * t,
  easeInOutCubic: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  easeOutQuart: (t) => 1 - Math.pow(1 - t, 4),
  easeOutQuint: (t) => 1 - Math.pow(1 - t, 5),
  easeInOutQuart: (t) => (t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2),
  easeOutExpo: (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  easeOutBack: (t) => {
    const c1 = 1.70158;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  },
  iosSpring: (t) => 1 - normalizedSpringOffset(t, 0.69, 0.73, 11.9),
};

/**
 * Closed-form underdamped spring remaining-offset function.
 * Native iOS send parameters measured from 60fps capture: damping=0.73, frequency=11.9 rad/s.
 */
export function springOffset(tSec, damping = 0.73, frequency = 11.9) {
  if (tSec <= 0) return 1;
  if (damping >= 1) {
    return (1 + frequency * tSec) * Math.exp(-frequency * tSec);
  }
  const root = Math.sqrt(1 - damping * damping);
  const wd = frequency * root;
  return Math.exp(-damping * frequency * tSec) * (Math.cos(wd * tSec) + (damping / root) * Math.sin(wd * tSec));
}

export function normalizedSpringOffset(tNorm, durationSec = 0.69, damping = 0.73, frequency = 11.9) {
  const t = clamp(tNorm, 0, 1);
  const end = springOffset(durationSec, damping, frequency);
  const cur = springOffset(t * durationSec, damping, frequency);
  return (cur - end) / (1 - end);
}

/**
 * Piecewise keyframe evaluator over native frame indices or seconds.
 * points: Array of [timeOrFrame, value, easeName?]
 */
export function kf(t, points, defaultEase = "easeOutCubic") {
  if (!points || points.length === 0) return 0;
  if (t <= points[0][0]) return points[0][1];
  for (let i = 0; i < points.length - 1; i++) {
    const [t0, v0] = points[i];
    const [t1, v1, easeSpec] = points[i + 1];
    if (t <= t1) {
      const span = t1 - t0;
      const u = span <= 1e-9 ? 1 : clamp((t - t0) / span, 0, 1);
      const easeFn = typeof easeSpec === "function" ? easeSpec : EASINGS[easeSpec || defaultEase] || EASINGS.linear;
      return lerp(v0, v1, easeFn(u));
    }
  }
  return points[points.length - 1][1];
}

/**
 * Exact multi-channel piecewise-linear keyframe path sampler.
 * Consumes `js_keyframes` from `scripts/measure_ui_events.py path`:
 *   points: Array of [frame, x, y, ...optionalExtraChannels]
 * Returns { x, y, extra: [...] } with exact native-frame interpolation & clamping.
 */
export function sampleKeyframePath(points, frame) {
  if (!points || points.length === 0) return { x: 0, y: 0, extra: [] };
  if (frame <= points[0][0]) {
    return { x: points[0][1], y: points[0][2], extra: points[0].slice(3) };
  }
  const last = points[points.length - 1];
  if (frame >= last[0]) {
    return { x: last[1], y: last[2], extra: last.slice(3) };
  }
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[i];
    const p1 = points[i + 1];
    if (frame <= p1[0]) {
      const span = p1[0] - p0[0];
      const u = span <= 1e-9 ? 1 : clamp((frame - p0[0]) / span, 0, 1);
      const extra = [];
      for (let k = 3; k < Math.min(p0.length, p1.length); k++) {
        extra.push(lerp(p0[k], p1[k], u));
      }
      return { x: lerp(p0[1], p1[1], u), y: lerp(p0[2], p1[2], u), extra };
    }
  }
  return { x: last[1], y: last[2], extra: last.slice(3) };
}

/**
 * Deterministic headline/pill width calibration helper.
 * Adjusts CSS `letter-spacing` once at init so an element's rendered width matches
 * the native pixel ink width measured by `scripts/measure_ui_events.py boxes` (±1 px),
 * eliminating system-font kerning halos across macOS/Linux Chrome renderers.
 */
export function fitTextTracking(el, targetWidthPx, { minPx = -3.0, maxPx = 3.0 } = {}) {
  if (!el || !targetWidthPx || targetWidthPx <= 0) return 0;
  const text = (el.textContent || "").trim();
  const gaps = Math.max(1, text.length - 1);
  el.style.letterSpacing = "0px";
  const currentW = el.getBoundingClientRect().width;
  if (!currentW || Math.abs(currentW - targetWidthPx) < 0.75) return 0;
  const delta = clamp((targetWidthPx - currentW) / gaps, minPx, maxPx);
  el.style.letterSpacing = `${delta.toFixed(3)}px`;
  return delta;
}

/** Deterministic typing-indicator dot phase (pure function of t in seconds). */
export function applyTypingDots(rootEl, tSec, loopSec = 1.2, staggerSec = 0.2) {
  if (!rootEl) return;
  const dots = rootEl.querySelectorAll(".im-typing-dot");
  dots.forEach((dot, idx) => {
    const phase = (((tSec - idx * staggerSec) % loopSec) + loopSec) % loopSec;
    const norm = phase / loopSec;
    let pulse = 0;
    if (norm < 0.3) pulse = norm / 0.3;
    else if (norm < 0.6) pulse = (0.6 - norm) / 0.3;
    const opacity = 0.35 + 0.65 * pulse;
    const ty = -1.5 * pulse;
    const sc = 1 + 0.08 * pulse;
    dot.style.opacity = opacity.toFixed(3);
    dot.style.transform = `translate3d(0, ${ty.toFixed(2)}px, 0) scale(${sc.toFixed(3)})`;
  });
}

/**
 * Directional SVG motion blur controller.
 * Avoids symmetric CSS blur() by updating feGaussianBlur stdDeviation="sx sy".
 */
export function setDirectionalBlur(filterNodeId, sx = 0, sy = 0) {
  const fe = document.getElementById(filterNodeId);
  if (fe) {
    fe.setAttribute("stdDeviation", `${Math.max(0, sx).toFixed(2)} ${Math.max(0, sy).toFixed(2)}`);
  }
}

/**
 * Binds a pure `draw(t, frameIndex)` function to HyperFrames' paused GSAP timeline contract.
 */
export function bindHyperFramesTimeline({ compositionId = "main", duration, fps, draw }) {
  const state = { t: 0 };
  const renderAt = (tSec) => {
    const clamped = clamp(tSec, 0, duration);
    const frameIndex = Math.floor(clamped * fps + 1e-6);
    draw(clamped, frameIndex);
  };
  const tl = window.gsap.timeline({ paused: true });
  tl.to(state, {
    t: duration,
    duration,
    ease: "none",
    onUpdate: () => renderAt(state.t),
  }, 0);
  window.addEventListener("hf-seek", (ev) => {
    if (ev && ev.detail && typeof ev.detail.time === "number") {
      renderAt(ev.detail.time);
    }
  });
  renderAt(0);
  window.__timelines = window.__timelines || {};
  window.__timelines[compositionId] = tl;
  return tl;
}

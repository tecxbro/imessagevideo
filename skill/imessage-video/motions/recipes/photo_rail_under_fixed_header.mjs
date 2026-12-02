/**
 * Motion Recipe: photo_rail_under_fixed_header — Photo Rail Swipe Under Fixed Heading
 * Category: photo_rail
 * Goal / When to choose: Browse photos horizontally while the restaurant name stays visible and anchored.
 * Source donor: 04-poke (frames 675..718 @ 29.97003 fps)
 * Moving layers: restaurant_photo_rail
 * Fixed layers: restaurant_name_heading, nav_header
 */

import { clamp, lerp, EASINGS, normalizedSpringOffset } from "../../lib/motion-core.mjs";

export const DEFAULT_PARAMS = {
  "startSec": 0.0,
  "durationSec": 0.0667,
  "startX": 0.0,
  "startY": 0.0,
  "travelX": -487.72,
  "travelY": -26.68,
  "startScale": 1.0,
  "endScale": 3.2183,
  "startRotDeg": 0.0,
  "endRotDeg": -16.876,
  "startOpacity": 1.0,
  "endOpacity": 1.0,
  "ease": "easeInOutCubic",
  "springDamping": 0.73,
  "springFrequency": 11.9,
  "maxBlurPx": 150.11,
  "maskEscapeProgress": null
};

export function evaluateMotion(tSec, userParams = {}) {
  const p = { ...DEFAULT_PARAMS, ...userParams };
  const startSec = p.startSec ?? 0;
  const dur = Math.max(1e-4, p.durationSec ?? 0.5);
  const rawU = clamp((tSec - startSec) / dur, 0, 1);

  let prog;
  if (p.ease === "iosSpring") {
    prog = 1 - normalizedSpringOffset(rawU, dur, p.springDamping ?? 0.73, p.springFrequency ?? 11.9);
  } else {
    const fn = EASINGS[p.ease] || EASINGS.easeOutQuart;
    prog = fn(rawU);
  }

  const dx = lerp(p.startX ?? 0, (p.startX ?? 0) + (p.travelX ?? 0), prog);
  const dy = lerp(p.startY ?? 0, (p.startY ?? 0) + (p.travelY ?? 0), prog);
  const scale = lerp(p.startScale ?? 1, p.endScale ?? 1, prog);
  const rot = lerp(p.startRotDeg ?? 0, p.endRotDeg ?? 0, prog);
  const opacity = lerp(p.startOpacity ?? 1, p.endOpacity ?? 1, clamp(rawU * (p.fadeSpeed ?? 1), 0, 1));

  // Velocity-coupled directional blur
  const speedFactor = rawU > 0 && rawU < 1 ? Math.sin(Math.PI * rawU) : 0;
  const blurX = Math.abs(p.travelX ?? 0) > 60 ? (p.maxBlurPx ?? 0) * speedFactor : 0;
  const blurY = Math.abs(p.travelY ?? 0) > 60 ? (p.maxBlurPx ?? 0) * speedFactor : 0;

  return {
    progress: prog,
    rawProgress: rawU,
    x: dx,
    y: dy,
    scale,
    rotationDeg: rot,
    opacity,
    blurX,
    blurY,
    maskEscaped: p.maskEscapeProgress != null ? rawU >= p.maskEscapeProgress : false,
  };
}

export function applyToElement(el, tSec, userParams = {}) {
  if (!el) return null;
  const st = evaluateMotion(tSec, userParams);
  el.style.transform = `translate3d(${st.x.toFixed(2)}px, ${st.y.toFixed(2)}px, 0) scale(${st.scale.toFixed(4)}) rotate(${st.rotationDeg.toFixed(2)}deg)`;
  el.style.opacity = st.opacity.toFixed(3);
  return st;
}

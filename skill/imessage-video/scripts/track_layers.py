#!/usr/bin/env python3
"""
track_layers.py — Layer-Aware Motion & Mask Measurement for iMessage Videos

Key invariants enforced (fixing historical regressions):
  1. Tracks native pixel coordinates directly (NO self-normalization by final displacement!).
  2. Separates parent/phone movement from child/in-screen movement via relative decomposition.
  3. Measures fixed-layer drift relative to its parent on every frame.
  4. Detects screen-mask escape (when a moving object's pixels cross outside the phone screen box).
  5. Estimates directional motion blur kernel along the velocity vector.
  6. Supports automatic moving vs fixed ROI discovery from a donor clip when no ROIs are given.
"""

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np


def load_frames_gray_and_bgr(video_path: Path, start_f: int, end_f: int, scale: float = 0.5):
    cap = cv2.VideoCapture(str(video_path))
    grays = {}
    bgrs = {}
    i = 0
    while True:
        ok, im = cap.read()
        if not ok or i > end_f:
            break
        if i >= start_f:
            bgrs[i] = im
            g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
            if scale != 1.0:
                g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            grays[i] = cv2.GaussianBlur(g, (5, 5), 0).astype(np.float32)
        i += 1
    cap.release()
    return grays, bgrs


def discover_moving_and_fixed_rois(bgrs: dict, start_f: int, end_f: int) -> dict:
    """Automatically identify the dominant moving region and a high-texture fixed region."""
    keys = sorted(bgrs.keys())
    if len(keys) < 2:
        raise RuntimeError("Need at least 2 frames to discover moving/fixed layers")
    h, w = bgrs[keys[0]].shape[:2]
    acc_diff = np.zeros((h, w), dtype=np.float32)
    for k0, k1 in zip(keys[:-1], keys[1:]):
        d = np.mean(np.abs(bgrs[k1].astype(np.float32) - bgrs[k0].astype(np.float32)), axis=2)
        acc_diff += d
    acc_diff /= max(1, len(keys) - 1)

    # Moving mask: top motion energy pixels
    thresh = max(4.0, float(np.percentile(acc_diff, 92)))
    moving_mask = (acc_diff >= thresh).astype(np.uint8) * 255
    moving_mask = cv2.morphologyEx(moving_mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    contours, _ = cv2.findContours(moving_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        mx, my, mw, mh = cv2.boundingRect(largest)
    else:
        mx, my, mw, mh = int(w * 0.2), int(h * 0.35), int(w * 0.6), int(h * 0.3)

    # Fixed mask: textured area (high Sobel gradient) with very low temporal diff
    g0 = cv2.cvtColor(bgrs[keys[0]], cv2.COLOR_BGR2GRAY)
    gx = cv2.Sobel(g0, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g0, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)
    static_textured = ((acc_diff < max(1.5, thresh * 0.15)) & (grad > np.percentile(grad, 80))).astype(np.uint8) * 255
    static_textured = cv2.morphologyEx(static_textured, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    f_contours, _ = cv2.findContours(static_textured, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if f_contours:
        best_fixed = max(f_contours, key=cv2.contourArea)
        fx, fy, fw, fh = cv2.boundingRect(best_fixed)
    else:
        fx, fy, fw, fh = int(w * 0.15), int(h * 0.05), int(w * 0.7), int(h * 0.12)

    return {
        "moving_roi": [int(mx), int(my), int(max(16, mw)), int(max(16, mh))],
        "fixed_roi": [int(fx), int(fy), int(max(16, fw)), int(max(16, fh))],
    }


def track_roi_ecc(grays: dict, roi: list, anchor: int, scale: float = 0.5, mode_name: str = "affine") -> list:
    """Track one ROI across frames using masked ECC chained outward from anchor."""
    x, y, w, h = [float(v) for v in roi]
    H, W = next(iter(grays.values())).shape
    mode_map = {
        "translation": cv2.MOTION_TRANSLATION,
        "similarity": cv2.MOTION_EUCLIDEAN,
        "affine": cv2.MOTION_AFFINE,
        "homography": cv2.MOTION_HOMOGRAPHY,
    }
    mode = mode_map[mode_name]
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 150, 1e-5)
    Sm = np.diag([scale, scale, 1.0])
    Si = np.linalg.inv(Sm)
    H3 = lambda M: np.vstack([M, [0.0, 0.0, 1.0]])

    def mask_for(M):
        pts = np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], dtype=np.float64)
        q = (M @ np.c_[pts, np.ones(4)].T).T
        q = q[:, :2] / q[:, 2:3] * scale
        m = np.zeros((H, W), dtype=np.uint8)
        cv2.fillConvexPoly(m, q.astype(np.int32), 255)
        return m

    def step(src_f, dst_f, M_src):
        Wm = np.eye(3, 3, dtype=np.float32) if mode == cv2.MOTION_HOMOGRAPHY else np.eye(2, 3, dtype=np.float32)
        try:
            cc, Wm = cv2.findTransformECC(grays[dst_f], grays[src_f], Wm, mode, crit, mask_for(M_src), 5)
        except cv2.error:
            return np.eye(3, dtype=np.float64), -1.0
        Wf = Wm.astype(np.float64)
        Wf = Wf if Wf.shape[0] == 3 else H3(Wf)
        return Si @ np.linalg.inv(Wf) @ Sm, float(cc)

    keys = sorted(grays.keys())
    if anchor not in grays:
        anchor = keys[0]

    M = {anchor: np.eye(3, dtype=np.float64)}
    C = {anchor: 1.0}
    anchor_idx = keys.index(anchor)
    for idx in range(anchor_idx + 1, len(keys)):
        f_prev, f_cur = keys[idx - 1], keys[idx]
        T, cc = step(f_prev, f_cur, M[f_prev])
        M[f_cur] = T @ M[f_prev]
        C[f_cur] = cc
    for idx in range(anchor_idx - 1, -1, -1):
        f_next, f_cur = keys[idx + 1], keys[idx]
        T, cc = step(f_next, f_cur, M[f_next])
        M[f_cur] = T @ M[f_next]
        C[f_cur] = cc

    cxa, cya = x + w / 2.0, y + h / 2.0
    rows = []
    for f in keys:
        m = M[f] / M[f][2, 2]
        a, b, c, d, e, ff = m[0, 0], m[1, 0], m[0, 1], m[1, 1], m[0, 2], m[1, 2]
        sc = math.sqrt(max(1e-9, abs(a * d - b * c)))
        rot = math.degrees(math.atan2(b, a))
        q = m @ np.array([cxa, cya, 1.0])
        cx, cy = float(q[0] / q[2]), float(q[1] / q[2])
        rows.append({
            "frame": f,
            "cx": round(cx, 2),
            "cy": round(cy, 2),
            "dx": round(cx - cxa, 2),
            "dy": round(cy - cya, 2),
            "scale": round(sc, 5),
            "rotation_deg": round(rot, 3),
            "ecc_score": round(C[f], 4),
            "matrix2d": [round(float(v), 6) for v in (a, b, c, d, e, ff)],
        })
    return rows


def summarize_trajectory(moving_rows: list, fixed_rows: list | None = None, screen_box: list | None = None) -> dict:
    """Compute absolute native travel, direction, peak velocity, overshoot, fixed-layer drift, and mask escape."""
    if not moving_rows:
        return {}
    start = moving_rows[0]
    end = moving_rows[-1]

    # Relative motion if parent/fixed layer is tracked
    rel_dx = []
    rel_dy = []
    fixed_drift_px = []
    if fixed_rows and len(fixed_rows) == len(moving_rows):
        f0x, f0y = fixed_rows[0]["cx"], fixed_rows[0]["cy"]
        for mr, fr in zip(moving_rows, fixed_rows):
            fdx = fr["cx"] - f0x
            fdy = fr["cy"] - f0y
            fixed_drift_px.append(math.hypot(fdx, fdy))
            rel_dx.append(mr["dx"] - fdx)
            rel_dy.append(mr["dy"] - fdy)
    else:
        rel_dx = [r["dx"] for r in moving_rows]
        rel_dy = [r["dy"] for r in moving_rows]

    abs_dx = rel_dx[-1] - rel_dx[0]
    abs_dy = rel_dy[-1] - rel_dy[0]
    abs_travel_px = math.hypot(abs_dx, abs_dy)
    peak_disp_idx = int(np.argmax([math.hypot(dx - rel_dx[0], dy - rel_dy[0]) for dx, dy in zip(rel_dx, rel_dy)]))
    peak_travel_px = math.hypot(rel_dx[peak_disp_idx] - rel_dx[0], rel_dy[peak_disp_idx] - rel_dy[0])
    overshoot_px = max(0.0, peak_travel_px - abs_travel_px)

    # Frame-to-frame speed in px/frame
    speeds = [0.0]
    for i in range(1, len(moving_rows)):
        speeds.append(math.hypot(rel_dx[i] - rel_dx[i - 1], rel_dy[i] - rel_dy[i - 1]))
    peak_speed_idx = int(np.argmax(speeds))
    peak_speed_px_per_frame = float(speeds[peak_speed_idx])

    # Motion active interval (frames where speed >= 5% of peak and >= 0.75 px/f)
    active_thresh = max(0.75, peak_speed_px_per_frame * 0.08)
    active_indices = [i for i, sp in enumerate(speeds) if sp >= active_thresh]
    move_start_f = moving_rows[max(0, active_indices[0] - 1)]["frame"] if active_indices else start["frame"]
    move_end_f = moving_rows[active_indices[-1]]["frame"] if active_indices else end["frame"]

    # Direction classification
    if abs_travel_px < 2.0 and peak_travel_px < 2.0:
        direction = "static"
    else:
        ref_dx = rel_dx[peak_disp_idx] - rel_dx[0] if peak_travel_px > abs_travel_px * 1.25 else abs_dx
        ref_dy = rel_dy[peak_disp_idx] - rel_dy[0] if peak_travel_px > abs_travel_px * 1.25 else abs_dy
        angle = math.degrees(math.atan2(ref_dy, ref_dx))
        if -45 <= angle <= 45:
            direction = "right"
        elif 45 < angle <= 135:
            direction = "down"
        elif -135 <= angle < -45:
            direction = "up"
        else:
            direction = "left"

    # Optional screen-mask escape detection
    mask_escape_frame = None
    if screen_box:
        sx, sy, sw, sh = screen_box
        for mr in moving_rows:
            if mr["cx"] < sx or mr["cx"] > sx + sw or mr["cy"] < sy or mr["cy"] > sy + sh:
                mask_escape_frame = mr["frame"]
                break

    # Ease classification from velocity peak location
    move_span = max(1, move_end_f - move_start_f)
    peak_pos_ratio = (moving_rows[peak_speed_idx]["frame"] - move_start_f) / move_span
    if overshoot_px >= max(3.0, abs_travel_px * 0.03):
        inferred_ease = "iosSpring"
    elif peak_pos_ratio < 0.35:
        inferred_ease = "easeOutQuart"
    elif peak_pos_ratio > 0.65:
        inferred_ease = "easeInCubic"
    else:
        inferred_ease = "easeInOutCubic"

    return {
        "start_frame": start["frame"],
        "end_frame": end["frame"],
        "move_start_frame": move_start_f,
        "move_end_frame": move_end_f,
        "native_start_xy": [start["cx"], start["cy"]],
        "native_end_xy": [end["cx"], end["cy"]],
        "absolute_dx_px": round(abs_dx, 2),
        "absolute_dy_px": round(abs_dy, 2),
        "absolute_travel_px": round(abs_travel_px, 2),
        "peak_travel_px": round(peak_travel_px, 2),
        "overshoot_px": round(overshoot_px, 2),
        "direction": direction,
        "peak_speed_px_per_frame": round(peak_speed_px_per_frame, 2),
        "peak_speed_frame": moving_rows[peak_speed_idx]["frame"],
        "estimated_blur_std_px": round(peak_speed_px_per_frame * 0.35, 2) if peak_speed_px_per_frame >= 12.0 else 0.0,
        "inferred_ease": inferred_ease,
        "fixed_max_drift_px": round(float(max(fixed_drift_px)), 2) if fixed_drift_px else None,
        "fixed_mean_drift_px": round(float(np.mean(fixed_drift_px)), 2) if fixed_drift_px else None,
        "mask_escape_frame": mask_escape_frame,
    }


def parse_roi(spec: str | None) -> list | None:
    if not spec:
        return None
    parts = [float(x.strip()) for x in spec.split(",")]
    if len(parts) != 4:
        raise ValueError(f"ROI must have 4 values x,y,w,h, got: {spec}")
    return parts


def main():
    ap = argparse.ArgumentParser(description="Track moving & fixed layers in native pixels.")
    ap.add_argument("video", type=Path)
    ap.add_argument("--start-frame", type=int, required=True)
    ap.add_argument("--end-frame", type=int, required=True)
    ap.add_argument("--anchor-frame", type=int, default=None)
    ap.add_argument("--moving-roi", type=str, default=None, help="x,y,w,h in native px (auto-discovered if omitted)")
    ap.add_argument("--fixed-roi", type=str, default=None, help="x,y,w,h of parent/fixed layer (auto-discovered if omitted)")
    ap.add_argument("--screen-box", type=str, default=None, help="x,y,w,h of phone screen clip mask for breakout detection")
    ap.add_argument("--mode", choices=["translation", "similarity", "affine", "homography"], default="affine")
    ap.add_argument("--scale", type=float, default=0.5)
    ap.add_argument("-o", "--out", type=Path, required=True)
    args = ap.parse_args()

    grays, bgrs = load_frames_gray_and_bgr(args.video, args.start_frame, args.end_frame, scale=args.scale)
    auto = None
    moving_roi = parse_roi(args.moving_roi)
    fixed_roi = parse_roi(args.fixed_roi)
    if moving_roi is None or fixed_roi is None:
        auto = discover_moving_and_fixed_rois(bgrs, args.start_frame, args.end_frame)
        if moving_roi is None:
            moving_roi = auto["moving_roi"]
        if fixed_roi is None:
            fixed_roi = auto["fixed_roi"]

    anchor = args.anchor_frame if args.anchor_frame is not None else args.start_frame
    moving_rows = track_roi_ecc(grays, moving_roi, anchor=anchor, scale=args.scale, mode_name=args.mode)
    fixed_rows = track_roi_ecc(grays, fixed_roi, anchor=anchor, scale=args.scale, mode_name="translation")
    summary = summarize_trajectory(moving_rows, fixed_rows, parse_roi(args.screen_box))

    payload = {
        "video": str(args.video),
        "interval": [args.start_frame, args.end_frame],
        "anchor_frame": anchor,
        "mode": args.mode,
        "moving_roi": moving_roi,
        "fixed_roi": fixed_roi,
        "auto_discovered": auto is not None,
        "summary": summary,
        "moving_track": moving_rows,
        "fixed_track": fixed_rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2))
    print(f"Wrote {args.out}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

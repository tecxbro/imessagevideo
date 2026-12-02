#!/usr/bin/env python3
"""
measure_ui_events.py — Frame-Exact UI Onset, Motion-Path & Element Bounding-Box Measurer

General-purpose precision measurement helper for recreating ANY iMessage or UI video:
  1. `onsets` : Detect exact (±0 frame) state-change onset frames inside arbitrary ROI boxes
                (toggles, checkmarks, badges, pills, typing dots, delivered receipts).
  2. `path`   : Track exact native-pixel per-frame (frame, cx, cy, x, y, w, h) trajectories of
                moving foreground objects (flying bubbles, cursors, cards, swipes) using either
                background-subtraction diff centroids or normalized cross-correlation template
                matching, and emit ready-to-use `sampleKeyframePath` JS arrays.
  3. `boxes`  : Measure exact native-pixel ink bounding boxes (x, y, w, h) and dominant colors of
                headlines, pills, buttons, and cards on a reference frame so CSS positioning and
                letter-spacing/width match to ±1 px.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def parse_roi(spec: str) -> tuple[int, int, int, int]:
    parts = [int(v.strip()) for v in spec.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Expected x,y,w,h ROI, got {spec}")
    return parts[0], parts[1], parts[2], parts[3]


def read_frame_range(video: Path, start: int, end: int) -> tuple[dict[int, np.ndarray], float]:
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {video}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    f0 = max(0, start)
    f1 = min(total - 1, end)
    cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    frames = {}
    for fidx in range(f0, f1 + 1):
        ok, bgr = cap.read()
        if not ok:
            break
        frames[fidx] = bgr
    cap.release()
    return frames, fps


def cmd_onsets(args):
    rois = []
    for item in args.roi:
        name, box = item.split("=", 1)
        rois.append((name.strip(), parse_roi(box)))
    f0 = min(args.start_frame, args.baseline_frame if args.baseline_frame is not None else args.start_frame)
    frames, fps = read_frame_range(args.video, f0, args.end_frame)
    base_idx = args.baseline_frame if args.baseline_frame is not None else args.start_frame
    base_frame = frames[base_idx]

    results = []
    for name, (x, y, w, h) in rois:
        base_crop = base_frame[y : y + h, x : x + w].astype(np.float32)
        series = []
        onset_frame = None
        peak_frame = base_idx
        peak_val = 0.0
        for fidx in range(args.start_frame, args.end_frame + 1):
            if fidx not in frames:
                continue
            crop = frames[fidx][y : y + h, x : x + w].astype(np.float32)
            mae = float(np.mean(np.abs(crop - base_crop)))
            frac_changed = float(np.mean(np.max(np.abs(crop - base_crop), axis=2) > args.pixel_delta))
            series.append({"frame": fidx, "mae": round(mae, 3), "frac_changed": round(frac_changed, 4)})
            if onset_frame is None and (mae >= args.mae_threshold or frac_changed >= args.frac_threshold):
                onset_frame = fidx
            if mae > peak_val:
                peak_val = mae
                peak_frame = fidx
        results.append({
            "name": name,
            "roi": [x, y, w, h],
            "baseline_frame": base_idx,
            "onset_frame": onset_frame,
            "onset_time_sec": round(onset_frame / fps, 4) if onset_frame is not None else None,
            "peak_frame": peak_frame,
            "peak_mae": round(peak_val, 3),
            "series": series,
        })

    out = {"video": str(args.video), "fps": fps, "events": results}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2))
    print(json.dumps({
        "video": str(args.video),
        "events": [
            {k: v for k, v in ev.items() if k != "series"}
            for ev in results
        ],
    }, indent=2))


def cmd_path(args):
    sx, sy, sw, sh = parse_roi(args.search_roi)
    f_min = min(args.start_frame, args.bg_frame if args.bg_frame is not None else args.start_frame,
                args.template_frame if args.template_frame is not None else args.start_frame)
    f_max = max(args.end_frame, args.bg_frame if args.bg_frame is not None else args.end_frame,
                args.template_frame if args.template_frame is not None else args.end_frame)
    frames, fps = read_frame_range(args.video, f_min, f_max)

    pts = []
    if args.mode == "diff_centroid":
        bg_idx = args.bg_frame if args.bg_frame is not None else max(0, args.start_frame - 1)
        bg = frames[bg_idx][sy : sy + sh, sx : sx + sw].astype(np.float32)
        for fidx in range(args.start_frame, args.end_frame + 1):
            if fidx not in frames:
                continue
            cur = frames[fidx][sy : sy + sh, sx : sx + sw].astype(np.float32)
            diff = np.max(np.abs(cur - bg), axis=2)
            mask = (diff >= args.diff_threshold).astype(np.uint8)
            if args.morph_k > 1:
                kernel = np.ones((args.morph_k, args.morph_k), np.uint8)
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            ys, xs = np.nonzero(mask)
            if len(xs) < args.min_pixels:
                continue
            # Use largest connected component to reject background shimmer
            num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
            best_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            bx, by, bw, bh, area = [int(v) for v in stats[best_lbl]]
            cx, cy = float(centroids[best_lbl][0]), float(centroids[best_lbl][1])
            pts.append({
                "frame": fidx,
                "cx": round(sx + cx, 2),
                "cy": round(sy + cy, 2),
                "box": [sx + bx, sy + by, bw, bh],
                "area": area,
            })
    else:
        # Normalized cross-correlation template tracking
        if not args.template_roi:
            raise SystemExit("--template-roi x,y,w,h is required for --mode template")
        tx, ty, tw, th = parse_roi(args.template_roi)
        tf = args.template_frame if args.template_frame is not None else args.start_frame
        tmpl = cv2.cvtColor(frames[tf][ty : ty + th, tx : tx + tw], cv2.COLOR_BGR2GRAY)
        for fidx in range(args.start_frame, args.end_frame + 1):
            if fidx not in frames:
                continue
            search = cv2.cvtColor(frames[fidx][sy : sy + sh, sx : sx + sw], cv2.COLOR_BGR2GRAY)
            res = cv2.matchTemplate(search, tmpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            # Sub-pixel parabolic refinement around max_loc
            px, py = float(max_loc[0]), float(max_loc[1])
            if 1 <= max_loc[0] < res.shape[1] - 1:
                l, c, r = res[max_loc[1], max_loc[0] - 1], res[max_loc[1], max_loc[0]], res[max_loc[1], max_loc[0] + 1]
                denom = (l - 2 * c + r)
                if abs(denom) > 1e-6:
                    px += 0.5 * (l - r) / denom
            if 1 <= max_loc[1] < res.shape[0] - 1:
                u, c, d = res[max_loc[1] - 1, max_loc[0]], res[max_loc[1], max_loc[0]], res[max_loc[1] + 1, max_loc[0]]
                denom = (u - 2 * c + d)
                if abs(denom) > 1e-6:
                    py += 0.5 * (u - d) / denom
            bx = sx + px
            by = sy + py
            pts.append({
                "frame": fidx,
                "cx": round(bx + tw * 0.5, 2),
                "cy": round(by + th * 0.5, 2),
                "box": [round(bx, 2), round(by, 2), tw, th],
                "score": round(float(max_val), 4),
            })

    js_array = [[p["frame"], p["cx"], p["cy"]] for p in pts]
    out = {
        "video": str(args.video),
        "fps": fps,
        "mode": args.mode,
        "count": len(pts),
        "points": pts,
        "js_keyframes": js_array,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2))
    print(json.dumps({
        "count": len(pts),
        "first": pts[0] if pts else None,
        "last": pts[-1] if pts else None,
        "js_keyframes": js_array,
    }, indent=2))


def cmd_boxes(args):
    frames, fps = read_frame_range(args.video, args.frame, args.frame)
    frame = frames[args.frame]
    h, w = frame.shape[:2]
    if args.roi:
        rx, ry, rw, rh = parse_roi(args.roi)
    else:
        rx, ry, rw, rh = 0, 0, w, h
    crop = frame[ry : ry + rh, rx : rx + rw]

    # Auto-detect background color from crop border pixels
    border = np.concatenate([crop[0, :], crop[-1, :], crop[:, 0], crop[:, -1]], axis=0)
    bg_bgr = np.median(border, axis=0)
    dist = np.max(np.abs(crop.astype(np.float32) - bg_bgr.astype(np.float32)), axis=2)
    mask = (dist >= args.threshold).astype(np.uint8)

    if args.merge_x > 0 or args.merge_y > 0:
        kx = max(1, args.merge_x)
        ky = max(1, args.merge_y)
        mask_d = cv2.dilate(mask, np.ones((ky, kx), np.uint8), iterations=1)
    else:
        mask_d = mask

    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask_d, connectivity=8)
    boxes = []
    for lbl in range(1, num_labels):
        bx, by, bw, bh, area = [int(v) for v in stats[lbl]]
        if area < args.min_area:
            continue
        # Tighten to original undilated ink pixels within this bbox
        sub = mask[by : by + bh, bx : bx + bw]
        ys, xs = np.nonzero(sub)
        if len(xs) == 0:
            continue
        ix0, ix1 = int(xs.min()), int(xs.max())
        iy0, iy1 = int(ys.min()), int(ys.max())
        ink_bgr = crop[by + iy0 : by + iy1 + 1, bx + ix0 : bx + ix1 + 1][sub[iy0 : iy1 + 1, ix0 : ix1 + 1] > 0]
        med_ink = np.median(ink_bgr, axis=0)
        ink_hex = f"#{int(med_ink[2]):02x}{int(med_ink[1]):02x}{int(med_ink[0]):02x}"
        boxes.append({
            "x": rx + bx + ix0,
            "y": ry + by + iy0,
            "w": ix1 - ix0 + 1,
            "h": iy1 - iy0 + 1,
            "cx": round(rx + bx + 0.5 * (ix0 + ix1), 2),
            "cy": round(ry + by + 0.5 * (iy0 + iy1), 2),
            "ink_hex": ink_hex,
            "ink_pixels": int(len(xs)),
        })
    boxes.sort(key=lambda b: (b["y"], b["x"]))
    bg_hex = f"#{int(bg_bgr[2]):02x}{int(bg_bgr[1]):02x}{int(bg_bgr[0]):02x}"
    out = {
        "video": str(args.video),
        "frame": args.frame,
        "roi": [rx, ry, rw, rh],
        "bg_hex": bg_hex,
        "box_count": len(boxes),
        "boxes": boxes,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


def cmd_bggrid(args):
    """Sample an NxN grid of patch median RGB hexes (especially corners/edges for ambient glows)."""
    frames, fps = read_frame_range(args.video, args.frame, args.frame)
    frame = frames[args.frame]
    h, w = frame.shape[:2]
    n = max(2, args.grid)
    patch = max(4, min(h, w) // 50)
    rows = []
    for r in range(n):
        cy = int(round((r / (n - 1)) * (h - patch - 1))) + patch // 2
        row_cells = []
        for c in range(n):
            cx = int(round((c / (n - 1)) * (w - patch - 1))) + patch // 2
            y0, y1 = max(0, cy - patch // 2), min(h, cy + patch // 2)
            x0, x1 = max(0, cx - patch // 2), min(w, cx + patch // 2)
            med = np.median(frame[y0:y1, x0:x1].reshape(-1, 3), axis=0)
            hx = f"#{int(med[2]):02x}{int(med[1]):02x}{int(med[0]):02x}"
            row_cells.append({"x": cx, "y": cy, "hex": hx, "rgb": [int(med[2]), int(med[1]), int(med[0])]})
        rows.append(row_cells)
    out = {"video": str(args.video), "frame": args.frame, "width": w, "height": h, "grid": n, "samples": rows}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2))
    print(json.dumps({
        "frame": args.frame,
        "width": w,
        "height": h,
        "hex_matrix": [[cell["hex"] for cell in row] for row in rows],
    }, indent=2))


def cmd_bezel(args):
    """Measure exact dark phone bezel outer/inner bounding box, thickness, and corner radius on a frame."""
    frames, _ = read_frame_range(args.video, args.frame, args.frame)
    frame = frames[args.frame]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if args.roi:
        rx, ry, rw, rh = parse_roi(args.roi)
    else:
        rx, ry, rw, rh = 0, 0, w, h
    crop = gray[ry : ry + rh, rx : rx + rw]
    dark = (crop <= args.dark_threshold).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    if num_labels <= 1:
        raise SystemExit("No dark bezel contour found; adjust --dark-threshold or --roi")
    # Pick largest dark component by bounding-box area
    best = max(range(1, num_labels), key=lambda i: int(stats[i, cv2.CC_STAT_WIDTH]) * int(stats[i, cv2.CC_STAT_HEIGHT]))
    bx, by, bw, bh, area = [int(v) for v in stats[best]]
    comp = (labels[by : by + bh, bx : bx + bw] == best).astype(np.uint8)
    # Estimate horizontal bezel thickness at mid-height
    mid_y = bh // 2
    row = comp[mid_y, :]
    left_thick = int(np.argmin(row)) if np.any(row == 0) else 0
    right_thick = int(np.argmin(row[::-1])) if np.any(row == 0) else 0
    # Estimate top bezel thickness at mid-width
    col = comp[:, bw // 2]
    top_thick = int(np.argmin(col)) if np.any(col == 0) else 0
    # Estimate outer top-left corner radius by scanning diagonal from (0,0) to first dark pixel
    diag_dist = 0
    for d in range(min(bw, bh) // 2):
        if comp[d, d] > 0:
            diag_dist = d
            break
    # For a circle of radius R tangent to top/left edges, corner-to-arc diagonal is R*(1 - 1/sqrt(2)) = 0.2929*R
    est_radius = round(diag_dist / 0.292893, 1) if diag_dist > 0 else 0.0
    out = {
        "video": str(args.video),
        "frame": args.frame,
        "outer_box": {"x": rx + bx, "y": ry + by, "w": bw, "h": bh},
        "bezel_thickness_px": {"left": left_thick, "right": right_thick, "top": top_thick},
        "estimated_outer_radius_px": est_radius,
        "inner_screen_box": {
            "x": rx + bx + left_thick,
            "y": ry + by + top_thick,
            "w": max(0, bw - left_thick - right_thick),
            "h": max(0, bh - top_thick),
        },
        "dark_pixels": area,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


def main():
    ap = argparse.ArgumentParser(description="Frame-exact UI onset, motion-path, and ink bounding-box measurer.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_on = sub.add_parser("onsets", help="Detect exact (±0f) UI state-change onsets in ROIs.")
    p_on.add_argument("video", type=Path)
    p_on.add_argument("--start-frame", type=int, required=True)
    p_on.add_argument("--end-frame", type=int, required=True)
    p_on.add_argument("--baseline-frame", type=int, default=None)
    p_on.add_argument("--roi", action="append", required=True, help="name=x,y,w,h (repeatable)")
    p_on.add_argument("--mae-threshold", type=float, default=3.5)
    p_on.add_argument("--frac-threshold", type=float, default=0.03)
    p_on.add_argument("--pixel-delta", type=float, default=18.0)
    p_on.add_argument("-o", "--out", type=Path, default=None)

    p_path = sub.add_parser("path", help="Extract exact per-frame (frame, cx, cy) path of a moving element.")
    p_path.add_argument("video", type=Path)
    p_path.add_argument("--start-frame", type=int, required=True)
    p_path.add_argument("--end-frame", type=int, required=True)
    p_path.add_argument("--search-roi", type=str, required=True, help="x,y,w,h search window")
    p_path.add_argument("--mode", choices=["diff_centroid", "template"], default="diff_centroid")
    p_path.add_argument("--bg-frame", type=int, default=None, help="Static background reference frame for diff_centroid")
    p_path.add_argument("--template-roi", type=str, default=None, help="x,y,w,h template box for template mode")
    p_path.add_argument("--template-frame", type=int, default=None)
    p_path.add_argument("--diff-threshold", type=float, default=20.0)
    p_path.add_argument("--morph-k", type=int, default=3)
    p_path.add_argument("--min-pixels", type=int, default=20)
    p_path.add_argument("-o", "--out", type=Path, default=None)

    p_box = sub.add_parser("boxes", help="Measure exact native ink bounding boxes for headlines, pills, and cards.")
    p_box.add_argument("video", type=Path)
    p_box.add_argument("--frame", type=int, required=True)
    p_box.add_argument("--roi", type=str, default=None, help="Optional x,y,w,h crop")
    p_box.add_argument("--threshold", type=float, default=16.0)
    p_box.add_argument("--merge-x", type=int, default=18, help="Horizontal dilation to merge words into a line box")
    p_box.add_argument("--merge-y", type=int, default=4, help="Vertical dilation")
    p_box.add_argument("--min-area", type=int, default=40)
    p_box.add_argument("-o", "--out", type=Path, default=None)

    p_bg = sub.add_parser("bggrid", help="Sample an NxN background/glow RGB hex grid on a frame.")
    p_bg.add_argument("video", type=Path)
    p_bg.add_argument("--frame", type=int, required=True)
    p_bg.add_argument("--grid", type=int, default=5)
    p_bg.add_argument("-o", "--out", type=Path, default=None)

    p_bz = sub.add_parser("bezel", help="Measure exact phone bezel outer box, thickness, and corner radius on a frame.")
    p_bz.add_argument("video", type=Path)
    p_bz.add_argument("--frame", type=int, required=True)
    p_bz.add_argument("--roi", type=str, default=None)
    p_bz.add_argument("--dark-threshold", type=int, default=60)
    p_bz.add_argument("-o", "--out", type=Path, default=None)

    args = ap.parse_args()
    if args.cmd == "onsets":
        cmd_onsets(args)
    elif args.cmd == "path":
        cmd_path(args)
    elif args.cmd == "boxes":
        cmd_boxes(args)
    elif args.cmd == "bggrid":
        cmd_bggrid(args)
    elif args.cmd == "bezel":
        cmd_bezel(args)


if __name__ == "__main__":
    main()

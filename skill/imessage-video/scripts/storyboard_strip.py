#!/usr/bin/env python3
"""
storyboard_strip.py — Dense Storyboard & Frame-by-Frame Measurement Strip Generator

Extracts evenly spaced beats across a whole MP4 or frame-by-frame strips of a
specific interval, and optionally samples background colors / edge gradients so an
agent recreating any iMessage film can inspect every UI beat, copy string, cut,
and motion curve accurately.
"""

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def rgb_hex(bgr_arr: np.ndarray) -> str:
    b, g, r = [int(round(float(x))) for x in bgr_arr]
    return f"#{r:02x}{g:02x}{b:02x}"


def sample_frame_palette(frame_bgr: np.ndarray) -> dict:
    h, w = frame_bgr.shape[:2]
    m = max(4, min(h, w) // 40)
    corners = {
        "top_left": rgb_hex(frame_bgr[:m, :m].mean(axis=(0, 1))),
        "top_right": rgb_hex(frame_bgr[:m, -m:].mean(axis=(0, 1))),
        "bottom_left": rgb_hex(frame_bgr[-m:, :m].mean(axis=(0, 1))),
        "bottom_right": rgb_hex(frame_bgr[-m:, -m:].mean(axis=(0, 1))),
        "center": rgb_hex(frame_bgr[h // 2 - m : h // 2 + m, w // 2 - m : w // 2 + m].mean(axis=(0, 1))),
    }
    luma = float(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY).mean())
    return {"corners": corners, "mean_luma": round(luma, 2)}


def make_grid(tiles: list[tuple[str, np.ndarray]], cols: int, tile_w: int, out_path: Path):
    if not tiles:
        return
    h0, w0 = tiles[0][1].shape[:2]
    tile_h = max(60, int(round(tile_w * (h0 / max(1, w0)))))
    label_h = 24
    rows = math.ceil(len(tiles) / cols)
    canvas = Image.new("RGB", (cols * tile_w, rows * (tile_h + label_h)), (18, 18, 22))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, bgr) in enumerate(tiles):
        r, c = divmod(idx, cols)
        x0, y0 = c * tile_w, r * (tile_h + label_h)
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(rgb).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        canvas.paste(im, (x0, y0 + label_h))
        draw.rectangle([x0, y0, x0 + tile_w, y0 + label_h], fill=(24, 24, 28))
        draw.text((x0 + 6, y0 + 5), label, fill=(240, 240, 245))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)


def main():
    ap = argparse.ArgumentParser(description="Generate dense storyboard or frame-by-frame strips + color samples.")
    ap.add_argument("video", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True, help="Output PNG path")
    ap.add_argument("--json-out", type=Path, default=None, help="Optional JSON metadata/palette output")
    ap.add_argument("--start-frame", type=int, default=0)
    ap.add_argument("--end-frame", type=int, default=None)
    ap.add_argument("--step", type=int, default=None, help="Frame stride (overrides --every-sec)")
    ap.add_argument("--every-sec", type=float, default=0.5, help="Sampling interval in seconds when --step omitted")
    ap.add_argument("--frames", type=str, default=None, help="Explicit comma-separated frame indices")
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--tile-w", type=int, default=320)
    ap.add_argument("--crop", type=str, default=None, help="Optional x,y,w,h crop in native pixels")
    ap.add_argument("--ruler", action="store_true", help="Overlay native pixel coordinate grid lines (10%% steps) for exact CSS layout measurement")
    args = ap.parse_args()

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {args.video}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    crop_box = None
    if args.crop:
        cx, cy, cw, ch = [int(v) for v in args.crop.split(",")]
        crop_box = (max(0, cx), max(0, cy), max(1, cw), max(1, ch))

    if args.frames:
        indices = sorted({max(0, min(total - 1, int(x.strip()))) for x in args.frames.split(",") if x.strip()})
    else:
        f0 = max(0, args.start_frame)
        f1 = min(total - 1, args.end_frame if args.end_frame is not None else total - 1)
        step = args.step if args.step is not None else max(1, int(round(fps * args.every_sec)))
        indices = list(range(f0, f1 + 1, step))
        if indices and indices[-1] != f1:
            indices.append(f1)

    tiles = []
    samples = []
    for fidx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
        ok, frame = cap.read()
        if not ok:
            continue
        pal = sample_frame_palette(frame)
        vis = frame.copy() if args.ruler else frame
        if args.ruler:
            fh, fw = vis.shape[:2]
            for pct in range(10, 100, 10):
                gx = int(round(fw * pct / 100.0))
                gy = int(round(fh * pct / 100.0))
                cv2.line(vis, (gx, 0), (gx, fh - 1), (0, 200, 255), 1)
                cv2.line(vis, (0, gy), (fw - 1, gy), (0, 200, 255), 1)
                cv2.putText(vis, str(gx), (gx + 4, 24), cv2.FONT_HERSHEY_SIMPLEX, max(0.5, fw / 2400.0), (0, 140, 220), 2)
                cv2.putText(vis, str(gy), (6, gy - 6), cv2.FONT_HERSHEY_SIMPLEX, max(0.5, fw / 2400.0), (0, 140, 220), 2)
        if crop_box is not None:
            cx, cy, cw, ch = crop_box
            vis = vis[cy : cy + ch, cx : cx + cw]
        t_sec = fidx / fps
        tiles.append((f"f{fidx:04d} ({t_sec:5.2f}s) {pal['corners']['top_left']}", vis))
        samples.append({"frame": fidx, "time_sec": round(t_sec, 4), **pal})
    cap.release()

    make_grid(tiles, args.cols, args.tile_w, args.out)
    meta = {
        "video": str(args.video),
        "width": width,
        "height": height,
        "fps": fps,
        "total_frames": total,
        "sampled_count": len(samples),
        "output_png": str(args.out),
        "samples": samples,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(meta, indent=2))
    print(f"Wrote {args.out} ({len(samples)} tiles, {width}x{height} @ {fps:.3f} fps)")


if __name__ == "__main__":
    main()

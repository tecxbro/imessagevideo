#!/usr/bin/env python3
"""
diff_sheet.py — Side-by-Side Source | Candidate | 4x Amplified RGB Diff Diagnostic Sheet

Computes exact frame-by-frame RGB (0-255) MAE on the native clock, reports per-shot
mean/p95 MAE and worst failing frames, and renders a 3-column diagnostic PNG sheet
so an agent can iterate on any HyperFrames recreation with surgical precision.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def read_all_frames_rgb(path: Path) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    frames = []
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames, fps


def main():
    ap = argparse.ArgumentParser(description="Compute per-frame RGB MAE and render Source|Candidate|4xDiff sheet.")
    ap.add_argument("reference", type=Path)
    ap.add_argument("candidate", type=Path)
    ap.add_argument("-o", "--out-png", type=Path, required=True)
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--frames", type=str, default=None, help="Explicit comma-separated frame indices")
    ap.add_argument("--worst-k", type=int, default=8, help="Include top-K highest-MAE frames when --frames omitted")
    ap.add_argument("--even-k", type=int, default=8, help="Also include K evenly spaced frames")
    ap.add_argument("--tile-w", type=int, default=320)
    ap.add_argument("--shots-json", type=Path, default=None, help="Optional analyze_video manifest.json for per-shot stats")
    args = ap.parse_args()

    ref_frames, ref_fps = read_all_frames_rgb(args.reference)
    cand_frames, cand_fps = read_all_frames_rgb(args.candidate)
    n = min(len(ref_frames), len(cand_frames))
    if n == 0:
        raise SystemExit("Empty video input")

    h, w = ref_frames[0].shape[:2]
    maes = []
    for i in range(n):
        r = ref_frames[i]
        c = cand_frames[i]
        if c.shape[:2] != (h, w):
            c = cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA)
        mae = float(np.mean(np.abs(r.astype(np.float32) - c.astype(np.float32))))
        maes.append(mae)

    arr = np.array(maes, dtype=np.float64)
    summary = {
        "reference_frames": len(ref_frames),
        "candidate_frames": len(cand_frames),
        "compared_frames": n,
        "ref_fps": ref_fps,
        "cand_fps": cand_fps,
        "mean_mae": round(float(arr.mean()), 3),
        "p95_mae": round(float(np.percentile(arr, 95)), 3),
        "max_mae": round(float(arr.max()), 3),
        "max_mae_frame": int(np.argmax(arr)),
        "pass_mean_le_6": bool(arr.mean() <= 6.0),
        "pass_p95_le_10": bool(np.percentile(arr, 95) <= 10.0),
    }

    if args.shots_json and args.shots_json.exists():
        man = json.loads(args.shots_json.read_text())
        shot_stats = []
        for s in man.get("shots", []):
            sf = max(0, int(s["start_frame"]))
            ef = min(n - 1, int(s["end_frame"]))
            if ef >= sf:
                sub = arr[sf : ef + 1]
                shot_stats.append({
                    "shot_index": s["shot_index"],
                    "start_frame": sf,
                    "end_frame": ef,
                    "mean_mae": round(float(sub.mean()), 3),
                    "p95_mae": round(float(np.percentile(sub, 95)), 3),
                    "worst_frame": int(sf + np.argmax(sub)),
                    "worst_mae": round(float(sub.max()), 3),
                })
        summary["shots"] = shot_stats

    if args.frames:
        chosen = sorted({max(0, min(n - 1, int(x.strip()))) for x in args.frames.split(",") if x.strip()})
    else:
        even_idx = np.linspace(0, n - 1, max(1, args.even_k), dtype=int).tolist()
        worst_idx = np.argsort(arr)[::-1][: max(0, args.worst_k)].tolist()
        chosen = sorted(set(even_idx + worst_idx))

    tile_w = args.tile_w
    tile_h = max(60, int(round(tile_w * (h / max(1, w)))))
    label_h = 26
    canvas = Image.new("RGB", (tile_w * 3, len(chosen) * (tile_h + label_h)), (16, 16, 20))
    draw = ImageDraw.Draw(canvas)

    for row, fidx in enumerate(chosen):
        y0 = row * (tile_h + label_h)
        r = ref_frames[fidx]
        c = cand_frames[fidx]
        if c.shape[:2] != (h, w):
            c = cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA)
        diff = np.clip(np.abs(r.astype(np.int16) - c.astype(np.int16)) * 4, 0, 255).astype(np.uint8)
        for col, (arr_img, title) in enumerate([
            (r, f"REF f{fidx:04d} ({fidx / ref_fps:5.2f}s)"),
            (c, f"CAND f{fidx:04d} | MAE={maes[fidx]:.2f}"),
            (diff, f"4x RGB DIFF (max={int(np.max(np.abs(r.astype(np.int16) - c.astype(np.int16))))})"),
        ]):
            x0 = col * tile_w
            im = Image.fromarray(arr_img).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0 + label_h))
            draw.rectangle([x0, y0, x0 + tile_w, y0 + label_h], fill=(24, 24, 30))
            draw.text((x0 + 8, y0 + 6), title, fill=(242, 242, 248))

    args.out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.out_png)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

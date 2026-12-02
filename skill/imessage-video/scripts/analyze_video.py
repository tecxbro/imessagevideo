#!/usr/bin/env python3
"""
analyze_video.py — MP4 -> Editable Scene Analysis & Measurement Pipeline (Stage 1)

Recovers:
  1. Exact native frame clock (width, height, rational fps, float fps, presented frame count, duration)
  2. Hard cuts & UI state cuts (dual pixel-MAE + histogram + optional HyperFrames measure cuts)
  3. Per-shot contact sheets and consecutive-frame strips across every cut & major motion peak
  4. Optional rea-video survey/decompose summary (explicitly records VLM mode vs deterministic mode)
  5. Salient audio onsets, loudness (integrated LUFS, true peak), and frame-aligned audio cue map

Usage:
  python3 analyze_video.py <input.mp4> -o <analysis_dir> [--run-rea-video] [--vlm] [--cut-threshold 12.0]
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe_video(video_path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-count_frames",
        "-show_entries", "stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_read_frames,nb_frames,duration,sample_rate,channels",
        "-show_entries", "format=duration,size,bit_rate",
        "-of", "json",
        str(video_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    data = json.loads(out)
    vstream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    astream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not vstream:
        raise RuntimeError(f"No video stream found in {video_path}")

    r_fps = vstream.get("r_frame_rate", "30/1")
    fps_frac = Fraction(r_fps)
    fps_float = float(fps_frac)
    nb_frames = int(vstream.get("nb_read_frames") or vstream.get("nb_frames") or 0)
    duration = nb_frames / fps_float if nb_frames > 0 else float(vstream.get("duration") or data["format"]["duration"])

    return {
        "path": str(video_path),
        "sha256": sha256_file(video_path),
        "width": int(vstream["width"]),
        "height": int(vstream["height"]),
        "r_frame_rate": r_fps,
        "fps": round(fps_float, 6),
        "presented_frames": nb_frames,
        "duration_sec": round(duration, 6),
        "video_codec": vstream.get("codec_name"),
        "has_audio": astream is not None,
        "audio_codec": astream.get("codec_name") if astream else None,
        "audio_sample_rate": int(astream["sample_rate"]) if astream and astream.get("sample_rate") else None,
        "audio_channels": int(astream["channels"]) if astream and astream.get("channels") else None,
    }


def analyze_frames_and_cuts(video_path: Path, clock: dict, cut_threshold: float = 14.0):
    """Scan every native frame at low-res to compute frame-to-frame MAE, histogram chi-sq, motion energy, and hard cuts."""
    cap = cv2.VideoCapture(str(video_path))
    thumbs = []
    mae_series = [0.0]
    hist_series = [0.0]
    edge_series = [0.0]
    prev_small = None
    prev_hist = None
    prev_edges = None

    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        small = cv2.resize(frame, (320, max(180, int(320 * clock["height"] / clock["width"]))), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        hist = cv2.calcHist([cv2.cvtColor(small, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist)

        if prev_small is not None:
            mae = float(np.mean(np.abs(small.astype(np.float32) - prev_small.astype(np.float32))))
            hdiff = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA))
            ediff = float(np.mean(np.abs(edges.astype(np.float32) - prev_edges.astype(np.float32))) / 255.0)
            mae_series.append(round(mae, 4))
            hist_series.append(round(hdiff, 4))
            edge_series.append(round(ediff, 4))
        prev_small = small
        prev_hist = hist
        prev_edges = edges
        idx += 1
    cap.release()

    # Detect hard cuts: sharp local spike in MAE or combined histogram+edge discontinuity
    n = len(mae_series)
    cuts = []
    for f in range(1, n):
        m = mae_series[f]
        h = hist_series[f]
        e = edge_series[f]
        prev_m = mae_series[f - 1]
        next_m = mae_series[f + 1] if f + 1 < n else 0.0
        local_med = float(np.median(mae_series[max(0, f - 4):min(n, f + 5)]))
        is_hard_mae = m >= cut_threshold and m > max(local_med * 2.5, 8.0) and m >= prev_m * 1.35 and m >= next_m * 1.25
        is_ui_cut = (h >= 0.28 and e >= 0.045 and m >= 5.5) and m >= prev_m * 1.5
        if is_hard_mae or is_ui_cut:
            if not cuts or (f - cuts[-1]["frame"]) >= 3:
                cuts.append({
                    "frame": f,
                    "time_sec": round(f / clock["fps"], 6),
                    "mae": m,
                    "hist_diff": h,
                    "edge_diff": e,
                    "kind": "hard_cut" if is_hard_mae else "ui_state_cut",
                })

    # Build shots table
    boundaries = [0] + [c["frame"] for c in cuts] + [n]
    shots = []
    for i in range(len(boundaries) - 1):
        a, b = boundaries[i], boundaries[i + 1] - 1
        if b < a:
            continue
        seg_mae = mae_series[a + 1:b + 1] if b > a else [0.0]
        shots.append({
            "shot_index": i + 1,
            "start_frame": a,
            "end_frame": b,
            "frame_count": b - a + 1,
            "start_sec": round(a / clock["fps"], 6),
            "end_sec": round((b + 1) / clock["fps"], 6),
            "duration_sec": round((b - a + 1) / clock["fps"], 6),
            "mean_motion_mae": round(float(np.mean(seg_mae)), 4),
            "peak_motion_mae": round(float(np.max(seg_mae)), 4),
            "peak_motion_frame": int(a + 1 + int(np.argmax(seg_mae))) if b > a else a,
        })

    return {
        "total_scanned_frames": n,
        "cuts": cuts,
        "shots": shots,
        "motion_energy_mae": mae_series,
    }


def extract_frames_to_sheet(video_path: Path, frame_indices: list, out_png: Path, tile_w: int = 360, cols: int = 4):
    if not frame_indices:
        return
    wanted = sorted(set(int(f) for f in frame_indices if f >= 0))
    cap = cv2.VideoCapture(str(video_path))
    grabbed = {}
    max_f = wanted[-1]
    wanted_set = set(wanted)
    i = 0
    while i <= max_f:
        ok, frame = cap.read()
        if not ok:
            break
        if i in wanted_set:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            th = max(1, int(round(tile_w * h / w)))
            img = Image.fromarray(rgb).resize((tile_w, th), Image.Resampling.LANCZOS)
            grabbed[i] = img
        i += 1
    cap.release()

    if not grabbed:
        return
    sample = next(iter(grabbed.values()))
    tw, th = sample.size
    rows = math.ceil(len(wanted) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 24)), (18, 18, 20))
    draw = ImageDraw.Draw(sheet)
    for idx, f in enumerate(wanted):
        if f not in grabbed:
            continue
        r, c = divmod(idx, cols)
        x0, y0 = c * tw, r * (th + 24)
        sheet.paste(grabbed[f], (x0, y0 + 24))
        draw.rectangle([x0, y0, x0 + tw, y0 + 24], fill=(28, 28, 32))
        draw.text((x0 + 8, y0 + 5), f"f{f:04d}", fill=(240, 240, 245))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)


def analyze_audio(video_path: Path, clock: dict) -> dict:
    if not clock["has_audio"]:
        return {"has_audio": False, "integrated_lufs": None, "true_peak_db": None, "onsets": []}
    proc = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(video_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True
    )
    stderr = proc.stderr
    summ = stderr[stderr.rfind("Summary:"):] if "Summary:" in stderr else stderr
    m_i = re.search(r"I:\s+(-?[\d.]+)\s+LUFS", summ)
    m_tp = re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS", summ)
    lufs = float(m_i.group(1)) if m_i else None
    tp = float(m_tp.group(1)) if m_tp else None

    # Spectral flux onset extraction
    sr = 22050
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(video_path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    )
    samples = np.frombuffer(raw, dtype=np.float32)
    onsets = []
    if len(samples) >= 1024:
        hop, win = 256, 1024
        n_frames = 1 + (len(samples) - win) // hop
        frames = np.lib.stride_tricks.as_strided(
            samples, (n_frames, win), (samples.strides[0] * hop, samples.strides[0])
        )
        mag = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1))
        flux = np.concatenate([[0.0], np.maximum(0.0, np.diff(np.log1p(mag), axis=0)).sum(axis=1)])
        flux_z = (flux - flux.mean()) / (flux.std() + 1e-9)
        win_k = 4
        for idx in range(win_k, len(flux_z) - win_k):
            if flux_z[idx] > 1.2 and flux_z[idx] == flux_z[idx - win_k:idx + win_k + 1].max():
                t_sec = idx * hop / sr
                onsets.append({
                    "time_sec": round(t_sec, 4),
                    "frame": int(round(t_sec * clock["fps"])),
                    "strength_z": round(float(flux_z[idx]), 3),
                })

    return {
        "has_audio": True,
        "integrated_lufs": lufs,
        "true_peak_db": tp,
        "onset_count": len(onsets),
        "onsets": onsets,
    }


def run_hyperframes_measure_cuts(video_path: Path) -> dict:
    """Optionally invoke local HyperFrames measure cuts if npx hyperframes is available."""
    try:
        proc = subprocess.run(
            ["npx", "-y", "hyperframes", "measure", "cuts", str(video_path), "--json"],
            capture_output=True, text=True, timeout=120
        )
        if proc.returncode == 0 and proc.stdout.strip().startswith("{"):
            return {"status": "ok", "route": "local_hyperframes_measure", "result": json.loads(proc.stdout)}
        return {"status": "fallback", "route": "python_ffmpeg_opencv", "note": proc.stderr.strip()[:300]}
    except Exception as exc:
        return {"status": "fallback", "route": "python_ffmpeg_opencv", "note": str(exc)}


def run_rea_video(video_path: Path, out_dir: Path, use_vlm: bool = False) -> dict:
    rea_bin = shutil.which("rea-video")
    if not rea_bin:
        venv_rea = Path(sys.executable).parent / "rea-video"
        if venv_rea.exists():
            rea_bin = str(venv_rea)
    if not rea_bin:
        return {"ran": False, "vlm_mode": "unavailable", "note": "rea-video binary not found"}

    rea_out = out_dir / "rea_video"
    cmd = [rea_bin, "decompose", str(video_path), "-o", str(rea_out), "--lang", "en"]
    if use_vlm:
        cmd.append("--vlm")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    return {
        "ran": proc.returncode == 0,
        "vlm_mode": "vlm_requested" if use_vlm else "deterministic_no_vlm",
        "returncode": proc.returncode,
        "output_dir": str(rea_out),
        "video_md": str(rea_out / "VIDEO.md") if (rea_out / "VIDEO.md").exists() else None,
        "stderr_tail": proc.stderr.strip()[-400:],
    }


def main():
    ap = argparse.ArgumentParser(description="Analyze an iMessage video MP4 into native clock, cuts, strips, and audio cues.")
    ap.add_argument("video", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--cut-threshold", type=float, default=14.0)
    ap.add_argument("--no-hf-measure", action="store_true", help="Skip local `npx hyperframes measure cuts`")
    ap.add_argument("--run-rea-video", action="store_true", help="Also run `rea-video decompose`")
    ap.add_argument("--vlm", action="store_true", help="Pass --vlm to rea-video if configured")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    clock = probe_video(args.video)
    structure = analyze_frames_and_cuts(args.video, clock, cut_threshold=args.cut_threshold)
    hf_measure = {"status": "skipped"} if args.no_hf_measure else run_hyperframes_measure_cuts(args.video)

    # Prefer HyperFrames measure cuts when available (catches multi-frame whip & white-to-white UI cuts)
    if hf_measure.get("status") == "ok" and hf_measure.get("result", {}).get("ok"):
        hf_cuts = hf_measure["result"].get("cuts", [])
        if hf_cuts:
            merged_cuts = [
                {
                    "frame": int(c["frame"]),
                    "time_sec": round(int(c["frame"]) / clock["fps"], 6),
                    "change": c.get("change"),
                    "span_frames": c.get("frames", 1),
                    "kind": "hf_measured_cut",
                }
                for c in hf_cuts
                if 0 < int(c["frame"]) < clock["presented_frames"]
            ]
            if merged_cuts:
                structure["cuts"] = merged_cuts
                boundaries = [0] + [c["frame"] for c in merged_cuts] + [clock["presented_frames"]]
                mae_s = structure["motion_energy_mae"]
                shots = []
                for i in range(len(boundaries) - 1):
                    a, b = boundaries[i], boundaries[i + 1] - 1
                    if b < a:
                        continue
                    seg = mae_s[a + 1:b + 1] if b > a else [0.0]
                    shots.append({
                        "shot_index": i + 1,
                        "start_frame": a,
                        "end_frame": b,
                        "frame_count": b - a + 1,
                        "start_sec": round(a / clock["fps"], 6),
                        "end_sec": round((b + 1) / clock["fps"], 6),
                        "duration_sec": round((b - a + 1) / clock["fps"], 6),
                        "mean_motion_mae": round(float(np.mean(seg)), 4),
                        "peak_motion_mae": round(float(np.max(seg)), 4),
                        "peak_motion_frame": int(a + 1 + int(np.argmax(seg))) if b > a else a,
                    })
                structure["shots"] = shots

    audio = analyze_audio(args.video, clock)

    # Save overview contact sheet (first, middle, last of each shot)
    overview_frames = []
    for s in structure["shots"]:
        mid = (s["start_frame"] + s["end_frame"]) // 2
        overview_frames.extend([s["start_frame"], mid, s["end_frame"]])
    extract_frames_to_sheet(args.video, overview_frames, args.out / "overview_shots.png", tile_w=360, cols=3)

    # Save consecutive-frame cut verification strips (c-2..c+2) for every detected cut
    cut_strip_dir = args.out / "cut_strips"
    for idx, c in enumerate(structure["cuts"], 1):
        cf = c["frame"]
        strip = [max(0, min(clock["presented_frames"] - 1, cf + d)) for d in (-2, -1, 0, 1, 2)]
        extract_frames_to_sheet(args.video, strip, cut_strip_dir / f"cut_{idx:02d}_f{cf:04d}.png", tile_w=300, cols=5)

    rea_result = run_rea_video(args.video, args.out, use_vlm=args.vlm) if args.run_rea_video else {"ran": False, "vlm_mode": "not_requested"}

    manifest = {
        "schema_version": "1.0.0",
        "clock": clock,
        "shots": structure["shots"],
        "cuts": structure["cuts"],
        "audio": audio,
        "tooling_route": {
            "hyperframes_pro": False,
            "hyperframes_measure": hf_measure,
            "rea_video": rea_result,
        },
        "artifacts": {
            "overview_shots": str(args.out / "overview_shots.png"),
            "cut_strips_dir": str(cut_strip_dir),
        },
    }
    manifest_path = args.out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"Wrote {manifest_path}")
    print(f"Clock: {clock['width']}x{clock['height']} @ {clock['r_frame_rate']} ({clock['fps']} fps), {clock['presented_frames']} frames, {clock['duration_sec']}s")
    print(f"Detected {len(structure['cuts'])} cuts across {len(structure['shots'])} shots; audio LUFS={audio['integrated_lufs']} ({audio.get('onset_count', 0)} onsets)")


if __name__ == "__main__":
    main()

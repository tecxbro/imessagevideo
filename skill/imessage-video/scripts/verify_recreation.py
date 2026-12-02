#!/usr/bin/env python3
"""
verify_recreation.py — Rigorous Recreation, Motion, Cut-Leak & Audio Verification Gate

Enforces every regression check derived from the historical failure audit & acceptance rules:
  1. Exact native clock (width, height, r_frame_rate, presented_frames, duration)
  2. Hard-cut alignment (every reference cut matched on exact frame; no extra cuts)
  3. Obsolete-layer / cut-leak guard (verifies prior-shot layer does NOT persist past cut)
  4. Native geometry & motion check (NEVER normalizes trajectory by own final displacement!
     Explicitly compares native start position, absolute travel dx/dy, direction, timing,
     landing, per-axis error <= 4px on >=95% frames & <=8px max scaled by width/2000,
     and fixed-layer drift <= 2px scaled by width/2000)
  5. Documented RGB 0-255 picture error (per-shot mean MAE <= 6, p95 <= 10; ROI p95 <= 15)
  6. Sound check (integrated LUFS within 2 LU, salient cues within 1 picture frame)
  7. Reference-independence audit (verifies project files contain no reference MP4 embeds)
"""

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from analyze_video import analyze_audio, analyze_frames_and_cuts, probe_video
from track_layers import load_frames_gray_and_bgr, summarize_trajectory, track_roi_ecc


def compare_rgb_frames(ref_path: Path, cand_path: Path, shots: list, rois: list | None = None, out_dir: Path | None = None) -> dict:
    """Compare every frame in documented BGR->RGB 0..255 uint8 space."""
    cap_r = cv2.VideoCapture(str(ref_path))
    cap_c = cv2.VideoCapture(str(cand_path))
    frame_maes = []
    roi_maes = {r["name"]: [] for r in (rois or [])}
    worst_samples = []

    idx = 0
    while True:
        ok_r, fr = cap_r.read()
        ok_c, fc = cap_c.read()
        if not ok_r or not ok_c:
            break
        if fr.shape != fc.shape:
            fc = cv2.resize(fc, (fr.shape[1], fr.shape[0]), interpolation=cv2.INTER_AREA)
        # Documented RGB conversion: OpenCV BGR -> RGB float32 on 0-255 scale
        rgb_r = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB).astype(np.float32)
        rgb_c = cv2.cvtColor(fc, cv2.COLOR_BGR2RGB).astype(np.float32)
        diff = np.abs(rgb_r - rgb_c)
        mae = float(np.mean(diff))
        frame_maes.append(mae)

        for r in (rois or []):
            sf, ef = r.get("start_frame", 0), r.get("end_frame", 10**9)
            if sf <= idx <= ef:
                x, y, w, h = [int(v) for v in r["box"]]
                sub = diff[y:y + h, x:x + w]
                if sub.size > 0:
                    roi_maes[r["name"]].append(float(np.mean(sub)))

        if len(worst_samples) < 6 or mae > worst_samples[-1][0]:
            worst_samples.append((mae, idx, rgb_r.astype(np.uint8), rgb_c.astype(np.uint8)))
            worst_samples.sort(key=lambda t: -t[0])
            worst_samples = worst_samples[:6]
        idx += 1

    cap_r.release()
    cap_c.release()

    if out_dir and worst_samples:
        out_dir.mkdir(parents=True, exist_ok=True)
        for rank, (mae, fidx, im_r, im_c) in enumerate(worst_samples, 1):
            h, w = im_r.shape[:2]
            tw = min(500, w)
            th = max(1, int(round(tw * h / w)))
            p_r = Image.fromarray(im_r).resize((tw, th), Image.Resampling.LANCZOS)
            p_c = Image.fromarray(im_c).resize((tw, th), Image.Resampling.LANCZOS)
            heat = np.clip(np.mean(np.abs(im_r.astype(np.float32) - im_c.astype(np.float32)), axis=2) * 4.0, 0, 255).astype(np.uint8)
            p_d = Image.fromarray(np.stack([heat, np.zeros_like(heat), 255 - heat], axis=2)).resize((tw, th), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (tw * 3, th + 28), (18, 18, 22))
            canvas.paste(p_r, (0, 28))
            canvas.paste(p_c, (tw, 28))
            canvas.paste(p_d, (tw * 2, 28))
            draw = ImageDraw.Draw(canvas)
            draw.text((8, 7), f"REF f{fidx:04d}", fill=(240, 240, 245))
            draw.text((tw + 8, 7), f"CAND f{fidx:04d} (MAE={mae:.2f})", fill=(240, 240, 245))
            draw.text((tw * 2 + 8, 7), "4x ABS DIFF", fill=(255, 190, 120))
            canvas.save(out_dir / f"worst_{rank:02d}_f{fidx:04d}.png")

    arr = np.array(frame_maes, dtype=np.float64) if frame_maes else np.array([255.0])
    shot_results = []
    for s in shots:
        a, b = s["start_frame"], min(s["end_frame"], len(frame_maes) - 1)
        seg = arr[a:b + 1] if b >= a else np.array([255.0])
        mean_err = float(np.mean(seg))
        p95_err = float(np.percentile(seg, 95))
        shot_results.append({
            "shot_index": s["shot_index"],
            "frames": [a, b],
            "mean_mae": round(mean_err, 3),
            "p95_mae": round(p95_err, 3),
            "pass": bool(mean_err <= 6.0 and p95_err <= 10.0),
        })

    roi_results = {}
    for name, vals in roi_maes.items():
        if vals:
            p95 = float(np.percentile(vals, 95))
            roi_results[name] = {"p95_mae": round(p95, 3), "mean_mae": round(float(np.mean(vals)), 3), "pass": bool(p95 <= 15.0)}

    return {
        "compared_frames": len(frame_maes),
        "global_mean_mae": round(float(np.mean(arr)), 3),
        "global_p95_mae": round(float(np.percentile(arr, 95)), 3),
        "shots": shot_results,
        "rois": roi_results,
        "all_shots_pass": all(s["pass"] for s in shot_results) if shot_results else False,
        "all_rois_pass": all(v["pass"] for v in roi_results.values()) if roi_results else True,
    }


def verify_motion_track(ref_path: Path, cand_path: Path, spec: dict, native_width: int) -> dict:
    """
    Compare native anchor coordinates and absolute travel without self-normalization.
    Thresholds scale linearly with native_width / 2000.0 (4px p95, 8px max, 2px fixed drift).
    """
    scale_factor = native_width / 2000.0
    lim_p95 = 4.0 * scale_factor
    lim_max = 8.0 * scale_factor
    lim_fixed = 2.0 * scale_factor

    sf, ef = int(spec["start_frame"]), int(spec["end_frame"])
    anchor = int(spec.get("anchor_frame", sf))
    m_roi = spec["moving_roi"]
    f_roi = spec.get("fixed_roi")
    mode = spec.get("mode", "affine")

    g_ref, _ = load_frames_gray_and_bgr(ref_path, sf, ef, scale=0.5)
    g_cand, _ = load_frames_gray_and_bgr(cand_path, sf, ef, scale=0.5)
    ref_m = track_roi_ecc(g_ref, m_roi, anchor=anchor, scale=0.5, mode_name=mode)
    cand_m = track_roi_ecc(g_cand, m_roi, anchor=anchor, scale=0.5, mode_name=mode)
    ref_f = track_roi_ecc(g_ref, f_roi, anchor=anchor, scale=0.5, mode_name="translation") if f_roi else None
    cand_f = track_roi_ecc(g_cand, f_roi, anchor=anchor, scale=0.5, mode_name="translation") if f_roi else None

    ref_sum = summarize_trajectory(ref_m, ref_f)
    cand_sum = summarize_trajectory(cand_m, cand_f)

    # Frame-by-frame native per-axis error (NEVER normalized by candidate displacement!)
    err_x = [abs(r["cx"] - c["cx"]) for r, c in zip(ref_m, cand_m)]
    err_y = [abs(r["cy"] - c["cy"]) for r, c in zip(ref_m, cand_m)]
    err_axis_max_per_frame = [max(ex, ey) for ex, ey in zip(err_x, err_y)]
    within_p95_ratio = float(np.mean([e <= lim_p95 for e in err_axis_max_per_frame])) if err_axis_max_per_frame else 0.0
    worst_axis_err = float(max(err_axis_max_per_frame)) if err_axis_max_per_frame else 999.0

    travel_diff_px = abs(ref_sum["absolute_travel_px"] - cand_sum["absolute_travel_px"])
    travel_ratio = (cand_sum["absolute_travel_px"] / ref_sum["absolute_travel_px"]) if ref_sum["absolute_travel_px"] > 1.0 else 1.0
    direction_match = (ref_sum["direction"] == cand_sum["direction"]) or (
        ref_sum["absolute_travel_px"] <= lim_p95 and cand_sum["absolute_travel_px"] <= lim_p95
    )
    fixed_drift_ok = True if cand_sum.get("fixed_max_drift_px") is None else (cand_sum["fixed_max_drift_px"] <= lim_fixed)

    # Explicit non-normalized travel gate: rejects shortened swipes (e.g. 1/8 swipe)
    travel_ok = (travel_diff_px <= max(lim_max, ref_sum["absolute_travel_px"] * 0.12)) and direction_match
    anchor_ok = (within_p95_ratio >= 0.95) and (worst_axis_err <= lim_max)

    return {
        "name": spec.get("name", "track"),
        "limits_px": {"p95": round(lim_p95, 2), "max": round(lim_max, 2), "fixed_drift": round(lim_fixed, 2)},
        "reference": ref_sum,
        "candidate": cand_sum,
        "within_p95_ratio": round(within_p95_ratio, 4),
        "worst_axis_error_px": round(worst_axis_err, 2),
        "travel_diff_px": round(travel_diff_px, 2),
        "travel_ratio": round(travel_ratio, 4),
        "direction_match": direction_match,
        "fixed_drift_ok": fixed_drift_ok,
        "anchor_ok": anchor_ok,
        "travel_ok": travel_ok,
        "anchor_at_start_frame": anchor == sf,
        "pass": bool(anchor_ok and travel_ok and fixed_drift_ok),
    }


def check_cut_leak(ref_path: Path, cand_path: Path, cut_frame: int, obsolete_roi: list, pre_offset: int = -3, post_offset: int = 2) -> dict:
    """
    Regression test for Mini Apps failure:
    Verify an element present in `obsolete_roi` before `cut_frame` disappears cleanly at/after `cut_frame`
    and matches the new post-cut reference region instead of persisting across the cut.
    """
    x, y, w, h = [int(v) for v in obsolete_roi]
    def grab(path: Path, frame_idx: int):
        cap = cv2.VideoCapture(str(path))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, frame_idx))
        ok, im = cap.read()
        cap.release()
        if not ok:
            raise RuntimeError(f"Could not read frame {frame_idx} of {path}")
        return im[y:y + h, x:x + w].astype(np.float32)

    ref_pre = grab(ref_path, cut_frame + pre_offset)
    ref_post = grab(ref_path, cut_frame + post_offset)
    cand_post = grab(cand_path, cut_frame + post_offset)

    dist_to_old = float(np.mean(np.abs(cand_post - ref_pre)))
    dist_to_new = float(np.mean(np.abs(cand_post - ref_post)))
    ref_change = float(np.mean(np.abs(ref_post - ref_pre)))
    leaked = (ref_change > 10.0) and (dist_to_old < dist_to_new)
    return {
        "cut_frame": cut_frame,
        "obsolete_roi": obsolete_roi,
        "ref_pre_to_post_mae": round(ref_change, 3),
        "cand_post_to_ref_pre_mae": round(dist_to_old, 3),
        "cand_post_to_ref_post_mae": round(dist_to_new, 3),
        "obsolete_layer_leaked": leaked,
        "pass": not leaked and dist_to_new <= 15.0,
    }


def check_event_onset(ref_path: Path, cand_path: Path, spec: dict) -> dict:
    """
    Localized ROI onset gate (regression test for small-area UI controls like Poke's checkbox
    where a 12-frame delay was hidden by whole-frame MAE).
    Finds first frame inside [window_start, window_end] where ROI deviates > threshold from baseline.
    """
    x, y, w, h = [int(v) for v in spec["roi"]]
    ws, we = int(spec["window_start"]), int(spec["window_end"])
    thresh = float(spec.get("threshold_mae", 8.0))

    def find_onset(path: Path):
        cap = cv2.VideoCapture(str(path))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, ws))
        base = None
        onset = None
        for f in range(ws, we + 1):
            ok, im = cap.read()
            if not ok:
                break
            crop = im[y:y + h, x:x + w].astype(np.float32)
            if base is None:
                base = crop
                continue
            if float(np.mean(np.abs(crop - base))) >= thresh:
                onset = f
                break
        cap.release()
        return onset

    ref_f = find_onset(ref_path)
    cand_f = find_onset(cand_path)
    diff = None if (ref_f is None or cand_f is None) else abs(cand_f - ref_f)
    ok = (ref_f is not None and cand_f is not None and diff <= 1)
    return {
        "name": spec.get("name", "ui_event"),
        "roi": spec["roi"],
        "ref_onset_frame": ref_f,
        "cand_onset_frame": cand_f,
        "frame_offset": diff,
        "pass": ok,
    }


def check_audio_cue_sync(ref_audio: dict, cand_audio: dict, fps: float, max_frame_err: float = 1.0) -> dict:
    """Verify salient audio onsets align within ±1 picture frame."""
    if not ref_audio.get("has_audio"):
        return {"pass": True, "skipped": True}
    if not cand_audio.get("has_audio"):
        return {"pass": False, "reason": "candidate missing audio stream"}
    ref_salient = [o for o in ref_audio.get("onsets", []) if o.get("strength_z", 0) >= 2.5]
    cand_onsets = cand_audio.get("onsets", [])
    if not ref_salient:
        return {"pass": True, "checked_cues": 0}
    if not cand_onsets:
        return {"pass": False, "reason": "no salient onsets detected in candidate"}
    max_off = 0.0
    misses = []
    for ro in ref_salient:
        best = min(abs(co["time_sec"] - ro["time_sec"]) * fps for co in cand_onsets)
        max_off = max(max_off, best)
        if best > max_frame_err:
            misses.append({"ref_frame": ro["frame"], "nearest_frame_err": round(best, 2)})
    return {
        "checked_cues": len(ref_salient),
        "max_frame_error": round(max_off, 2),
        "missed_cues": misses,
        "pass": len(misses) == 0,
    }


def check_reference_independence(project_dir: Path, ref_video_name: str) -> dict:
    """Ensure the HyperFrames project source files contain no reference-film paths or embeds."""
    hits = []
    for p in project_dir.rglob("*"):
        if ".hyperframes" in p.parts or "node_modules" in p.parts:
            continue
        if not p.is_file() or p.suffix.lower() not in {".html", ".htm", ".js", ".mjs", ".css", ".json", ".md"}:
            continue
        txt = p.read_text(errors="ignore")
        if ref_video_name in txt or re.search(r"<(video|audio)[^>]+src=[\"'][^\"']*ref", txt, re.I):
            hits.append(str(p))
    return {"checked_dir": str(project_dir), "reference_hits": hits, "pass": len(hits) == 0}


def main():
    ap = argparse.ArgumentParser(description="Verify candidate iMessage video recreation against reference.")
    ap.add_argument("reference", type=Path)
    ap.add_argument("candidate", type=Path)
    ap.add_argument("--tracks", type=Path, default=None, help="JSON list of motion track specs to verify")
    ap.add_argument("--rois", type=Path, default=None, help="JSON list of localized UI ROI specs [{name, box:[x,y,w,h], start_frame, end_frame}] for <=15.0 p95 MAE gate")
    ap.add_argument("--cut-leaks", type=Path, default=None, help="JSON list of {cut_frame, obsolete_roi} checks")
    ap.add_argument("--event-onsets", type=Path, default=None, help="JSON list of {name, roi, window_start, window_end} localized UI onset checks")
    ap.add_argument("--project-dir", type=Path, default=None, help="Optional HyperFrames project dir to check independence")
    ap.add_argument("-o", "--out", type=Path, required=True)
    args = ap.parse_args()

    ref_clock = probe_video(args.reference)
    cand_clock = probe_video(args.candidate)
    clock_ok = (
        ref_clock["width"] == cand_clock["width"]
        and ref_clock["height"] == cand_clock["height"]
        and ref_clock["presented_frames"] == cand_clock["presented_frames"]
        and abs(ref_clock["fps"] - cand_clock["fps"]) < 1e-3
    )

    ref_struct = analyze_frames_and_cuts(args.reference, ref_clock)
    cand_struct = analyze_frames_and_cuts(args.candidate, cand_clock)
    ref_cuts = [c["frame"] for c in ref_struct["cuts"]]
    cand_cuts = [c["frame"] for c in cand_struct["cuts"]]
    cuts_ok = (ref_cuts == cand_cuts)

    roi_specs = None
    if args.rois and args.rois.exists():
        raw_rois = json.loads(args.rois.read_text())
        roi_specs = []
        for item in raw_rois:
            box = item.get("box") or item.get("roi")
            sf = int(item.get("start_frame", item.get("frames", [0, 10**9])[0]))
            ef = int(item.get("end_frame", item.get("frames", [0, 10**9])[1]))
            roi_specs.append({"name": item["name"], "box": box, "start_frame": sf, "end_frame": ef})

    picture = compare_rgb_frames(args.reference, args.candidate, ref_struct["shots"], rois=roi_specs, out_dir=args.out / "diff_frames")

    track_results = []
    if args.tracks and args.tracks.exists():
        for spec in json.loads(args.tracks.read_text()):
            track_results.append(verify_motion_track(args.reference, args.candidate, spec, ref_clock["width"]))

    leak_results = []
    if args.cut_leaks and args.cut_leaks.exists():
        for spec in json.loads(args.cut_leaks.read_text()):
            leak_results.append(check_cut_leak(args.reference, args.candidate, spec["cut_frame"], spec["obsolete_roi"]))

    onset_results = []
    if args.event_onsets and args.event_onsets.exists():
        for spec in json.loads(args.event_onsets.read_text()):
            onset_results.append(check_event_onset(args.reference, args.candidate, spec))

    ref_audio = analyze_audio(args.reference, ref_clock)
    cand_audio = analyze_audio(args.candidate, cand_clock)
    audio_lufs_ok = True
    if ref_audio["has_audio"] and cand_audio["has_audio"] and ref_audio["integrated_lufs"] is not None and cand_audio["integrated_lufs"] is not None:
        audio_lufs_ok = abs(ref_audio["integrated_lufs"] - cand_audio["integrated_lufs"]) <= 2.0
    elif ref_audio["has_audio"] != cand_audio["has_audio"]:
        audio_lufs_ok = False
    audio_sync = check_audio_cue_sync(ref_audio, cand_audio, ref_clock["fps"])

    indep = check_reference_independence(args.project_dir, args.reference.name) if args.project_dir else {"pass": True, "skipped": True}

    report = {
        "clock": {"reference": ref_clock, "candidate": cand_clock, "pass": clock_ok},
        "cuts": {"reference_cuts": ref_cuts, "candidate_cuts": cand_cuts, "pass": cuts_ok},
        "picture": picture,
        "tracks": track_results,
        "cut_leaks": leak_results,
        "event_onsets": onset_results,
        "audio": {"reference": ref_audio, "candidate": cand_audio, "lufs_within_2lu": audio_lufs_ok, "cue_sync": audio_sync},
        "independence": indep,
        "overall_pass": bool(
            clock_ok
            and cuts_ok
            and picture["all_shots_pass"]
            and picture["all_rois_pass"]
            and all(t["pass"] for t in track_results)
            and all(l["pass"] for l in leak_results)
            and all(o["pass"] for o in onset_results)
            and audio_lufs_ok
            and audio_sync["pass"]
            and indep["pass"]
        ),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    out_json = args.out / "verification_report.json"
    out_json.write_text(json.dumps(report, indent=2))
    print(f"Wrote {out_json} | overall_pass={report['overall_pass']}")
    if not report["overall_pass"]:
        print("Failing checks:", json.dumps({
            "clock": clock_ok,
            "cuts": cuts_ok,
            "picture_shots": picture["all_shots_pass"],
            "picture_rois": picture["all_rois_pass"],
            "tracks": [t["pass"] for t in track_results],
            "cut_leaks": [l["pass"] for l in leak_results],
            "event_onsets": [o["pass"] for o in onset_results],
            "audio_lufs": audio_lufs_ok,
            "audio_cue_sync": audio_sync["pass"],
            "independence": indep["pass"],
        }))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
synth_sfx.py — Independent Procedural iMessage & UI Audio Synthesizer

Generates clean, license-free, independently authored WAV cues and full-film mixes
aligned to exact native picture frames and loudness-matched via FFmpeg ebur128.

Supported cue types:
  - send_swoosh      : crisp upward filtered swoosh + soft harmonic tail (iMessage send)
  - receive_pop      : warm two-tone resonant bubble pop (incoming iMessage)
  - key_tap          : tactile short mechanical/iOS soft click
  - tapback_pop      : buoyant spring-plop harmonic chime
  - swipe_whoosh     : bandpassed air-movement whoosh for horizontal/vertical gestures
  - transition_whoosh: deeper scene-cut / breakout whoosh
  - call_ring        : dual-tone gentle marimba-like call pulse
  - notif_chime      : clear tri-tone notification ding
  - ambient_bed      : subtle warm stereo harmonic underscore (optional)
"""

import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000


def env_exp(n: int, attack_ms: float = 4.0, decay_ms: float = 120.0) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / SR
    att = np.minimum(1.0, t / max(1e-4, attack_ms / 1000.0))
    dec = np.exp(-t / max(1e-4, decay_ms / 1000.0))
    return att * dec


def synth_cue(kind: str, duration_s: float | None = None, seed: int = 42) -> tuple[np.ndarray, float]:
    """Return (mono float64 audio array, peak_offset_sec)."""
    rng = np.random.default_rng(seed)
    if kind == "send_swoosh":
        dur = duration_s or 0.24
        n = int(SR * dur)
        t = np.arange(n) / SR
        f0, f1 = 360.0, 1480.0
        phase = 2 * np.pi * (f0 * t + 0.5 * (f1 - f0) * (t ** 2) / dur)
        tone = np.sin(phase) * 0.42 + np.sin(phase * 1.5) * 0.14
        noise = rng.normal(0, 0.12, n)
        # simple 1-pole smoothing for swoosh texture
        smooth = np.convolve(noise, np.hanning(31) / np.hanning(31).sum(), mode="same")
        env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.3 * np.exp(-t * 6.5)
        sig = (tone + smooth) * env
        return sig, float(np.argmax(np.abs(sig)) / SR)

    if kind == "receive_pop":
        dur = duration_s or 0.26
        n = int(SR * dur)
        t = np.arange(n) / SR
        f_sweep = 520.0 + 360.0 * (1.0 - np.exp(-t * 38.0))
        phase = 2 * np.pi * np.cumsum(f_sweep) / SR
        pop1 = np.sin(phase) * env_exp(n, 3.0, 75.0)
        t2 = np.maximum(0.0, t - 0.045)
        pop2 = (t >= 0.045) * np.sin(2 * np.pi * 1046.5 * t2) * np.exp(-t2 * 20.0) * 0.55
        sig = 0.65 * pop1 + 0.45 * pop2
        return sig, float(np.argmax(np.abs(sig)) / SR)

    if kind == "key_tap":
        dur = duration_s or 0.045
        n = int(SR * dur)
        t = np.arange(n) / SR
        click = np.sin(2 * np.pi * 1400.0 * t) * np.exp(-t * 140.0)
        body = np.sin(2 * np.pi * 420.0 * t) * np.exp(-t * 95.0) * 0.6
        noise = rng.normal(0, 0.18, n) * np.exp(-t * 180.0)
        sig = (click + body + noise) * 0.6
        return sig, float(np.argmax(np.abs(sig)) / SR)

    if kind == "tapback_pop":
        dur = duration_s or 0.22
        n = int(SR * dur)
        t = np.arange(n) / SR
        f = 440.0 + 620.0 * (1.0 - np.exp(-t * 45.0))
        sig = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.3 * np.sin(2 * np.pi * 1318.5 * t)) * env_exp(n, 2.5, 65.0)
        return sig * 0.7, float(np.argmax(np.abs(sig)) / SR)

    if kind in ("swipe_whoosh", "transition_whoosh"):
        dur = duration_s or (0.32 if kind == "swipe_whoosh" else 0.44)
        n = int(SR * dur)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1.0, n)
        k = 65 if kind == "swipe_whoosh" else 115
        win = np.hanning(k)
        win /= win.sum()
        lp = np.convolve(noise, win, mode="same")
        hp = lp - np.convolve(lp, np.hanning(k * 3) / np.hanning(k * 3).sum(), mode="same")
        env = (np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6)
        pitch = 220.0 + (460.0 if kind == "swipe_whoosh" else 280.0) * np.sin(np.pi * t / dur)
        air = np.sin(2 * np.pi * np.cumsum(pitch) / SR) * 0.12
        sig = (hp * 1.4 + air) * env * 0.55
        return sig, float(np.argmax(np.abs(sig)) / SR)

    if kind == "call_ring":
        dur = duration_s or 0.55
        n = int(SR * dur)
        t = np.arange(n) / SR
        notes = [(0.0, 587.33), (0.14, 783.99), (0.28, 987.77)]
        sig = np.zeros(n, dtype=np.float64)
        for onset, freq in notes:
            dt = t - onset
            m = dt >= 0
            sig[m] += (np.sin(2 * np.pi * freq * dt[m]) + 0.25 * np.sin(4 * np.pi * freq * dt[m])) * np.exp(-dt[m] * 9.0) * 0.35
        return sig, 0.01

    if kind == "notif_chime":
        dur = duration_s or 0.42
        n = int(SR * dur)
        t = np.arange(n) / SR
        sig = (
            np.sin(2 * np.pi * 880.0 * t) * np.exp(-t * 10.0) * 0.45
            + (t >= 0.08) * np.sin(2 * np.pi * 1174.66 * np.maximum(0, t - 0.08)) * np.exp(-np.maximum(0, t - 0.08) * 9.0) * 0.45
        )
        return sig, 0.008

    if kind == "ambient_bed":
        dur = duration_s or 10.0
        n = int(SR * dur)
        t = np.arange(n) / SR
        freqs = [130.81, 196.0, 246.94, 329.63]
        sig = np.zeros(n, dtype=np.float64)
        for idx, f in enumerate(freqs):
            lfo = 0.8 + 0.2 * np.sin(2 * np.pi * (0.12 + 0.05 * idx) * t)
            sig += np.sin(2 * np.pi * f * t) * lfo * (0.045 / (idx + 1))
        fade = np.minimum(1.0, t / 0.6) * np.minimum(1.0, (dur - t) / 0.8)
        return sig * fade, 0.5

    if kind == "plucked_bed":
        dur = duration_s or 12.0
        n = int(SR * dur)
        sig = np.zeros(n, dtype=np.float64)
        # Warm Cmaj9 -> Am9 -> Fmaj7 -> G6 plucked electric-piano progression
        chords = [
            [261.63, 329.63, 392.00, 493.88],
            [220.00, 261.63, 329.63, 392.00],
            [174.61, 220.00, 261.63, 329.63],
            [196.00, 246.94, 293.66, 392.00],
        ]
        step_s = 0.5
        step_idx = 0
        t_cur = 0.0
        while t_cur < dur - 0.15:
            chord = chords[(step_idx // 4) % len(chords)]
            freq = chord[step_idx % len(chord)]
            note_len = min(int(SR * 0.85), n - int(t_cur * SR))
            if note_len > 10:
                tt = np.arange(note_len) / SR
                env = np.minimum(1.0, tt / 0.008) * np.exp(-tt * 4.2)
                tone = (np.sin(2 * np.pi * freq * tt) + 0.25 * np.sin(4 * np.pi * freq * tt)) * env * 0.11
                i0 = int(t_cur * SR)
                sig[i0 : i0 + note_len] += tone
            t_cur += step_s
            step_idx += 1
        t_all = np.arange(n) / SR
        fade = np.minimum(1.0, t_all / 0.4) * np.minimum(1.0, np.maximum(0.0, (dur - t_all) / 0.8))
        return sig * fade, 0.25

    raise ValueError(f"Unknown cue kind: {kind}")


def render_cue_plan(plan: dict, out_wav: Path, target_lufs: float | None = None):
    duration_s = float(plan["duration_sec"])
    fps = float(plan.get("fps", 30.0))
    n_total = max(1, int(round(duration_s * SR)))
    mix = np.zeros(n_total, dtype=np.float64)

    if plan.get("ambient_bed", False):
        bed_kind = plan.get("bed_kind", "plucked_bed")
        bed_gain = float(plan.get("ambient_gain", 0.35))
        bed, _ = synth_cue(bed_kind, duration_s=duration_s, seed=101)
        mix[: min(len(bed), n_total)] += bed[:n_total] * bed_gain

    placed = []
    for idx, cue in enumerate(plan.get("cues", [])):
        kind = cue["kind"]
        gain = float(cue.get("gain", 0.75))
        if "frame" in cue and cue["frame"] is not None:
            event_t = float(cue["frame"]) / fps
        else:
            event_t = float(cue["time_sec"])
        sig, peak_off = synth_cue(kind, duration_s=cue.get("duration_sec"), seed=100 + idx)
        # Align acoustic peak to exact frame timestamp
        start_s = max(0.0, event_t - peak_off)
        i0 = int(round(start_s * SR))
        i1 = min(n_total, i0 + len(sig))
        if i1 > i0:
            mix[i0:i1] += sig[: i1 - i0] * gain
        placed.append({
            "kind": kind,
            "frame": cue.get("frame", int(round(event_t * fps))),
            "target_time_sec": round(event_t, 5),
            "start_sec": round(start_s, 5),
            "peak_sec": round(start_s + peak_off, 5),
            "gain": gain,
        })

    peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
    if peak > 0.92:
        mix = mix * (0.92 / peak)

    stereo = np.column_stack([mix, mix]).astype(np.float32)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    if target_lufs is not None:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        sf.write(str(tmp_path), stereo, SR, subtype="PCM_16")
        cmd = [
            "ffmpeg", "-y", "-v", "error", "-i", str(tmp_path),
            "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
            "-ar", str(SR), "-ac", "2", str(out_wav),
        ]
        subprocess.check_call(cmd)
        tmp_path.unlink(missing_ok=True)
    else:
        sf.write(str(out_wav), stereo, SR, subtype="PCM_16")

    return placed


def main():
    ap = argparse.ArgumentParser(description="Synthesize independent iMessage UI SFX track aligned to native frames.")
    ap.add_argument("--plan", type=Path, help="JSON cue plan: {duration_sec, fps, ambient_bed, cues:[{kind, frame|time_sec, gain}]}")
    ap.add_argument("--from-analysis", type=Path, help="Build an independent frame-aligned mix directly from analyze_video.py manifest.json (uses only detected onset times & LUFS, never source audio)")
    ap.add_argument("--single-kind", type=str, help="Synthesize one standalone cue WAV instead of a plan")
    ap.add_argument("--target-lufs", type=float, default=None, help="Normalize output integrated loudness (e.g. -16.0)")
    ap.add_argument("-o", "--out", type=Path, required=True)
    args = ap.parse_args()

    if args.single_kind:
        sig, peak_off = synth_cue(args.single_kind)
        stereo = np.column_stack([sig, sig]).astype(np.float32)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(args.out), stereo, SR, subtype="PCM_16")
        print(json.dumps({"file": str(args.out), "kind": args.single_kind, "peak_offset_sec": round(peak_off, 5)}))
        return

    if args.from_analysis:
        man = json.loads(args.from_analysis.read_text())
        clock = man.get("clock", {})
        dur = float(clock.get("duration_sec", 10.0))
        fps = float(clock.get("fps", 25.0))
        cut_frames = {int(c["frame"]) for c in man.get("cuts", [])}
        cues = []
        for idx, on in enumerate(man.get("audio", {}).get("onsets", [])):
            z = float(on.get("strength_z", 1.5))
            fr = int(on.get("frame", round(float(on["time_sec"]) * fps)))
            if any(abs(fr - cf) <= 2 for cf in cut_frames):
                kind = "transition_whoosh"
            elif z >= 4.2:
                kind = "send_swoosh" if idx % 2 == 0 else "receive_pop"
            elif z >= 2.6:
                kind = "tapback_pop" if idx % 3 == 0 else "swipe_whoosh"
            else:
                kind = "key_tap"
            gain = min(0.88, max(0.22, 0.25 + 0.11 * z))
            cues.append({"kind": kind, "time_sec": float(on["time_sec"]), "frame": fr, "gain": round(gain, 3)})
        plan = {
            "duration_sec": dur,
            "fps": fps,
            "ambient_bed": True,
            "bed_kind": "plucked_bed",
            "ambient_gain": 0.28,
            "cues": cues,
        }
        target_lufs = args.target_lufs
        if target_lufs is None and man.get("audio", {}).get("integrated_lufs") is not None:
            target_lufs = float(man["audio"]["integrated_lufs"])
        placed = render_cue_plan(plan, args.out, target_lufs=target_lufs)
        print(json.dumps({"file": str(args.out), "mode": "from_analysis", "target_lufs": target_lufs, "cue_count": len(placed)}))
        return

    if not args.plan:
        raise SystemExit("Pass --plan <plan.json>, --from-analysis <manifest.json>, or --single-kind <kind>")
    plan = json.loads(args.plan.read_text())
    placed = render_cue_plan(plan, args.out, target_lufs=args.target_lufs)
    print(json.dumps({"file": str(args.out), "placed_cues": placed}, indent=2))


if __name__ == "__main__":
    main()

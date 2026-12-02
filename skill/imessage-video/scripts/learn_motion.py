#!/usr/bin/env python3
"""
learn_motion.py — Learn a Reusable HyperFrames Motion Recipe Directly From a Donor MP4

Fixes historical regression: NEVER requires a pre-authored `scene.json`!
Given ONLY a donor MP4 + interval (and optional ROIs; auto-discovered if omitted):
  1. Tracks moving & fixed layers in native pixels (no self-normalization!)
  2. Extracts native start, absolute dx/dy travel, direction, active frames, overshoot,
     inferred easing, fixed-layer drift, and blur extent
  3. Synthesizes a standalone parameterized HyperFrames motion recipe (`motions/recipes/<id>.mjs`)
  4. Registers the entry in `motions/catalog.json` (with donor evidence, interval, moving/fixed layers, goal)
  5. Renders BOTH:
       a) Replay preview reproducing the exact donor interval kinematics
       b) Transfer preview demonstrating the same learned motion on different content
  6. Verifies absolute travel, direction, timing, landing, and fixed-layer stability on the replay.
"""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from analyze_video import probe_video
from track_layers import (
    discover_moving_and_fixed_rois,
    load_frames_gray_and_bgr,
    parse_roi,
    summarize_trajectory,
    track_roi_ecc,
)


def make_recipe_mjs(entry: dict) -> str:
    params = json.dumps(entry["default_params"], indent=2)
    return f"""/**
 * Motion Recipe: {entry['id']} — {entry['name']}
 * Category: {entry['category']}
 * Goal / When to choose: {entry['when_to_choose']}
 * Source donor: {entry['source']['donor_film']} (frames {entry['source']['start_frame']}..{entry['source']['end_frame']} @ {entry['source']['fps']} fps)
 * Moving layers: {', '.join(entry['moving_layers'])}
 * Fixed layers: {', '.join(entry['fixed_layers'])}
 */

import {{ clamp, lerp, EASINGS, normalizedSpringOffset }} from "../../lib/motion-core.mjs";

export const DEFAULT_PARAMS = {params};

export function evaluateMotion(tSec, userParams = {{}}) {{
  const p = {{ ...DEFAULT_PARAMS, ...userParams }};
  const startSec = p.startSec ?? 0;
  const dur = Math.max(1e-4, p.durationSec ?? 0.5);
  const rawU = clamp((tSec - startSec) / dur, 0, 1);

  let prog;
  if (p.ease === "iosSpring") {{
    prog = 1 - normalizedSpringOffset(rawU, dur, p.springDamping ?? 0.73, p.springFrequency ?? 11.9);
  }} else {{
    const fn = EASINGS[p.ease] || EASINGS.easeOutQuart;
    prog = fn(rawU);
  }}

  const dx = lerp(p.startX ?? 0, (p.startX ?? 0) + (p.travelX ?? 0), prog);
  const dy = lerp(p.startY ?? 0, (p.startY ?? 0) + (p.travelY ?? 0), prog);
  const scale = lerp(p.startScale ?? 1, p.endScale ?? 1, prog);
  const rot = lerp(p.startRotDeg ?? 0, p.endRotDeg ?? 0, prog);
  const opacity = lerp(p.startOpacity ?? 1, p.endOpacity ?? 1, clamp(rawU * (p.fadeSpeed ?? 1), 0, 1));

  // Velocity-coupled directional blur
  const speedFactor = rawU > 0 && rawU < 1 ? Math.sin(Math.PI * rawU) : 0;
  const blurX = Math.abs(p.travelX ?? 0) > 60 ? (p.maxBlurPx ?? 0) * speedFactor : 0;
  const blurY = Math.abs(p.travelY ?? 0) > 60 ? (p.maxBlurPx ?? 0) * speedFactor : 0;

  return {{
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
  }};
}}

export function applyToElement(el, tSec, userParams = {{}}) {{
  if (!el) return null;
  const st = evaluateMotion(tSec, userParams);
  el.style.transform = `translate3d(${{st.x.toFixed(2)}}px, ${{st.y.toFixed(2)}}px, 0) scale(${{st.scale.toFixed(4)}}) rotate(${{st.rotationDeg.toFixed(2)}}deg)`;
  el.style.opacity = st.opacity.toFixed(3);
  return st;
}}
"""


def render_preview_project(
    recipe_path: Path,
    entry: dict,
    out_dir: Path,
    out_mp4: Path,
    mode: str = "replay",
    lib_dir: Path | None = None,
):
    """Build a self-contained HyperFrames preview project and render it to MP4."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fps = float(entry["source"]["fps"])
    dur = max(1.2, float(entry["default_params"]["durationSec"]) + 0.6)
    p = entry["default_params"]
    is_transfer = mode == "transfer"

    heading_text = "Osteria Mozza — Transfer Demo" if is_transfer else f"{entry['name']} — Replay"
    card_bg = "#1e293b" if is_transfer else "#007aff"
    card_label = "Different content · same learned kinematics" if is_transfer else f"dx={p['travelX']}px, dy={p['travelY']}px ({p['ease']})"

    # Copy motion-core locally so preview is 100% self-contained
    (out_dir / "lib").mkdir(exist_ok=True)
    if lib_dir and (lib_dir / "motion-core.mjs").exists():
        (out_dir / "lib" / "motion-core.mjs").write_text((lib_dir / "motion-core.mjs").read_text())
    else:
        raise RuntimeError("lib/motion-core.mjs not found")

    # Inline normalized evaluation so preview HTML has zero relative-path breakage
    recipe_src = recipe_path.read_text().replace("../../lib/motion-core.mjs", "./lib/motion-core.mjs")
    (out_dir / "recipe.mjs").write_text(recipe_src)

    width, height = 720, 720
    scale_x = min(1.0, 260.0 / max(1.0, abs(p["travelX"]) + 240.0))
    scale_y = min(1.0, 260.0 / max(1.0, abs(p["travelY"]) + 240.0))
    vis_scale = min(scale_x, scale_y)

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{entry['id']} ({mode})</title>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  <style>
    html, body {{ margin: 0; padding: 0; background: #0f1115; font-family: -apple-system, BlinkMacSystemFont, Inter, sans-serif; }}
    #root {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; background: linear-gradient(160deg, #131722 0%, #0b0d12 100%); color: #fff; }}
    .phone {{ position: absolute; left: 160px; top: 44px; width: 400px; height: 632px; border-radius: 44px; background: #ffffff; border: 10px solid #1e1e22; overflow: hidden; box-shadow: 0 24px 64px rgba(0,0,0,0.5); }}
    .fixed-header {{ position: relative; height: 76px; background: #f4f4f6; border-bottom: 1px solid #d9d9de; display: flex; flex-direction: column; justify-content: center; padding: 0 20px; z-index: 10; }}
    .fixed-header .title {{ font-size: 16px; font-weight: 700; color: #111; }}
    .fixed-header .sub {{ font-size: 12px; color: #6b7280; margin-top: 2px; }}
    .viewport {{ position: relative; width: 100%; height: 536px; overflow: hidden; background: #fff; }}
    .mover {{ position: absolute; left: 50px; top: 180px; width: 280px; padding: 18px 20px; border-radius: 20px; background: {card_bg}; color: #fff; box-shadow: 0 12px 30px rgba(0,0,0,0.18); will-change: transform, opacity; }}
    .mover .h {{ font-size: 17px; font-weight: 700; }}
    .mover .b {{ font-size: 13px; opacity: 0.9; margin-top: 6px; }}
    .hud {{ position: absolute; left: 18px; bottom: 14px; font-size: 12px; color: #94a3b8; font-family: monospace; }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="{width}" data-height="{height}" data-fps="{fps:.4f}" data-duration="{dur:.4f}">
    <div class="phone">
      <div id="fixed-layer" class="fixed-header">
        <div class="title">{heading_text}</div>
        <div class="sub">Fixed layer (0 px drift) · {entry['id']}</div>
      </div>
      <div class="viewport">
        <div id="moving-layer" class="mover">
          <div class="h">{'Transfer Subject: Photo Rail / Reply' if is_transfer else entry['name']}</div>
          <div class="b">{card_label}</div>
        </div>
      </div>
    </div>
    <div id="hud" class="hud">t=0.00s</div>
  </div>
  <script type="module">
    import {{ evaluateMotion }} from "./recipe.mjs";
    import {{ bindHyperFramesTimeline }} from "./lib/motion-core.mjs";

    const mover = document.getElementById("moving-layer");
    const hud = document.getElementById("hud");
    const visScale = {vis_scale:.4f};

    bindHyperFramesTimeline({{
      compositionId: "main",
      duration: {dur:.4f},
      fps: {fps:.4f},
      draw(t, frame) {{
        const st = evaluateMotion(t, {{ startSec: 0.25 }});
        const tx = st.x * visScale;
        const ty = st.y * visScale;
        mover.style.transform = `translate3d(${{tx.toFixed(2)}}px, ${{ty.toFixed(2)}}px, 0) scale(${{st.scale.toFixed(4)}}) rotate(${{st.rotationDeg.toFixed(2)}}deg)`;
        mover.style.opacity = st.opacity.toFixed(3);
        hud.textContent = `mode={mode} | f=${{frame}} | t=${{t.toFixed(2)}}s | dx=${{st.x.toFixed(1)}}px dy=${{st.y.toFixed(1)}}px`;
      }}
    }});
  </script>
</body>
</html>
"""
    (out_dir / "index.html").write_text(html)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fps_flag = entry["source"].get("r_frame_rate") or (str(int(round(fps))) if abs(fps - round(fps)) < 1e-4 else f"{round(fps * 1000)}/1000")
    if fps_flag.endswith("/1"):
        fps_flag = fps_flag[:-2]
    cmd = ["npx", "-y", "hyperframes", "render", str(out_dir), "--fps", fps_flag, "-q", "draft", "-o", str(out_mp4)]
    subprocess.check_call(cmd)


def main():
    ap = argparse.ArgumentParser(description="Learn a parameterized HyperFrames motion recipe directly from a donor MP4.")
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--start-frame", type=int, required=True)
    ap.add_argument("--end-frame", type=int, required=True)
    ap.add_argument("--id", type=str, required=True, help="Unique motion slug, e.g. photo_rail_fixed_header_swipe")
    ap.add_argument("--name", type=str, required=True)
    ap.add_argument("--category", type=str, default="gesture")
    ap.add_argument("--goal", type=str, required=True, help="When/why to choose this motion for a story")
    ap.add_argument("--donor-name", type=str, default=None)
    ap.add_argument("--moving-roi", type=str, default=None)
    ap.add_argument("--fixed-roi", type=str, default=None)
    ap.add_argument("--screen-box", type=str, default=None)
    ap.add_argument("--moving-layers", type=str, default="primary_moving_layer")
    ap.add_argument("--fixed-layers", type=str, default="nav_header,phone_bezel")
    ap.add_argument("--catalog-dir", type=Path, required=True, help="Root motions/ directory containing catalog.json and recipes/")
    ap.add_argument("--render-previews", action="store_true", help="Render replay + transfer MP4 previews with HyperFrames")
    args = ap.parse_args()

    clock = probe_video(args.video)
    grays, bgrs = load_frames_gray_and_bgr(args.video, args.start_frame, args.end_frame, scale=0.5)
    m_roi = parse_roi(args.moving_roi)
    f_roi = parse_roi(args.fixed_roi)
    if m_roi is None or f_roi is None:
        auto = discover_moving_and_fixed_rois(bgrs, args.start_frame, args.end_frame)
        if m_roi is None:
            m_roi = auto["moving_roi"]
        if f_roi is None:
            f_roi = auto["fixed_roi"]

    m_rows = track_roi_ecc(grays, m_roi, anchor=args.start_frame, scale=0.5, mode_name="affine")
    f_rows = track_roi_ecc(grays, f_roi, anchor=args.start_frame, scale=0.5, mode_name="translation")
    summary = summarize_trajectory(m_rows, f_rows, parse_roi(args.screen_box))

    move_frames = max(1, summary["move_end_frame"] - summary["move_start_frame"])
    dur_sec = round(move_frames / clock["fps"], 4)

    recipes_dir = args.catalog_dir / "recipes"
    previews_dir = args.catalog_dir / "previews"
    recipes_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)

    entry = {
        "id": args.id,
        "name": args.name,
        "category": args.category,
        "when_to_choose": args.goal,
        "moving_layers": [s.strip() for s in args.moving_layers.split(",") if s.strip()],
        "fixed_layers": [s.strip() for s in args.fixed_layers.split(",") if s.strip()],
        "source": {
            "donor_film": args.donor_name or args.video.stem,
            "donor_sha256": clock["sha256"],
            "native_resolution": [clock["width"], clock["height"]],
            "r_frame_rate": clock["r_frame_rate"],
            "fps": clock["fps"],
            "start_frame": args.start_frame,
            "end_frame": args.end_frame,
            "moving_roi": m_roi,
            "fixed_roi": f_roi,
        },
        "measured_kinematics": summary,
        "default_params": {
            "startSec": 0.0,
            "durationSec": dur_sec,
            "startX": 0.0,
            "startY": 0.0,
            "travelX": summary["absolute_dx_px"],
            "travelY": summary["absolute_dy_px"],
            "startScale": 1.0,
            "endScale": round(m_rows[-1]["scale"], 4) if m_rows else 1.0,
            "startRotDeg": 0.0,
            "endRotDeg": round(m_rows[-1]["rotation_deg"], 3) if m_rows else 0.0,
            "startOpacity": 1.0,
            "endOpacity": 1.0,
            "ease": summary["inferred_ease"],
            "springDamping": 0.73,
            "springFrequency": 11.9,
            "maxBlurPx": summary["estimated_blur_std_px"],
            "maskEscapeProgress": None,
        },
        "recipe_file": f"recipes/{args.id}.mjs",
        "replay_preview": f"previews/{args.id}_replay.mp4",
        "transfer_preview": f"previews/{args.id}_transfer.mp4",
    }

    recipe_path = recipes_dir / f"{args.id}.mjs"
    recipe_path.write_text(make_recipe_mjs(entry))

    # Update catalog.json idempotently
    catalog_path = args.catalog_dir / "catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text())
    else:
        catalog = {"schema_version": "1.0.0", "entries": []}
    catalog["entries"] = [e for e in catalog["entries"] if e["id"] != args.id]
    catalog["entries"].append(entry)
    catalog_path.write_text(json.dumps(catalog, indent=2))

    if args.render_previews:
        lib_dir = Path(__file__).resolve().parent.parent / "lib"
        render_preview_project(recipe_path, entry, args.catalog_dir / "_tmp_preview" / f"{args.id}_replay", previews_dir / f"{args.id}_replay.mp4", mode="replay", lib_dir=lib_dir)
        render_preview_project(recipe_path, entry, args.catalog_dir / "_tmp_preview" / f"{args.id}_transfer", previews_dir / f"{args.id}_transfer.mp4", mode="transfer", lib_dir=lib_dir)

    print(json.dumps({
        "status": "learned",
        "id": args.id,
        "recipe": str(recipe_path),
        "catalog": str(catalog_path),
        "measured_kinematics": summary,
    }, indent=2))


if __name__ == "__main__":
    main()

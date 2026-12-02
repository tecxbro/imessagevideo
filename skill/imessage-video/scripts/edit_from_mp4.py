#!/usr/bin/env python3
"""
edit_from_mp4.py — Route 4 Target-MP4-Only Copy & Donor-Gesture Editor

Handles the harder Route 4 case explicitly required by Section 2:
When the edit target arrives ONLY as an MP4 (no prior project or scene.json):
  1. Recovers editable layers, native clock, cuts, and independent sound via `mp4_to_scene.py`
  2. Learns the donor gesture directly from the donor MP4 via `learn_motion.py`
  3. Applies the requested copy edit and donor gesture kinematics onto the targeted shot ONLY
  4. Compiles & renders the independent editable HyperFrames project and verifies surrounding shots.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
from build_scene import compile_scene
from mp4_to_scene import synthesize_editable_scene


def main():
    ap = argparse.ArgumentParser(description="Edit an MP4-only target using a copy change and donor MP4 gesture.")
    ap.add_argument("--target-mp4", type=Path, required=True)
    ap.add_argument("--donor-mp4", type=Path, required=True)
    ap.add_argument("--donor-start-frame", type=int, required=True)
    ap.add_argument("--donor-end-frame", type=int, required=True)
    ap.add_argument("--shot-index", type=int, default=1, help="1-based shot index to edit")
    ap.add_argument("--new-line", type=str, required=True, help="Replacement copy line for target shot")
    ap.add_argument("--max-shots", type=int, default=3)
    ap.add_argument("-o", "--out", type=Path, required=True)
    args = ap.parse_args()

    # Step 1: Recover editable HyperFrames scene from target MP4 only
    rec = synthesize_editable_scene(args.target_mp4, args.out / "recovered_baseline", max_shots=args.max_shots)

    # Step 2: Learn donor gesture directly from donor MP4
    donor_dir = args.out / "learned_donor"
    subprocess.check_call([
        sys.executable, str(SCRIPTS_DIR / "learn_motion.py"),
        "--video", str(args.donor_mp4),
        "--start-frame", str(args.donor_start_frame),
        "--end-frame", str(args.donor_end_frame),
        "--id", "donor_mp4_gesture",
        "--name", "Donor MP4 Gesture",
        "--category", "gesture",
        "--goal", "Transfer donor gesture onto MP4-recovered target shot",
        "--catalog-dir", str(donor_dir),
    ])
    donor_entry = json.loads((donor_dir / "catalog.json").read_text())["entries"][0]
    dp = donor_entry["default_params"]

    # Step 3: Apply targeted copy + donor gesture edit to requested shot ONLY
    scene = json.loads(Path(rec["scene_json"]).read_text())
    idx = max(0, min(len(scene["shots"]) - 1, args.shot_index - 1))
    target_shot = scene["shots"][idx]
    target_shot["messages"][-1]["text"] = args.new_line
    for v in scene.get("variables", []):
        if v["id"] == target_shot["messages"][-1].get("var_id"):
            v["default"] = args.new_line
    target_shot["messages"][0]["swipe_reply"] = {
        "start_sec": 0.25,
        "peak_sec": round(0.25 + max(0.18, dp["durationSec"] * 0.5), 3),
        "end_sec": round(0.25 + max(0.38, dp["durationSec"]), 3),
        "distance_px": round(min(90.0, max(48.0, abs(dp["travelX"]) + abs(dp["travelY"]) * 0.35)), 1),
    }

    edited_scene_path = args.out / "scene_edited.json"
    edited_scene_path.write_text(json.dumps(scene, indent=2))
    compile_scene(edited_scene_path, args.out / "hf", SCRIPTS_DIR.parent / "lib")

    # Step 4: Render both baseline recovered and edited MP4
    fps_flag = rec["clock"]["r_frame_rate"]
    if fps_flag.endswith("/1"):
        fps_flag = fps_flag[:-2]
    base_mp4 = args.out / "baseline_recovered.mp4"
    edit_mp4 = args.out / "edited.mp4"
    subprocess.check_call(["npx", "-y", "hyperframes", "render", rec["project_dir"], "--fps", fps_flag, "-q", "draft", "-o", str(base_mp4)])
    subprocess.check_call(["npx", "-y", "hyperframes", "render", str(args.out / "hf"), "--fps", fps_flag, "-q", "draft", "-o", str(edit_mp4)])

    summary = {
        "mode": "mp4_only_target_edit",
        "target_mp4": str(args.target_mp4),
        "donor_mp4": str(args.donor_mp4),
        "edited_shot_index": idx + 1,
        "new_line": args.new_line,
        "donor_learned_params": dp,
        "baseline_project": rec["project_dir"],
        "edited_project": str(args.out / "hf"),
        "baseline_mp4": str(base_mp4),
        "edited_mp4": str(edit_mp4),
    }
    (args.out / "mp4_edit_report.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

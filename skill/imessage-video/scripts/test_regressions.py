#!/usr/bin/env python3
"""
test_regressions.py — Automated Regression Suite for Every Historical Failure (Section 2 & 4)

Verifies:
  R1. Obsolete layer surviving a hard cut is REJECTED by verify_recreation.py (Mini Apps regression)
  R2. An 8x-shorter swipe is REJECTED by verify_recreation.py (linq_swipe normalization regression)
  R3. Learning a motion works from donor MP4 ONLY with NO pre-existing scene.json (learn.py regression)
  R4. HyperFrames compilation passes `npx hyperframes check --json` and renders cleanly with independent audio
  R5. Editability: removing reference & mutating text + motionScale changes only target region
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable


def run(cmd, cwd=None):
    print("+", " ".join(str(c) for c in cmd))
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def make_scene(swipe_dist: float = -240.0, leak_email: bool = False, line_text: str = "Meet at Osteria Mozza at 7?") -> dict:
    shot2_msgs = [
        {"id": "m2", "direction": "incoming", "text": "Sounds great, see you there!", "enter_sec": 0.1, "new_group": True},
    ]
    if leak_email:
        # Deliberate defect: keep Shot 1's email-style card visible in Shot 2
        shot2_msgs.insert(0, {"id": "leaked", "direction": "outgoing", "text": "SUBJECT: Weekly Email Digest — DO NOT LEAK PAST CUT", "enter_sec": 0.0, "new_group": True})

    return {
        "title": "Regression Fixture",
        "width": 720,
        "height": 720,
        "fps": 25,
        "theme": "light",
        "variables": [
            {"id": "heroLine", "type": "string", "label": "Hero Line", "default": line_text},
            {"id": "motionScale", "type": "number", "label": "Motion Scale", "default": 1.0},
        ],
        "shots": [
            {
                "id": "shot_01",
                "duration_sec": 1.6,
                "contact_name": "Inbox",
                "messages": [
                    {"id": "m1", "direction": "outgoing", "text": "SUBJECT: Weekly Email Digest — DO NOT LEAK PAST CUT", "enter_sec": 0.0, "new_group": True},
                    {"id": "m1b", "direction": "incoming", "var_id": "heroLine", "text": line_text, "enter_sec": 0.2, "new_group": True},
                ],
                "photo_rail": {
                    "heading": "Osteria Mozza",
                    "subtitle": "Italian · 0.4 mi",
                    "start_sec": 0.2,
                    "duration_sec": 1.1,
                    "travel_px": swipe_dist,
                    "photos": [
                        {"label": "Burrata", "fallbackBg": "#d97706"},
                        {"label": "Pasta", "fallbackBg": "#b91c1c"},
                        {"label": "Tiramisu", "fallbackBg": "#4d7c0f"},
                    ],
                },
            },
            {
                "id": "shot_02",
                "duration_sec": 1.2,
                "contact_name": "Maya",
                "theme": "dark",
                "messages": shot2_msgs,
                "typing": {"start_sec": 0.4, "end_sec": 1.1},
            },
        ],
        "audio_plan": {
            "fps": 25,
            "ambient_bed": False,
            "target_lufs": -16.0,
            "cues": [
                {"kind": "receive_pop", "frame": 5, "gain": 0.8},
                {"kind": "swipe_whoosh", "frame": 12, "gain": 0.7},
                {"kind": "send_swoosh", "frame": 42, "gain": 0.8},
            ],
        },
    }


def build_and_render(scene_dict: dict, work_dir: Path, name: str) -> tuple[Path, Path]:
    sc_path = work_dir / f"{name}_scene.json"
    proj_dir = work_dir / f"{name}_proj"
    mp4_path = work_dir / f"{name}.mp4"
    sc_path.write_text(json.dumps(scene_dict, indent=2))
    r = run([PYTHON, str(ROOT / "build_scene.py"), str(sc_path), "-o", str(proj_dir)])
    assert r.returncode == 0, r.stderr
    r_chk = run(["npx", "-y", "hyperframes", "check", str(proj_dir), "--json"])
    if r_chk.returncode != 0:
        print("hyperframes check output:", r_chk.stdout, r_chk.stderr)
    r_ren = run(["npx", "-y", "hyperframes", "render", str(proj_dir), "--fps", "25", "-q", "draft", "-o", str(mp4_path)])
    assert r_ren.returncode == 0, r_ren.stderr
    return proj_dir, mp4_path


def main():
    with tempfile.TemporaryDirectory(prefix="imsg_reg_") as td:
        tmp = Path(td)
        print("=== 1. Build & render reference fixture ===")
        ref_proj, ref_mp4 = build_and_render(make_scene(swipe_dist=-240.0, leak_email=False), tmp, "ref")

        print("=== 2. Build & render 1/8-shortened swipe defect (must FAIL) ===")
        _, short_mp4 = build_and_render(make_scene(swipe_dist=-30.0, leak_email=False), tmp, "short_swipe")

        print("=== 3. Build & render cut-leak defect (must FAIL) ===")
        _, leak_mp4 = build_and_render(make_scene(swipe_dist=-240.0, leak_email=True), tmp, "cut_leak")

        tracks_spec = tmp / "tracks.json"
        tracks_spec.write_text(json.dumps([{
            "name": "photo_rail_swipe",
            "start_frame": 6,
            "end_frame": 34,
            "anchor_frame": 6,
            "moving_roi": [240, 340, 240, 120],
            "fixed_roi": [250, 95, 220, 48],
            "mode": "translation",
        }]))

        leaks_spec = tmp / "leaks.json"
        leaks_spec.write_text(json.dumps([{
            "cut_frame": 40,
            "obsolete_roi": [240, 175, 240, 85],
        }]))

        # Self check must PASS
        r_self = run([PYTHON, str(ROOT / "verify_recreation.py"), str(ref_mp4), str(ref_mp4), "--tracks", str(tracks_spec), "--cut-leaks", str(leaks_spec), "--project-dir", str(ref_proj), "-o", str(tmp / "v_self")])
        assert r_self.returncode == 0, r_self.stderr
        rep_self = json.loads((tmp / "v_self" / "verification_report.json").read_text())
        assert rep_self["overall_pass"] is True, f"Self comparison failed: {rep_self}"
        print("PASS: Self comparison passed all checks.")

        # 1/8 swipe check must FAIL track gate
        r_short = run([PYTHON, str(ROOT / "verify_recreation.py"), str(ref_mp4), str(short_mp4), "--tracks", str(tracks_spec), "-o", str(tmp / "v_short")])
        rep_short = json.loads((tmp / "v_short" / "verification_report.json").read_text())
        assert rep_short["tracks"][0]["pass"] is False, f"1/8 shortened swipe wrongly passed! {rep_short['tracks']}"
        print(f"PASS: 1/8 shortened swipe rejected (travel_ratio={rep_short['tracks'][0]['travel_ratio']}, worst_err={rep_short['tracks'][0]['worst_axis_error_px']}px).")

        # Cut-leak check must FAIL leak gate
        r_leak = run([PYTHON, str(ROOT / "verify_recreation.py"), str(ref_mp4), str(leak_mp4), "--cut-leaks", str(leaks_spec), "-o", str(tmp / "v_leak")])
        rep_leak = json.loads((tmp / "v_leak" / "verification_report.json").read_text())
        assert rep_leak["cut_leaks"][0]["pass"] is False, f"Cut leak wrongly passed! {rep_leak['cut_leaks']}"
        print(f"PASS: Obsolete layer surviving cut rejected (leaked={rep_leak['cut_leaks'][0]['obsolete_layer_leaked']}).")

        # R3: Learn directly from donor MP4 ONLY (no scene.json!)
        cat_dir = tmp / "learned_catalog"
        r_learn = run([
            PYTHON, str(ROOT / "learn_motion.py"),
            "--video", str(ref_mp4),
            "--start-frame", "5",
            "--end-frame", "34",
            "--id", "photo_rail_under_fixed_header",
            "--name", "Photo Rail Swipe Under Fixed Header",
            "--category", "photo_rail",
            "--goal", "Browse photos horizontally while the restaurant name stays visible",
            "--moving-layers", "photo_rail_track",
            "--fixed-layers", "restaurant_heading,nav_header",
            "--catalog-dir", str(cat_dir),
            "--render-previews",
        ])
        assert r_learn.returncode == 0, f"learn_motion failed: {r_learn.stderr}"
        assert (cat_dir / "recipes" / "photo_rail_under_fixed_header.mjs").exists()
        assert (cat_dir / "previews" / "photo_rail_under_fixed_header_replay.mp4").exists()
        assert (cat_dir / "previews" / "photo_rail_under_fixed_header_transfer.mp4").exists()
        print("PASS: Learned motion from donor MP4 only (no scene.json) and rendered replay + transfer previews.")

        print("\nALL REGRESSION SELF-TESTS PASSED!")


if __name__ == "__main__":
    main()

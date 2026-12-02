#!/usr/bin/env python3
"""Measure decoded evidence. Exit 0 only when the declared checks pass, 1 on failure."""
import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

from decode import audio, clock, digest, pixels, video
from measure import Actor, box_distance, bucket_failures, geometry, grid, image_diff, region


def save(report, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as out:
        json.dump(report, out, indent=2, ensure_ascii=False, allow_nan=False)
        out.write("\n")
    os.replace(out.name, path)


def setup(args, kind):
    ledger = json.loads(args.ledger.read_text())
    report = {"schema": 1, "kind": kind, "passed": False, "failures": [],
              "reference_sha256": digest(args.reference), "candidate_sha256": digest(args.candidate),
              "ledger_sha256": digest(args.ledger)}
    if report["reference_sha256"] != ledger["reference_sha256"]:
        raise ValueError("Independent reference SHA-256 differs from the ledger")
    return ledger, report


def compared_audio(mode, a, b):
    if mode == "visual-only":
        return {"mode": mode, "checked": False}
    if mode != "exact":
        raise ValueError("audio must be exact or visual-only")
    src, made = audio(a), audio(b)
    return {"mode": mode, "checked": True, "passed": src == made, "reference": src, "candidate": made}


def compare(args):
    ledger, report = setup(args, "replay")
    src, made = video(args.reference), video(args.candidate)
    r0, c0, length = args.reference_start, args.candidate_start, args.length
    report["scope"] = ledger["scope"]
    if ledger["scope"] not in {"film","visual-excerpt"}:
        raise ValueError("Unknown replay scope")
    if ledger["scope"] == "film" and (length is not None or ledger["audio"] != "exact"):
        raise ValueError("Film verification requires the complete picture and exact audio")
    if length is not None and ledger["audio"] != "visual-only":
        raise ValueError("Use complete audio tracks for exact audio, or mark a visual excerpt visual-only")
    timer = clock(src, made, r0, c0, length)
    report["clock"] = timer
    report["failures"].extend(timer["errors"])
    actors = [Actor(a) for a in ledger["actors"]]
    if not actors or len({a.spec["id"] for a in actors}) != len(actors):
        raise ValueError("Provide distinct actor IDs and at least one observable")
    count = timer["frames"]
    if timer.get("same_size") and count:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        grid_file = args.output.with_suffix(".grid.tsv")
        total = 0.0
        peak = {"mae": -1}
        with tempfile.NamedTemporaryFile("w", dir=grid_file.parent, delete=False) as tab:
            writer = csv.writer(tab, delimiter="\t")
            writer.writerow(["donor_frame","render_frame","global_mae"] +
                            [f"r{y}c{x}" for y in range(6) for x in range(8)])
            with pixels(src, r0, count) as left, pixels(made, c0, count) as right:
                for i in range(count):
                    original, result = next(left), next(right)
                    diff, mae = image_diff(original, result)
                    cells = grid(diff)
                    y, x = np.unravel_index(cells.argmax(), cells.shape)
                    if cells[y,x] > peak["mae"]:
                        peak = {"mae": round(float(cells[y,x]), 5), "reference_frame": r0+i, "row": int(y), "column": int(x)}
                    writer.writerow([r0+i, c0+i, f"{mae:.5f}"]+[f"{v:.5f}" for v in cells.flat])
                    total += mae
                    for actor in actors:
                        actor.add(r0+i, original, result, diff)
        os.replace(tab.name, grid_file)
        report["picture"] = {"checked_frames": count, "mean_mae": total/count, "worst_cell": peak,
                             "grid_file": grid_file.name, "grid_sha256": digest(grid_file)}
    report["actors"] = [a.result() for a in actors]
    for actor in report["actors"]:
        report["failures"].extend(f"{actor['id']}: {e}" for e in actor["failures"])
    report["audio"] = compared_audio(ledger["audio"], args.reference, args.candidate)
    if report["audio"].get("passed") is False:
        report["failures"].append("Decoded audio samples, format, start, or presentation tail differ")
    report["passed"] = not report["failures"]
    return report


def read_image(path):
    # imdecode avoids file-system encoding differences and makes alpha explicit.
    img = cv2.imdecode(np.frombuffer(Path(path).read_bytes(), np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None or img.dtype != np.uint8 or len(img.shape) != 3 or img.shape[2] not in (3,4):
        raise ValueError(f"Expected RGB/RGBA 8-bit image: {Path(path).name}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGBA if img.shape[2] == 3 else cv2.COLOR_BGRA2RGBA)


def drift(args):
    ledger, report = setup(args, "drift")
    files = {"donor": args.reference, "react": args.candidate, "paper": args.paper}
    report["paper_sha256"] = digest(args.paper)
    from hashlib import sha256
    from io import BytesIO
    from PIL import Image, ImageCms
    profiles, images = {}, {}
    target = ImageCms.createProfile("sRGB")
    for key,path in files.items():
        with Image.open(path) as image:
            rgba = image.convert("RGBA")
            icc = image.info.get("icc_profile",b"")
            profiles[key] = {"icc_sha256":sha256(icc).hexdigest() if icc else None,
                             "gamma":image.info.get("gamma"),"srgb_intent":image.info.get("srgb")}
            if icc:
                rgb = ImageCms.profileToProfile(rgba.convert("RGB"),ImageCms.getOpenProfile(BytesIO(icc)),target)
                rgb.putalpha(rgba.getchannel("A"))
                rgba = rgb
            elif abs(image.info.get("gamma",.45455)-.45455)>.001:
                raise ValueError("Non-sRGB PNG transfer requires an embedded profile")
            images[key] = np.asarray(rgba)
    report["input_color_profiles"] = profiles
    report["comparison_color_space"] = "sRGB; untagged RGB input interpreted as sRGB"
    if len({im.shape for im in images.values()}) != 1:
        raise ValueError("Paper, React and reference must share delivery dimensions")
    report["pairs"] = []
    if not ledger["actors"]:
        raise ValueError("At least one independent drift landmark required")
    for a,b in [("donor","paper"),("donor","react"),("paper","react")]:
        left,right = images[a],images[b]
        pair = {"inputs":[a,b],"actors":[]}
        diff = cv2.absdiff(left,right)
        pair["channel_mae"] = list(cv2.mean(diff))
        for spec in ledger["actors"]:
            left_box,right_box = geometry(left[:,:,:3],spec),geometry(right[:,:,:3],spec)
            roi = region(diff,spec["roi"])
            err = list(cv2.mean(roi))
            if not left_box or not right_box:
                failed = "landmark absent"
            elif box_distance(left_box,right_box) > 2:
                failed = "landmark geometry"
            elif max(err[:3]) > spec["max_rgb_mae"] or err[3] > spec["max_alpha_mae"]:
                failed = "local color or alpha"
            else:
                failed = None
            if failed:
                report["failures"].append(f"{a}/{b}/{spec['id']}: {failed}")
            pair["actors"].append({"id":spec["id"],"boxes":[left_box,right_box],"channel_mae":err})
        report["pairs"].append(pair)
    report["passed"] = not report["failures"]
    return report


def text_at(image, witness):
    roi = region(image,witness["roi"])
    ok, data = cv2.imencode(".png",cv2.cvtColor(roi,cv2.COLOR_RGB2BGR))
    if not ok:
        raise ValueError("Failed to encode OCR witness")
    proc = subprocess.run(["tesseract","stdin","stdout","-l","eng","--psm","7"],input=data.tobytes(),
                          capture_output=True,check=True)
    return " ".join(proc.stdout.decode().split())


def transfer(args):
    ledger, report = setup(args, "transfer")
    src, made = video(args.reference), video(args.candidate)
    timer = clock(src, made, 0, 0, None)
    report["clock"] = timer
    report["failures"].extend(timer["errors"])
    edits = ledger["edits"]
    if not edits or len({e["id"] for e in edits}) != len(edits):
        raise ValueError("Transfer requires uniquely named edits")
    if report["reference_sha256"] == report["candidate_sha256"]:
        report["failures"].append("Transfer video is identical to the baseline file")
    if not 0 <= ledger["noise_floor"] <= 40:
        raise ValueError("Invalid codec noise floor")
    outside_budget = ledger["outside_changed_fraction"]
    if not 0 <= outside_budget <= .01:
        raise ValueError("Invalid outside-change budget")
    target_crops = {}
    for edit in edits:
        lo,hi = edit["frames"]
        if not (0 <= lo < hi <= len(src.pts)) or not edit.get("witness"):
            raise ValueError("Each edit needs a valid frame interval and content witness")
        if not 0 < edit["min_changed_fraction"] <= 1:
            raise ValueError("Each edit needs a positive minimum visible change")
        witness = edit["witness"]
        if not lo <= witness["frame"] < hi:
            raise ValueError("Transfer needs a measured edited actor witness within the edit interval")
        kind = witness.get("kind","geometry")
        if kind == "reference-crop":
            crop = (args.ledger.parent / witness["path"]).resolve()
            if digest(crop) != witness["sha256"] or not 0 <= witness["max_mae"] < 255:
                raise ValueError("Invalid independent transfer crop")
            target_crops[edit["id"]] = read_image(crop)[:,:,:3]
        elif kind == "text":
            if not all(isinstance(witness.get(k),str) and witness[k].strip() for k in ("expected","baseline")):
                raise ValueError("OCR witness requires two exact strings")
        elif kind != "geometry" or len(witness["expected_sizes_xywh"]) != 4:
            raise ValueError("Transfer requires target geometry or a reference crop")
    peaks = {e["id"]:0 for e in edits}
    observations = {}
    outside_peak = 0
    outside_errors = []
    if timer.get("same_size") and timer["frames"]:
        count = timer["frames"]
        with pixels(src,0,count) as baseline, pixels(made,0,count) as revision:
            for frame in range(count):
                a,b = next(baseline),next(revision)
                diff = cv2.absdiff(a,b)
                changed = np.max(diff,axis=2) > ledger["noise_floor"]
                outside = np.ones(changed.shape,bool)
                for edit in edits:
                    if not edit["frames"][0] <= frame < edit["frames"][1]:
                        continue
                    if "frame_rois" in edit:
                        if len(edit["frame_rois"]) != edit["frames"][1]-edit["frames"][0]:
                            raise ValueError("Expected one authorized region per edit frame")
                        roi = edit["frame_rois"][frame-edit["frames"][0]]
                        if roi is None:
                            continue
                    else:
                        roi = edit["roi"]
                    region(outside,roi)[:] = False
                    fraction = float(region(changed,roi).mean())
                    peaks[edit["id"]] = max(peaks[edit["id"]],fraction)
                    witness = edit["witness"]
                    if frame == witness["frame"]:
                        target_image = target_crops.get(edit["id"])
                        if witness.get("kind") == "text":
                            before,after = text_at(a,witness),text_at(b,witness)
                            matches = before == witness["baseline"] and after == witness["expected"] and after != before
                            observations[edit["id"]] = {"baseline_text":before,"edited_text":after,"expected":witness["expected"]}
                        elif target_image is not None:
                            baseline_roi, edited_roi = region(a,witness["roi"]),region(b,witness["roi"])
                            if target_image.shape != edited_roi.shape:
                                raise ValueError("Transfer crop is not at native dimensions")
                            _,before = image_diff(baseline_roi,target_image)
                            _,after = image_diff(edited_roi,target_image)
                            matches = after <= witness["max_mae"] < before
                            observations[edit["id"]] = {"crop_sha256":witness["sha256"],"baseline_mae":before,"edited_mae":after}
                        else:
                            before,after = geometry(a,witness),geometry(b,witness)
                            target = witness["expected_sizes_xywh"]
                            matches = (after and box_distance(after,target) <= 2 and
                                       (not before or box_distance(before,target) > 2))
                            observations[edit["id"]] = {"before":before,"after":after,"expected":target}
                        if not matches:
                            report["failures"].append(f"{edit['id']}: edited state witness mismatch")
                outside_count = int(outside.sum())
                if not outside_count:
                    raise ValueError("An edit mask cannot authorize the entire frame")
                fraction = float(np.count_nonzero(changed & outside)/outside_count)
                outside_peak = max(fraction,outside_peak)
                if fraction > outside_budget:
                    outside_errors.append(("outside edit mask",frame))
    for edit in edits:
        if peaks[edit["id"]] < edit["min_changed_fraction"] or edit["id"] not in observations:
            report["failures"].append(f"{edit['id']}: transfer lacks expected visible difference")
    if outside_errors:
        report["failures"].append("Unexpected changes outside authorized regions")
    report["maximum_changed_fractions"] = peaks
    report["expected_content_witnesses"] = observations
    report["outside_peak_fraction"] = outside_peak
    report["outside_violations"] = bucket_failures(outside_errors)
    report["audio"] = compared_audio(ledger["audio"],args.reference,args.candidate)
    if report["audio"].get("passed") is False:
        report["failures"].append("Edited audio changed unexpectedly")
    report["passed"] = not report["failures"]
    return report


def time_expression(movie, start, count, origin):
    """Compress the source presentation timestamps into affine runs for FFmpeg."""
    points = [int((movie.at(start+i)-movie.at(start)+origin)/movie.tick) for i in range(count+1)]
    runs = []
    for i in range(count):
        step = points[i+1] - points[i]
        if not runs or step != runs[-1][1]:
            runs.append((i,step,points[i]-step*i))
    def branch(lo,hi):
        if hi-lo == 1:
            _,step,intercept = runs[lo]
            return f"N*{step}+({intercept})"
        mid = (lo+hi)//2
        return f"if(lt(N,{runs[mid][0]}),{branch(lo,mid)},{branch(mid,hi)})"
    return branch(0,len(runs))


def pair(args):
    src,made = video(args.reference),video(args.candidate)
    timer = clock(src,made,args.reference_start,args.candidate_start,args.length)
    if not timer["passed"]:
        raise ValueError("Cannot label a comparison frame-locked with inconsistent clocks: "+str(timer["errors"]))
    count = timer["frames"]
    # Both streams now have matching presentation times (within representation precision).
    # Keep both separate source soundtracks available in the uncut review pair.
    origin = src.pts[0] if args.length is None else 0
    filters = []
    for i,(label,start) in enumerate([("Reference",args.reference_start),("Candidate",args.candidate_start)]):
        text = f"{label}   frame %{{eif\\:n+{start}\\:d}}"
        filters.append(f"[{i}:v]trim=start_frame={start}:end_frame={start+count},settb=1/30,setpts=N,"
                       f"pad={'2*iw' if i==0 else 'iw'}:ih+44:0:44:black,drawtext=text='{text}':x=10:y=10:fontcolor=white:fontsize=20[v{i}]")
    pts_expr = time_expression(src,args.reference_start,count,origin)
    filters.append(f"[v0][v1]overlay=x=main_w/2:y=0:shortest=1,settb={src.tick},setpts='{pts_expr}'[out]")
    cmd = ["ffmpeg","-y","-v","error","-copyts","-i",str(args.reference),"-i",str(args.candidate),
           "-filter_complex",";".join(filters),"-map","[out]"]
    if args.length is None:
        cmd += ["-map","0:a?","-map","1:a?","-c:a","copy","-metadata:s:a:0","title=Reference audio",
                "-metadata:s:a:1","title=Candidate audio"]
    # Keep video stream timing and full audio tails; never shorten to the shorter stream.
    stop = args.reference_start+count
    last_duration = src.at(stop)-src.at(stop-1)
    cmd += ["-bf","0","-bsf:v",f"setts=duration=if(eq(N\\,{count-1})\\,{int(last_duration/src.tick)}\\,DURATION)","-enc_time_base",str(src.tick),
            "-video_track_timescale",str(src.tick.denominator),"-fps_mode","passthrough","-c:v","libx264","-pix_fmt","yuv420p","-crf","16",
            "-preset","veryfast","-movflags","+faststart",str(args.output)]
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        draft = Path(tmp) / "pair.mp4"
        cmd[-1] = str(draft)
        subprocess.run(cmd,check=True)
        output = video(draft)
        if len(output.pts) != count:
            raise ValueError("Review export frame count changed")
        for i in range(count+1):
            if abs(output.at(i) - (src.at(args.reference_start+i)-src.at(args.reference_start)+origin)) > src.tick/2:
                raise ValueError(f"Review export changed presentation boundary {i}")
        if args.length is None and audio(draft) != audio(args.reference)+audio(args.candidate):
            raise ValueError("Review export altered an audio timeline or mix")
        os.replace(draft,args.output)
    print(f"{count} aligned frames written to {args.output.name}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="command", required=True)
    for command in ["compare","transfer","drift","pair"]:
        sub = subs.add_parser(command)
        sub.add_argument("reference",type=Path)
        sub.add_argument("candidate",type=Path)
        sub.add_argument("--output",required=True,type=Path)
        if command != "pair":
            sub.add_argument("--ledger",required=True,type=Path)
        if command in ("compare","pair"):
            sub.add_argument("--reference-start",type=int,default=0)
            sub.add_argument("--candidate-start",type=int,default=0)
            sub.add_argument("--length",type=int)
        if command == "drift":
            sub.add_argument("--paper",required=True,type=Path)
    args = p.parse_args()
    try:
        if args.output.resolve() in {args.reference.resolve(),args.candidate.resolve(),*(p.resolve() for p in [getattr(args,"paper",None),getattr(args,"ledger",None)] if p)}:
            print("Output path overlaps an input",file=sys.stderr)
            return 2
        if args.command == "pair":
            pair(args)
            return 0
        report = {"compare":compare,"transfer":transfer,"drift":drift}[args.command](args)
    except (ValueError, ArithmeticError, RuntimeError, OSError, subprocess.SubprocessError, IndexError, TypeError, KeyError) as exc:
        if args.command == "pair":
            print(str(exc),file=sys.stderr)
            return 1
        report = {"schema":1,"kind":{"compare":"replay","transfer":"transfer","drift":"drift"}[args.command],
                  "passed":False,"failures":[f"{type(exc).__name__}: {exc}"]}
    save(report,args.output)
    print(json.dumps({"passed":report["passed"],"failures":report["failures"],"output":args.output.name}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

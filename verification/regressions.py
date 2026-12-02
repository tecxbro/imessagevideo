#!/usr/bin/env python3
"""Recheck the historical failures on independent pinned donor and archive bytes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from decode import digest

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "3725586b8fe3759008046001c9deee0fb7c75db7"
FOLDER = "resources/frozen-visual-delivery-v1/imessage-recreations/deliverables"
OLD = {"04-poke":"1f32694052d966a0cc58deeed2bb002ce6628999ab871434b6ace475fe869f73",
       "05-linq":"71a3d6661c13235b09e116a9364184b4adbc14bb932ebea7952928a526c73663"}


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    for film, sha in OLD.items():
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            if args.archive_dir:
                archived = args.archive_dir / film / "remotion.mp4"
            else:
                archived = temp / "remotion.mp4"
                with archived.open("wb") as out:
                    subprocess.run(["git","-C",str(ROOT),"show",f"{ARCHIVE}:{FOLDER}/{film}/remotion.mp4"],check=True,stdout=out)
            if digest(archived) != sha:
                raise ValueError(f"Historical film identity changed: {film}")
            donor = args.donors / film / "source.mp4"
            ledger_path = ROOT / "verification" / "fixtures" / (film+".json")
            ledger = json.loads(ledger_path.read_text())
            first,stop = ledger["actors"][0]["frames"]
            window = ["--reference-start",str(first),"--candidate-start",str(first),"--length",str(stop-first)]
            cmd = [sys.executable,str(ROOT/"verification"/"media.py")]
            good_ledger = temp / "control.json"
            good_ledger.write_text(json.dumps({**ledger,"scope":"visual-excerpt","audio":"visual-only"}))
            subprocess.run(cmd+["compare",str(donor),str(donor),"--ledger",str(good_ledger),
                                "--output",str(temp/"positive.json"),*window],check=True)
            out = args.output / (film+".json")
            result = subprocess.run(cmd+["compare",str(donor),str(archived),"--ledger",str(ledger_path),"--output",str(out)])
            card = json.loads(out.read_text())
            if card.get("passed") is not False or result.returncode != 1:
                raise RuntimeError(f"Historical negative unexpectedly passed: {film}")
            actor = card["actors"][0]
            if film == "04-poke":
                expected = actor["reference_states"] == [[625,False],[633,True]] and actor["candidate_states"] == [[625,False],[645,True]]
            else:
                expected = any(on and frame <=748 for frame,on in actor["reference_states"]) and actor["candidate_states"] == [[723,False]]
            if not expected or not card["clock"]["passed"] or card["picture"]["checked_frames"] != card["clock"]["reference_frames"]:
                raise RuntimeError(f"Expected historical defect was not measured: {film}")
            subprocess.run(cmd+["pair",str(donor),str(archived),*window,"--output",str(args.output/(film+"-pair.mp4"))],check=True)
            print(f"PASS: historical {film} regression detected and controls passed",flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--donors",type=Path,default=ROOT/"donors")
    p.add_argument("--archive-dir",type=Path,help="An existing checkout's archived deliverables directory; SHA-256 still enforced.")
    p.add_argument("--output",type=Path,required=True)
    run(p.parse_args())

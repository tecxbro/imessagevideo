"""Validate an original film against its beat ledger and publish immutable film evidence."""
from .store import ROOT, atomic, digest, encoded, entries, identifier, load, local, locked, sha
import subprocess
import json


def direct_check(spec,trace,movie):
    beats=load(local(spec["ledger"]))["beats"]
    count=int(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-count_frames",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",str(movie)]))
    approved={(r["id"],r["revision"]):r for r in entries()}
    errors=[]
    end=0
    ran={(r["id"],r["revision"]) for r in trace.get("entries",[])}
    for beat in beats:
        begin,stop=beat["frames"]
        if begin!=end or stop<=begin or not all(beat.get(k) for k in ("intent","reason","alternative")):
            errors.append("Beat coverage or recorded choice missing")
        end=stop
        for item in beat["entries"]:
            key=(item["id"],item["revision"])
            if key not in approved or key not in ran:
                errors.append(f"Untraced beat entry {key[0]}")
            else:
                card=load(local(approved[key]["artifacts"]["card"]))
                if card["status"]!="passed" or not all(card["gates"].values()):
                    errors.append(f"Gate evidence incomplete for {key[0]}")
        if not beat["entries"]:
            errors.append("Beat has no approved actors")
    if not beats or count!=end:errors.append("Decoded film differs from beat clock")
    return {"kind":"beat-replay","passed":not errors,"failures":errors,"decoded_frames":count,
            "candidate_sha256":sha(movie),"beats":beats}


def release(id_,spec,folder):
    target=ROOT/"films"/identifier(id_)/"releases"
    with locked():
        target.mkdir(parents=True,exist_ok=True)
        ptr=target/"current.json"
        previous=load(ptr)["revision"] if ptr.exists() else None
        card=load(folder/"card.json")
        if card["status"]!="passed" or not all(card["gates"].values()):
            raise ValueError("Film admission is incomplete")
        rev=digest(encoded([card["candidate_sha256"],card["spec_sha256"]]))
        if previous==rev:return
        if previous!=spec.get("previous"):raise ValueError("Film release changed during review")
        data=encoded({"revision":rev,"evidence":folder.relative_to(ROOT).as_posix(),
            "film":(folder/"replay.mp4").relative_to(ROOT).as_posix(),"spec_sha256":card["spec_sha256"]})
        atomic(target/(rev+".json"),data)
        atomic(ptr,data)

"""Build, measure, transfer, blind-review and publish through one entry point."""
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from . import blind
from .corrections import aggregate
from .store import ROOT, atomic, digest, encoded, entries, load, local, locked, promote, revision, sha


def run_media(args, report):
    command=[sys.executable,str(ROOT/"verification/media.py"),*map(str,args),"--output",str(report)]
    subprocess.run(command,cwd=ROOT,check=False)
    return load(report)


def render(options, movie, mode):
    allowed={"--from","--to","--composition","--transfer","--native","--props","--project","--candidate-project","--precision"}
    if any(str(t).startswith("--") and t not in allowed for t in options):
        raise ValueError("Unsupported render argument")
    if mode=="film" and ("--project" not in options or "--candidate-project" in options):
        raise ValueError("Film release requires an approved-entry project")
    subprocess.run(["node","renderer/render.mjs",*options,"--out",str(movie)],cwd=ROOT,check=True)
    trace=load(Path(str(movie)+".trace.json"))
    if trace["mediaSha256"]!=sha(movie):
        raise ValueError("Renderer trace does not match output bytes")
    return trace


def checked(condition,message):
    if not condition:
        raise ValueError(message)


def gate(path):
    spec=load(path)
    # An identical ingestion retains the evidence that approved it. A changed gate request is a fresh attempt.
    if spec.get("route","learn")=="learn" and spec.get("entry"):
        approved=next((r for r in entries() if r["id"]==spec["entry"].get("id")),None)
        if approved:
            old_path=local(approved["artifacts"]["card"])
            old_card=load(old_path)
            if old_card["spec_sha256"]==sha(path) and approved["revision"]==revision(spec["entry"]):
                if old_card["status"]=="passed" and all(old_card["gates"].values()):
                    return old_path,True
    attempt=uuid.uuid4().hex
    folder=ROOT/"evidence/runs"/attempt
    folder.mkdir(parents=True)
    route=spec.get("route","learn")
    card={"attempt":attempt,"run":spec.get("run",attempt),"route":route,"status":"staged",
          "spec_sha256":sha(path),"gates":{},"issues":[]}
    atomic(folder/"request.json",encoded(spec))
    entry=spec.get("entry",{})
    mode="entry" if route=="learn" else "film"
    id_=entry.get("id") or spec.get("id","unnamed")
    card["id"]=id_
    started=time.monotonic()
    def issue(prop,why):
        card["issues"].append({"route":route,"entry":id_,"property":prop,"cause":str(why)})
    try:
        checked(route in ("learn","recreate","edit","direct"),"Unsupported gate route")
        if mode=="entry":
            card["revision"]=revision(entry)
            previous=next((r["revision"] for r in entries() if r["id"]==id_),None)
        reference=local(spec["reference"])
        if mode=="entry":
            checked(sha(reference)==entry["donor"]["sha256"],"Replay must use the declared donor")
        replay=folder/"replay.mp4"
        transfer=folder/"transfer.mp4"
        trace=render(spec["render"],replay,mode)
        changed=render(spec["edit_render"],transfer,mode)
        checked(trace["revision"]==changed["revision"] or mode=="film","Changed implementation in transfer")
        if mode=="entry":
            if "--candidate-project" in spec["render"]:
                checked(trace.get("candidateRevision")==card["revision"]==changed.get("candidateRevision"),"Staged revision mismatch")
            checked(trace.get("implementation",{}).get(entry["implementation"])==sha(local(entry["implementation"])),
                    "Candidate module absent from actual render trace")
        card.update(candidate_sha256=sha(replay),transfer_sha256=sha(transfer),reference_sha256=sha(reference),
                    renderer_revision=trace["revision"])
        ledger=local(spec["ledger"])
        window=spec.get("window")
        opts=[]
        if window:
            checked(mode=="entry","Film release requires the entire timeline")
            checked(window==entry["donor"]["frames"],"Window differs from entry")
            opts=["--reference-start",window[0],"--length",window[1]-window[0]]
        if mode=="film":
            if route in ("recreate","edit"):
                checked(load(ledger).get("audio")=="exact","Film needs a complete audio check")
            checked(trace.get("mode")=="approved" and changed.get("mode")=="approved","Unapproved project trace")
        if mode=="entry" and entry.get("donor",{}).get("crop"):
            # An isolated component is judged at native pixel scale within an independently specified crop.
            # Preserve the original source clock. Never rescale a crop to help a candidate pass.
            box=entry["donor"]["crop"]
            checked(len(box)==4 and all(type(x) is int and x>=0 for x in box) and min(box[2:])>0,"Invalid ROI")
            original=reference
            reference=folder/"reference-crop.mp4"
            x,y,w,h=box
            subprocess.run(["ffmpeg","-v","error","-i",str(original),"-vf",f"crop={w}:{h}:{x}:{y}",
                            "-an","-c:v","libx264","-qp","0","-fps_mode","passthrough",str(reference)],check=True)
            content=load(ledger)
            checked(content["reference_sha256"]==sha(original),"Crop ledger must be bound to the original")
            content["reference_sha256"]=sha(reference)
            ledger=folder/"crop-ledger.json"
            atomic(ledger,encoded(content))
        if route=="direct":
            from .timeline import direct_check
            report=direct_check(spec,trace,replay)
            atomic(folder/"replay.json",encoded(report))
        elif route=="edit" or (route=="recreate" and spec.get("changes")):
            report=run_media(["transfer",reference,replay,"--ledger",ledger],folder/"replay.json")
        else:
            report=run_media(["compare",reference,replay,"--ledger",ledger,*opts],folder/"replay.json")
        card["gates"]["replay"]=report["passed"]
        for reason in report["failures"]:issue("replay",reason)
        edit_ledger=load(local(spec["edit_ledger"]))
        # Scope/witnesses are supplied before rendering. Bind their baseline to the exact new encoding.
        edit_ledger["reference_sha256"]=sha(replay)
        for edit in edit_ledger.get("edits",[]):
            witness=edit.get("witness",{})
            if witness.get("kind")=="reference-crop":
                original=(local(spec["edit_ledger"]).parent/witness["path"]).resolve()
                original.relative_to(ROOT)
                dest=folder/("target-"+sha(original)+".png")
                atomic(dest,original.read_bytes())
                witness["path"]=dest.name
        atomic(folder/"edit-ledger.json",encoded(edit_ledger))
        report=run_media(["transfer",replay,transfer,"--ledger",folder/"edit-ledger.json"],folder/"transfer.json")
        card["gates"]["transfer"]=report["passed"]
        for reason in report["failures"]:issue("transfer",reason)
        if mode=="entry":
            states=spec.get("drift",[])
            checked({s["state"] for s in states}==set(entry["states"]),"Each named state needs a drift test")
            ok=True
            for i,s in enumerate(states):
                image=folder/f"state-{i}.png"
                still=render(s["render"],image,mode)
                checked(still["revision"]==trace["revision"],"State renderer changed")
                report=run_media(["drift",local(s["reference"]),image,"--paper",local(s["paper"]),
                                  "--ledger",local(s["ledger"])],folder/f"drift-{i}.json")
                ok &= report["passed"]
                for reason in report["failures"]:issue("drift",reason)
            card["gates"]["drift"]=ok
        if route!="direct":
            pair=folder/"comparison.mp4"
            subprocess.run([sys.executable,str(ROOT/"verification/media.py"),"pair",str(reference),str(replay),
                            *map(str,opts),"--output",str(pair)],cwd=ROOT,check=True)
        blind_ref=reference
        if window:
            blind_ref=folder/"reference-window.mp4"
            subprocess.run(["ffmpeg","-v","error","-i",str(reference),"-vf",
                            f"trim=start_frame={window[0]}:end_frame={window[1]},setpts=PTS-STARTPTS",
                            "-an","-c:v","libx264","-crf","10",str(blind_ref)],check=True)
        verdict=blind.review(blind_ref,[(replay,transfer)],spec["review_brief"],folder/"blind",spec["review_frames"])
        card["gates"]["blind"]=verdict["candidates"][0]["passed"]
        if not card["gates"]["blind"]:issue("blind","Independent reviewer rejected the candidate")
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as exc:
        issue("execution",str(exc).replace(str(ROOT)+"/",""))
    if mode=="entry" and "--candidate-project" not in spec.get("render",[]):
        issue("publication","Experiment composition also needs replay as a staged library module through the approved project runtime")
    required=["replay","transfer","blind"]+(["drift"] if mode=="entry" else [])
    for key in required:card["gates"].setdefault(key,False)
    card["usage"]={"wall_seconds":round(time.monotonic()-started,3),"tokens":None}
    card["status"]="passed" if all(card["gates"][key] for key in required) and not card["issues"] else "rejected"
    card_path=folder/"card.json"
    atomic(card_path,encoded(card))
    if card["status"]=="passed":
        try:
            if mode=="entry":
                promote(entry,previous,str(card_path.relative_to(ROOT)),card["revision"])
            else:
                from .timeline import release
                release(id_,spec,folder)
        except (ValueError,OSError,KeyError) as exc:
            issue("publication",str(exc))
            card["status"]="rejected"
            atomic(card_path,encoded(card))
    aggregate()
    return card_path,card["status"]=="passed"

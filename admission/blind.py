"""Review de-identified movies in a fresh, read-only Codex session."""
import argparse
import json
import random
import shutil
import subprocess
import tempfile
from pathlib import Path
from .store import atomic, encoded, sha

SCHEMA = {
    "type":"object","additionalProperties":False,"required":["observations","verdicts"],
    "properties":{
        "observations":{"type":"array","items":{"type":"object","additionalProperties":False,
            "required":["label","frame","observation"],"properties":{"label":{"type":"string"},
            "frame":{"type":"integer","minimum":0},"observation":{"type":"string"}}}},
        "verdicts":{"type":"array","items":{"type":"object","additionalProperties":False,
            "required":["label","pass"],"properties":{"label":{"type":"string"},"pass":{"type":"boolean"}}}}}
}


def neutral(source, target):
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(source),"-map","0:v:0","-map","0:a?",
                    "-c","copy","-map_metadata","-1","-map_chapters","-1",str(target)],check=True)


def review(reference, pairs, brief, out, frames):
    if not pairs or not frames or min(frames)<0:
        raise ValueError("Supply candidate/transfer pairs and local inspection frames")
    if out.exists():
        raise ValueError("Review output already exists")
    order = list(range(len(pairs)))
    random.SystemRandom().shuffle(order)
    labels = [f"Version-{i+1}" for i in range(len(order))]
    with tempfile.TemporaryDirectory(prefix="film-critic-") as folder:
        stage = Path(folder)
        neutral(reference,stage/"Reference.mp4")
        for label, idx in zip(labels,order):
            for suffix, movie in zip(("", "-edit"),pairs[idx]):
                neutral(movie,stage/(label+suffix+".mp4"))
        movie_names = sorted(x.name for x in stage.glob("*.mp4"))
        images = []
        for name in movie_names:
            dst = stage/(Path(name).stem+".jpg")
            expr = "+".join(f"eq(n\\,{n})" for n in sorted(set(frames)))
            subprocess.run(["ffmpeg","-v","error","-i",str(stage/name),"-vf",
                            f"select='{expr}',scale=560:-2,tile=2x{(len(set(frames))+1)//2}",
                            "-frames:v","1","-y",str(dst)],check=True)
            if not dst.is_file():
                raise ValueError("No frames decoded for blinded review")
            images.append(dst)
        (stage/"schema.json").write_bytes(encoded(SCHEMA))
        prompt = ("You are the independent release reviewer. Review only the neutral files in this directory. "
                  "The Reference is the fidelity target. Compare every version and its edit; neither may pass. "
                  "Inspect the MP4 and local regions at full delivery size using ffmpeg as necessary. "
                  "Give concrete local frame observations for every version including its transfer. "
                  "Fail missing or visually divergent content, geometry, timing, editability or cues. "
                  "Direct mode uses the supplied storyboard reference and brief for intent. "
                  "Return verdicts for exactly "+str(labels)+". Contact sheet frames in order: "+str(frames)+
                  ". Attached sheets in order: "+str(movie_names)+". Transfer and viewing brief: "+brief)
        command = ["codex","exec","--ephemeral","--ignore-user-config","--skip-git-repo-check",
                   "--sandbox","read-only","--output-schema","schema.json","-o","verdict.json"]
        for img in images:
            command.extend(["-i",str(img)])
        # Place the prompt on stdin; --image accepts multiple values and can absorb a positional prompt.
        process=subprocess.run(command+["--","-"],cwd=stage,input=prompt,text=True,timeout=1200,
                               stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if process.returncode:
            lines=[line for line in process.stderr.splitlines() if "mcp" not in line.lower()]
            raise ValueError("Fresh reviewer did not return a verdict: "+" ".join(lines[-3:])[:600])
        raw = json.loads((stage/"verdict.json").read_text())
        observations = raw["observations"]
        verdicts = {v["label"]:v["pass"] for v in raw["verdicts"]}
        if set(verdicts)!=set(labels) or len(raw["verdicts"])!=len(labels):
            raise ValueError("Reviewer failed to grade all versions")
        for label in labels:
            if not any(x["label"]==label and x["observation"].strip() for x in observations):
                raise ValueError(f"Missing independent observation for {label}")
        out.mkdir(parents=True)
        atomic(out/"blinded-verdict.json",encoded(raw))
        for img in images:
            shutil.copyfile(img,out/img.name)
        result = {"schema":1,"kind":"blind","reference_sha256":sha(reference),"brief":brief,
                  "frames":frames,"verdict_sha256":sha(out/"blinded-verdict.json"),
                  "candidates":[{"label":label,"candidate_sha256":sha(pairs[idx][0]),
                                 "transfer_sha256":sha(pairs[idx][1]),"passed":verdicts[label]}
                                for label,idx in zip(labels,order)]}
        atomic(out/"unblinded.json",encoded(result))
        return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("reference",type=Path)
    cli.add_argument("--candidate",action="append",nargs=2,type=Path,required=True)
    cli.add_argument("--brief",required=True)
    cli.add_argument("--frames",nargs="+",type=int,required=True)
    cli.add_argument("--out",type=Path,required=True)
    opt=cli.parse_args()
    review(opt.reference,opt.candidate,opt.brief,opt.out,opt.frames)

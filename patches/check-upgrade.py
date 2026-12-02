"""Test patch applicability against a local candidate upstream SHA without changing the active pin."""
import argparse
from pathlib import Path
import json
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument("checkout",type=Path)
p.add_argument("revision")
p.add_argument("--report",type=Path,required=True)
args=p.parse_args()
if args.report.exists():
    raise SystemExit("Choose a new report path to preserve prior attempts")
def git(*argv):
    return subprocess.check_output(["git","-C",str(args.checkout),*argv])
pin=json.loads((ROOT/"vendor/imessage-ui/pin.json").read_text())
sha=git("rev-parse","--verify",args.revision+"^{commit}").decode().strip()
result={"active":pin["commit"],"candidate":sha,"patches":[],"eligible":False,"unchanged_active_pin":True}
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for name in pin["files"]:
        file=root/name;file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(git("show",sha+":"+name))
    for patch in json.loads((ROOT/"patches/series.json").read_text())["patches"]:
        proc=subprocess.run(["patch","-p1","--batch","--forward","-i",str(ROOT/"patches"/patch["patch"])],cwd=root,capture_output=True,text=True)
        result["patches"].append({"patch":patch["patch"],"applies":proc.returncode==0,"output":proc.stdout+proc.stderr})
        if proc.returncode: break
result["required_independent_checks"]=["candidate pristine native fixtures","candidate with series against local donors","each patch removed individually against its regression fixture","Paper/export/React drift for changed components","affected film replay and release gates"]
args.report.parent.mkdir(parents=True,exist_ok=True)
args.report.write_text(json.dumps(result,indent=2)+"\n")
if len(result["patches"])<3 or not all(r["applies"] for r in result["patches"]):
    raise SystemExit(1)

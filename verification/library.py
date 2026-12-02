"""Verify generated catalog, approved objects, review evidence and once-per-edition retrieval."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from admission.store import ROOT,LIB,digest,encoded,entries,library_page,load,local,sha


def require(condition,message):
    if not condition:raise ValueError(message)


def verify():
    records=entries()
    content=encoded({"schema":1,"entries":records})
    edition=digest(content+(LIB/"template.html").read_bytes())
    require((LIB/"current").resolve()==(LIB/"editions"/edition).resolve(),"Index or template changed outside publication")
    require((LIB/"index.html").read_text()==library_page(records),"Gallery differs from manifest")
    require(len(records)==len({r["id"] for r in records}),"Duplicate entry")
    for r in records:
        obj=LIB/"objects"/r["revision"]
        bound=load(obj/"entry.json")
        require(sha(obj/"entry.json")==r["revision"],"Unexpected descriptor revision")
        for f,h in bound["files"].items():
            require(sha(obj/"files"/f)==h,f"Changed approved file {f}")
        for path in r["artifacts"].values():require(local(path).is_file(),f"Missing artifact {path}")
        folder=local(r["artifacts"]["card"]).parent
        card=load(folder/"card.json")
        require(card["revision"]==r["revision"] and card["status"]=="passed","Revision missing admission")
        require(all(card["gates"].get(g) is True for g in ["replay","drift","transfer","blind"]),"Gate incomplete")
        for f,key in [("replay.mp4","candidate_sha256"),("transfer.mp4","transfer_sha256")]:
            require(sha(folder/f)==card[key],"Reviewed movie changed")
            require(load(folder/(f+".trace.json"))["mediaSha256"]==card[key],"Changed runtime trace")
        require(load(folder/"replay.json")["passed"] and load(folder/"transfer.json")["passed"],"Failed measured comparison")
        spec=load(folder/"request.json")
        require(all(load(folder/f"drift-{i}.json")["passed"] for i in range(len(spec["drift"]))),"Failed Paper drift")
        blind=load(folder/"blind/unblinded.json")
        require(blind["verdict_sha256"]==sha(folder/"blind/blinded-verdict.json"),"Changed blind verdict")
        require(any(x["passed"] and x["candidate_sha256"]==card["candidate_sha256"] and
                    x["transfer_sha256"]==card["transfer_sha256"] for x in blind["candidates"]),"No matching independent approval")
    return {"approved":len(records),"edition":edition}


if __name__=="__main__":
    print(json.dumps(verify(),indent=2))

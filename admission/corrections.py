"""Aggregate completed runs and propose regression-backed repairs."""
from collections import defaultdict
from datetime import datetime, timezone
from .store import ROOT, atomic, digest, encoded, load


def aggregate(milestone=None):
    cards = sorted((ROOT/"evidence/runs").glob("*/card.json"))
    if not cards or (not milestone and len(cards)%5):
        return
    groups = defaultdict(list)
    for path in cards:
        item = load(path)
        for problem in item.get("issues",[]):
            key = tuple(str(problem.get(k,"unknown")) for k in ("route","entry","property","cause"))
            groups[key].append({"card":path.relative_to(ROOT).as_posix(),"run":item.get("run",item["attempt"]),
                                "cost":item.get("usage"),"first_frame":problem.get("frame")})
    rows = []
    for key, evidence in sorted(groups.items()):
        count = len({e["run"] for e in evidence})
        row = dict(zip(("route","entry","property","cause"),key))
        row.update(evidence=evidence,independent_runs=count)
        if count>=2:
            proposal = {**row,"status":"proposed","change_target":"skill/imessage-video/routes/"+("learn" if key[0]=="admit" else key[0].lower())+".md",
                "proposed_change":f"Before rendering {key[1]}, add a source witness for {key[2]} that catches {key[3]}.",
                "acceptance":["replay both cited cases","pass an independently held-out case","re-run previous approved cases"]}
            pr = ROOT/"evidence/corrections/proposals"/(digest(encoded(row))+".json")
            if not pr.exists():
                atomic(pr,encoded(proposal))
        rows.append(row)
    report = {"runs":len(cards),"milestone":milestone,"groups":rows,"time":datetime.now(timezone.utc).isoformat()}
    path = ROOT/"evidence/corrections"/f"review-{len(cards)}-{digest(encoded([milestone,[p.parent.name for p in cards]]))[:12]}.json"
    if not path.exists():
        atomic(path,encoded(report))
    return str(path.relative_to(ROOT))

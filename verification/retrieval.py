#!/usr/bin/env python3
"""Evaluate ordinary requests through the same semantic search as the director."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from admission.retrieve import Encoder, MIN_SIMILARITY, search
from admission.store import entries
from media import save


def evaluate(cases, records, lookup):
    available = {r["family"] for r in records if r["kind"] == "motion"}
    rows = []
    for case in cases:
        response = lookup(case["brief"])
        expected = case["family"] if case["family"] in available else None
        ranking = response["ranking"]
        best = next((r for r in ranking if r["id"] == response["decision"]), None)
        valid_top3 = response["decision"] != "no-fit" and any(
            r["family"] == expected and not r["excluded"] and r["score"] >= MIN_SIMILARITY for r in ranking[:3])
        if expected is None:
            ok = response["decision"] == "no-fit"
        elif case["critical"]:
            ok = bool(best and best["family"] == expected)
        else:
            ok = valid_top3
        rows.append({**case,"expect_at_this_edition":expected,"ranking":ranking,"decision":response["decision"],
                     "chosen_revision":best["revision"] if best else None,"passed":ok})
    wider = [r for r in rows if r["expect_at_this_edition"] and not r["critical"]]
    recall = sum(r["passed"] for r in wider)/len(wider) if wider else None
    critical_ok = all(r["passed"] for r in rows if r["critical"] or r["expect_at_this_edition"] is None)
    stage_ok = critical_ok and (recall is None or recall >= .9)
    complete = {c["family"] for c in cases if c["family"]} <= available
    return {"schema":1,"stage_passed":stage_ok,"all_families_exercised":complete,
            "passed":stage_ok and complete,"available_families":sorted(available),"top_three_recall":recall,"cases":rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--stage",action="store_true",help="Exit according to currently admitted families; report wider coverage separately.")
    args = parser.parse_args()
    cases = json.loads(Path(__file__).with_name("retrieval-held-out.json").read_text())["cases"]
    records = [r for r in entries() if r["kind"] == "motion"]
    encoder = Encoder() if records else None
    report = evaluate(cases,records,lambda brief:search(brief,encoder=encoder,records=records))
    save(report,args.output)
    print(json.dumps({k:v for k,v in report.items() if k!="cases"}))
    sys.exit(0 if report["stage_passed" if args.stage else "passed"] else 1)

#!/usr/bin/env python3
"""One entry point shared by the installed skill and checkout."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="action",required=True)
    commands.add_parser("start")
    retrieve=commands.add_parser("search")
    retrieve.add_argument("brief")
    observe=commands.add_parser("observe")
    observe.add_argument("source",type=Path)
    observe.add_argument("output",type=Path)
    gate=commands.add_parser("gate")
    gate.add_argument("request",type=Path)
    review=commands.add_parser("corrections")
    review.add_argument("--milestone")
    opt=parser.parse_args()
    if opt.action=="start":
        paths=["skill/imessage-video/routes/"+s+".md" for s in ("recreate","direct","edit","learn")]
        paths+=["library/index.json","library/index.html","admission/README.md"]
        for path in paths:
            if not (ROOT/path).is_file():raise ValueError(f"Router cannot resolve {path}")
        print(json.dumps({"repository":str(ROOT),"open":paths},indent=2))
    elif opt.action=="search":
        from admission.retrieve import search
        print(json.dumps(search(opt.brief),indent=2))
    elif opt.action=="observe":
        from admission.observe import observe
        print(observe(opt.source,opt.output))
    elif opt.action=="gate":
        from admission.gates import gate
        path,passed=gate(opt.request)
        print(path)
        return 0 if passed else 1
    else:
        from admission.corrections import aggregate
        print(aggregate(opt.milestone) or "No scheduled review is due")
    return 0


if __name__=="__main__":
    sys.exit(main())

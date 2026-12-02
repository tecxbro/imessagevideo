#!/usr/bin/env python3
"""
check_portability.py — Generic Portability & Cleanliness Scanner

Verifies that a skill directory or project has:
  - Zero .git directories or worktree pointers
  - Zero symlinks pointing outside the package
  - Zero machine-specific home paths (/Users/... or /home/...)
  - Zero matches for any caller-supplied --forbid regex patterns
"""

import argparse
import json
import re
from pathlib import Path

HOME_PAT = re.compile(r"(/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)")
TEXT_EXTS = {".md", ".txt", ".json", ".js", ".mjs", ".css", ".html", ".htm", ".py", ".sh", ".yaml", ".yml", ".csv", ".svg"}


def main():
    ap = argparse.ArgumentParser(description="Verify skill or project portability.")
    ap.add_argument("target_dir", type=Path)
    ap.add_argument("--forbid", action="append", default=[])
    args = ap.parse_args()

    extra = [(f"forbid_{i}", re.compile(p, re.IGNORECASE)) for i, p in enumerate(args.forbid)]
    findings = []
    for p in sorted(args.target_dir.rglob("*")):
        rel = str(p.relative_to(args.target_dir))
        if p.name == ".git" or ".git/" in rel:
            findings.append({"location": rel, "rule": "git_artifact"})
            continue
        if p.is_symlink():
            findings.append({"location": rel, "rule": "symlink", "target": str(p.readlink())})
            continue
        if p.is_file() and p.suffix.lower() in TEXT_EXTS:
            text = p.read_text(errors="ignore")
            for m in HOME_PAT.finditer(text):
                findings.append({"location": rel, "rule": "local_home_path", "match": m.group(0)})
            for rname, pat in extra:
                for m in pat.finditer(text):
                    findings.append({"location": rel, "rule": rname, "match": m.group(0)})
    print(json.dumps({"target_dir": str(args.target_dir), "pass": len(findings) == 0, "findings": findings}, indent=2))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
project_registry.py — Verified Editable Project Registry (Prevents Duplicate Recreation)

Tracks verified editable HyperFrames projects by source MP4 SHA-256 and project ID.
When Route 1 receives "Recreate this video." on an MP4 whose SHA-256 already maps to
a verified editable project on disk, this returns `action: "reopen"` and the existing
project path instead of duplicating the project.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_registry(reg_path: Path) -> dict:
    if reg_path.exists():
        return json.loads(reg_path.read_text())
    return {"schema_version": "1.0.0", "projects": []}


def save_registry(reg_path: Path, data: dict):
    reg_path.parent.mkdir(parents=True, exist_ok=True)
    reg_path.write_text(json.dumps(data, indent=2))


def main():
    ap = argparse.ArgumentParser(description="Register or look up verified editable iMessage projects.")
    ap.add_argument("--registry", type=Path, required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)

    reg = sub.add_parser("register")
    reg.add_argument("--id", required=True)
    reg.add_argument("--project-dir", type=Path, required=True)
    reg.add_argument("--source-mp4", type=Path, required=True)
    reg.add_argument("--render-mp4", type=Path, default=None)

    look = sub.add_parser("lookup")
    look.add_argument("--source-mp4", type=Path, required=True)

    args = ap.parse_args()
    data = load_registry(args.registry)

    if args.cmd == "register":
        digest = sha256_file(args.source_mp4)
        proj_rel = str(args.project_dir)
        entry = {
            "id": args.id,
            "source_sha256": digest,
            "source_name": args.source_mp4.name,
            "project_dir": proj_rel,
            "render_mp4": str(args.render_mp4) if args.render_mp4 else None,
            "verified": True,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        data["projects"] = [p for p in data["projects"] if p["source_sha256"] != digest and p["id"] != args.id]
        data["projects"].append(entry)
        save_registry(args.registry, data)
        print(json.dumps({"action": "registered", "entry": entry}, indent=2))
        return

    if args.cmd == "lookup":
        digest = sha256_file(args.source_mp4)
        for p in data["projects"]:
            if p["source_sha256"] == digest and p.get("verified"):
                pdir = Path(p["project_dir"])
                if (pdir / "index.html").exists():
                    print(json.dumps({
                        "action": "reopen",
                        "duplicated": False,
                        "source_sha256": digest,
                        "existing_project": p,
                    }, indent=2))
                    return
        print(json.dumps({
            "action": "create_new",
            "source_sha256": digest,
            "existing_project": None,
        }, indent=2))


if __name__ == "__main__":
    main()

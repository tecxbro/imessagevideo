"""Verify the sole skill in this checkout and switch local discovery to it."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

ROOT=Path(__file__).resolve().parent
SKILL=ROOT/"skill/imessage-video"


def verify(target):
    if list((ROOT/"skill").glob("*/SKILL.md")) != [SKILL/"SKILL.md"]:
        raise ValueError("Expected exactly one packaged skill")
    subprocess.run([sys.executable,str(target/"imvideo.py"),"start"],check=True,stdout=subprocess.DEVNULL)


def install(skills):
    dst=skills/SKILL.name
    if (skills/"imessage-motion-recreation/SKILL.md").exists():
        raise ValueError("A second recreation skill is still discoverable in the target directory")
    verify(SKILL)
    if dst.is_symlink() and dst.resolve()==SKILL:return dst
    skills.mkdir(parents=True,exist_ok=True)
    link=skills/("."+uuid.uuid4().hex)
    link.symlink_to(SKILL,target_is_directory=True)
    previous=None
    try:
        verify(link)
        if dst.exists() and not dst.is_symlink():
            backups=skills.parent/"skill-backups"
            backups.mkdir(exist_ok=True)
            previous=backups/(SKILL.name+"-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
            dst.rename(previous)
        os.replace(link,dst)
    except BaseException:
        link.unlink(missing_ok=True)
        if previous and not dst.exists():previous.rename(dst)
        raise
    verify(dst)
    if previous:print(f"Previous installation: {previous}")
    return dst


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--skills",type=Path,default=Path.home()/".agents/skills")
    print(install(cli.parse_args().skills))

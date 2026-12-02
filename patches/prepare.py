"""Verify the pin and materialize its ordered patch series for the renderer."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import fcntl
import os

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/imessage-ui"
PATCHES = sorted(Path(__file__).parent.glob("[0-9][0-9]-*.patch"))

def prepare():
    pin = json.loads((VENDOR / "pin.json").read_text())
    source = VENDOR / "pristine"
    for name, expected in pin["files"].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed pristine file: {name}")
    key = hashlib.sha256((VENDOR / "pin.json").read_bytes() + b"".join(p.read_bytes() for p in PATCHES)).hexdigest()
    cache = ROOT / "renderer/.cache"
    cache.mkdir(exist_ok=True)
    destination = cache / ("swerdlow-" + key)
    with (cache / "prepare.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not destination.exists():
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                staged = Path(tmp) / "upstream"
                shutil.copytree(source, staged)
                for patch in PATCHES:
                    subprocess.run(["patch", "--batch", "-p1", "-i", str(patch.resolve())], cwd=staged, check=True, stdout=subprocess.DEVNULL)
                os.rename(staged, destination)
    return destination

if __name__ == "__main__":
    print(prepare())

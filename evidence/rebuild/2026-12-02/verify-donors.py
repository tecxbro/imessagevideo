"""Check the six independent donor blobs in the pre-rebuild Git tree."""
import csv
import hashlib
from pathlib import Path
import subprocess

snapshot = "3725586b8fe3759008046001c9deee0fb7c75db7"
with Path(__file__).with_name("donor-identity.tsv").open() as stream:
    donors = list(csv.DictReader(stream, delimiter="\t"))
if len(donors) != 6:
    raise SystemExit("Expected six archival sources")
for donor in donors:
    path = donor["path_in_3725586"]
    original = subprocess.check_output(["git", "show", f"{snapshot}:{path}"])
    if hashlib.sha256(original).hexdigest() != donor["donor_sha256"]:
        raise SystemExit(f"Donor hash mismatch: {path}")
    print(donor["donor_sha256"], path)

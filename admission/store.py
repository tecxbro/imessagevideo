"""Content-bound entries, append-only attempts and an atomic approved edition."""
from contextlib import contextmanager
import fcntl
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "library"


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local(path):
    path = Path(path)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Expected a repository-relative path: {path}")
    result = (ROOT / path).resolve()
    result.relative_to(ROOT)
    return result


def load(path):
    return json.loads(path.read_text())


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
        temp.flush()
        os.fsync(temp.fileno())
    os.replace(temp.name, path)


@contextmanager
def locked():
    LIB.mkdir(exist_ok=True)
    with (LIB / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def entries():
    index = LIB / "index.json"
    return load(index)["entries"] if index.exists() else []


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}", value):
        raise ValueError(f"Invalid ID: {value!r}")
    return value


def validate_entry(entry):
    for field in ("id","kind","family","description","use","avoid","tags","donor","states","implementation",
                  "dependencies","thumbnail","clip","filmstrip","paper","guide","device","theme","actors","fixed"):
        if field not in entry:
            raise ValueError(f"Missing entry field: {field}")
    identifier(entry["id"])
    identifier(entry["family"])
    if entry["kind"] not in ("component", "motion"):
        raise ValueError("Expected component or motion")
    for field in ("description","use","avoid","device","theme"):
        if not isinstance(entry[field],str) or not entry[field].strip():
            raise ValueError(f"Missing text: {field}")
    for field in ("tags","actors","states"):
        if not isinstance(entry[field],list) or not entry[field]:
            raise ValueError(f"Expected nonempty list: {field}")
    if not isinstance(entry["fixed"],list) or not isinstance(entry["dependencies"],list):
        raise ValueError("fixed and dependencies must be lists")
    donor = entry["donor"]
    start,end = donor["frames"]
    if not (0 <= start < end) or sha(local(donor["path"])) != donor["sha256"]:
        raise ValueError("Invalid donor identity or interval")
    if entry["kind"] == "motion":
        phases = entry["phases"]
        if not phases or sum(x["frames"] for x in phases) != end-start or any(x["frames"] < 1 for x in phases):
            raise ValueError("Phases must cover the full donor interval")
        if not entry.get("components"):
            raise ValueError("Motion needs named component bindings")
    for key in ("file","page","artboard","export"):
        if not entry["paper"].get(key):
            raise ValueError(f"Missing Paper state: {key}")
    files = [entry[k] for k in ("implementation","guide","thumbnail","clip","filmstrip")]
    files += [entry["paper"]["export"], *entry["dependencies"]]
    return {p: sha(local(p)) for p in sorted(set(files))}


def bind(entry):
    return {"descriptor":entry,"files":validate_entry(entry)}


def revision(entry):
    return digest(encoded(bind(entry)))


def record(card):
    attempt = uuid.uuid4().hex
    path = ROOT / "evidence" / "runs" / attempt / "card.json"
    atomic(path, encoded({**card, "attempt":attempt}))
    return str(path.relative_to(ROOT))


def build_edition(records):
    records = sorted(records,key=lambda e:e["id"])
    content = encoded({"schema":1,"entries":records})
    edition = digest(content + (LIB/"template.html").read_bytes())
    editions = LIB / "editions"
    editions.mkdir(exist_ok=True)
    dest = editions / edition
    if not dest.exists():
        tmp = Path(tempfile.mkdtemp(dir=editions))
        try:
            (tmp/"index.json").write_bytes(content)
            (tmp/"index.html").write_text(library_page(records))
            tmp.rename(dest)
        finally:
            if tmp.exists():
                shutil.rmtree(tmp)
    for name in ("index.html","index.json"):
        link = LIB / name
        if not link.is_symlink():
            link.symlink_to("current/"+name)
    link = LIB / ("."+uuid.uuid4().hex)
    link.symlink_to("editions/"+edition,target_is_directory=True)
    os.replace(link, LIB/"current")
    return edition


def library_page(records):
    esc = html.escape
    cards = []
    for item in records:
        fields = " ".join([item["description"],item["use"],item["family"],*item["tags"]])
        files = item["artifacts"]
        anchors = ' · '.join(f'<a href="{esc(files[k],quote=True)}">{label}</a>' for k,label in
                            [("clip","Replay"),("filmstrip","Filmstrip"),("paper","Paper state"),("guide","Guide"),("card","Review")])
        cards.append(f'<article data-kind="{esc(item["kind"])}" data-search="{esc(fields.lower(),quote=True)}"><img alt="" src="{esc(files["thumbnail"],quote=True)}"><h2>{esc(item["description"])}</h2><p>{esc(item["use"])}</p><p>Avoid when {esc(item["avoid"])}</p><p>{anchors}</p></article>')
    return (LIB/"template.html").read_text().replace("<!--CARDS-->","".join(cards)).replace("<!--COUNT-->",str(len(cards)))


def promote(entry, expected, card, snapshot):
    """Publish only the measured media and revision recorded by the gate runner."""
    proof = local(card)
    proof.relative_to(ROOT/"evidence/runs")
    result = load(proof)
    required = ("replay","transfer","blind","drift")
    if result.get("id") != entry["id"] or result.get("revision") != snapshot or result.get("status") != "passed":
        raise ValueError("Review card does not approve this content revision")
    if any(result.get("gates",{}).get(k) is not True for k in required):
        raise ValueError("Missing mandatory gate")
    for media,field in (("replay.mp4","candidate_sha256"),("transfer.mp4","transfer_sha256")):
        if sha(proof.parent/media)!=result.get(field):
            raise ValueError("Reviewed output no longer matches the gate card")
    with locked():
        current = entries()
        key = entry["id"]
        old = next((x for x in current if x["id"] == key), None)
        bound = bind(entry)
        rev = digest(encoded(bound))
        if rev != snapshot:
            raise ValueError("Entry inputs changed during review")
        if old and old["revision"] == rev:
            return old
        if (old["revision"] if old else None) != expected:
            raise ValueError("Approved revision changed; re-evaluate against current revision")
        for binding in entry.get("components",[]):
            if not any(x["id"]==binding["id"] and x["revision"]==binding["revision"] and x["kind"]=="component" for x in current):
                raise ValueError(f'Component revision unavailable: {binding["id"]}')
        obj = LIB/"objects"/rev
        obj.mkdir(parents=True,exist_ok=True)
        for file, checksum in bound["files"].items():
            dest = obj/"files"/file
            if not dest.exists():
                atomic(dest,local(file).read_bytes())
            if sha(dest) != checksum:
                raise ValueError(f"Immutable source mismatch: {file}")
        atomic(obj/"entry.json",encoded(bound))
        rel = obj.relative_to(ROOT).as_posix()+"/files/"
        summary = {k:entry[k] for k in ("id","kind","family","description","tags","use","avoid")}
        summary.update(revision=rev,donor=entry["donor"],artifacts={
            **{k:rel+entry[k] for k in ("thumbnail","filmstrip","clip","guide","implementation")},
            "paper":rel+entry["paper"]["export"],"card":card})
        proposed = [x for x in current if x["id"] != key]+[summary]
        if entry["kind"] == "motion":
            import sys
            sys.path.insert(0,str(ROOT/"verification"))
            from retrieval import evaluate
            from .retrieve import Encoder, search
            cases = load(ROOT/"verification/retrieval-held-out.json")["cases"]
            model = Encoder()
            test = evaluate(cases,proposed,lambda brief:search(brief,encoder=model,records=proposed))
            atomic(proof.parent/"retrieval.json",encoded(test))
            if not test["stage_passed"]:
                raise ValueError("Held-out retrieval failed for proposed edition")
        build_edition(proposed)
        return summary

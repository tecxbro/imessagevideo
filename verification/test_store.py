"""Exercise publication isolation and repeat ingestion in a temporary library."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from admission import store as s


class Publication(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.lib=self.root/"library"
        self.lib.mkdir()
        (self.lib/"template.html").write_bytes((s.LIB/"template.html").read_bytes())
        for key,value in (("ROOT",self.root),("LIB",self.lib)):
            patcher=patch.object(s,key,value)
            patcher.start()
            self.addCleanup(patcher.stop)
        s.build_edition([])
        (self.root/"fixture").write_bytes(b"test-state")
        self.entry={"id":"control","kind":"component","family":"choice","description":"Choice control",
                    "use":"Confirm selection","avoid":"Open navigation","tags":["choice"],"device":"test","theme":"light",
                    "states":["empty"],"actors":["circle"],"fixed":[],"donor":{"path":"fixture","sha256":s.sha(self.root/"fixture"),"frames":[0,1]},
                    "dependencies":[],"paper":{"file":"f","page":"p","artboard":"a","export":"fixture"}}
        for k in ("guide","thumbnail","clip","filmstrip","implementation"):self.entry[k]="fixture"
        self.rev=s.revision(self.entry)
        self.proof=self.root/"evidence/runs/attempt/card.json"
        self.proof.parent.mkdir(parents=True)
        for k in ("replay.mp4","transfer.mp4"):(self.proof.parent/k).write_bytes(k.encode())
        self.card={"id":"control","revision":self.rev,"status":"passed",
                   "gates":dict.fromkeys(("replay","transfer","drift","blind"),True),
                   "candidate_sha256":s.sha(self.proof.parent/"replay.mp4"),
                   "transfer_sha256":s.sha(self.proof.parent/"transfer.mp4")}
        self.save()

    def save(self):
        self.proof.write_bytes(s.encoded(self.card))

    def publish(self,previous=None):
        return s.promote(self.entry,previous,str(self.proof.relative_to(self.root)),self.rev)

    def test_retry_and_stale_writers(self):
        expected=self.publish()
        prior=(self.lib/"current").readlink()
        self.assertEqual(expected,self.publish())
        self.entry["description"]="Updated choice"
        self.rev=s.revision(self.entry)
        self.card["revision"]=self.rev
        self.save()
        with self.assertRaisesRegex(ValueError,"revision changed"):self.publish()
        self.assertEqual(prior,(self.lib/"current").readlink())
        for gate in ("blind","transfer","replay","drift"):
            self.card["gates"][gate]=False
            self.save()
            with self.assertRaises(ValueError):self.publish(expected["revision"])
            self.card["gates"][gate]=True
        self.assertEqual(prior,(self.lib/"current").readlink())
        self.save()
        updated=self.publish(expected["revision"])
        self.assertNotEqual(updated["revision"],expected["revision"])
        self.assertTrue((self.lib/prior/"index.json").exists())

    def test_reviewed_bytes_required(self):
        (self.proof.parent/"replay.mp4").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError,"output no longer matches"):self.publish()
        self.assertEqual([],s.entries())

    def test_changes_during_review(self):
        self.entry["tags"].append("unreviewed")
        with self.assertRaisesRegex(ValueError,"inputs changed"):self.publish()
        self.assertEqual([],s.entries())


if __name__=="__main__":
    unittest.main()

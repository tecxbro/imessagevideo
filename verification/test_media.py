import json
import subprocess
import tempfile
import unittest
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

from decode import clock, digest, video
from media import compare, drift, pair, transfer


def movie(path, frames):
    subprocess.run(["ffmpeg","-y","-nostdin","-v","error","-f","rawvideo","-pixel_format","rgb24",
                    "-video_size","64x48","-framerate","10","-i","-","-c:v","libx264rgb",
                    "-crf","0","-preset","ultrafast",str(path)],input=np.stack(frames).tobytes(),check=True)


def picture(path,rgb):
    if not cv2.imwrite(str(path),cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR)):
        raise RuntimeError("Test image write failed")


class MediaVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.reference = cls.root/"base.mp4"
        cls.candidate = cls.root/"alt.mp4"
        cls.frames = [np.zeros((48,64,3),np.uint8) for _ in range(4)]
        cls.changed = [f.copy() for f in cls.frames]
        for i in (1,2,3):
            cls.frames[i][8:16,8:16] = [0,0,255]
            cls.changed[i][8:16,24:32] = [0,0,255]
        movie(cls.reference,cls.frames)
        movie(cls.candidate,cls.changed)
        cls.actor = {"id":"selection","roi":[0,0,40,24],"frames":[0,4],"rgb_min":[0,0,250],
                     "rgb_max":[10,10,255],"min_pixels":30,"source_present_at":[1],"source_absent_at":[0]}
        cls.replay = {"reference_sha256":digest(cls.reference),"audio":"exact","scope":"film","actors":[cls.actor]}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def args(self,ledger,**extra):
        lp = self.root/"fixture.json"
        lp.write_text(json.dumps(ledger))
        args = dict(reference=self.reference,candidate=self.candidate,reference_start=0,candidate_start=0,
                    length=None,ledger=lp,output=self.root/"result.json")
        return SimpleNamespace(**{**args,**extra})

    def test_clock_rejects_short_and_retimed_and_shifted(self):
        base = video(self.reference)
        changed = replace(base,pts=[base.pts[0],base.pts[1]+Fraction(1,100),*base.pts[2:]])
        self.assertFalse(clock(base,changed,0,0,None)["passed"])
        self.assertFalse(clock(base,replace(base,pts=base.pts[:-1]),0,0,None)["passed"])
        self.assertFalse(clock(base,replace(base,end=base.end+Fraction(1,100)),0,0,None)["passed"])
        shifted = replace(base,pts=[x+1 for x in base.pts],end=base.end+1)
        self.assertFalse(clock(base,shifted,0,0,None)["passed"])
        self.assertTrue(clock(base,shifted,0,0,4)["passed"])

    def test_replay_measures_each_cell_and_actor(self):
        a = self.args(self.replay)
        result = compare(a)
        self.assertFalse(result["passed"])
        self.assertEqual(result["actors"][0]["worst_geometry_px"],16)
        self.assertEqual(result["actors"][0]["reference_states"],[[0,False],[1,True]])
        self.assertEqual(len((a.output.parent/result["picture"]["grid_file"]).read_text().splitlines()),5)
        self.assertTrue(compare(self.args(self.replay,candidate=self.reference))["passed"])

    def test_transfer_requires_expected_change_and_unchanged_surroundings(self):
        witness = {**self.actor,"frame":2,"expected_sizes_xywh":[24,8,8,8]}
        edit = {"id":"choice","frames":[1,4],"roi":[8,8,24,8],"min_changed_fraction":.1,"witness":witness}
        spec = {"reference_sha256":digest(self.reference),"audio":"exact","noise_floor":2,
                "outside_changed_fraction":0,"edits":[edit]}
        self.assertTrue(transfer(self.args(spec))["passed"])
        self.assertFalse(transfer(self.args(spec,candidate=self.reference))["passed"])
        unexpected = [f.copy() for f in self.changed]
        unexpected[0][0:8,0:8] = 200
        bad = self.root/"outside.mp4"
        movie(bad,unexpected)
        self.assertFalse(transfer(self.args(spec,candidate=bad))["passed"])
        image = self.root/"target.png"
        picture(image,self.changed[2][8:16,24:32])
        edit["witness"] = {"kind":"reference-crop","roi":[24,8,8,8],"frame":2,"max_mae":2,
                           "path":image.name,"sha256":digest(image)}
        self.assertTrue(transfer(self.args(spec))["passed"])

    def test_paper_and_react_can_both_be_wrong(self):
        ref, other = self.root/"donor.png", self.root/"both.png"
        picture(ref,self.frames[2])
        picture(other,self.changed[2])
        ledger = {"reference_sha256":digest(ref),"actors":[{**self.actor,"max_rgb_mae":0,"max_alpha_mae":0}]}
        result = drift(self.args(ledger,reference=ref,candidate=other,paper=other))
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["failures"]),2)
        self.assertTrue(drift(self.args(ledger,reference=ref,candidate=ref,paper=ref))["passed"])

    def test_variable_rate_pair_preserves_all_source_boundaries(self):
        vfr = self.root/"vfr.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(self.reference),"-vf","settb=1/1000,setpts='if(eq(N,2),230,100*N)'",
                        "-enc_time_base","1/1000","-fps_mode","passthrough","-vcodec","libx264rgb","-crf","0","-bf","0",str(vfr)],check=True)
        pair(self.args(self.replay,reference=vfr,candidate=vfr,output=self.root/"pair.mp4"))
        src, paired = video(vfr),video(self.root/"pair.mp4")
        self.assertGreater(len({b-a for a,b in zip(src.pts,src.pts[1:])}),1)
        self.assertEqual(src.pts,paired.pts)
        self.assertEqual(src.end,paired.end)
        self.assertEqual(paired.width,src.width*2)
        self.assertEqual(paired.height,src.height+44)


if __name__ == "__main__":
    unittest.main()

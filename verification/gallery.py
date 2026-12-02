"""Reproduce the Gallery frame omission against the immutable archival deliverable."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from decode import video, clock, digest
from media import save

ROOT=Path(__file__).resolve().parents[1]


def frames(source,indices):
    cap=cv2.VideoCapture(str(source))
    out={}
    try:
        for i in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES,i)
            ok,image=cap.read()
            if not ok:raise ValueError(f"Could not read frame {i}")
            out[i]=cv2.resize(image,(240,135),interpolation=cv2.INTER_AREA).astype(float)
    finally:cap.release()
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    reference=ROOT/"donors/06-gallery/source.mp4"
    timer=clock(video(reference),video(args.archive),0,0,None)
    source=frames(reference,[1048,1049,1050,1230,1231,1291])
    old=frames(args.archive,[1048,1049,1050,1110])
    samples=[]
    for r,c in [(1048,1048),(1230,1049),(1231,1050),(1291,1110),(1049,1049)]:
        samples.append({"source_frame":r,"archive_frame":c,"thumbnail_rgb_mae":float(np.abs(source[r]-old[c]).mean())})
    record={"source_sha256":digest(reference),"archive_sha256":digest(args.archive),"clock":timer,
            "boundary_probes":samples,"interval":[1049,1230],"frame_deficit":timer["reference_frames"]-timer["candidate_frames"]}
    save(record,args.output)
    if timer["passed"] or record["frame_deficit"]!=181:raise RuntimeError("Expected the archived 181-frame deficit")

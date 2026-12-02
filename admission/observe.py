"""Cache cut proposals and frame-clock evidence for a source; every interval is half open."""
from pathlib import Path
import json
import subprocess
import cv2
from PIL import Image, ImageDraw
from rea_video.media import video_info
from rea_video.shots import build_track,detect_shots
from .store import atomic, encoded, sha


def observe(source, out):
    source = Path(source)
    out = Path(out)
    identity = sha(source)
    path = out/"observation.json"
    if path.exists() and json.loads(path.read_text())["donor_sha256"] == identity and (out/"cuts.jpg").exists():
        return path
    info = video_info(str(source))
    track = build_track(str(source),info)
    shots = detect_shots(track)
    pts = json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_frames",
          "-show_entries","frame=best_effort_timestamp:stream=width,height,time_base,r_frame_rate,avg_frame_rate",
          "-of","json",str(source)]))
    stamps = [f["best_effort_timestamp"] for f in pts["frames"]]
    if len(stamps) != track.n or any(b<=a for a,b in zip(stamps,stamps[1:])):
        raise ValueError("Inconsistent presentation clock")
    capture = cv2.VideoCapture(str(source))
    strip=Image.new("RGB",(3*210,len(shots)*140),"white")
    draw=ImageDraw.Draw(strip)
    try:
        for row,shot in enumerate(shots):
            for col,idx in enumerate([max(0,shot.start_frame-1),shot.start_frame,(shot.start_frame+shot.end_frame-1)//2]):
                capture.set(cv2.CAP_PROP_POS_FRAMES,idx)
                ok,frame=capture.read()
                if not ok:raise ValueError(f"Missing frame {idx}")
                im=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                im.thumbnail((200,114));strip.paste(im,(col*210,row*140))
                draw.text((col*210,row*140+114),f"{idx}  {shot.transition_in}",fill="black")
    finally:
        capture.release()
    out.mkdir(parents=True,exist_ok=True);strip.save(out/"cuts.jpg")
    atomic(path,encoded({"donor_sha256":identity,"clock":pts["streams"][0],"pts":stamps,
        "status":"detector proposals; inspect boundaries and add in-shot events",
        "shots":[s.to_dict() for s in shots]}))
    return path

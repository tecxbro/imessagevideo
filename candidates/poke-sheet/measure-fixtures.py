"""Prepare independent donor controls and source media for the restaurant-sheet candidate."""
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
sys.path.insert(0,str(ROOT / "verification"))
from decode import digest,pixels,video
from measure import geometry

SOURCE = ROOT/"donors/04-poke/source.mp4"
EXPECTED = "a3d5dd064dc4482813a332d7e3821a43d557c015c5cbb5be6ff09b29874db50f"
if digest(SOURCE) != EXPECTED:
    raise ValueError("Wrong donor")


def put(name,data):
    (BASE/name).write_text(json.dumps(data,indent=2)+"\n")


def png(name,image):
    if not cv2.imwrite(str(BASE/name),cv2.cvtColor(image,cv2.COLOR_RGB2BGR)):
        raise OSError(name)


def donor_frame(index):
    with pixels(movie,index,1) as rows:
        return next(rows).copy()


def actor(name,roi,fr,visible,low,high,area,**other):
    return dict(id=name,roi=roi,frames=fr,source_present_at=[visible],rgb_min=low,rgb_max=high,min_pixels=area,**other)


movie = video(SOURCE)
snap = {f:donor_frame(f) for f in [600,625,632,633,657]}
for f in (625,633):
    png(f"donor-{f}.png",snap[f])
blue = dict(channel_difference_min=[["b","r",80]])
actors = [
    actor("selected Zareen’s control",[1078,462,80,106],[625,646],633,[0,0,160],[255,210,255],200,
          source_absent_at=[632],max_roi_mae=4,**blue),
    actor("Khazana title ink",[478,185,190,85],[625,646],625,[0]*3,[55]*3,60,max_roi_mae=4),
    actor("Zareen’s name ink",[478,448,180,83],[625,646],633,[0]*3,[55]*3,60,max_roi_mae=4),
    actor("Darbar distance ink",[478,756,320,77],[625,646],633,[70]*3,[184]*3,30,max_roi_mae=4),
    actor("sheet left fixed edge on an empty segment",[230,939,60,70],[625,646],633,[240]*3,[255]*3,500,max_roi_mae=2),
    actor("sheet right fixed edge on an empty segment",[1150,930,70,70],[625,646],633,[240]*3,[255]*3,500,max_roi_mae=2),
    actor("restaurant photo interior on row three",[315,456,121,82],[625,646],633,[0]*3,[135]*3,35,max_roi_mae=4),
    actor("heading at opening checkpoint",[300,228,690,82],[600,601],600,[0]*3,[55]*3,500,max_roi_mae=4),
    actor("distance at opening checkpoint",[477,571,321,44],[600,601],600,[60]*3,[185]*3,50,max_roi_mae=4),
]
put("replay.json",dict(reference_sha256=EXPECTED,scope="visual-excerpt",audio="visual-only",actors=actors))
for f in [625,633]:
    static = []
    for a in actors:
        if not a["frames"][0]<=f<a["frames"][1]:
            continue
        if not geometry(snap[f],a):
            continue
        static.append({k:v for k,v in a.items() if k not in ["frames","source_present_at","source_absent_at","max_roi_mae"]}|
                      dict(max_rgb_mae=a["max_roi_mae"],max_alpha_mae=0))
    if f==625:
        static.append(dict(id="empty choice outline",roi=[1082,488,71,70],rgb_min=[0]*3,rgb_max=[125]*3,min_pixels=8,
                           max_rgb_mae=3,max_alpha_mae=0))
    put(f"drift-{f}.json",dict(reference_sha256=digest(BASE/f"donor-{f}.png"),actors=static))

# The search templates come only from donor frames. Their vertical offsets are
# expressed relative to the fully visible Ettan photograph at 600 (top 483).
templates = []
for ref,x,y,w,h,offset in [(600,315,548,85,36,65),(600,315,786,85,33,303),
                            (625,316,498,90,35,569),(625,314,756,86,34,827),
                            (600,402,259,90,24,-224),(600,355,397,96,26,-86)]:
    templates.append((x,cv2.cvtColor(snap[ref][y:y+h,x:x+w],cv2.COLOR_RGB2GRAY),offset))
def locate(image):
    gray = cv2.cvtColor(image,cv2.COLOR_RGB2GRAY)
    matches = []
    for x,template,offset in templates:
        result=cv2.matchTemplate(gray[:,x:x+template.shape[1]],template,cv2.TM_CCOEFF_NORMED)
        _,score,_,(_,y)=cv2.minMaxLoc(result)
        if score >= .90:
            matches.append(y-offset)
    return int(np.median(matches)) if matches else None


def clip(x,y,w,h):
    top=max(0,y)
    return [x,top,w,min(1080,y+h)-top] if min(1080,y+h)>top else None


windows = [[],[],[],[]]
with pixels(movie,574,101) as pictures:
    for frame,image in zip(range(574,675),pictures):
        pos=locate(image)
        for i,(x,offset,w,h) in enumerate([(286,-8,183,183),(478,28,567,68),(1075,43,84,82),(1075,553,84,82)]):
            windows[i].append(None if pos is None or (i>=2 and frame<633) else clip(x,pos+offset,w,h))
# The target photo is independently extracted from row four of the donor.
png("target-photo.png",snap[625][721:821,320:420])
png("target-empty.png",snap[632][468:542,1080:1154])
ring = dict(roi=[1078,42,80,87],rgb_min=[0]*3,rgb_max=[170]*3,min_pixels=15)
ring_box = geometry(snap[657],ring)
if not ring_box:
    raise ValueError("Cannot locate row zero empty ring at 657")
photo=dict(kind="reference-crop",frame=26,roi=[320,510,100,100],path="target-photo.png",sha256=digest(BASE/"target-photo.png"),max_mae=6)
name=dict(kind="text",frame=26,roi=[478,514,566,58],baseline="Ettan",expected="Little Kyoto Noodle House")
selected=dict(kind="geometry",frame=83,roi=ring["roi"],rgb_min=[0,0,160],rgb_max=[255,210,255],min_pixels=200,expected_sizes_xywh=ring_box,**blue)
empty=dict(kind="reference-crop",frame=59,roi=[1080,468,74,74],path="target-empty.png",sha256=digest(BASE/"target-empty.png"),max_mae=5)
put("transfer.json",dict(audio="visual-only",noise_floor=12,outside_changed_fraction=.0002,
                         edits=[dict(id=label,frames=[0,101],frame_rois=track,min_changed_fraction=minimum,witness=witness)
                                for label,track,minimum,witness in zip(["new photograph","new restaurant name","new selected row","former selection cleared"],
                                                                      windows,[.25,.02,.1,.1],[photo,name,selected,empty])]))
checks = [579,600,625,632,633,645,657,664]
strip = np.full((2*(180+27),4*240,3),24,np.uint8)
for i,f in enumerate(checks):
    r,c=divmod(i,4)
    y,x=r*207,c*240
    strip[y:y+180,x:x+240]=cv2.resize(donor_frame(f),(240,180),interpolation=cv2.INTER_AREA)
    cv2.putText(strip,str(f),(x+9,y+199),cv2.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),1,cv2.LINE_AA)
png("filmstrip.png",strip)
png("thumbnail.png",cv2.resize(snap[600],(360,270),interpolation=cv2.INTER_AREA))
subprocess.run(["ffmpeg","-v","error","-y","-i",str(SOURCE),"-vf","trim=start_frame=574:end_frame=675,setpts=PTS-STARTPTS",
                "-an","-c:v","libx264","-crf","14","-movflags","+faststart",str(BASE/"donor-clip.mp4")],check=True)

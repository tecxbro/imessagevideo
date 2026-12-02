"""Derive native-scale control fixtures from independently decoded Poke/Paper evidence."""
from pathlib import Path
import sys
import json
import subprocess
import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/"verification"))
from decode import digest,pixels,video
from measure import geometry,region

EXPECTED = "a3d5dd064dc4482813a332d7e3821a43d557c015c5cbb5be6ff09b29874db50f"
donor = ROOT/"donors/04-poke/source.mp4"
if digest(donor) != EXPECTED:
    raise ValueError("Donor identity changed")
paper = ROOT/"evidence/paper/selection-control"
paper_info = json.loads((paper/"fixture.json").read_text())
crop = [1072,462,92,92]
x0,y0,w,h = crop
if paper_info["donor_sha256"] != EXPECTED:
    raise ValueError("Mismatched Paper donor")
x1,y1,x2,y2 = paper_info["source_xyxy_half_open"]


def write(name,data):
    (HERE/name).write_text(json.dumps(data,indent=2)+"\n")


def png(name,image):
    if not cv2.imwrite(str(HERE/name),cv2.cvtColor(image,cv2.COLOR_RGB2BGR)):
        raise OSError(name)


def edges_allowed(image,roi):
    """Reference-only RGB envelope for eight edge translations of at most two pixels."""
    rgb = np.float32(image)
    differences = []
    for dx,dy in [(-2,-2),(-2,0),(-2,2),(0,-2),(0,2),(2,-2),(2,0),(2,2)]:
        shifted = cv2.warpAffine(rgb,np.float32([[1,0,dx],[0,1,dy]]),(w,h),borderMode=cv2.BORDER_REPLICATE)
        differences.append(region(np.abs(shifted-rgb),roi).mean((0,1)))
    return round(float(np.max(differences))+1,3)


movie=video(donor)
with pixels(movie,632,10) as rows:
    pictures=[region(im,crop).copy() for im in rows]
for frame,state in ((632,"empty"),(633,"selected")):
    pic=pictures[frame-632]
    png(state+"-donor.png",pic)
    background=tuple(map(int,np.median(pic[:7,:7],(0,1))))
    with Image.open(paper/(state+"-srgb.png")) as master:
        canvas=Image.new("RGB",(w,h),background)
        if master.size!=(x2-x1,y2-y1):
            raise ValueError("Paper source scale differs from donor")
        canvas.paste(master,(x1-x0,y1-y0))
        canvas.save(HERE/(state+"-paper.png"),icc_profile=master.info.get("icc_profile"))

def actor(name,rgb_min,rgb_max,roi,frames,witness,min_pixels,**extra):
    return dict(id=name,rgb_min=rgb_min,rgb_max=rgb_max,roi=roi,frames=frames,
                source_present_at=[witness],min_pixels=min_pixels,**extra)


edge_specs=[
    actor("empty outline",[0]*3,[128]*3,[9,5,72,74],[632,642],632,5,source_absent_at=[633]),
    actor("blue disk",[0,0,170],[100,210,255],[9,5,72,74],[632,642],633,200,source_absent_at=[632]),
    actor("white check ink",[215,224,230],[255]*3,[32,30,27,25],[633,642],633,15)]
actors=edge_specs+[
    actor("blue interior swatch",[0,110,220],[40,170,255],[38,21,8,5],[633,642],633,20,max_roi_mae=3),
    actor("fixed sheet surface",[247]*3,[255]*3,[2,2,10,10],[632,642],632,90,max_roi_mae=2)]
for a in edge_specs:
    a["max_roi_mae"]=edges_allowed(pictures[a["source_present_at"][0]-632],a["roi"])
write("replay-ledger.json",dict(reference_sha256=EXPECTED,scope="visual-excerpt",audio="visual-only",actors=actors))
for frame,state in ((632,"empty"),(633,"selected")):
    pic=pictures[frame-632]
    controls=[]
    for a in actors:
        if a["frames"][0]<=frame<a["frames"][1] and geometry(pic,a):
            controls.append({k:v for k,v in a.items() if k not in ("frames","source_absent_at","source_present_at","max_roi_mae") } |
                            {"max_rgb_mae":a["max_roi_mae"],"max_alpha_mae":0})
    write(state+"-drift.json",dict(reference_sha256=digest(HERE/(state+"-donor.png")),actors=controls))
disk=actors[1]
edit_mask=[11,7,70,73]
target=[14,11,65,65]
png("transfer-empty-target.png",region(pictures[0],target))
write("edit-ledger.json",dict(audio="visual-only",noise_floor=10,outside_changed_fraction=.001,
    edits=[dict(id="starts selected",frames=[0,1],roi=edit_mask,min_changed_fraction=.25,
                witness={k:disk[k] for k in ("roi","rgb_min","rgb_max","min_pixels")}|
                        dict(kind="geometry",frame=0,expected_sizes_xywh=geometry(pictures[1],disk))),
           dict(id="clears selection",frames=[1,10],roi=edit_mask,min_changed_fraction=.25,
                witness=dict(kind="reference-crop",frame=9,roi=target,path="transfer-empty-target.png",
                             sha256=digest(HERE/"transfer-empty-target.png"),
                             max_mae=edges_allowed(pictures[0],target)))]))
strip=np.full((120,92*4,3),24,np.uint8)
for i,index in enumerate([0,1,2,9]):
    strip[:92,i*92:(i+1)*92]=pictures[index]
    cv2.putText(strip,str(632+index),(i*92+7,111),cv2.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),1,cv2.LINE_AA)
png("filmstrip.png",strip)
subprocess.run(["ffmpeg","-v","error","-y","-i",str(donor),"-vf","trim=start_frame=632:end_frame=642,crop=92:92:1072:462,setpts=PTS-STARTPTS",
                "-an","-c:v","libx264","-qp","0","-movflags","+faststart",str(HERE/"donor-clip.mp4")],check=True)

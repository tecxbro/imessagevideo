"""Decode independent landmarks and extract only source art (no UI text/controls)."""
import hashlib
import json
from pathlib import Path
import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parents[1] / "donors/04-poke/source.mp4"
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == 'a3d5dd064dc4482813a332d7e3821a43d557c015c5cbb5be6ff09b29874db50f'
decoder = cv2.VideoCapture(str(SOURCE))
def grab(frame):
    decoder.set(cv2.CAP_PROP_POS_FRAMES, frame)
    ok, picture = decoder.read()
    assert ok
    return picture

def save_art(name, f, x, y, w, h):
    cv2.imwrite(str(BASE/'art'/f'{name}.png'), grab(f)[y:y+h, x:x+w])

# Clipped corners of each original photograph stay inside the CSS corner mask.
save_art('ettan',600,294,483,167,167)
save_art('khazana',600,294,738,167,167)
save_art('zareens',633,294,421,167,167)
save_art('darbar',633,294,676,167,167)
save_art('map',574,604,0,551,489)

# Small independent grayscale texture patches from pictures and frame header.
templates=[]
def template(f,x,y,w,h,relative_y):
    gray = cv2.cvtColor(grab(f)[y:y+h,x:x+w],cv2.COLOR_BGR2GRAY)
    templates.append((x,gray,relative_y))
template(600,678,174,82,10,11)
template(600,314,253,370,30,90)
template(600,321,518,104,78,355)
template(600,321,776,104,78,613)
template(633,321,462,104,78,871)
template(633,321,720,104,78,1129)

tracks=[]
for frame in range(574,675):
    pic=grab(frame)
    gray=cv2.cvtColor(pic,cv2.COLOR_BGR2GRAY)
    possible=[]
    for x,img,rel in templates:
        match=cv2.matchTemplate(gray[:,x:x+img.shape[1]],img,cv2.TM_CCOEFF_NORMED)
        _,score,_,(_,t)=cv2.minMaxLoc(match)
        if score>.68:
            possible.append((round(score,4),t-rel))
    # Take consensus; one high-contrast photograph can exceed a whole-text NCC match.
    ys=[t for _,t in possible]
    if ys:
        top=round(float(np.median(ys)))
    else:
        top=1080
    level=int(np.median(gray[0:32,0:200]))
    tracks.append({'f':frame,'top':top,'back':level})
# Last opening of the frame still shows the bright header strip when the templates
# are occluded. A scan down the center column locates the first white header
# row; it sits 42 px below the sheet rim.
for item in tracks:
    if item['f'] >= 668 and item['top'] == 1080:
        gray = cv2.cvtColor(grab(item['f']),cv2.COLOR_BGR2GRAY)
        bright = (gray[:,720] >= 249)
        runs = np.where(np.diff(np.r_[False,bright,False]))[0].reshape(-1,2)
        header = [lo for lo,hi in runs if lo > 920 and hi-lo >= 5]
        if header:
            item['top'] = int(header[-1])-42
        else:
            item['top'] = min(1125, tracks[item['f']-575]['top']+13)
(BASE/'sheet-track.json').write_text(json.dumps(tracks,separators=(',',':'))+'\n')

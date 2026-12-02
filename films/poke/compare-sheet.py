"""Measure every delivery-size pixel, 48 grid cells, and the selected-row control."""
import argparse
import csv
import json
from pathlib import Path
import cv2
import numpy as np
p=argparse.ArgumentParser()
p.add_argument('render',type=Path)
p.add_argument('--start',type=int,default=574)
a=p.parse_args()
root=Path(__file__).resolve().parents[2]
src=cv2.VideoCapture(str(root/'donors/04-poke/source.mp4'))
src.set(cv2.CAP_PROP_POS_FRAMES,a.start)
cam=cv2.VideoCapture(str(a.render))
rows=[]
f=a.start
while True:
    ok,record=cam.read()
    if not ok:break
    passed,donor=src.read()
    assert passed and record.shape==donor.shape
    err=cv2.absdiff(record,donor).mean(axis=2)
    cells=err.reshape(6,180,8,180).mean((1,3))
    y,x=np.unravel_index(cells.argmax(),cells.shape)
    rows.append([f,round(err.mean(),4),int(x),int(y),round(cells[y,x],4),round(err[450:557,1076:1157].mean(),4)])
    f+=1
assert rows
with a.render.with_suffix('.errors.csv').open('w') as out:
    w=csv.writer(out);w.writerow(['donor_frame','mae','worst_cell_x','worst_cell_y','worst_cell_mae','selection_roi_mae']);w.writerows(rows)
print('worst cell',max(rows,key=lambda r:r[4]),'worst frame',max(rows,key=lambda r:r[1]),'mean',np.mean([r[1] for r in rows]))

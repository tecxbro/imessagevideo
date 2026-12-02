"""Observe rendered fixture pixels. Preserve donor-specific unknowns in the report."""
import json
from pathlib import Path
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
results={}
for name in ['upstream','patch']:
    pic=cv2.imread(str(ROOT/'evidence/react'/f'{name}-components-light.png'))
    gray=cv2.cvtColor(pic,cv2.COLOR_BGR2GRAY)
    region=gray[6:36,80:334]
    # At 1x, exclude pale shadow/rim. The placeholder is the only ink in this field window.
    ys,xs=np.where(region<209)
    left,right=int(xs.min()+80),int(xs.max()+80)
    normalized=((left+right)/2-48)/(352.8-48)
    b,g,r=cv2.split(pic)
    blue=((b.astype(int)>r.astype(int)+55)&(b>170)&(g>75)).astype('uint8')
    blue[:70,:]=0;blue[165:,:]=0
    count,labels,stats,centers=cv2.connectedComponentsWithStats(blue)
    blobs=[{'x':round(float(centers[i][0]),2),'y':round(float(centers[i][1]),2),'area':int(stats[i,4])} for i in range(1,count) if stats[i,4]>5]
    results[name]={'placeholder_ink_x':[left,right],'center_over_plus_to_mic':round(normalized,4),'tapback_components':blobs}
results['references']={'placeholder_daniel_tian_f90':0.541,'linq_frame748_detached_dot_xy_at_main_diameter_67':[46,46],'poke_frame742':'Top row visible only. Full keyboard fidelity and geometry not verified.'}
(ROOT/'evidence/react/patch-measurements.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results))

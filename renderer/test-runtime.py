"""Run the actual production renderer against a disposable synthetic store."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def checksum(p):return hashlib.sha256(p.read_bytes()).hexdigest()

with tempfile.TemporaryDirectory() as temp:
    test=Path(temp)
    shutil.copytree(ROOT/'renderer',test/'renderer',ignore=shutil.ignore_patterns('node_modules','.cache'))
    (test/'renderer/node_modules').symlink_to(ROOT/'renderer/node_modules',target_is_directory=True)
    for directory in ('vendor','patches','admission'):
        shutil.copytree(ROOT/directory,test/directory,ignore=shutil.ignore_patterns('__pycache__'))
    # One red 16x16 donor, independent of the editable test component.
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=red:s=16x16:r=30','-frames:v','2','-pix_fmt','yuv420p',str(test/'tiny.mp4')],check=True)
    (test/'actor.tsx').write_text('import React from "react"; export default function Fixture({frame,props}){ return <div style={{width:16,height:16,background:props.color}}>{frame}</div>; }\n')
    (test/'fixture.txt').write_text('Synthetic test metadata. Never eligible for admission.\n')
    data=dict(id='fixture',family='fixture',kind='component',description='Test',use='Test',avoid='Production',tags=['fixture'],donor={'path':'tiny.mp4','sha256':checksum(test/'tiny.mp4'),'frames':[0,2]},states=['plain'],implementation='actor.tsx',dependencies=[],thumbnail='fixture.txt',clip='tiny.mp4',filmstrip='fixture.txt',paper={'file':'fixture','page':'fixture','artboard':'fixture','export':'fixture.txt'},guide='fixture.txt',device='synthetic',theme='light',actors=['fixture'],fixed=[])
    write(test/'candidate.json',data)
    write(test/'library/index.json',{'entries':[]})
    a={'actor':'unit','id':'fixture','revision':'candidate','start':0,'end':2,'props':{'color':'red'}}
    project={'width':16,'height':16,'frames':2,'clock':'30/1','candidate':'candidate.json','actors':[a]}
    write(test/'project.json',project)
    def run(mode,pass_expected):
        proc=subprocess.run(['node','renderer/render.mjs',mode,'project.json','--out','out.mp4'],cwd=test,capture_output=True,text=True)
        if (proc.returncode==0)!=pass_expected:raise RuntimeError(proc.stdout+proc.stderr)
        return json.loads((test/'out.mp4.trace.json').read_text()) if pass_expected else proc.stderr
    assert 'staging mode' in run('--project',False)
    staged=run('--candidate-project',True)
    revision=staged['candidateRevision']
    assert staged['mode']=='candidate' and staged['executed']['unit@'+revision]==[[0,2]]
    assert staged['implementation']['actor.tsx']==checksum(test/'actor.tsx')
    # Install a synthetic pinned edition in this temp registry only. This tests the
    # loader independently of admission, which has its own evidence requirements.
    bound=subprocess.check_output(['python3','renderer/stage-entry.py','candidate.json'],cwd=test)
    obj=test/'library/objects'/revision
    (obj/'files').mkdir(parents=True)
    (obj/'entry.json').write_bytes(bound)
    for rel in json.loads(bound)['files']:
        shutil.copy2(test/rel,obj/'files'/rel)
    row={'id':'fixture','kind':'component','revision':revision,'artifacts':{'implementation':str((obj/'files/actor.tsx').relative_to(test))}}
    old='1'*64
    old_index=test/'library/editions'/old/'index.json';write(old_index,{'entries':[row]})
    del project['candidate'];a['revision']=revision
    write(test/'project.json',project);assert 'Unapproved actor' in run('--project',False)
    project.update(edition=old,indexSha256=checksum(old_index));write(test/'project.json',project)
    approved=run('--project',True)
    assert approved['mode']=='approved' and approved['executed']['unit@'+revision]==[[0,2]]
    assert approved['approvedManifest']==checksum(old_index)
    print(json.dumps({'passed':True,'tested':['approved mode rejects candidate project','generic single-candidate render through Project.tsx','runtime DOM interval observed on both frames','candidate source matches trace','current empty edition rejects retired entry','pinned historical edition renders prior approved entry'],'synthetic':True},indent=2))

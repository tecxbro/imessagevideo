import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';

export const hash = input => createHash('sha256').update(input).digest('hex');
const fileHash = file => hash(fs.readFileSync(file));

function inside(dir, relative) {
  if (path.isAbsolute(relative)) throw Error('Expected a relative asset path');
  const resolved=fs.realpathSync(path.resolve(dir,relative));
  if (!resolved.startsWith(fs.realpathSync(dir)+path.sep)) throw Error('Asset outside its manifest');
  return resolved;
}

// Projects carry content and timing. Only the approved store can supply code.
export function loadProject(root,file,stage,{allowCandidate=false}={}) {
  const project=JSON.parse(fs.readFileSync(file,'utf8'));
  if(Boolean(project.candidate)!==allowCandidate) throw Error(allowCandidate?'Declare exactly one candidate descriptor':'Candidate projects require explicit staging mode');
  if(project.edition!==undefined && !/^[0-9a-f]{64}$/.test(project.edition)) throw Error('Invalid pinned edition');
  const indexFile=path.join(root,'library',project.edition?'editions/'+project.edition+'/index.json':'index.json');
  const indexSha256=fileHash(indexFile);
  if(project.indexSha256 && project.indexSha256!==indexSha256) throw Error('Pinned index content changed');
  let candidate=null;
  if(allowCandidate) {
    inside(root,project.candidate);
    const bytes=execFileSync('python3',[path.join(root,'renderer/stage-entry.py'),project.candidate],{cwd:root});
    const {descriptor,files}=JSON.parse(bytes);
    const revision=hash(bytes), directory=path.join(stage,'candidate');
    for(const [name,digest] of Object.entries(files)) {
      const contents=fs.readFileSync(inside(root,name));
      if(hash(contents)!==digest) throw Error('Candidate changed during snapshot');
      const destination=path.join(directory,name);
      fs.mkdirSync(path.dirname(destination),{recursive:true});
      fs.writeFileSync(destination,contents);
    }
    candidate={id:descriptor.id,kind:descriptor.kind,revision,source:inside(directory,descriptor.implementation),path:descriptor.implementation,files};
  }
  const index=JSON.parse(fs.readFileSync(indexFile,'utf8'));
  const positive=v=>Number.isSafeInteger(v)&&v>0;
  if(!positive(project.width)||!positive(project.height)||!positive(project.frames)||!/^\d+\/[1-9]\d*$/.test(project.clock)||!positive(Number(project.clock.split('/')[0]))) throw Error('Invalid project delivery clock or dimensions');
  if(!Array.isArray(project.actors)||!project.actors.length) throw Error('No actors in project');
  if(candidate && index.entries.some(e=>e.id===candidate.id&&e.revision===candidate.revision)) throw Error('Candidate already present in this edition');
  const entries=new Map(), labels=new Set(), intervals=[];
  function visit(actor,start,end,ancestry) {
    if(!/^[a-z][a-z0-9-]*$/.test(actor.actor)||labels.has(actor.actor)) throw Error('Actor labels must be unique');
    labels.add(actor.actor);
    if(!Number.isSafeInteger(actor.start)||!Number.isSafeInteger(actor.end)||actor.start<start||actor.end>end||actor.end<=actor.start) throw Error('Actor exceeds its parent interval');
    const staging=!!candidate && actor.id===candidate.id && (actor.revision==='candidate' || actor.revision===candidate.revision);
    const row=staging?candidate:index.entries.find(e=>e.id===actor.id&&e.revision===actor.revision);
    if(staging) {
      actor.revision=candidate.revision;
      entries.set(candidate.revision,{source:candidate.source,digest:candidate.files[candidate.path],kind:candidate.kind,id:candidate.id});
    }
    if(!row||!/^([a-f0-9]{64})$/.test(row.revision)) throw Error('Unapproved actor revision '+actor.id);
    if(!entries.has(row.revision)) {
      const obj=path.join(root,'library/objects',row.revision);
      const entryFile=path.join(obj,'entry.json');
      if(fileHash(entryFile)!==row.revision) throw Error('Changed descriptor for '+row.id);
      const {files,descriptor}=JSON.parse(fs.readFileSync(entryFile,'utf8'));
      const source=inside(path.join(obj,'files'),descriptor.implementation);
      if(source!==inside(root,row.artifacts.implementation)||descriptor.id!==row.id||descriptor.kind!==row.kind) throw Error('Entry identity mismatch');
      for(const [rel,digest] of Object.entries(files))
        if(fileHash(inside(path.join(obj,'files'),rel))!==digest) throw Error('Changed approved file '+rel);
      entries.set(row.revision,{source,digest:files[descriptor.implementation],kind:row.kind,id:row.id});
    }
    intervals.push({actor:actor.actor,id:row.id,revision:row.revision,kind:row.kind,
      range:[actor.start,actor.end],propsHash:hash(JSON.stringify(actor.props??{})),implementation:entries.get(row.revision).digest,
      parent:ancestry});
    for(const child of actor.children??[]) visit(child,actor.start,actor.end,actor.actor);
  }
  for(const actor of project.actors) visit(actor,0,project.frames,null);
  if(candidate && !entries.has(candidate.revision)) throw Error('Candidate descriptor was never used');
  const publicDir=path.join(stage,'public');fs.mkdirSync(publicDir);
  for(const a of project.assets??[]) {
    if(!/^[\w.-]+$/.test(a.name)||['.','..'].includes(a.name)) throw Error('Invalid public filename');
    const source=inside(root,a.path);
    if(fileHash(source)!==a.sha256) throw Error('Asset digest mismatch');
    fs.copyFileSync(source,path.join(publicDir,a.name),fs.constants.COPYFILE_EXCL);
  }
  if(project.audio && !(project.assets??[]).some(a=>a.name===project.audio)) throw Error('Audio must be a verified asset');
  const imports=[...entries].map(([rev,item],i)=>`import C${i} from ${JSON.stringify(item.source)};`);
  const register=path.join(root,'renderer/src/Project.tsx');
  fs.writeFileSync(path.join(stage,'entry.tsx'),[
    ...imports,'import {registerRoot} from "remotion";',`import {projectRoot} from ${JSON.stringify(register)};`,
    'registerRoot(projectRoot({'+[...entries.keys()].map((r,i)=>JSON.stringify(r)+':C'+i).join(',')+'},'+
      JSON.stringify({width:project.width,height:project.height,frames:project.frames,clock:project.clock})+'));',
  ].join('\n'));
  return {project,entry:path.join(stage,'entry.tsx'),publicDir,intervals,indexSha256,candidate};
}

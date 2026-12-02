import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';

export const hash = input => createHash('sha256').update(input).digest('hex');
const fileHash = file => hash(fs.readFileSync(file));

function inside(dir, relative) {
  if (path.isAbsolute(relative)) throw Error('Expected a relative asset path');
  const resolved=fs.realpathSync(path.resolve(dir,relative));
  if (!resolved.startsWith(fs.realpathSync(dir)+path.sep)) throw Error('Asset outside its manifest');
  return resolved;
}

// Projects carry content and timing. Only the approved store can supply code.
export function loadProject(root,file,stage) {
  const project=JSON.parse(fs.readFileSync(file,'utf8'));
  const indexFile=path.join(root,'library/index.json');
  const index=JSON.parse(fs.readFileSync(indexFile,'utf8'));
  const positive=v=>Number.isSafeInteger(v)&&v>0;
  if(!positive(project.width)||!positive(project.height)||!positive(project.frames)||!/^\d+\/[1-9]\d*$/.test(project.clock)||!positive(Number(project.clock.split('/')[0]))) throw Error('Invalid project delivery clock or dimensions');
  if(!Array.isArray(project.actors)||!project.actors.length) throw Error('No actors in project');
  const entries=new Map(), labels=new Set(), intervals=[];
  function visit(actor,start,end,ancestry) {
    if(!/^[a-z][a-z0-9-]*$/.test(actor.actor)||labels.has(actor.actor)) throw Error('Actor labels must be unique');
    labels.add(actor.actor);
    if(!Number.isSafeInteger(actor.start)||!Number.isSafeInteger(actor.end)||actor.start<start||actor.end>end||actor.end<=actor.start) throw Error('Actor exceeds its parent interval');
    const row=index.entries.find(e=>e.id===actor.id&&e.revision===actor.revision);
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
    ...imports,`import {registerProject} from ${JSON.stringify(register)};`,
    'registerProject({'+[...entries.keys()].map((r,i)=>JSON.stringify(r)+':C'+i).join(',')+'},'+
      JSON.stringify({width:project.width,height:project.height,frames:project.frames,clock:project.clock})+');',
  ].join('\n'));
  return {project,entry:path.join(stage,'entry.tsx'),publicDir,intervals,indexSha256:fileHash(indexFile)};
}

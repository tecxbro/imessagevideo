// This synthetic store is scoped to an OS temp directory and cannot publish entries.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {loadProject} from './project.mjs';

const sha=data=>createHash('sha256').update(data).digest('hex');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'imessage-project-'));
try {
  const body='export default () => null;\n';
  const impl='src/entry.tsx';
  const bound=JSON.stringify({descriptor:{id:'fixture',kind:'component',implementation:impl},files:{[impl]:sha(body)}},null,2)+'\n';
  const revision=sha(bound),object='library/objects/'+revision;
  fs.mkdirSync(path.join(tmp,object,'files/src'),{recursive:true});
  fs.writeFileSync(path.join(tmp,object,'files',impl),body);
  fs.writeFileSync(path.join(tmp,object,'entry.json'),bound);
  fs.writeFileSync(path.join(tmp,'library/index.json'),JSON.stringify({entries:[{id:'fixture',kind:'component',revision,artifacts:{implementation:object+'/files/'+impl}}]}));
  const p={width:16,height:16,frames:2,clock:'30000/1001',actors:[{actor:'sample',id:'fixture',revision,start:0,end:2}]};
  const projectFile=path.join(tmp,'project.json');
  const run=()=>{ fs.writeFileSync(projectFile,JSON.stringify(p));return loadProject(tmp,projectFile,fs.mkdtempSync(path.join(tmp,'stage-'))); };
  assert.equal(run().intervals[0].implementation,sha(body));
  p.actors[0].id='missing'; assert.throws(run,/Unapproved/);p.actors[0].id='fixture';
  p.actors[0].end=3;assert.throws(run,/interval/);p.actors[0].end=2;
  fs.writeFileSync(path.join(tmp,object,'files',impl),body+'/* changed */');assert.throws(run,/Changed approved file/);
  console.log('PASS approved resolution, unregistered actor rejection, interval containment, pinned-byte tamper detection.');
} finally { fs.rmSync(tmp,{recursive:true,force:true}); }

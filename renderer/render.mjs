import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {bundle} from '@remotion/bundler';
import {renderMedia, renderStill, selectComposition} from '@remotion/renderer';
import {loadProject,hash} from './project.mjs';
const src=path.dirname(fileURLToPath(import.meta.url));
const root=path.dirname(src);
const {values} = parseArgs({options:{
  from:{type:'string'},to:{type:'string'},out:{type:'string'},transfer:{type:'boolean'},
  precision:{type:'boolean'},project:{type:'string'},'candidate-project':{type:'string'},composition:{type:'string'}, native:{type:'boolean'}, props:{type:'string'},
}});
if(!values.out) throw Error('Supply --out PATH (.mp4 or .png).');
const cache=path.join(src,'.cache');
fs.mkdirSync(cache,{recursive:true});
const session=fs.mkdtempSync(path.join(cache,'render-'));
process.on('exit',()=>fs.rmSync(session,{recursive:true,force:true}));
if(values.project && values['candidate-project']) throw Error('Choose exactly one project mode');
const projectPath=values.project??values['candidate-project'];
if(projectPath && (values.transfer || values.composition || values.native || values.props)) throw Error('Project mode accepts only the project and frame range.');
const approved=projectPath?loadProject(root,path.resolve(projectPath),session,{allowCandidate:!!values['candidate-project']}):null;
const out=path.resolve(values.out), id=approved?'ApprovedFilm':values.composition??'PokeRestaurantSheet';
const still=out.endsWith('.png');
if (!still && !out.endsWith('.mp4')) throw Error('Use .png or .mp4.');
const first=Number(values.from??(id==='PokeRestaurantSheet'?574:0));
const last=Number(values.to??(still?first:approved?approved.project.frames-1:id==='PokeRestaurantSheet'?674:0));
if(!Number.isInteger(first)||!Number.isInteger(last)||last<first||(still&&first!==last)) throw Error('Invalid inclusive frame range.');
if(id==='PokeRestaurantSheet'&&(first<574||last>674)) throw Error('Sheet measurements cover only frames 574–674.');
const props=values.props?JSON.parse(fs.readFileSync(values.props,'utf8')):{};
if(first<0 || (approved&&last>=approved.project.frames)) throw Error('Project frame out of range');
const inputProps=approved?{project:approved.project}:id==='PokeRestaurantSheet'?{...props,start:first,transfer:!!values.transfer}:{...props,native:!!values.native};
const prepared=execFileSync('python3',[path.join(root,'patches/prepare.py')],{encoding:'utf8'}).trim();
const cssIn=path.join(cache,'native-input.css');
fs.writeFileSync(cssIn,`@import "tailwindcss" source(none);\n@source "${path.basename(prepared)}/registry/imessage";\n@custom-variant dark (&:where(.dark, .dark *));\n*{box-sizing:border-box}\n`);
execFileSync(path.join(src,'node_modules/.bin/tailwindcss'),['-i',cssIn,'-o',path.join(cache,'native.css'),'--minify'],{cwd:src});
const sha=p=>createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const paths=['renderer/package-lock.json','renderer/render.mjs','renderer/project.mjs','patches/prepare.py',approved?'renderer/src/Project.tsx':'renderer/src/Root.tsx','vendor/imessage-ui/pin.json',...fs.readdirSync(path.join(root,'patches')).filter(p=>p.endsWith('.patch')).map(p=>'patches/'+p)];
if(id==='PokeRestaurantSheet') paths.push('films/poke/RestaurantSheet.tsx','films/poke/content.json','films/poke/transfer.json','films/poke/sheet-track.json',...fs.readdirSync(path.join(root,'films/poke/art')).sort().map(p=>'films/poke/art/'+p));
if(approved?.candidate) paths.push('renderer/stage-entry.py');
const digests=Object.assign(Object.fromEntries(paths.map(p=>[p,sha(path.join(root,p))])),approved?.candidate?.files??{});
const revision=createHash('sha256').update(JSON.stringify(digests)).digest('hex');
const originalMix=approved?.project.audioMode==='copy-source';
if(originalMix && (!approved.project.audio || first!==0 || last+1!==approved.project.frames)) throw Error('Original mix copying requires an entire project with a verified audio asset.');
const serveUrl=await bundle({
  entryPoint:approved?.entry??path.join(src,'src/Root.tsx'),publicDir:approved?.publicDir??path.join(root,'films/poke/art'),
  webpackOverride:config=>({...config,resolve:{...config.resolve,alias:{...config.resolve.alias,'@':prepared},
    modules:[path.join(src,'node_modules'),...(config.resolve.modules??['node_modules'])]}}),
});
const macChrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const browserExecutable=process.env.CHROME_BINARY??(fs.existsSync(macChrome)?macChrome:undefined);
const visited=new Map();
function observe({text}) {
  if (!text.startsWith('IMESSAGE_ACTOR ')) return;
  const [name,frame,rev]=JSON.parse(text.slice(15));
  const key=name+'@'+rev;
  if(!visited.has(key)) visited.set(key,new Set());
  visited.get(key).add(frame);
}
const opts={serveUrl,inputProps,browserExecutable,logLevel:'error',onBrowserLog:observe};
const composition=await selectComposition({...opts,id});
fs.mkdirSync(path.dirname(out),{recursive:true});
if(still) await renderStill({...opts,composition,output:out,frame:approved?first:0,imageFormat:'png'});
else await renderMedia({...opts,composition,codec:'h264',crf:values.precision?1:12,imageFormat:values.precision?'png':'jpeg',pixelFormat:'yuv420p',frameRange:approved?[first,last]:[0,last-first],outputLocation:out,concurrency:3,muted:originalMix || !approved?.project.audio});
if(originalMix && !still) {
  const mux=path.join(session,'mux.mp4');
  execFileSync('ffmpeg',['-v','error','-y','-i',out,'-i',path.join(approved.publicDir,approved.project.audio),'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',mux]);
  fs.copyFileSync(mux,out);
}
if(paths.some(p=>digests[p]!==sha(path.join(root,p)))) throw Error('Source changed while rendering. Run from a stable checkout.');
const runs=frames=>{
  const sorted=[...frames].filter(f=>f>=first&&f<=last).sort((a,b)=>a-b), spans=[];
  for(const f of sorted){const prev=spans.at(-1);if(prev?.[1]===f)prev[1]++;else spans.push([f,f+1]);}
  return spans;
};
const executed=Object.fromEntries([...visited].map(([key,frames])=>[key,runs(frames)]));
if(approved) for(const actor of approved.intervals) {
  for(let f=Math.max(first,actor.range[0]);f<Math.min(last+1,actor.range[1]);f++)
    if(!visited.get(actor.actor+'@'+actor.revision)?.has(f)) throw Error(`Missing rendered actor ${actor.actor} on frame ${f}`);
}
fs.writeFileSync(out+'.trace.json',JSON.stringify({mode:approved&&!approved.candidate?'approved':'candidate',candidateRevision:approved?.candidate?.revision,precision:!!values.precision,inputPropsSha256:hash(JSON.stringify(inputProps)),
  entries:approved?.intervals,approvedManifest:approved?.indexSha256,executed,composition:id,revision,implementation:digests,frameRange:[first,last+1],clock:approved?approved.project.clock:id==='PokeRestaurantSheet'?'30000/1001':'30/1',inputProps,renderer:'remotion@4.0.541',mediaSha256:sha(out),audio:approved?.project.audio??'silent'},null,2)+'\n');
console.log(JSON.stringify({file:out,revision,sha256:sha(out)}));

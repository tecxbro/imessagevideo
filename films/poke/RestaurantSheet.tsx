import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";
import { MessageBubble } from "@/registry/imessage/message-bubble";
import content from "./content.json";
import alternate from "./transfer.json";
import samples from "./sheet-track.json";

type Row = typeof content.rows[number];
type Props = { transfer?: boolean; start?: number; data?: typeof content };
const stretch = (x:number):React.CSSProperties => ({transform:`scaleX(${x})`,transformOrigin:"left center"});
const font = '-apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif';
const pos = (left:number, top:number):React.CSSProperties => ({position:"absolute",left,top});

export function RowControl({selected}:{selected:boolean}) {
  return <div data-actor="choice" aria-checked={selected} role="radio" style={{...pos(795,54),width:57,height:57,borderRadius:"50%",border:selected?"1.7px solid #076ec0":"2px solid #929292",background:selected?"#0a8df9":"transparent",display:"grid",placeItems:"center"}}>
    {selected && <svg width="32" height="32" viewBox="0 0 32 32"><path d="m7.2 16.8 6 6.8 12.1-15" fill="none" stroke="#fff" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round"/></svg>}
  </div>;
}

export function RestaurantRow({row,selected,y}:{row:Row; selected:boolean; y:number}) {
  return <div data-actor="restaurant-row" style={{...pos(44,y),width:851,height:168}}>
    <Img src={staticFile(row.image)} style={{...pos(0,0),width:167,height:167,borderRadius:12}}/>
    <div style={{...pos(195,39),...stretch(1.055),fontSize:35,lineHeight:"44px",fontWeight:600,letterSpacing:"-1.2px"}}>{row.name}</div>
    <div style={{...pos(194,90),...stretch(1.095),fontSize:29,lineHeight:"34px",fontWeight:300,letterSpacing:"-.45px",color:"#999"}}>{row.detail}</div>
    <RowControl selected={selected}/>
  </div>;
}

export function Backdrop({frame,data}:{frame:number; data:typeof content}) {
  const exit = frame >= 630;
  const t=Math.min(1,Math.max(0,(frame-663)/11));
  const ease=1-Math.pow(1-t,3);
  const chipLeft=118+60*ease;
  const chipWidth=141-24*ease;
  return <>
    {!exit && <div data-actor="shared-location" style={{...pos(604,-6),width:553,height:635,background:"#e4e5e2",borderRadius:"0 0 42px 42px"}}>
      <Img src={staticFile("map.png")} style={{...pos(0,6),width:551,height:489}}/>
      <div style={{...pos(32,516),fontSize:36,fontWeight:550,letterSpacing:"-1.3px"}}>{data.location.name}</div>
      <div style={{...pos(32,565),fontSize:31,color:"#555"}}>{data.location.address}</div>
      <svg style={{...pos(470,612)}} width="69" height="43" viewBox="0 0 69 43"><path d="M0 0 h61 q-22 25 4 42 q-37 -2 -65 -29Z" fill="#e4e5e2"/></svg>
    </div>}
    <style>{'[data-actor="incoming-message"] [data-slot="bubble"]{padding-block:8px !important;letter-spacing:-.03px !important}[data-actor="incoming-message"] [data-slot="text"]{display:inline-block;transform-origin:left center;transform:translateX(3px) scaleX(.982)}'}</style>
    <div data-actor="incoming-message" style={{...pos(exit?151:235,exit?Math.max(418,423-Math.max(0,frame-663)*.45):701),transformOrigin:"top left",transform:`scale(${exit?3.44:2.65})`}}>
      <MessageBubble tail maxWidth={400} platform="ios" style={{"--im-gray-top":"#ebebeb","--im-gray-bottom":"#ebebeb","--im-incoming-text":"#000","--im-screen-h":"800px"} as React.CSSProperties}>{data.conversation}</MessageBubble>
    </div>
    {exit && <div data-actor="reply-chip" style={{...pos(chipLeft,611),display:"flex",gap:28,alignItems:"center",fontSize:39,color:"#999",letterSpacing:"-.8px"}}><span style={{border:"4px solid #999",borderRadius:99,width:chipWidth,height:84-7*ease,display:"grid",placeItems:"center",fontSize:48}}>✓</span>{data.question}</div>}
  </>;
}

export default function RestaurantSheet({transfer=false,start=574,data=content}:Props) {
  const frame=start+useCurrentFrame();
  React.useLayoutEffect(()=>{
    const seen=new Map<string,number>();
    for(const element of document.querySelectorAll('[data-actor]')) {
      const name=element.getAttribute('data-actor')!;
      const i=seen.get(name)??0; seen.set(name,i+1);
      console.log('IMESSAGE_ACTOR '+JSON.stringify([name+'-'+i,frame,'staging']));
    }
  },[frame]);
  const sample=samples[frame-574];
  if (!sample) throw Error(`No measured sheet sample for donor frame ${frame}`);
  const rows=data.rows.map((row,i)=>transfer && i===alternate.row?{...row,name:alternate.name,image:alternate.image}:row);
  const choice=transfer?alternate.selected:data.selected;
  return <AbsoluteFill style={{fontFamily:font,background:"#fdfdfd",color:"#000",overflow:"hidden"}}>
    <Backdrop frame={frame} data={data}/>
    <AbsoluteFill data-actor="scrim" style={{background:"#000",opacity:1-sample.back/253}}/>
    <section data-actor="sheet" style={{...pos(250,sample.top),width:940,height:1950,borderRadius:"88px 88px 0 0",overflow:"hidden",boxShadow:"0 -12px 76px 18px rgba(0,0,0,.075)",background:"#fdfdfd"}}>
      <div style={{position:"relative",height:42,background:"#f3f3f5"}}><div style={{...pos(427,11),width:86,height:11,borderRadius:12,background:"#c0c0c2"}}/></div>
      <h1 style={{...pos(64,76),...stretch(1.073),margin:0,fontSize:50,lineHeight:"62px",fontWeight:700,letterSpacing:"-1.65px"}}>{data.title}</h1>
      <div style={{...pos(0,173),width:"100%",height:108,background:"#f3f3f5",borderBottom:"1px solid #e5e5e6"}}>
        <div style={{...pos(45,52),...stretch(1.14),fontSize:29,lineHeight:"40px",color:"#929292",fontWeight:350,letterSpacing:"-.7px"}}>{data.section}</div>
      </div>
      {rows.map((row,i)=><RestaurantRow key={i} row={row} selected={frame>=633 && i===choice} y={320+255*i}/>)}
    </section>
  </AbsoluteFill>;
}

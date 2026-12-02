import "../.cache/native.css";
import React,{useLayoutEffect,useRef} from "react";
import {AbsoluteFill,Audio,Composition,staticFile,useCurrentFrame} from "remotion";

type Actor = {actor:string; revision:string; start:number; end:number; props?:Record<string,unknown>; children?:Actor[]};
type Project = {actors:Actor[]; audio?:string};
type Entry = React.ComponentType<{frame:number;props:Record<string,unknown>; children?:React.ReactNode}>;
export function projectRoot(entries:Record<string,Entry>,clock:{width:number;height:number;frames:number;clock:string}) {
  function Instance({actor,frame}:{actor:Actor;frame:number}) {
    const ref=useRef<HTMLDivElement>(null);
    useLayoutEffect(()=>{
      if(frame<actor.start||frame>=actor.end) return;
      const node=ref.current;
      if (!node?.firstElementChild) throw Error("Actor produced no DOM: "+actor.actor);
      console.log("IMESSAGE_ACTOR "+JSON.stringify([actor.actor,frame,actor.revision]));
    },[actor,frame]);
    if (frame<actor.start||frame>=actor.end) return null;
    const Element=entries[actor.revision];
    return <div ref={ref} data-approved-actor={actor.actor} style={{display:"contents"}}>
      <Element frame={frame-actor.start} props={actor.props??{}}>
        {actor.children?.map(child=><Instance key={child.actor} actor={child} frame={frame}/>)}
      </Element>
    </div>;
  }
  function Film({project}:{project:Project}) {
    const frame=useCurrentFrame();
    return <AbsoluteFill>{project.actors.map(actor=><Instance key={actor.actor} actor={actor} frame={frame}/>)}{project.audio&&<Audio src={staticFile(project.audio)}/>}</AbsoluteFill>;
  }
  const [a,b]=clock.clock.split("/").map(Number);
  return ()=> <Composition id="ApprovedFilm" component={Film} defaultProps={{project:{actors:[]}}} fps={a/b} durationInFrames={clock.frames} width={clock.width} height={clock.height}/>;
}

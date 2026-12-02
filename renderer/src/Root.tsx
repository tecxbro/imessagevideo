import React from "react";
import {AbsoluteFill, Composition, registerRoot} from "remotion";
import {IosComposer} from "@/registry/imessage/ios-composer";
import {Tapback} from "@/registry/imessage/tapback";
import {IosSoftwareKeyboard} from "@/registry/imessage/ios-software-keyboard";
import RestaurantSheet from "../../films/poke/RestaurantSheet";
import "../.cache/native.css";

function PatchFixtures({native=false}:{native?:boolean}) {
  return <AbsoluteFill style={{background:"#fff",fontFamily:"-apple-system, sans-serif"}}>
    <div style={{width:402}}><IosComposer placeholder="iMessage" placeholderVariant={native?"native":"daniel-tian"}/></div>
    <div style={{display:"flex",justifyContent:"space-between",margin:"40px 54px 60px"}}>
      {(["left","right"] as const).map(side=><Tapback key={side} platform="ios" reaction="like" side={side} donorVariant={native?undefined:"linq-cash"}/>)}
    </div>
    {!native && <IosSoftwareKeyboard suggestions={["","",""]} uppercase={false}/>}
  </AbsoluteFill>;
}
registerRoot(()=> <>
  <Composition id="PokeRestaurantSheet" component={RestaurantSheet} width={1440} height={1080} defaultProps={{start:574,transfer:false}} durationInFrames={101} fps={30000/1001}/>
  <Composition id="PatchFixtures" component={PatchFixtures} width={402} height={510} defaultProps={{native:false}} durationInFrames={1} fps={30}/>
</>);

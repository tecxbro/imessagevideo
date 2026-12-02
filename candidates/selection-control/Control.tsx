import React from "react";

type Props = {
  selected: boolean;
  x?: number;
  y?: number;
  previewSurface?: {width: number; height: number; color: string};
};

export default function SelectionControl({props}: {props: Props}) {
  const {selected, x = 0, y = 0, previewSurface} = props;
  const control = <svg aria-label={selected ? "Selected" : "Unselected"} width="64" height="64"
    viewBox="0 0 64 64" style={{position: "absolute", left: x, top: y}}>
    {selected ? <>
      <circle cx="32.2" cy="30.7" r="28.35" fill="#0a8df7" />
      <path d="M23 32.3 L29.5 40.5 L41 23.5" fill="none" stroke="white" strokeWidth="3.2"
        strokeLinecap="round" strokeLinejoin="round" />
    </> : <ellipse cx="31.9" cy="32" rx="27.55" ry="27.65" fill="none" stroke="#181818" strokeWidth="1.05" />}
  </svg>;
  if (!previewSurface) return control;
  return <div style={{position:"relative", width:previewSurface.width, height:previewSurface.height,
    background:previewSurface.color}}>{control}</div>;
}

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
      <ellipse cx="32.2" cy="31.1" rx="28.2" ry="28.15" fill="#0a8df8" />
      <path d="M23.7 32.6 L29.6 40.25 Q29.85 40.55 30.15 40.1 L41.2 23.65" fill="none" stroke="#fcfdff" strokeWidth="3.05"
        strokeLinecap="round" strokeLinejoin="round" />
    </> : <ellipse cx="31.9" cy="32" rx="27.55" ry="27.65" fill="none" stroke="#181818" strokeWidth="1.05" />}
  </svg>;
  if (!previewSurface) return control;
  return <div style={{position:"relative", width:previewSurface.width, height:previewSurface.height,
    background:previewSurface.color}}>{control}</div>;
}

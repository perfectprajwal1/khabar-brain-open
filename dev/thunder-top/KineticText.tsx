import React from 'react';
import {Easing, interpolate, useCurrentFrame, useVideoConfig, spring} from 'remotion';
import {kineticLineHeight} from './headline-fit';
export type TypographySpec = {lines:string[]; effect:'pop'|'slide'|'scale'|'dance'; accent_line?:number; word_at_s?:number[]};
// Opt-in whole-word/line motion. Never split Unicode grapheme clusters.
export const KineticText:React.FC<{spec:TypographySpec}> = ({spec}) => {
 const frame=useCurrentFrame();const {fps}=useVideoConfig();
 if(spec.effect==='dance') {
  let index=0;
  // More than 5 wrapped lines (a long spoken hook) shrink so the stack always fits the panel.
  const shrink=spec.lines.length>5?5/spec.lines.length:1;
  // A multi-row Devanagari stack needs room for its descenders; see kineticLineHeight.
  const lh=kineticLineHeight(spec.lines,1.02);
  return <div style={{width:900,display:'flex',flexDirection:'column',alignItems:'center',gap:lh>1.02?10:4,fontFamily:'Mukta, Arial, sans-serif',fontWeight:900,lineHeight:lh,textAlign:'center'}}>
   {spec.lines.map((line,i)=><div key={i} style={{display:'flex',justifyContent:'center',gap:26*shrink,fontSize:(line.length>15?78:line.length>10?96:124)*shrink,whiteSpace:'nowrap'}}>
    {line.split(/\s+/).map((word,j)=>{
     const n=index++;const onset=spec.word_at_s?.[n]??n*.13;const f=frame-Math.round(onset*fps);const t=Math.max(0,f/fps);
     // Hidden before its spoken onset: each word pops in when the voice says it and
     // stays (pk 2026-11-29 TikTok reference). Previously pre-onset words rendered
     // fully visible, so the whole hook showed at frame 0.
     const bounce=f<0?0:spring({frame:f,fps,config:{damping:10,stiffness:230,mass:.6}});
     // One damped dance at the spoken onset, then a stable reading hold. No strobe.
     const wobble=Math.sin(t*17)*Math.exp(-t*3.8)*4.2*(n%2?-1:1);
     const lift=-Math.abs(Math.sin(t*12))*Math.exp(-t*3)*14;
     const accent=i===(spec.accent_line??0)&&j===line.split(/\s+/).length-1;const flash=accent&&t<.13;
     return <span key={j} style={{display:'inline-block',opacity:f<0?0:1,color:flash?'#FFFFFF':accent?'#FFDC00':'#F7F2F0',transform:`translateY(${lift}px) rotate(${wobble}deg) scale(${.52+.48*bounce})`,textShadow:accent&&t<.4?'0 0 28px #FFDC0066':'0 8px 34px #0008'}}>{word}</span>;
    })}
   </div>)}
  </div>;
 }
 // Devanagari descenders (ू, ्) reach far below the Latin baseline the 1.13 leading was tuned for, so a multi-row
 // Devanagari card is set with its own leading and a slightly smaller gap. If that makes the stack taller than the
 // panel allows, the type shrinks: the leading is the thing that must not give, because it is what stops the rows
 // touching.
 const lh=kineticLineHeight(spec.lines,1.13);
 const gap=lh>1.13?12:18;
 const base=spec.lines.map(t=>t.length>15?82:t.length>10?102:132);
 const STACK_MAX=700;
 const stackH=(k:number)=>base.reduce((sum,b)=>sum+b*k*lh,0)+gap*(spec.lines.length-1);
 let k=1;
 while(stackH(k)>STACK_MAX&&k>0.5)k-=0.02;
 return <div style={{width:900,display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'center',gap,textAlign:'center',fontFamily:'Mukta, "Noto Sans Devanagari", Arial, sans-serif',fontWeight:900,lineHeight:lh}}>
 {spec.lines.map((text,i)=>{
  const f=frame-i*Math.round(fps*.085);
  const enter=interpolate(f,[0,Math.round(fps*.34)],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp',easing:Easing.bezier(.16,1,.3,1)});
  const pop=interpolate(f,[0,Math.round(fps*.23),Math.round(fps*.4)],[.62,1.075,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const scale=spec.effect==='pop'?pop:spec.effect==='scale'?.78+.22*enter:1;
  const x=spec.effect==='slide'?(i%2?-1:1)*(1-enter)*160:0;
  const size=Math.round(base[i]*k);
  return <div key={i} style={{fontSize:size,maxWidth:880,whiteSpace:'nowrap',color:i===(spec.accent_line??0)?'#FFDC00':'#F7F2F0',opacity:enter,transform:`translateX(${x}px) scale(${scale})`,textShadow:'0 8px 34px #0008'}}>{text}</div>;
 })}
 </div>;
};

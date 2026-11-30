import React from 'react';
import {AbsoluteFill,interpolate,useCurrentFrame} from 'remotion';
export const ProcessDiagram:React.FC<{steps?:string[];heading?:string}>=({steps=['Cut onion','Irritant reaches eyes','Tears are released'],heading='WHY ONIONS MAKE YOU CRY'})=>{
 const f=useCurrentFrame();
 return <AbsoluteFill style={{background:'radial-gradient(ellipse at center,#45141c,#090709)',fontFamily:'Arial',color:'#fff',padding:70,boxSizing:'border-box'}}>
 <div style={{fontSize:20,letterSpacing:4,color:'#ffdc00',fontWeight:800}}>KHABAR MINUTE</div>
 <div style={{fontSize:58,fontWeight:900,lineHeight:1.05,marginTop:40,maxWidth:860}}>{heading}</div>
 <div style={{position:'absolute',top:310,left:80,right:80,display:'flex',flexDirection:'column',alignItems:'center'}}>
 {steps.slice(0,4).map((label,i)=>{const p=interpolate(f,[i*55,i*55+16],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});return <React.Fragment key={label}>
 {i>0&&<svg width='100' height='65' style={{opacity:p}}><path d='M50 5 V48 M34 33 L50 50 L66 33' stroke='#ffdc00' strokeWidth='7' fill='none' strokeLinecap='round' strokeDasharray='110' strokeDashoffset={110*(1-p)}/></svg>}
 <div style={{width:820,minHeight:130,boxSizing:'border-box',padding:'28px 32px',borderRadius:24,background:i===1?'#6b1726':'#281018',border:'2px solid #ffdc0077',display:'flex',alignItems:'center',gap:28,opacity:p,transform:`translateY(${(1-p)*25}px) scale(${.94+.06*p})`}}><div style={{width:60,height:60,borderRadius:'50%',background:'#ffdc00',color:'#17090c',fontSize:34,fontWeight:900,display:'grid',placeItems:'center',flexShrink:0}}>{i+1}</div><div style={{fontSize:44,fontWeight:850,lineHeight:1.12}}>{label}</div></div>
 </React.Fragment>})}
 </div>
 <div style={{position:'absolute',bottom:48,left:80,color:'#bdaeb1',fontSize:22}}>Simplified process illustration</div>
 </AbsoluteFill>;
};

import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame} from 'remotion';

// The three drawn relations that survived measurement (direction, gate, cause), at headline
// scale in the panel. Abstract relation only: no ant, no jaw, no subject. Same palette and
// type as the real card, so the drawing is judged against the headline it has to sit with.
const FONT_STACK = 'Mukta, Arial, sans-serif';
const BRAND_RED = '#D7141E';
const BRAND_YELLOW = '#FFDC00';
const TEXT = '#F7F2F0';
const SOFT = '#B9AAAC';
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

const card: React.CSSProperties = {
  borderRadius: 34,
  padding: '34px 40px',
  background: 'linear-gradient(145deg, rgba(215,20,30,.17), rgba(255,211,61,.045) 70%)',
  border: '1px solid rgba(255,255,255,.1)',
  boxShadow: 'inset 0 1px 0 rgba(255,255,255,.1), 0 24px 90px rgba(0,0,0,.28)',
};

const W = 760, H = 300, STROKE = 11;

function draw(local: number, from = 6, to = 32) {
  return interpolate(local, [from, to], [0, 1], {...clamp, easing: OUT});
}

function Frame({headline, children}: {headline: string; children: React.ReactNode}) {
  return (
    <AbsoluteFill style={{background: '#120C0D', padding: 70, fontFamily: FONT_STACK}}>
      <div style={{...card, height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 26}}>
        <div style={{fontSize: 64, lineHeight: 1.02, fontWeight: 800, color: TEXT, letterSpacing: -0.6}}>{headline}</div>
        <div style={{width: W, height: H}}>{children}</div>
      </div>
    </AbsoluteFill>
  );
}

// direction: a relation that rises. The axis is quiet, the relation is the loud thing.
export const PrimDirection: React.FC = () => {
  const local = useCurrentFrame();
  const p = draw(local);
  const path = 'M 20 244 L 250 244 L 250 168 L 480 168 L 480 90 L 668 90';
  const len = 900;
  return (
    <Frame headline="प्रयोग बढ्दै जाँदा दर पनि बढ्छ">
      <svg width={W} height={H}>
        <line x1={20} y1={252} x2={740} y2={252} stroke={SOFT} strokeOpacity={0.35} strokeWidth={4} />
        <path d={path} fill="none" stroke={BRAND_YELLOW} strokeWidth={STROKE} strokeLinecap="round" strokeLinejoin="round"
              strokeDasharray={len} strokeDashoffset={len * (1 - p)} />
        <g opacity={interpolate(p, [0.75, 1], [0, 1], clamp)}>
          <path d="M 736 90 L 664 56 L 664 124 z" fill={BRAND_RED} />
        </g>
      </svg>
    </Frame>
  );
};

// gate: two jaws closing on the gap until the thing in it is held. The relation is "shut".
export const PrimGate: React.FC = () => {
  const local = useCurrentFrame();
  const p = draw(local, 6, 34);
  const r = 30;
  const gap = interpolate(p, [0, 1], [190, 2 * r + 6]);
  const jaw = 64, midY = H / 2, half = 280, x = W / 2 - half;
  const topY = midY - gap / 2 - jaw, botY = midY + gap / 2;
  const held = interpolate(p, [0.86, 1], [0, 1], clamp);
  return (
    <Frame headline="मेकानिजमले मुख लक भएर बन्द हुन्छ">
      <svg width={W} height={H}>
        <circle cx={W / 2} cy={midY} r={r} fill={held > 0.5 ? BRAND_RED : BRAND_YELLOW} />
        <rect x={x} y={topY} width={half * 2} height={jaw} rx={14} fill={BRAND_YELLOW} opacity={0.95} />
        <rect x={x} y={botY} width={half * 2} height={jaw} rx={14} fill={BRAND_YELLOW} opacity={0.95} />
      </svg>
    </Frame>
  );
};

// cause: one thing produces another. The second node only arrives once the arrow lands.
export const PrimCause: React.FC = () => {
  const local = useCurrentFrame();
  const p = draw(local, 6, 26);
  const q = interpolate(local, [26, 34], [0, 1], clamp);
  const r = 54;
  const y = H / 2;
  return (
    <Frame headline="ब्राइन मिसिँदैन किनभने घनत्व फरक छ">
      <svg width={W} height={H}>
        <circle cx={120} cy={y} r={r} fill="none" stroke={BRAND_YELLOW} strokeWidth={STROKE} />
        <path d={`M ${120 + r + 14} ${y} L ${120 + r + 268} ${y}`} stroke={BRAND_YELLOW} strokeWidth={STROKE}
              strokeLinecap="round" strokeDasharray={268} strokeDashoffset={268 * (1 - p)} />
        <g opacity={interpolate(p, [0.7, 1], [0, 1], clamp)}>
          <path d={`M ${120 + r + 320} ${y} l -52 -28 l 0 56 z`} fill={BRAND_RED} />
        </g>
        <circle cx={640} cy={y} r={r} fill={BRAND_RED} opacity={q} transform={`translate(${(1 - q) * 40},0)`} />
      </svg>
    </Frame>
  );
};

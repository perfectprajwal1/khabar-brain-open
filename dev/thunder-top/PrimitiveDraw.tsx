import React from 'react';
import {Easing, interpolate} from 'remotion';

// The drawn relations that survived measurement (direction, gate, cause). Abstract relation only,
// never the subject: no ant, no jaw, no pool.
//
// pk via main 2026-12-11 ("make it more premium", which overrides the flat no-shadow guidance):
//   drawn on, not placed - the stroke draws itself with the card and the accent pulses on the word;
//   material - a grain that breaks the stroke edge and a soft ink shadow, so it reads as printed on
//   the panel; stroke craft - weighted strokes with round terminals and a swept head, not a triangle
//   bolted on; palette with intent - gold for the relation, red for the single accent, no flat fill.
const BRAND_RED = '#D7141E';
const BRAND_YELLOW = '#FFDC00';
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

// main 2026-12-11: the same margin discipline as the type. Nothing in a drawing may come closer than
// this to the box edge or to another element, so a head can never sit on the panel edge or touch the
// node it points at. tests/test_primitive_clearance.py holds the numbers to this constant.
export const CLEARANCE = 34;

export type PrimitiveKind = 'direction' | 'gate' | 'cause';
type Variant = 'pressure' | 'seam';

const progress = (local: number, from = 6, to = 34) =>
  interpolate(local, [from, to], [0, 1], {...clamp, easing: OUT});

const Defs: React.FC = () => (
  <defs>
    <linearGradient id="kbGold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#FFE96B" />
      <stop offset="0.45" stopColor={BRAND_YELLOW} />
      <stop offset="1" stopColor="#DCA400" />
    </linearGradient>
    <linearGradient id="kbHot" x1="0" y1="0" x2="0.4" y2="1">
      <stop offset="0" stopColor="#FF5546" />
      <stop offset="0.6" stopColor={BRAND_RED} />
      <stop offset="1" stopColor="#A80C16" />
    </linearGradient>
    {/* The ink: a fine turbulence breaks the stroke edge, then a soft shadow lifts it off the paper. */}
    <filter id="kbInk" x="-25%" y="-25%" width="150%" height="150%">
      <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7" result="grain" />
      <feDisplacementMap in="SourceGraphic" in2="grain" scale="1.8" xChannelSelector="R" yChannelSelector="G" result="rough" />
      <feDropShadow in="rough" dx="0" dy="5" stdDeviation="6" floodColor="#000000" floodOpacity="0.45" />
    </filter>
    {/* A paper grain laid over the drawing only, so it sits in the panel surface instead of on top of it. */}
    <filter id="kbPaper" x="0%" y="0%" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" seed="3" result="paper" />
      <feColorMatrix in="paper" type="saturate" values="0" result="grey" />
      <feComponentTransfer in="grey" result="faint">
        <feFuncA type="linear" slope="0.16" />
      </feComponentTransfer>
      <feComposite in="faint" in2="SourceAlpha" operator="in" />
    </filter>
  </defs>
);

export const PrimitiveDraw: React.FC<{kind: PrimitiveKind; local: number; width?: number; height?: number; variant?: Variant}> =
({kind, local, width = 880, height = 400, variant = 'seam'}) => {
  const p = progress(local);
  const landed = interpolate(local, [34, 44, 58], [0.92, 1.06, 1], {...clamp, easing: OUT});
  const stroke = 15;

  const body = () => {
    if (kind === 'direction') {
      const path = `M ${CLEARANCE} 392 L 250 392 L 250 268 L 500 268 L 500 142 L 750 142 L 750 96 L 792 96`;
      const len = 1500;
      const dash = {strokeDasharray: len, strokeDashoffset: len * (1 - p)};
      return (
        <g filter="url(#kbInk)">
          {/* the ink: weighted gold, then a thin light edge on top so the stroke has a lit side */}
          <path d={path} fill="none" stroke="url(#kbGold)" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" {...dash} />
          <path d={path} fill="none" stroke="#FFF6C2" strokeOpacity={0.5} strokeWidth={4.5} strokeLinecap="round"
                strokeLinejoin="round" transform="translate(0,-2.5)" {...dash} />
          {/* the head: a swept solid, concave at the back, not a triangle bolted on */}
          <g transform={`translate(866 96) scale(${landed}) translate(-866 -96)`} opacity={interpolate(p, [0.72, 1], [0, 1], clamp)}>
            <path d="M 866 96 Q 826 58 786 40 L 804 96 L 786 152 Q 826 134 866 96 Z" fill="url(#kbHot)" />
            <path d="M 866 96 Q 838 74 812 60 L 818 96 Z" fill="#FF8A7A" fillOpacity={0.45} />
          </g>
        </g>
      );
    }
    if (kind === 'gate') {
      if (variant === 'pressure') {
        const gap = interpolate(p, [0, 1], [150, 14]);
        const mid = 215, h = 132, y0 = mid - gap / 2 - h, y1 = mid + gap / 2;
        return (
          <g filter="url(#kbInk)">
            <rect x={-40} y={y0} width={980} height={h} rx={26} fill="url(#kbGold)" />
            <rect x={-40} y={y1} width={980} height={h} rx={26} fill="url(#kbGold)" />
            <rect x={-40} y={y0 + 10} width={980} height={10} rx={5} fill="#FFF6C2" fillOpacity={0.35} />
            <rect x={-40} y={y1 + 10} width={980} height={10} rx={5} fill="#FFF6C2" fillOpacity={0.35} />
          </g>
        );
      }
      const gapB = interpolate(p, [0, 1], [120, 0]);
      const yB = 60, hB = 300, halfB = 450, rB = 30;
      return (
        <g filter="url(#kbInk)">
          <rect x={CLEARANCE} y={yB} width={halfB - CLEARANCE - gapB / 2} height={hB} rx={rB} fill="url(#kbGold)" />
          <rect x={halfB + gapB / 2} y={yB} width={halfB - CLEARANCE - gapB / 2} height={hB} rx={rB} fill="#DCA400" />
          <g opacity={interpolate(p, [0.8, 1], [0, 1], clamp)}>
            <circle cx={halfB} cy={yB + hB / 2 - 52} r={15} fill="url(#kbHot)" />
            <circle cx={halfB} cy={yB + hB / 2 + 52} r={15} fill="url(#kbHot)" />
          </g>
        </g>
      );
    }
    const q = interpolate(local, [26, 36], [0, 1], clamp);
    const r = 74, y = 200, ax = CLEARANCE + r, bx = 900 - CLEARANCE - r;
    const shaft = {strokeDasharray: 520, strokeDashoffset: 520 * (1 - p)};
    const d = `M ${ax + r + 18} ${y} L ${bx - r - CLEARANCE - 58} ${y}`;
    return (
      <g filter="url(#kbInk)">
        <circle cx={ax} cy={y} r={r} fill="none" stroke="url(#kbGold)" strokeWidth={stroke} />
        <path d={d} stroke="url(#kbGold)" strokeWidth={stroke} strokeLinecap="round" {...shaft} />
        <path d={d} stroke="#FFF6C2" strokeOpacity={0.5} strokeWidth={4.5} strokeLinecap="round" transform="translate(0,-2.5)" {...shaft} />
        <g transform={`translate(${bx - r - CLEARANCE} ${y}) scale(${landed}) translate(${-(bx - r - CLEARANCE)} ${-y})`}
           opacity={interpolate(p, [0.7, 1], [0, 1], clamp)}>
          <path d={`M ${bx - r - CLEARANCE} ${y} Q ${bx - r - CLEARANCE - 40} ${y - 36} ${bx - r - CLEARANCE - 78} ${y - 52} L ${bx - r - CLEARANCE - 62} ${y} L ${bx - r - CLEARANCE - 78} ${y + 52} Q ${bx - r - CLEARANCE - 40} ${y + 36} ${bx - r - CLEARANCE} ${y} Z`} fill="url(#kbHot)" />
        </g>
        <circle cx={bx} cy={y} r={r} fill="url(#kbHot)" opacity={q} transform={`translate(${(1 - q) * 50},0)`} />
      </g>
    );
  };

  return (
    <svg width={width} height={height} viewBox="0 0 900 430" preserveAspectRatio="xMidYMid meet">
      <Defs />
      {body()}
      <rect x="0" y="0" width="900" height="430" filter="url(#kbPaper)" fill="transparent" style={{pointerEvents: 'none'}} />
    </svg>
  );
};

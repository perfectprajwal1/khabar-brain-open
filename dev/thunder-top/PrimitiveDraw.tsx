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

// main 2026-12-11: a hard offset copy reads as a sticker on the card. This is a contact shadow:
// tiny offset, blur scaled to the stroke weight, low opacity, so it reads as depth under ink.
const ContactShadow: React.FC<{id: string; dy?: number; blur?: number; opacity?: number}> = ({id, dy = 3, blur = 3, opacity = 0.34}) => (
  <filter id={id} x="-30%" y="-30%" width="160%" height="160%">
    <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7" result="grain" />
    <feDisplacementMap in="SourceGraphic" in2="grain" scale="1.8" xChannelSelector="R" yChannelSelector="G" result="rough" />
    <feDropShadow in="rough" dx="0" dy={dy} stdDeviation={blur} floodColor="#000000" floodOpacity={opacity} />
  </filter>
);

// A two-radius taper of our own: the centreline becomes a filled outline that starts thin, swells and
// ends in a point. Vendored rather than pulled in as a package, and precomputed once per shape.
function taperOutline(points: [number, number][], w0 = 5, wMid = 9, w1 = 0): string {
  if (points.length < 2) return '';
  const n = points.length;
  const widthAt = (t: number) => (t < 0.5 ? w0 + (wMid - w0) * (t / 0.5) : wMid + (w1 - wMid) * ((t - 0.5) / 0.5));
  const left: string[] = [], right: string[] = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    const w = widthAt(t) / 2;
    const prev = points[Math.max(0, i - 1)], next = points[Math.min(n - 1, i + 1)];
    const dx = next[0] - prev[0], dy = next[1] - prev[1];
    const len = Math.hypot(dx, dy) || 1;
    const nx = -dy / len, ny = dx / len;
    left.push(`${(points[i][0] + nx * w).toFixed(2)} ${(points[i][1] + ny * w).toFixed(2)}`);
    right.push(`${(points[i][0] - nx * w).toFixed(2)} ${(points[i][1] - ny * w).toFixed(2)}`);
  }
  return `M ${left.join(' L ')} L ${right.reverse().join(' L ')} Z`;
}

// Vendored annular arc (d3-shape's arc, reduced): inner and outer radius, and the pad angle closes so
// the ring visibly seals.
function annulus(cx: number, cy: number, rIn: number, rOut: number, padRad: number): string {
  const a0 = -Math.PI / 2 + padRad / 2, a1 = (3 * Math.PI) / 2 - padRad / 2;
  const pt = (r: number, a: number) => `${(cx + r * Math.cos(a)).toFixed(2)} ${(cy + r * Math.sin(a)).toFixed(2)}`;
  const large = a1 - a0 > Math.PI ? 1 : 0;
  return `M ${pt(rOut, a0)} A ${rOut} ${rOut} 0 ${large} 1 ${pt(rOut, a1)} L ${pt(rIn, a1)} A ${rIn} ${rIn} 0 ${large} 0 ${pt(rIn, a0)} Z`;
}

const Defs: React.FC<{headBlur: number; headOpacity: number}> = ({headBlur, headOpacity}) => (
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
    <ContactShadow id="kbInk" dy={2.5} blur={3} opacity={0.32} />
    <ContactShadow id="kbHead" dy={2} blur={headBlur} opacity={headOpacity} />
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

export const PrimitiveDraw: React.FC<{kind: PrimitiveKind; local: number; width?: number; height?: number; variant?: Variant; shadow?: 'soft' | 'print'}> =
({kind, local, width = 880, height = 400, variant = 'seam', shadow = 'soft'}) => {
  const p = progress(local);
  const landed = interpolate(local, [34, 44, 58], [0.92, 1.06, 1], {...clamp, easing: OUT});
  // the head's shadow tightens as it settles: wide and soft on the way in, tight once it is home
  const headBlur = interpolate(local, [34, 58], [6, 2.2], clamp);
  const headOpacity = interpolate(local, [34, 58], [0.4, 0.3], clamp);
  const stroke = 15;

  const body = () => {
    if (kind === 'direction') {
      // main 2026-12-11: approved at this state. The riser taper is NOT here: the first attempt broke the
      // tread draw-on sequencing and rendered the treads as hairlines, so it is reverted until the
      // sequencing is rebuilt properly rather than shipped broken on an approved drawing.
      const path = `M ${CLEARANCE} 392 L 250 392 L 250 268 L 500 268 L 500 142 L 750 142 L 750 96 L 792 96`;
      const len = 1500;
      const dash = {strokeDasharray: len, strokeDashoffset: len * (1 - p)};
      const printShadow = shadow === 'print';
      const shadowOn = interpolate(local, [8, 16], [0, 1], clamp);
      return (
        <g filter={printShadow ? undefined : 'url(#kbInk)'}>
          {printShadow && (
            <g opacity={0.32 * shadowOn} transform="translate(6 10)">
              <path d={path} fill="none" stroke="#0B0708" strokeWidth={stroke + 4} strokeLinecap="round" strokeLinejoin="round" {...dash} />
              <path d="M 866 96 Q 826 58 786 40 L 804 96 L 786 152 Q 826 134 866 96 Z" fill="#0B0708"
                    transform={`translate(2 0) scale(${landed}) translate(-866 -96)`} />
            </g>
          )}
          <path d={path} fill="none" stroke="url(#kbGold)" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" {...dash} />
          <path d={path} fill="none" stroke="#FFF6C2" strokeOpacity={0.5} strokeWidth={4.5} strokeLinecap="round"
                strokeLinejoin="round" transform="translate(0,-2.5)" {...dash} />
          <g filter={printShadow ? undefined : 'url(#kbHead)'} transform={`translate(866 96) scale(${landed}) translate(-866 -96)`} opacity={interpolate(p, [0.72, 1], [0, 1], clamp)}>
            <path d="M 866 96 Q 826 58 786 40 L 804 96 L 786 152 Q 826 134 866 96 Z" fill="url(#kbHot)" />
            <path d="M 866 96 Q 838 74 812 60 L 818 96 Z" fill="#FF8A7A" fillOpacity={0.45} />
          </g>
        </g>
      );
    }
    if (kind === 'gate') {
      // main 2026-12-11: the ring is out. Two heavy masses travel toward each other until the gap is
      // almost gone, so the still itself shows pressure about to close. They differ in weight and angle
      // so it cannot read as an equals sign, and the red sits on the one point of contact.
      const gap = interpolate(p, [0, 1], [132, 12]);
      const mid = 215;
      const topH = 150, botH = 104;
      const tilt = interpolate(p, [0, 1], [2.6, 1.1], {...clamp, easing: OUT});
      const yTop = mid - gap / 2 - topH, yBot = mid + gap / 2;
      return (
        <g filter="url(#kbInk)">
          <g transform={`rotate(${tilt} 450 ${yTop + topH})`}>
            <rect x={CLEARANCE} y={yTop} width={900 - 2 * CLEARANCE} height={topH} rx={22} fill="url(#kbGold)" />
            <rect x={CLEARANCE} y={yTop + 14} width={900 - 2 * CLEARANCE} height={9} rx={4.5} fill="#FFF6C2" fillOpacity={0.3} />
          </g>
          <g transform={`rotate(${-tilt * 0.6} 450 ${yBot})`}>
            <rect x={CLEARANCE + 46} y={yBot} width={900 - 2 * CLEARANCE - 92} height={botH} rx={16} fill="#DCA400" />
            <rect x={CLEARANCE + 46} y={yBot + botH - 16} width={900 - 2 * CLEARANCE - 92} height={8} rx={4} fill="#00000022" />
          </g>
          <g opacity={interpolate(p, [0.7, 1], [0, 1], clamp)} filter="url(#kbHead)">
            <circle cx={450} cy={mid} r={17} fill="url(#kbHot)" />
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
      <Defs headBlur={headBlur} headOpacity={headOpacity} />
      {body()}
      <rect x="0" y="0" width="900" height="430" filter="url(#kbPaper)" fill="transparent" style={{pointerEvents: 'none'}} />
    </svg>
  );
};

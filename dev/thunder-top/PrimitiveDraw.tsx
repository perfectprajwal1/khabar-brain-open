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
      // Rebuilt to the craft spec: a filled taper outline (16px at the start, 26px at the arrival) drawn on
      // per segment with a clip that travels along the segment, a ghost of the untravelled path at 0.4 that
      // fades in the settle, a teardrop head whose rear matches the taper's final swell, 2 frames of
      // anticipation, a 6px overshoot for 2 frames, one gold pulse ring at the terminus, and an off-axis
      // rest: the drawing owns the left two thirds and points out.
      const W0 = 22, W1 = 36, RISE = 55;
      const xs = [40, 170, 300, 430, 560];
      // centred in the box rather than bottom-anchored, so the drawing sits left and mid, pointing out
      const ys = [322, 322 - RISE, 322 - 2 * RISE, 322 - 3 * RISE];
      const segs: {x1: number; y1: number; x2: number; y2: number}[] = [];
      for (let i = 0; i < xs.length - 1; i++) {
        segs.push({x1: xs[i], y1: ys[i], x2: xs[i + 1], y2: ys[i]});
        if (i < xs.length - 2) segs.push({x1: xs[i + 1], y1: ys[i], x2: xs[i + 1], y2: ys[i + 1]});
      }
      const lens = segs.map(g => Math.hypot(g.x2 - g.x1, g.y2 - g.y1));
      const total = lens.reduce((a, b) => a + b, 0);
      const widthAt = (t: number) => W0 + (W1 - W0) * t;

      // a segment as a filled trapezoid with rounded outer corners (>= 12px where the geometry allows)
      const band = (g: {x1: number; y1: number; x2: number; y2: number}, wa: number, wb: number) => {
        const horiz = Math.abs(g.x2 - g.x1) > Math.abs(g.y2 - g.y1);
        const r = 7;
        if (horiz) {
          const yT = g.y1 - wa / 2, yB = g.y1 + wa / 2, yT2 = g.y2 - wb / 2, yB2 = g.y2 + wb / 2;
          return `M ${g.x1 + r} ${yT} L ${g.x2 - r} ${yT2} Q ${g.x2} ${yT2} ${g.x2} ${yT2 + r} L ${g.x2} ${yB2 - r} Q ${g.x2} ${yB2} ${g.x2 - r} ${yB2} L ${g.x1 + r} ${yB} Q ${g.x1} ${yB} ${g.x1} ${yB - r} L ${g.x1} ${yT + r} Q ${g.x1} ${yT} ${g.x1 + r} ${yT} Z`;
        }
        const xL = g.x1 - wa / 2, xR = g.x1 + wa / 2, xL2 = g.x2 - wb / 2, xR2 = g.x2 + wb / 2;
        return `M ${xL} ${g.y1 + (g.y2 > g.y1 ? r : -r)} L ${xL2} ${g.y2 + (g.y2 > g.y1 ? -r : r)} Q ${xL2} ${g.y2} ${xL2 + r} ${g.y2} L ${xR2 - r} ${g.y2} Q ${xR2} ${g.y2} ${xR2} ${g.y2 + (g.y2 > g.y1 ? -r : r)} L ${xR} ${g.y1 + (g.y2 > g.y1 ? r : -r)} Q ${xR} ${g.y1} ${xR - r} ${g.y1} L ${xL + r} ${g.y1} Q ${xL} ${g.y1} ${xL} ${g.y1 + (g.y2 > g.y1 ? r : -r)} Z`;
      };

      // One continuous tapered outline for the whole run, revealed by a mask whose white stroke follows the
      // travelled length. Building it per segment produced notches at every join and read as a 3D pipe.
      const pts: [number, number][] = [[xs[0], ys[0]]];
      for (let i = 0; i < xs.length - 1; i++) {
        pts.push([xs[i + 1], ys[i]]);
        if (i < xs.length - 2) pts.push([xs[i + 1], ys[i + 1]]);
      }
      const widthAtPoint = (i: number) => W0 + (W1 - W0) * (i / (pts.length - 1));
      const outline = pts.map((pt, i) => {
        const w = widthAtPoint(i) / 2;
        const prev = pts[Math.max(0, i - 1)], next = pts[Math.min(pts.length - 1, i + 1)];
        const dx = next[0] - prev[0], dy = next[1] - prev[1];
        const len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len, ny = dx / len;
        return {pt, w, nx, ny};
      });
      const left = outline.map(o => `${o.pt[0] + o.nx * o.w} ${o.pt[1] + o.ny * o.w}`);
      const right = outline.map(o => `${o.pt[0] - o.nx * o.w} ${o.pt[1] - o.ny * o.w}`).reverse();
      const body = `M ${left.join(' L ')} L ${right.join(' L ')} Z`;

      const DRAW_START = 4, DRAW_END = 34;
      const pDraw = interpolate(local, [DRAW_START, DRAW_END], [0, 1], {...clamp, easing: Easing.bezier(0.4, 0, 0.2, 1)});
      // the travelled centreline, trimmed at the drawn arc length
      const travelled = (() => {
        let budget = pDraw * total;
        const out: [number, number][] = [pts[0]];
        for (let i = 0; i < pts.length - 1; i++) {
          const a = pts[i], b = pts[i + 1];
          const segLen = Math.hypot(b[0] - a[0], b[1] - a[1]);
          if (budget >= segLen) { out.push(b); budget -= segLen; }
          else { out.push([a[0] + (b[0] - a[0]) * (budget / segLen), a[1] + (b[1] - a[1]) * (budget / segLen)]); break; }
        }
        return out;
      })();
      const ghost = interpolate(local, [DRAW_END, DRAW_END + 12], [0.4, 0.06], clamp);
      const headAt = interpolate(local, [DRAW_END - 2, DRAW_END + 3, DRAW_END + 5, DRAW_END + 14],
                                [0.86, 1.045, 1, 1], {...clamp, easing: Easing.bezier(0.34, 1.4, 0.5, 1)});
      const ring = interpolate(local, [DRAW_END + 4, DRAW_END + 20], [0, 1], clamp);
      const endX = pts[pts.length - 1][0], endY = pts[pts.length - 1][1];

      return (
        <g filter={shadow === 'print' ? undefined : 'url(#kbInk)'}>
          <defs>
            <mask id="kbSweep" maskUnits="userSpaceOnUse" x="0" y="0" width="900" height="430">
              <path d={`M ${travelled.map(t => t.join(' ')).join(' L ')}`} fill="none" stroke="#ffffff"
                    strokeWidth={90} strokeLinecap="round" strokeLinejoin="round" />
            </mask>
          </defs>
          <path d={body} fill="#FFDC00" opacity={ghost} />
          <g mask="url(#kbSweep)">
            <path d={body} fill="url(#kbGold)" />
          </g>
          <circle cx={endX} cy={endY} r={18 + ring * 46} fill="none" stroke={BRAND_YELLOW} strokeWidth={3}
                  opacity={interpolate(local, [DRAW_END + 4, DRAW_END + 20], [0.55, 0], clamp)} />
          <g transform={`translate(${endX} ${endY}) scale(${headAt})`}>
            <path d={`M 0 ${-W1 / 2} C ${W1 * 1.1} ${-W1 / 2} ${W1 * 0.95} ${-W1 * 0.44} ${W1 * 1.7} 0 C ${W1 * 0.95} ${W1 * 0.44} ${W1 * 0.5} ${W1 / 2} 0 ${W1 / 2} Z`}
                  fill="url(#kbHot)" />
            <path d={`M ${W1 * 0.2} ${-W1 * 0.3} C ${W1 * 0.6} ${-W1 * 0.3} ${W1 * 1.1} ${-W1 * 0.18} ${W1 * 1.4} ${-W1 * 0.05} L ${W1 * 0.15} ${-W1 * 0.05} Z`}
                  fill="#FF8A7A" fillOpacity={0.4} />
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
    </svg>
  );
};

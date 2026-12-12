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

export type PrimitiveKind = 'direction' | 'gate' | 'cause' | 'layering';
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

  // ---- shared craft helpers: every primitive is built from the same material ----
  // A closed tapered outline through a centreline: the same construction the accepted direction uses, so gate
  // and cause cannot drift into a different visual language.
  const taperPath = (pts: [number, number][], w0: number, w1: number) => {
    const n = pts.length;
    if (n < 2) return '';
    const left: string[] = [], right: string[] = [];
    pts.forEach((pt, i) => {
      const w = (w0 + (w1 - w0) * (i / (n - 1))) / 2;
      const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)];
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const len = Math.hypot(dx, dy) || 1;
      const nx = -dy / len, ny = dx / len;
      left.push(`${(pt[0] + nx * w).toFixed(2)} ${(pt[1] + ny * w).toFixed(2)}`);
      right.push(`${(pt[0] - nx * w).toFixed(2)} ${(pt[1] - ny * w).toFixed(2)}`);
    });
    return `M ${left.join(' L ')} L ${right.reverse().join(' L ')} Z`;
  };
  const trimPoly = (pts: [number, number][], prog: number): [number, number][] => {
    const lens = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]));
    let budget = prog * lens.reduce((a, b) => a + b, 0);
    const out: [number, number][] = [pts[0]];
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1];
      if (budget >= lens[i]) { out.push(b); budget -= lens[i]; }
      else { out.push([a[0] + (b[0] - a[0]) * (budget / lens[i]), a[1] + (b[1] - a[1]) * (budget / lens[i])]); break; }
    }
    return out;
  };
  const polyline = (pts: [number, number][]) => `M ${pts.map(q => `${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(' L ')}`;
  // A heavy mass as a drawn slab: bowed on one edge, rounded at every corner, so it reads as ink rather than a
  // flat rectangle (pk: no flat fill of a large area).
  const slab = (x0: number, y0: number, x1: number, y1: number, bow: number, r: number) =>
    `M ${x0 + r} ${y0} Q ${(x0 + x1) / 2} ${y0 - bow} ${x1 - r} ${y0} Q ${x1} ${y0} ${x1} ${y0 + r}` +
    ` L ${x1} ${y1 - r} Q ${x1} ${y1} ${x1 - r} ${y1} Q ${(x0 + x1) / 2} ${y1 + bow} ${x0 + r} ${y1}` +
    ` Q ${x0} ${y1} ${x0} ${y1 - r} L ${x0} ${y0 + r} Q ${x0} ${y0} ${x0 + r} ${y0} Z`;
  // A heavy mass: tapered from h0 at the left end to h1 at the right, with round ends, so two masses with
  // different h0/h1 cannot read as an equals sign.
  const wedge = (x0: number, yc: number, x1: number, h0: number, h1: number) => {
    const yt0 = yc - h0 / 2, yb0 = yc + h0 / 2, yt1 = yc - h1 / 2, yb1 = yc + h1 / 2;
    return `M ${x0} ${yt0} L ${x1} ${yt1} A ${h1 / 2} ${h1 / 2} 0 0 1 ${x1} ${yb1}` +
           ` L ${x0} ${yb0} A ${h0 / 2} ${h0 / 2} 0 0 1 ${x0} ${yt0} Z`;
  };
  // The stroke's arrival: a teardrop whose rear meets the taper, pointing +x in local space.
  const headPath = (w: number) =>
    `M 0 ${-w / 2} C ${w * 1.1} ${-w / 2} ${w * 0.95} ${-w * 0.44} ${w * 1.7} 0 ` +
    `C ${w * 0.95} ${w * 0.44} ${w * 0.5} ${w / 2} 0 ${w / 2} Z`;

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
      // main 2026-12-11: the ring is out. Two heavy masses travel toward each other until the gap is almost
      // gone, so the still itself shows pressure about to close. They differ in weight and angle so it cannot
      // read as an equals sign, and the red sits on the one point of contact.
      const MID = 206;
      // two frames of anticipation (the gap widens) before the travel, a small overshoot, then a settle with
      // enough daylight left that the red contact reads as pressure rather than a crack
      const gap = interpolate(local, [2, 6, 24, 30, 34, 44], [150, 158, 42, 30, 34, 34],
                              {...clamp, easing: Easing.bezier(0.5, 0, 0.18, 1)});
      const tiltTop = interpolate(local, [0, 44], [-3.1, -2.2], {...clamp, easing: OUT});
      const tiltBot = interpolate(local, [0, 44], [2.2, 1.5], {...clamp, easing: OUT});
      const topH0 = 126, topH1 = 84, botH0 = 64, botH1 = 92;
      const topY = MID - gap / 2, botY = MID + gap / 2;
      const x0 = CLEARANCE + 6, x1 = 900 - CLEARANCE - 6;
      const draw = interpolate(local, [4, 26], [0, 1], {...clamp, easing: OUT});
      const contact = interpolate(local, [28, 38], [0, 1], clamp);
      return (
        <g filter={shadow === 'print' ? undefined : 'url(#kbInk)'}>
          <defs>
            <mask id="kbGateMask" maskUnits="userSpaceOnUse" x="0" y="0" width="900" height="430">
              <path d={`M ${x0} ${topY - topH0 / 2} L ${x0 + (x1 - x0) * draw} ${topY - topH0 / 2}`}
                    stroke="#ffffff" strokeWidth={topH0 + 40} fill="none" strokeLinecap="round" />
              <path d={`M ${x0 + 40} ${botY + botH0 / 2} L ${x0 + 40 + (x1 - x0 - 80) * draw} ${botY + botH0 / 2}`}
                    stroke="#ffffff" strokeWidth={botH1 + 40} fill="none" strokeLinecap="round" />
            </mask>
          </defs>
          <g mask="url(#kbGateMask)">
            <g transform={`rotate(${tiltTop} 450 ${topY})`}>
              <path d={wedge(x0, topY, x1, topH0, topH1)} fill="url(#kbGold)" />
              <path d={`M ${x0 + 20} ${topY - topH0 / 2 + 14} L ${x1 - 20} ${topY - topH1 / 2 + 14}`}
                    stroke="#FFF6C2" strokeOpacity={0.28} strokeWidth={7} strokeLinecap="round" />
            </g>
            <g transform={`rotate(${tiltBot} 450 ${botY})`}>
              <path d={wedge(x0 + 40, botY, x1 - 40, botH0, botH1)} fill="#DCA400" />
              <path d={`M ${x0 + 60} ${botY + botH0 / 2 - 12} L ${x1 - 60} ${botY + botH1 / 2 - 12}`}
                    stroke="#00000026" strokeWidth={7} strokeLinecap="round" />
            </g>
          </g>
          {/* the one accent: pressure at the point of contact, drawn as the gap closes */}
          <g opacity={contact}>
            <path d={taperPath([[450, MID - gap / 2 - 10], [450, MID - gap / 2 + 2], [450, MID],
                                [450, MID + gap / 2 - 2], [450, MID + gap / 2 + 10]], 3, 34)}
                  fill="url(#kbHot)" />
          </g>
        </g>
      );
    }
    if (kind === 'layering') {
      // 2026-12-12 (GLM via main, applied): the old band read as a CHART - straight band edges, one uniform
      // zigzag, a single flat fill, symmetry, and a baseline under everything. This is a SCENE instead:
      //   one filled mountain silhouette with steep 3:1 peaks, a volcano with a real crater notch set off
      //   centre, a darker back ridge behind it with one lighter facet, and three overlapping cloud clumps
      //   with real gaps between the groups. A cloud overlaps the volcano, so the layers occlude each other.
      //   There is no bottom edge: the silhouette is masked into a vertical fade and dissolves into the dark.
      // Fills only, no stroked outlines. The white-stroke craft belongs to a standalone object like the arrow,
      // where the stroke IS the shape; a scene carries no stroke. Proportions follow GLM's grid (every feature
      // at least ~36px in this 900px box, one stroke weight where a stroke exists), colours are the house KM
      // palette rather than its hexes, and the draw-in keeps the house timing (wipe 2 to 30, settle 30 to 46).
      const GOLD_HI = '#FFE96B', GOLD_MID = '#DCA400', GOLD_DEEP = '#A87A00', GOLD_BACK = '#6B4E00', GOLD_FAR = '#4A3600';
      const draw = interpolate(local, [2, 30], [0, 1], {...clamp, easing: OUT});
      const settle = interpolate(local, [30, 46], [10, 0], {...clamp, easing: OUT});
      const vent = interpolate(local, [22, 38], [0, 1], clamp);

      // A cloud clump: a bumpy top with a flat base, so several of them read as weather rather than as a bar.
      // A cloud clump: bumpy on BOTH sides. A flat base is a band edge, and a band edge is what made the old
      // drawing read as a chart, so the underside is lumpy too and the clumps overlap each other's bases.
      const clump = (x0: number, cy: number, w: number, h: number) =>
        `M ${x0} ${cy}` +
        ` C ${x0 + w * 0.02} ${cy - h * 0.55} ${x0 + w * 0.16} ${cy - h * 0.78} ${x0 + w * 0.26} ${cy - h * 0.34}` +
        ` C ${x0 + w * 0.32} ${cy - h * 0.98} ${x0 + w * 0.50} ${cy - h * 1.02} ${x0 + w * 0.57} ${cy - h * 0.38}` +
        ` C ${x0 + w * 0.63} ${cy - h * 0.92} ${x0 + w * 0.80} ${cy - h * 0.86} ${x0 + w * 0.85} ${cy - h * 0.28}` +
        ` C ${x0 + w * 0.93} ${cy - h * 0.6} ${x0 + w * 0.99} ${cy - h * 0.24} ${x0 + w} ${cy + h * 0.1}` +
        ` C ${x0 + w * 0.88} ${cy + h * 0.34} ${x0 + w * 0.78} ${cy + h * 0.2} ${x0 + w * 0.68} ${cy + h * 0.42}` +
        ` C ${x0 + w * 0.56} ${cy + h * 0.62} ${x0 + w * 0.44} ${cy + h * 0.36} ${x0 + w * 0.33} ${cy + h * 0.5}` +
        ` C ${x0 + w * 0.2} ${cy + h * 0.66} ${x0 + w * 0.08} ${cy + h * 0.3} ${x0} ${cy} Z`;

      // The back ridge: darker, higher-frequency, and it never reaches the bottom, so it sits behind.
      const backRidge =
        'M 10 246 L 92 168 L 150 222 L 232 150 L 300 218 L 366 178 L 444 226 L 520 168 L 600 222 ' +
        'L 684 160 L 772 214 L 890 166 L 890 430 L 10 430 Z';
      // The near silhouette: steep peaks (about 3:1 height to half-width) with shoulders, so it is broken
      // ground rather than a sawtooth.
      const nearRidge =
        'M 10 372 L 88 244 L 128 268 L 172 296 L 214 214 L 250 150 L 286 226 L 322 300 L 360 250 ' +
        'L 396 232 L 430 306 L 466 330 L 500 288 L 700 356 L 736 276 L 762 258 L 792 300 L 828 326 ' +
        'L 862 280 L 890 262 L 890 430 L 10 430 Z';
      // The volcano: off centre, tall enough that its crater clears the cloud, with a notch cut into the top.
      const volcano = 'M 498 372 L 546 162 L 574 162 L 590 206 L 630 206 L 650 162 L 678 162 L 730 372 Z';

      return (
        <g filter={shadow === 'print' ? undefined : 'url(#kbInk)'}>
          <defs>
            <linearGradient id="kbLaySky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={GOLD_HI} />
              <stop offset="0.55" stopColor={GOLD_MID} />
              <stop offset="1" stopColor={GOLD_DEEP} />
            </linearGradient>
            {/* a darker cloud tone for the clumps behind, so an overlap reads as depth rather than as a seam */}
            <linearGradient id="kbLayFar" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={GOLD_MID} />
              <stop offset="0.6" stopColor={GOLD_DEEP} />
              <stop offset="1" stopColor={GOLD_BACK} />
            </linearGradient>
            {/* no bottom edge: the ground dissolves into the panel instead of ending on a line */}
            <linearGradient id="kbLayFade" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#ffffff" stopOpacity="1" />
              <stop offset="0.62" stopColor="#ffffff" stopOpacity="1" />
              <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
            </linearGradient>
            <mask id="kbLayDissolve" maskUnits="userSpaceOnUse" x="0" y="0" width="900" height="430">
              <rect x="0" y="0" width="900" height="430" fill="url(#kbLayFade)" />
            </mask>
            <clipPath id="kbLayWipe">
              <rect x="0" y="0" width={900 * draw} height="430" />
            </clipPath>
          </defs>
          <g clipPath="url(#kbLayWipe)">
            <g mask="url(#kbLayDissolve)">
              {/* the back range, darker and behind */}
              <path d={backRidge} fill={GOLD_BACK} opacity={0.95} />
              {/* the near silhouette, one filled mass */}
              <path d={nearRidge} fill="url(#kbLaySky)" />
              {/* one lighter facet on the big peak, so the mass has a lit side */}
              <path d="M 250 150 L 232 202 L 200 292 L 172 296 L 214 214 Z" fill={GOLD_HI} opacity={0.15} />
              {/* the volcano, in front of the silhouette, so it occludes it */}
              <path d={volcano} fill="url(#kbLaySky)" />
              <path d="M 546 162 L 590 206 L 546 206 Z" fill={GOLD_HI} opacity={0.16} />
              {/* the vent: the one red accent, sitting in the crater notch */}
              <g opacity={vent}>
                <path d="M 590 206 L 630 206 L 624 226 L 596 226 Z" fill="url(#kbHot)" />
                <path d="M 596 224 L 624 224 L 618 240 L 602 240 Z" fill="url(#kbHot)" opacity={0.5} />
              </g>
              {/* three overlapping cloud clumps with real gaps between the groups; the third lies over the
                  volcano's summit, which is what makes the layers read as layers */}
              <g transform={`translate(0 ${settle})`}>
                <path d={clump(0, 206, 252, 66)} fill="url(#kbLayFar)" />
                <path d={clump(668, 200, 210, 50)} fill="url(#kbLayFar)" />
                <path d={clump(150, 152, 300, 92)} fill="url(#kbLaySky)" />
                <path d={clump(400, 264, 320, 56)} fill="url(#kbLaySky)" />
              </g>
            </g>
          </g>
        </g>
      );
    }
    // cause: the connector is one cubic with both control points on the midpoint x (d3 curveBumpX reduced), so
    // it leaves the cause and lands on the effect horizontally. Same material as the direction: taper, ghost,
    // one red accent at the cause, the head as the stroke's arrival, off-axis in the left two thirds.
    const A: [number, number] = [150, 306], B: [number, number] = [614, 166];
    const N = 40, cx = (A[0] + B[0]) / 2;
    const curve: [number, number][] = [];
    for (let i = 0; i <= N; i++) {
      const t = i / N, u = 1 - t;
      curve.push([u * u * u * A[0] + 3 * u * u * t * cx + 3 * u * t * t * cx + t * t * t * B[0],
                  u * u * u * A[1] + 3 * u * u * t * A[1] + 3 * u * t * t * B[1] + t * t * t * B[1]]);
    }
    const CW = 30;
    const causeP = interpolate(local, [4, 30], [0, 1], {...clamp, easing: Easing.bezier(0.4, 0, 0.2, 1)});
    const drawn = trimPoly(curve, causeP);
    const ghost = interpolate(local, [30, 42], [0.4, 0.06], clamp);
    const arrive = interpolate(local, [28, 33, 35, 44], [0.86, 1.045, 1, 1],
                               {...clamp, easing: Easing.bezier(0.34, 1.4, 0.5, 1)});
    const tan = Math.atan2(B[1] - curve[N - 3][1], B[0] - curve[N - 3][0]) * 180 / Math.PI;
    return (
      <g filter={shadow === 'print' ? undefined : 'url(#kbInk)'}>
        <defs>
          <mask id="kbCauseMask" maskUnits="userSpaceOnUse" x="0" y="0" width="900" height="430">
            <path d={polyline(drawn)} stroke="#ffffff" strokeWidth={80} fill="none"
                  strokeLinecap="round" strokeLinejoin="round" />
          </mask>
        </defs>
        <path d={taperPath(curve, 24, CW)} fill="#FFDC00" opacity={ghost} />
        <g mask="url(#kbCauseMask)">
          <path d={taperPath(curve, 24, CW)} fill="url(#kbGold)" />
        </g>
        <circle cx={A[0]} cy={A[1]} r={interpolate(local, [2, 9], [0, 19], clamp)} fill="url(#kbHot)" />
        <circle cx={A[0]} cy={A[1]} r={interpolate(local, [2, 9], [0, 27], clamp)} fill="none"
                stroke={BRAND_RED} strokeWidth={3} opacity={0.4} />
        <g transform={`translate(${B[0]} ${B[1]}) rotate(${tan}) scale(${arrive})`}>
          <path d={headPath(CW)} fill="url(#kbHot)" />
        </g>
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

import React from 'react';
import {Easing, interpolate} from 'remotion';

// The drawn relations that survived measurement (direction and gate; cause is next). Abstract relation
// only, never the subject: no ant, no jaw, no pool. One source of truth for the review lab and the panel.
const BRAND_RED = '#D7141E';
const BRAND_YELLOW = '#FFDC00';
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

export type PrimitiveKind = 'direction' | 'gate' | 'cause';

const progress = (local: number, from = 6, to = 32) =>
  interpolate(local, [from, to], [0, 1], {...clamp, easing: OUT});

export const PrimitiveDraw: React.FC<{kind: PrimitiveKind; local: number; width?: number; height?: number}> =
({kind, local, width = 880, height = 400}) => {
  const sx = width / 900, sy = height / 430;
  const p = progress(local);
  const stroke = 13;
  const body = () => {
    if (kind === 'direction') {
      const path = 'M 0 392 L 250 392 L 250 268 L 500 268 L 500 142 L 750 142 L 750 96 L 806 96';
      const len = 1560;
      return (
        <>
          <path d={path} fill="none" stroke={BRAND_YELLOW} strokeWidth={stroke} strokeLinecap="round"
                strokeLinejoin="round" strokeDasharray={len} strokeDashoffset={len * (1 - p)} />
          <g opacity={interpolate(p, [0.78, 1], [0, 1], clamp)}>
            <path d="M 884 96 L 800 58 L 800 134 z" fill={BRAND_RED} />
          </g>
        </>
      );
    }
    if (kind === 'gate') {
      const q = interpolate(local, [24, 34], [0, 1], {...clamp, easing: OUT});
      const gap = interpolate(p, [0, 1], [210, 8]);
      const x0 = 14, x1 = 886, h = 300, y = 60, half = (x0 + x1) / 2, r = 34;
      const left = `M ${x0 + r} ${y} L ${half - gap / 2} ${y} L ${half - gap / 2} ${y + h} L ${x0 + r} ${y + h} `
                 + `Q ${x0} ${y + h} ${x0} ${y + h - r} L ${x0} ${y + r} Q ${x0} ${y} ${x0 + r} ${y} Z`;
      const right = `M ${x1 - r} ${y} L ${half + gap / 2} ${y} L ${half + gap / 2} ${y + h} L ${x1 - r} ${y + h} `
                  + `Q ${x1} ${y + h} ${x1} ${y + h - r} L ${x1} ${y + r} Q ${x1} ${y} ${x1 - r} ${y} Z`;
      return (
        <>
          <path d={left} fill="none" stroke={BRAND_YELLOW} strokeWidth={stroke} strokeLinejoin="round" />
          <path d={right} fill="none" stroke={BRAND_YELLOW} strokeWidth={stroke} strokeLinejoin="round" />
          <line x1={half} y1={y + 8} x2={half} y2={y + h - 8} stroke="#120C0D" strokeWidth={7}
                opacity={interpolate(p, [0.85, 1], [0, 1], clamp)} />
          <g opacity={q}>
            <rect x={half - 96} y={y + h / 2 - 30} width={192} height={60} rx={30} fill={BRAND_RED} />
          </g>
        </>
      );
    }
    const q = interpolate(local, [26, 34], [0, 1], clamp);
    const r = 74, y = 200, ax = 20 + r, bx = 880 - r;
    return (
      <>
        <circle cx={ax} cy={y} r={r} fill="none" stroke={BRAND_YELLOW} strokeWidth={stroke} />
        <path d={`M ${ax + r + 18} ${y} L ${bx - r - 52} ${y}`} stroke={BRAND_YELLOW} strokeWidth={stroke}
              strokeLinecap="round" strokeDasharray={520} strokeDashoffset={520 * (1 - p)} />
        <g opacity={interpolate(p, [0.7, 1], [0, 1], clamp)}>
          <path d={`M ${bx - r - 4} ${y} l -64 -34 l 0 68 z`} fill={BRAND_RED} />
        </g>
        <circle cx={bx} cy={y} r={r} fill={BRAND_RED} opacity={q} transform={`translate(${(1 - q) * 50},0)`} />
      </>
    );
  };
  return (
    <svg width={width} height={height} viewBox="0 0 900 430" preserveAspectRatio="xMidYMid meet">
      <g transform={`scale(${sx} ${sy})`}>{body()}</g>
    </svg>
  );
};

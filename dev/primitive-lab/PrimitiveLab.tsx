import React from 'react';
import {AbsoluteFill} from 'remotion';
import {PrimitiveDraw, type PrimitiveKind} from '../thunder-top/PrimitiveDraw';

// Review lab: the drawn relations at headline scale on the real card background and type, so each
// relation is judged against the headline it has to sit with. The drawing itself lives in
// dev/thunder-top/PrimitiveDraw.tsx, which is what the panel renders.
const FONT_STACK = 'Mukta, Arial, sans-serif';
const TEXT = '#F7F2F0';

const card: React.CSSProperties = {
  borderRadius: 34,
  padding: '34px 40px',
  background: 'linear-gradient(145deg, rgba(215,20,30,.17), rgba(255,211,61,.045) 70%)',
  border: '1px solid rgba(255,255,255,.1)',
  boxShadow: 'inset 0 1px 0 rgba(255,255,255,.1), 0 24px 90px rgba(0,0,0,.28)',
};

const Frame: React.FC<{headline: string; kind: PrimitiveKind; variant?: 'pressure' | 'seam'; shadow?: 'soft' | 'print'}> = ({headline, kind, variant, shadow}) => (
  <AbsoluteFill style={{background: '#120C0D', padding: 70, fontFamily: FONT_STACK}}>
    <div style={{...card, height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'flex-start'}}>
      <div style={{fontSize: 64, lineHeight: 1.02, fontWeight: 800, color: TEXT, letterSpacing: -0.6}}>{headline}</div>
      <div style={{flex: 1}} />
      <div style={{width: 900, height: 430}}><PrimitiveDraw kind={kind} local={36} width={900} height={430} variant={variant} shadow={shadow} /></div>
    </div>
  </AbsoluteFill>
);

export const PrimDirection: React.FC = () => <Frame headline="प्रयोग बढ्दै जाँदा दर पनि बढ्छ" kind="direction" shadow="soft" />;
export const PrimDirectionPrint: React.FC = () => <Frame headline="प्रयोग बढ्दै जाँदा दर पनि बढ्छ" kind="direction" shadow="print" />;
export const PrimGatePressure: React.FC = () => <Frame headline="मेकानिजमले मुख लक भएर बन्द हुन्छ" kind="gate" variant="pressure" />;
export const PrimGateSeam: React.FC = () => <Frame headline="मेकानिजमले मुख लक भएर बन्द हुन्छ" kind="gate" variant="seam" />;
export const PrimCause: React.FC = () => <Frame headline="ब्राइन मिसिँदैन किनभने घनत्व फरक छ" kind="cause" />;

export const PrimLayering: React.FC = () => <Frame headline="बाक्लो बादलमुनि ज्वालामुखी र भत्किएका पहाड छन्" kind="layering" />;

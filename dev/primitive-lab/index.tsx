import React from 'react';
import {Composition, registerRoot, staticFile, delayRender, continueRender} from 'remotion';
import {loadFont} from '@remotion/fonts';
import {PrimDirection, PrimDirectionPrint, PrimGatePressure, PrimGateSeam, PrimCause, PrimLayering} from './PrimitiveLab';

const fontHandle = delayRender('mukta-fonts');
Promise.all([
  loadFont({family: 'Mukta', url: staticFile('fonts/Mukta-SemiBold.ttf'), weight: '600'}),
  loadFont({family: 'Mukta', url: staticFile('fonts/Mukta-Bold.ttf'), weight: '700'}),
  loadFont({family: 'Mukta', url: staticFile('fonts/Mukta-ExtraBold.ttf'), weight: '800'}),
]).then(() => continueRender(fontHandle)).catch((e) => { console.error(e); continueRender(fontHandle); });

registerRoot(() => (
  <>
    <Composition id="PrimDirection" component={PrimDirection} width={1080} height={960} fps={30} durationInFrames={90} />
    <Composition id="PrimDirectionPrint" component={PrimDirectionPrint} width={1080} height={960} fps={30} durationInFrames={90} />
    <Composition id="PrimGatePressure" component={PrimGatePressure} width={1080} height={960} fps={30} durationInFrames={40} />
    <Composition id="PrimGateSeam" component={PrimGateSeam} width={1080} height={960} fps={30} durationInFrames={40} />
    <Composition id="PrimCause" component={PrimCause} width={1080} height={960} fps={30} durationInFrames={40} />
    <Composition id="PrimLayering" component={PrimLayering} width={1080} height={960} fps={30} durationInFrames={60} />
  </>
));

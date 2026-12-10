import React from 'react';
import {Composition,registerRoot,staticFile,delayRender,continueRender} from 'remotion';
import {loadFont} from '@remotion/fonts';
// pk 2026-12-10 via main ('Lets post nepali'): this composition renders the reel top clip and loaded no
// fonts at all, so a Devanagari headline had nothing to fall back to. Mukta is the Nepali face the rest of
// the reel already uses (public/fonts). Latin tops keep Arial through the fallback in the font stacks.
const fontHandle = delayRender('mukta-fonts');
Promise.all([
  loadFont({family: 'Mukta', url: staticFile('fonts/Mukta-SemiBold.ttf'), weight: '600'}),
  loadFont({family: 'Mukta', url: staticFile('fonts/Mukta-Bold.ttf'), weight: '700'}),
  loadFont({family: 'Mukta', url: staticFile('fonts/Mukta-ExtraBold.ttf'), weight: '800'}),
]).then(() => continueRender(fontHandle)).catch((e) => { console.error(e); continueRender(fontHandle); });
import {ProcessDiagram} from './ProcessDiagram';
import {KhabarTopPanel} from './KhabarTopPanel';
const defaults={duration_s:29.211,topic_label:'THUNDER / LIGHTNING',scenes:[],motion_beats:[],word_times:[],icons:{}};
registerRoot(()=> <><Composition id="ThunderTop" component={KhabarTopPanel} width={1080} height={960} fps={30} durationInFrames={876} defaultProps={defaults} calculateMetadata={({props})=>({durationInFrames:Math.round(props.duration_s*30)})}/><Composition id="ProcessDiagram" component={ProcessDiagram} width={1080} height={1280} fps={30} durationInFrames={240}/></>);

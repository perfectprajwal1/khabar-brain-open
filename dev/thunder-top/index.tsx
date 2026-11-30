import React from 'react';
import {Composition,registerRoot} from 'remotion';
import {ProcessDiagram} from './ProcessDiagram';
import {KhabarTopPanel} from './KhabarTopPanel';
const defaults={duration_s:29.211,topic_label:'THUNDER / LIGHTNING',scenes:[],motion_beats:[],word_times:[],icons:{}};
registerRoot(()=> <><Composition id="ThunderTop" component={KhabarTopPanel} width={1080} height={960} fps={30} durationInFrames={876} defaultProps={defaults} calculateMetadata={({props})=>({durationInFrames:Math.round(props.duration_s*30)})}/><Composition id="ProcessDiagram" component={ProcessDiagram} width={1080} height={1280} fps={30} durationInFrames={240}/></>);

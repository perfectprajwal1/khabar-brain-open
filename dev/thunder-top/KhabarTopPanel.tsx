import React from 'react';
import {KineticText, type TypographySpec} from './KineticText';
import {
  AbsoluteFill, OffthreadVideo, staticFile, Easing, Sequence, interpolate, useCurrentFrame, useVideoConfig, Audio, Img,
} from 'remotion';
import {Lottie, type LottieAnimationData} from '@remotion/lottie';
import {headlineFontSize, headlineTracking, fillHeadlineSize, isBareCard} from './headline-fit';
import {STICKER_ART} from './stickerArt';
import {PrimitiveDraw, type PrimitiveKind} from './PrimitiveDraw';

// Mukta is the Nepali face the reel already ships (loaded in dev/thunder-top/index.tsx); Arial stays the
// Latin fallback, so English tops look exactly as they did.
const FONT_STACK = 'Mukta, Arial, sans-serif';

export type WordTime = {text: string; start_s: number; end_s: number};
export type Scene = {
  id: string;
  at_s: number;
  end_s?: number;
  kind: 'hook' | 'metric' | 'compare' | 'orbit' | 'steps' | 'stamp' | 'source' | 'diagram' | 'icon';
  eyebrow?: string;
  title: string;
  detail?: string;
  metric?: string;
  unit?: string;
  secondary_metric?: string;
  secondary_unit?: string;
  source_title?: string;
  source_url?: string;
  sources?: {publisher: string; title: string; url: string}[];
  asset_credit?: string;
  asset_source?: string;
  sticker?: {sprite: string; frames: number; durations_ms: number[]};
  no_icon?: boolean;
  // pk 2026-12-10 via main: "sometimes art emoji sticker animations". Optional and empty by default, so
  // every other reel renders exactly as before. The sticker pops in as the card enters and idles in the
  // empty space under the headline; it never sits over the type and never moves the headline layout.
  art?: {icon: string};
  accent_icons?: string[];
  fallback_text?: string;
  stock_video?: {src: string; credit: string};
  card_video?: {src: string};
  icon_key?: string;
  svg_markup?: string;
  motion_target?: string;
  typography?: TypographySpec;
  pop_text?: TypographySpec;
  bar_a?: number;
  bar_b?: number;
  // main 2026-12-11: the drawn relation this card may carry (direction, gate, cause). Chosen by
  // scripts/draw_primitive.py from the card's own words; absent means the card renders as before.
  primitive?: PrimitiveKind;
};
export type MotionBeat = {at_s: number; scene_id: string; cue: string; target: string};
export type KhabarTopPanelProps = {
  duration_s: number;
  topic_label: string;
  // What the header prints. pk 2026-12-10 via main: a card label is a short clean phrase or
  // nothing at all - run 48418238855 printed a cut sentence there on every frame. Absent means
  // the full topic is shown (older timelines); an empty string means no label is drawn.
  card_label?: string;
  scenes: Scene[];
  motion_beats: MotionBeat[];
  word_times?: WordTime[];
  icons?: Record<string, LottieAnimationData>;
};

const BRAND_RED = '#D7141E';
const BRAND_YELLOW = '#FFDC00';
const TEXT = '#F7F2F0';
const SOFT = '#B9AAAC';
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const SLIDE_FRAMES = 12;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

// Devanagari has no a-z0-9 characters, so the old ASCII-only strip reduced every Nepali word to an empty
// string: word timing could not align and the spoken word never turned amber (pk 2026-12-10 via main:
// the amber spoken word is part of "everything same").
const plain = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
// Same words twice on one card reads as broken (pk 2026-12-10 via main, run 48418238855).
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]/g, '').replace(/\s+/g, ' ').trim();
// Function words never take the spoken-word highlight.
const FILLER = new Set('a an the of to in on for with by at as and or but so it its is are was were do does did this that these those we you i they he she us them our your their his her turn turns out also be been being has have had can will would could just still like from into than then there here if not no more most some any very much what which who when where how why ones one get gets got'.split(' '));

const card: React.CSSProperties = {
  borderRadius: 34,
  padding: '28px 36px',
  background: 'linear-gradient(145deg, rgba(215,20,30,.17), rgba(255,211,61,.045) 70%)',
  border: '1px solid rgba(255,255,255,.1)',
  boxShadow: 'inset 0 1px 0 rgba(255,255,255,.1), 0 24px 90px rgba(0,0,0,.28)',
};

// A card with nothing moving in it reads as a frozen frame on video (freezedetect trips at 2.5 s), and
// pk 2026-12-10 wants a still card to read as designed, not broken. So a still card builds its headline
// word by word on the spoken timing, and the last spoken word that is in the title stays lit. No icons,
// no borders, no filler art: the type itself carries the motion.
function revealFrames(title: string, words: WordTime[], sceneStartS: number, fps: number, live: number) {
  const parts = title.split(/\s+/).filter(Boolean);
  const cap = Math.max(1, live * 0.85);
  const exact: number[] = [];
  let cursor = 0;
  for (let i = 0; i < parts.length; i++) {
    const w = plain(parts[i]);
    let abs = -1;
    for (let j = cursor; j < words.length; j++) {
      if (plain(words[j].text) === w) { abs = words[j].start_s; cursor = j + 1; break; }
    }
    exact.push(abs);
  }
  const known = exact.map((v, i) => ({v, i})).filter(x => x.v >= 0);
  const span = Math.max(1, parts.length - 1);
  return exact.map((v, i) => {
    let at = v;
    if (at < 0) {
      const prev = [...known].reverse().find(x => x.i < i);
      const next = known.find(x => x.i > i);
      if (prev && next) at = prev.v + (next.v - prev.v) * ((i - prev.i) / (next.i - prev.i));
      else if (prev) at = prev.v + 0.11 * (i - prev.i);
      else if (next) at = Math.max(0, next.v - 0.11 * (next.i - i));
      else at = sceneStartS + (i / span) * (live / fps) * 0.8;
    }
    return Math.max(0, Math.min(cap, Math.round((at - sceneStartS) * fps)));
  });
}

// pk 2026-12-11 via main (GLM visual review): on a text card the rule used to start drawing at the card's middle,
// which lands while the words are still building. Read back, that is decoration racing the type. It now starts 8
// frames after the last word lands, and it is dropped entirely when the build itself runs past 80% of the card,
// because a card that spends four fifths of its life building has no room for a second event. A rule that cannot
// finish before the card ends is also dropped rather than shown half drawn.
const RULE_DELAY = 8;
const RULE_FRAMES = 16;
function ruleProgress(appear: number[] | undefined, local: number, live: number) {
  if (!appear || !appear.length) return 0;
  const buildEnd = Math.max(...appear) + 5;
  if (buildEnd > live * 0.8) return 0;
  const at = buildEnd + RULE_DELAY;
  if (at + RULE_FRAMES > live) return 0;
  return interpolate(local, [at, at + RULE_FRAMES], [0, 1], {...clamp, easing: OUT});
}

function Headline({title, words, nowS, local, appear}: {
  title: string; words: WordTime[]; nowS: number; local: number; appear?: number[];
}) {
  const parts = title.split(/\s+/);
  const inTitle = new Set(parts.map(plain));
  const usable = (t?: string) => t && inTitle.has(plain(t)) && !FILLER.has(plain(t)) ? plain(t) : '';
  const spoken = words.find(w => nowS >= w.start_s && nowS <= w.end_s)?.text;
  const recent = [...words].filter(w => w.start_s <= nowS).reverse().find(w => usable(w.text))?.text;
  const hot = usable(spoken) || usable(recent);
  // Light only the occurrence actually being spoken: a title can repeat a word ("rate ... rate") and
  // both used to light at once.
  const hotOrd = hot ? Math.max(0, words.filter(w => w.start_s <= nowS && plain(w.text) === hot).length - 1) : -1;
  const ords: number[] = [];
  let seen = 0;
  for (const word of parts) ords.push(hot !== '' && plain(word) === hot ? seen++ : -1);
  return <div style={{display: 'flex', flexWrap: 'wrap', columnGap: 18, rowGap: 4}}>
    {parts.map((word, i) => {
      const isHot = hot !== '' && ords[i] === hotOrd;
      const at = appear ? (appear[i] ?? 0) : 0;
      const p = appear ? interpolate(local, [at, at + 5], [0, 1], clamp) : 1;
      return <span key={word + i} style={{display: 'inline-block', opacity: p, color: isHot ? BRAND_YELLOW : TEXT,
        transform: `translateY(${(1 - p) * 14}px)`,
        textShadow: isHot ? '0 0 28px #ffd33d55' : 'none'}}>{word}</span>;
    })}
  </div>;
}

function PulseMark({local}: {local: number}) {
  const t = local / 30;
  return <svg width="390" height="270" viewBox="0 0 390 270">
    {[0, 1, 2].map(i => {
      const r = 46 + ((t * 26 + i * 44) % 132);
      return <circle key={i} cx="195" cy="138" r={r} fill="none" stroke={i % 2 ? '#FFD33D88' : '#ff8179aa'} strokeWidth="3" opacity={Math.max(0, 1 - r / 178)} />;
    })}
    <circle cx="195" cy="138" r={26 + 4 * Math.sin(t * 4)} fill="#DA352A" stroke="#ff8179" strokeWidth="3" />
  </svg>;
}

function Visual({scene, local, icons, midP}: {scene: Scene; local: number; icons: Record<string, LottieAnimationData>; midP: number}) {
  const intro = interpolate(local, [0, 26], [0, 1], {...clamp, easing: OUT});
  if (scene.sticker) {
    const s = scene.sticker;
    const total = s.durations_ms.reduce((a, b) => a + b, 0);
    let ms = ((local / 30) * 1000) % total;
    let frame = 0;
    while (frame < s.frames - 1 && ms >= s.durations_ms[frame]) { ms -= s.durations_ms[frame]; frame++; }
    return <div style={{width: 256, height: 256, backgroundImage: `url(${staticFile(s.sprite)})`, backgroundPosition: `0 -${frame * 256}px`, transform: 'scale(1.25)'}} />;
  }
  if (scene.stock_video) {
    return <div style={{width: 850, height: 410, borderRadius: 24, overflow: 'hidden', position: 'relative', border: '2px solid #ffdc0044'}}>
      <OffthreadVideo src={staticFile(scene.stock_video.src)} muted volume={0} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
      <div style={{position: 'absolute', bottom: 8, right: 14, fontSize: 15, color: '#ffffffcc'}}>Illustrative stock · {scene.stock_video.credit}</div>
    </div>;
  }
  if (scene.fallback_text && norm(scene.fallback_text) !== norm(scene.title)) {
    return <div style={{width: 820, minHeight: 290, borderLeft: `8px solid ${BRAND_YELLOW}`, borderRadius: 24, padding: '36px 40px', boxSizing: 'border-box',
      background: 'linear-gradient(135deg,#53151dcc,#190b10)', display: 'flex', alignItems: 'center'}}>
      <div style={{fontFamily: FONT_STACK, fontSize: 44, fontWeight: 800, lineHeight: 1.15}}>{scene.fallback_text}</div>
    </div>;
  }
  if (scene.primitive) {
    // The drawing fills the card under the headline and never over it. Type wins: the box is the
    // lower panel only, and a headline that needs the room keeps it (the fitter runs first).
    // main 2026-12-11: no enclosure. A visible box around the drawing is what makes it read as a
    // diagram dropped into the card, so the drawing sits on the panel surface itself.
    return <div style={{display: 'grid', placeItems: 'center', width: 900}}>
      <PrimitiveDraw kind={scene.primitive} local={local} width={900} height={400} />
    </div>;
  }
  if (scene.no_icon) return null;
  const lottie = scene.icon_key ? icons[scene.icon_key] : undefined;
  if (lottie) {
    return <div style={{...card, width: 720, height: 390, display: 'grid', placeItems: 'center'}}><Lottie animationData={lottie} loop style={{width: 330, height: 330}} /></div>;
  }
  if (scene.svg_markup) {
    const reveal = interpolate(local, [0, 18], [0, 100], clamp);
    const sized = scene.svg_markup.replace('<svg ', '<svg width="100%" height="100%" ');
    return <div style={{...card, width: 720, height: 390, display: 'grid', placeItems: 'center'}}>
      <div style={{width: 300, height: 300, borderRadius: 18, clipPath: `inset(0 ${100 - reveal}% 0 0)`,
        background: scene.asset_source === 'bioicons' ? '#f2ede6' : undefined}} dangerouslySetInnerHTML={{__html: sized}} />
    </div>;
  }
  if (scene.kind === 'metric') {
    // The one mid-card event on a metric card: the disc leans forward once and settles. sin(pi*p) is 0 at both
    // ends, so the card is exactly where it started when the event is over.
    const pulse = 1 + 0.05 * Math.sin(Math.PI * midP);
    return <div style={{...card, display: 'flex', alignItems: 'center', gap: 30}}>
      <div style={{width: 230, height: 230, borderRadius: '50%', display: 'grid', placeItems: 'center', transform: `scale(${pulse})`,
        background: `radial-gradient(circle at 35% 30%, #f4544d, ${BRAND_RED} 62%, #741018)`}}>
        <span style={{fontSize: 94, fontWeight: 900, letterSpacing: -5, color: TEXT}}>{scene.metric}</span>
      </div>
      <div><div style={{fontSize: 34, color: BRAND_YELLOW, fontWeight: 800, textTransform: 'uppercase', letterSpacing: 2}}>{scene.unit}</div>
        <div style={{fontSize: 24, color: SOFT, marginTop: 8}}>{scene.detail}</div></div>
    </div>;
  }
  if (scene.kind === 'compare') {
    const rows = [
      {label: scene.metric ?? '', share: Math.max(0.05, Math.min(1, scene.bar_a ?? 0.9)), value: scene.unit ?? ''},
      {label: scene.secondary_metric ?? '', share: Math.max(0.05, Math.min(1, scene.bar_b ?? 0.82)), value: scene.secondary_unit ?? ''},
    ];
    return <div style={{...card, width: 720, display: 'flex', flexDirection: 'column', gap: 25}}>
      {rows.map((r, i) => <div key={i}>
        <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 10}}>
          <span style={{fontSize: 20, letterSpacing: 2, color: SOFT, fontWeight: 800}}>{r.label}</span>
          <span style={{fontSize: 26, fontWeight: 800}}>{r.value}</span>
        </div>
        <div style={{height: 18, borderRadius: 20, background: '#ffffff12', overflow: 'hidden'}}>
          {/* The second bar is the card's one mid-card event: the first bar lands on entry, the second lands in
              the middle, so the comparison arrives as a comparison instead of both at once. */}
          <div style={{width: `${i === 0 ? interpolate(intro, [0, 1], [4, r.share * 100]) : Math.max(4, r.share * 100 * midP)}%`, height: '100%', borderRadius: 20, background: `linear-gradient(90deg, ${BRAND_RED}, ${BRAND_YELLOW})`}} />
        </div>
      </div>)}
    </div>;
  }
  if (scene.kind === 'stamp') {
    const pop = interpolate(local, [0, 15, 25], [0.45, 1.08, 1], {...clamp, easing: OUT});
    // Stamp: enters tilted further over, then squares up once at the card's middle.
    return <div style={{transform: `rotate(${-7 - 5 * (1 - midP)}deg) scale(${pop})`, border: `8px solid ${BRAND_RED}`, background: 'linear-gradient(120deg,#f12832,#b90c18)',
      padding: '24px 38px', borderRadius: 22, fontSize: 62, fontWeight: 900}}>{scene.metric ?? scene.title}</div>;
  }
  if (scene.kind === 'source') {
    const list = scene.sources ?? [{publisher: 'SOURCE', title: scene.source_title ?? scene.detail ?? '', url: scene.source_url ?? ''}];
    return <div style={{...card, width: 760}}>
      <div style={{color: BRAND_YELLOW, fontSize: 17, letterSpacing: 3, fontWeight: 800, marginBottom: 11}}>SOURCE NOTES</div>
      {list.slice(0, 2).map((s, i) => <div key={s.url} style={{marginTop: 8,
        opacity: i === 0 ? 1 : midP, transform: `translateY(${i === 0 ? 0 : (1 - midP) * 14}px)`}}>
        <span style={{fontSize: 19, fontWeight: 800}}>{s.publisher} · {s.title}</span>
        <div style={{color: SOFT, fontSize: 15, marginTop: 3}}>{s.url}</div>
      </div>)}
    </div>;
  }
  // Fact reels use kind "icon": show the scene's concept icon if there is one, else a neutral pulse.
  const accent = scene.accent_icons?.length ? icons[scene.accent_icons[0]] : undefined;
  return <div style={{...card, display: 'grid', placeItems: 'center'}}>
    {accent ? <Lottie animationData={accent} loop style={{width: 330, height: 330}} /> : <PulseMark local={local} />}
  </div>;
}

const SLIDE_DIRS: [number, number][] = [[1, 0], [0, 1], [-1, 0], [0, -1]];

// A sticker landing: one quick overshoot pop as the card enters, then it holds. pk 2026-12-11 via main (GLM):
// the idle float and tilt read as a wobbling badge and put a second, permanent motion on the card.
function Sticker({art, local}: {art: {icon: string}; local: number}) {
  const svg = STICKER_ART[art.icon];
  if (!svg) return null;
  const pop = interpolate(local, [0, 7, 11], [0, 1.12, 1], {...clamp, easing: OUT});
  const lift = interpolate(local, [0, 8], [26, 0], {...clamp, easing: OUT});
  const rot = -8;
  return <div style={{position: 'absolute', right: 54, bottom: 22, width: 196, height: 196, zIndex: 3,
    transform: `translateY(${lift}px) scale(${pop}) rotate(${rot}deg)`,
    borderRadius: 52, display: 'grid', placeItems: 'center',
    background: 'radial-gradient(circle at 34% 28%, #40141c 0%, #200d12 62%, #140a0e 100%)',
    border: '2px solid #ffdc0055', boxShadow: '0 18px 44px #00000066, inset 0 1px 0 #ffffff14'}}>
    <div style={{width: 104, height: 104, color: BRAND_YELLOW}} dangerouslySetInnerHTML={{__html: svg}} />
  </div>;
}

function SceneLayer({scene, startFrame, endFrame, words, icons, index}: {
  scene: Scene; startFrame: number; endFrame: number; words: WordTime[]; icons: Record<string, LottieAnimationData>; index: number;
}) {
  const local = useCurrentFrame();
  const {fps} = useVideoConfig();
  const [dx, dy] = SLIDE_DIRS[index % SLIDE_DIRS.length];
  const live = Math.max(1, endFrame - startFrame);
  // Scenes stay opaque; they slide a short way in and out, so there is never a blank or ghosted frame at a cut.
  const inP = interpolate(local, [0, SLIDE_FRAMES], [0, 1], {...clamp, easing: OUT});
  // pk 2026-12-11 via main (GLM visual review): the exit slide spent 12 frames of every card sliding a card the
  // eye had already read. A hard cut costs nothing: the next card is opaque from its first frame, so the frame at
  // the cut is never blank or ghosted, and no frame is added or removed.
  const outP = 0;
  // Every card gets exactly one motion event in its middle: 20 frames, timed off the card's own span, on an
  // element that is already drawn. One element moves once. Nothing new is added and no frame is added.
  const MID_FRAMES = 20;
  const midAt = Math.round(live * 0.45);
  const midP = interpolate(local, [midAt, midAt + MID_FRAMES], [0, 1], {...clamp, easing: OUT});
  // pk 2026-12-11 via main (GLM visual review): one event per card is the rule, and this is the one documented
  // exception. A card that runs longer than ~174 frames (5.8 s at 30 fps) has a dead stretch between its mid
  // event and the next cut, so it gets a second, shorter event at 80%: 12 frames, a rule drawing under the
  // eyebrow. It is deliberately not a new element type, not a move, and adds no frame; a card at or under 174
  // frames keeps exactly one event, which is the majority of cards.
  const LATE_MIN_FRAMES = 174;
  const LATE_FRAMES = 12;
  const lateAt = Math.round(live * 0.80);
  const lateP = live > LATE_MIN_FRAMES
    ? interpolate(local, [lateAt, lateAt + LATE_FRAMES], [0, 1], {...clamp, easing: OUT})
    : 0;
  const travel = startFrame === 0 ? 0 : (1 - inP) * 28;
  const move = `translate(${travel * dx - outP * 28 * dx}px, ${travel * dy - outP * 28 * dy}px)`;
  const nowS = (startFrame + local) / fps;
  const sceneStartS = startFrame / fps;
  // Only a card with nothing moving in it needs the word build; clips, videos, stickers, Lottie icons and
  // typography already move on their own.
  const accentKeys = (scene.accent_icons ?? []).filter((k, n) => !(scene.kind === 'icon' && !scene.icon_key && n === 0));
  const accentOne = accentKeys[0] ? icons[accentKeys[0]] : undefined;
  const still = !scene.stock_video && !scene.card_video && !scene.sticker && !scene.typography && !scene.pop_text
    && !(scene.icon_key && icons[scene.icon_key]) && !(scene.accent_icons?.some(k => icons[k]));
  const appear = still ? revealFrames(scene.title, words, sceneStartS, fps, Math.max(1, endFrame - startFrame)) : undefined;

  const ruleP = ruleProgress(appear, local, live);
  const headRef = React.useRef<HTMLDivElement>(null);
  const [visualTop, setVisualTop] = React.useState(405);
  React.useLayoutEffect(() => {
    const el = headRef.current;
    if (el) setVisualTop(Math.max(405, el.offsetTop + el.offsetHeight + 16));
  }, [scene.id, scene.title]);

  if (scene.card_video) {
    return <AbsoluteFill style={{transform: move}}>
      <OffthreadVideo src={staticFile(scene.card_video.src)} muted volume={0} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
    </AbsoluteFill>;
  }
  const centred = (spec: TypographySpec, label: string, withStock: boolean) => <AbsoluteFill style={{transform: move, padding: '150px 70px 80px', boxSizing: 'border-box'}}>
    {withStock && scene.stock_video && <>
      <div style={{position: 'absolute', top: 0, left: 0, width: 1080, height: 960, overflow: 'hidden'}}>
        <OffthreadVideo src={staticFile(scene.stock_video.src)} muted volume={0} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
      </div>
      <div style={{position: 'absolute', top: 0, left: 0, width: 1080, height: 960, background: 'rgba(8,7,8,0.55)'}} />
      <div style={{position: 'absolute', right: 80, bottom: 110, fontSize: 16, color: SOFT, zIndex: 2}}>Illustrative stock · {scene.stock_video.credit}</div>
    </>}
    <div style={{color: BRAND_YELLOW, fontSize: 20, letterSpacing: 4, fontWeight: 800}}>{label}</div>
    {/* A card that carries a drawn primitive keeps the type in the upper band and gives the lower panel to the
        drawing. Without this the pop_text branch returned before the primitive was ever rendered, so a card
        place_primitives had drawn on still shipped as type only (venus reel, 2026-12-12). */}
    <div style={{position: 'absolute', inset: scene.primitive ? '190px 70px 430px' : '230px 70px 120px',
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      // the dance type is sized for a full card; in the upper band of a drawn card it has to come down or it
      // clips at the top edge (first venus still, 2026-12-12)
      transform: scene.primitive ? 'scale(0.66)' : undefined, transformOrigin: 'center center'}}>
      <KineticText spec={spec} />
    </div>
    {scene.primitive && <div style={{position: 'absolute', left: 80, right: 80, bottom: 56, height: 350,
      display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
      <PrimitiveDraw kind={scene.primitive} local={local} width={900} height={350} />
    </div>}
    {/* pk 2026-12-10 via main: sticker art also lands on typography cards; without this the hook's art was silently dropped. */}
    {scene.art && <Sticker art={scene.art} local={local} />}
    {/* One accent at most, and it holds still: the Lottie plays, the badge does not drift. pk 2026-12-11 via main
        (GLM): two accents and a wobbling badge on every card is decoration, not information. */}
    {accentOne && <div style={{position: 'absolute', right: 56, top: 540, zIndex: 3}}>
      <div style={{width: 100, height: 100, padding: 10, borderRadius: 24, background: '#210b10e8', border: '1px solid #ffdc0066'}}>
        <Lottie animationData={accentOne} loop style={{width: 100, height: 100}} /></div>
    </div>}
  </AbsoluteFill>;
  if (scene.typography) return centred(scene.typography, scene.eyebrow ?? '', true);
  // No stock clip: the exact spoken line pops in word by word instead of a static card.
  if (scene.pop_text && !scene.stock_video) return centred(scene.pop_text, scene.eyebrow ?? '', false);

  // pk 2026-12-10 via main: a card with no clip and no visual is a TEXT card, not a broken one.
  // Use the frame - bigger type, centred - and add no icons, borders or filler art.
  // isBareCard lives in headline-fit.ts so the rule that a drawn primitive keeps the card out of the bare
  // branch can be tested without a render (tests/test_headline_fit.cjs).
  const bare = isBareCard({...scene, icons});
  if (bare) return <AbsoluteFill style={{transform: move, padding: '130px 70px 90px', boxSizing: 'border-box',
    display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
    <div style={{color: BRAND_YELLOW, fontSize: 22, fontWeight: 800, letterSpacing: 4, textTransform: 'uppercase', marginBottom: 30}}>{scene.eyebrow ?? ''}</div>
    <div style={{fontFamily: FONT_STACK, fontSize: fillHeadlineSize(scene.title), lineHeight: 1.06,
      letterSpacing: headlineTracking(scene.title), fontWeight: 900, maxWidth: 940}}>
      <Headline title={scene.title} words={words} nowS={nowS} local={local} appear={appear} />
    </div>
    {/* A text card's one event: a single rule draws itself under the headline once the words have landed
        (see ruleProgress). It is absent when the build runs too late, which is the expected case on long titles. */}
    {ruleP > 0 && <div style={{height: 8, marginTop: 26, width: 700 * ruleP, borderRadius: 9, opacity: 0.9,
      background: `linear-gradient(90deg, ${BRAND_RED}, ${BRAND_YELLOW})`}} />}
    {scene.art && <Sticker art={scene.art} local={local} />}
  </AbsoluteFill>;

  // Shrink long titles so the stock visual below never covers the text (headline-fit.ts).
  const size = headlineFontSize(scene.title);
  const showDetail = scene.detail && scene.detail !== scene.title && !['source', 'metric', 'orbit', 'diagram'].includes(scene.kind);
  // The outer clip keeps sliding text out of the header band; the visual sits below the measured headline.
  return <AbsoluteFill style={{clipPath: 'inset(102px 0px 0px 0px)'}}>
    <div style={{position: 'absolute', inset: 0, transform: move, padding: '114px 70px 62px', boxSizing: 'border-box'}}>
      <div style={{color: BRAND_YELLOW, fontSize: 20, fontWeight: 800, letterSpacing: 4, textTransform: 'uppercase', marginBottom: 22}}>{scene.eyebrow ?? ''}</div>
      {/* The long-card second event (see lateP). Absolutely placed so it never shifts the headline. */}
      {lateP > 0 && <div style={{position: 'absolute', left: 70, top: 146, width: 220 * lateP, height: 6, borderRadius: 3,
        background: `linear-gradient(90deg, ${BRAND_RED}, ${BRAND_YELLOW})`}} />}
      <div ref={headRef} style={{fontFamily: FONT_STACK, fontSize: size, lineHeight: 1.02, letterSpacing: headlineTracking(scene.title), fontWeight: 900, maxWidth: 930, minHeight: 160}}>
        <Headline title={scene.title} words={words} nowS={nowS} local={local} appear={appear} />
      </div>
      <div style={{position: 'absolute', top: visualTop, left: 80, right: 80, bottom: 74, display: 'flex', justifyContent: 'center', alignItems: 'center'}}>
        <Visual scene={scene} local={local} icons={icons} midP={midP} />
      </div>
      {accentOne && !scene.stock_video && <div style={{position: 'absolute', right: 56, top: 540, zIndex: 3}}>
        <div style={{width: 100, height: 100, padding: 10, borderRadius: 24, background: '#210b10e8', border: '1px solid #ffdc0066'}}>
          <Lottie animationData={accentOne} loop style={{width: 100, height: 100}} /></div>
      </div>}
      {scene.art && <Sticker art={scene.art} local={local} />}
      {scene.asset_credit && <div style={{position: 'absolute', right: 80, bottom: 75, fontSize: 16, color: SOFT}}>{scene.asset_credit}</div>}
      {showDetail && <div style={{position: 'absolute', left: 82, bottom: 42, color: SOFT, fontSize: 22}}>{scene.detail}</div>}
    </div>
  </AbsoluteFill>;
}

function Cue({beat}: {beat: MotionBeat}) {
  const f = useCurrentFrame();
  const opacity = interpolate(f, [0, 7, 19], [0, 0.85, 0], {...clamp, easing: OUT});
  const grow = interpolate(f, [0, 7, 19], [0.65, 1.14, 1.42], {...clamp, easing: OUT});
  const color = beat.cue.includes('source') ? BRAND_YELLOW : BRAND_RED;
  const base: React.CSSProperties = {position: 'absolute', pointerEvents: 'none', opacity};
  if (beat.cue === 'underline_sweep' || beat.cue === 'bar_wipe') {
    const w = interpolate(f, [0, 12], [0, 700], {...clamp, easing: OUT});
    return <div style={{...base, left: 80, top: 444, width: w, height: beat.cue === 'bar_wipe' ? 8 : 3, borderRadius: 9, background: `linear-gradient(90deg, ${BRAND_RED}, ${BRAND_YELLOW})`}} />;
  }
  if (beat.cue === 'orbit_sweep' || beat.cue === 'diagram_trace') {
    return <div style={{...base, left: 185, top: 487, width: 400, height: 128, border: `3px solid ${color}bb`, borderRadius: '50%',
      transform: `rotate(${f * (beat.cue === 'orbit_sweep' ? 3 : 1.5)}deg) scale(${grow})`}} />;
  }
  if (beat.cue === 'stamp_hit' || beat.cue === 'hook_snap') {
    const hit = interpolate(f, [0, 5, 14], [0.62, 1.08, 1], {...clamp, easing: OUT});
    return <div style={{...base, left: '43%', top: 500, width: 110, height: 110, border: `6px solid ${color}`,
      borderRadius: beat.cue === 'hook_snap' ? '50%' : 18, transform: `rotate(-8deg) scale(${hit})`}} />;
  }
  if (beat.cue === 'step_reveal' || beat.cue === 'counter_tick') {
    const w = interpolate(f, [0, 12], [0, 220], {...clamp, easing: OUT});
    return <div style={{...base, left: '43%', top: 510, width: w, height: 10, borderRadius: 10, background: color}} />;
  }
  return null;
}

// Card sounds. The set already exists (public/sfx, baked by scripts/make_sfx.py: paper_swipe -20 dBFS, tick
// -28); nothing here makes a new asset and no frame is added. One sound when a card lands, one on its mid-card
// event. The wavs are baked quiet (peak -20 and -28 dBFS) and the panel plays them at unity; the gain that makes
// them audible belongs to the join, which owns the mix, so the level is set in one place and not two. pk 2026-12-11 via main (GLM): this was the one visual-package item that
// needed new work.
const SFX_FRAMES = 36; // 1.2 s at 30 fps: longer than the longest wav, so a sound is never cut off
// The same swipe on every landing is what makes a card change sound like a loop, so the landing rotates between
// three takes (make_sfx.py paper_swipe, _b, _c: same family, same peak, different noise draw and band).
const SWIPES = ['sfx/paper_swipe.wav', 'sfx/paper_swipe_b.wav', 'sfx/paper_swipe_c.wav'];
// A tick marks a second piece of information arriving. That is the compare card's second bar, the source card's
// second row, and the close. The metric card's pulse is one number getting slightly bigger, which is not new
// information, so it gets no tick.
const TICKS = new Set(['compare', 'source']);
const CardSounds: React.FC<{scenes: Scene[]; fps: number; total: number}> = ({scenes, fps, total}) => <>
  {scenes.map((s, i) => {
    const start = Math.round(s.at_s * fps);
    const next = i + 1 < scenes.length ? Math.round(scenes[i + 1].at_s * fps) : total;
    const mid = start + Math.round(Math.max(1, next - start) * 0.45);
    const tick = TICKS.has(s.kind) || i === scenes.length - 1;
    return <React.Fragment key={'sfx-' + s.id}>
      <Sequence from={start} durationInFrames={Math.min(SFX_FRAMES, Math.max(1, total - start))} layout="none">
        <Audio src={staticFile(SWIPES[i % SWIPES.length])} volume={1} />
      </Sequence>
      {tick && <Sequence from={mid} durationInFrames={Math.min(SFX_FRAMES, Math.max(1, total - mid))} layout="none">
        <Audio src={staticFile('sfx/tick.wav')} volume={1} />
      </Sequence>}
    </React.Fragment>;
  })}
</>;

export const KhabarTopPanel: React.FC<KhabarTopPanelProps> = ({duration_s, topic_label, card_label, scenes, motion_beats, word_times = [], icons = {}}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const total = Math.round(duration_s * fps);
  const progress = interpolate(frame, [0, total], [0, 100], clamp);
  const ordered = [...scenes].sort((a, b) => a.at_s - b.at_s);
  // pk 2026-12-11 via main (GLM): a bar that fills all the way through is a timer, not a story. It marks the hook
  // and the close and leaves the body alone.
  const activeIdx = ordered.findIndex((s, i) => frame >= Math.round(s.at_s * fps)
    && (i + 1 === ordered.length || frame < Math.round(ordered[i + 1].at_s * fps)));
  const barOn = activeIdx <= 0 || activeIdx === ordered.length - 1;
  // Diatom run 47497427057: every stop sat under the render-check blackdetect pixel floor
  // (pix_th 0.10 ~= luminance 25.5), so a sparse one-word scene read as a 0.3 s 'black stretch'
  // and failed the reel. Stops lifted just above the floor; the dark-maroon look is unchanged.
  return <AbsoluteFill style={{background: 'radial-gradient(ellipse at 52% 59%, #401820 0%, #1e0e12 41%, #0d0a0b 100%)', color: TEXT, overflow: 'hidden'}}>
    {/* pk 2026-12-11 via main: no card is flat maroon. The same paper the face background is printed on sits under
        every card at low opacity, with the brand red rail down the edge. Nothing moves; it is a surface, not an event. */}
    <AbsoluteFill style={{opacity: 0.16, mixBlendMode: 'screen'}}>
      <Img src={staticFile('paper_v9.png')} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
    </AbsoluteFill>
    <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 8, background: BRAND_RED, opacity: 0.9}} />
    <AbsoluteFill style={{opacity: 0.13, backgroundImage: 'radial-gradient(#ffffff 0.6px, transparent 0.6px)', backgroundSize: '36px 36px',
      maskImage: 'linear-gradient(to bottom, transparent, black 30%, black 76%, transparent)'}} />
    {ordered.map((scene, i) => {
      const start = Math.round(scene.at_s * fps);
      const next = i + 1 < ordered.length ? Math.round(ordered[i + 1].at_s * fps) : total;
      const end = Math.min(total, next);
      return <Sequence key={scene.id} from={start} durationInFrames={Math.max(1, end - start)}>
        <SceneLayer scene={scene} startFrame={start} endFrame={next} words={word_times} icons={icons} index={i} />
      </Sequence>;
    })}
    <CardSounds scenes={ordered} fps={fps} total={total} />
    {motion_beats.filter(b => !ordered.find(s => s.id === b.scene_id)?.typography).map((b, i) =>
      <Sequence key={`${b.at_s}-${i}`} from={Math.round(b.at_s * fps)} durationInFrames={20}><Cue beat={b} /></Sequence>)}
    <div style={{position: 'absolute', top: 42, left: 70, right: 70, display: 'flex', justifyContent: 'space-between', alignItems: 'center', zIndex: 5}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 15}}>
        <div style={{width: 38, height: 38, borderRadius: 11, display: 'grid', placeItems: 'center', background: BRAND_RED, fontSize: 17, fontWeight: 900}}>KM</div>
        <span style={{color: '#E9E0E1', letterSpacing: 3, fontSize: 15, fontWeight: 800}}>KHABAR MINUTE</span>
      </div>
      {!!(card_label ?? topic_label) && <div style={{color: BRAND_YELLOW, fontSize: 14, letterSpacing: 3, fontWeight: 800, textTransform: 'uppercase'}}>{card_label ?? topic_label}</div>}
    </div>
    <div style={{position: 'absolute', top: 94, left: 70, right: 70, height: 3, background: '#ffffff1c', borderRadius: 5, zIndex: 5,
      opacity: barOn ? 1 : 0}}>
      <div style={{width: `${progress}%`, height: '100%', background: `linear-gradient(90deg, ${BRAND_RED}, ${BRAND_YELLOW})`, borderRadius: 5}} />
    </div>
  </AbsoluteFill>;
};

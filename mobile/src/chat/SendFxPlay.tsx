// LoopVib Chat send effects, the players (owner 26 Dec; features.chatSendFx, OFF, each effect OFF until the admin switches it on).
// ONE list, lib/moodSet EFFECTS (37), in three groups: arrive (how the bubble comes in), play (what it does once it is there), hide (SendFxHide).
// Phone: React Native Animated on the native driver (transform and opacity only) with react-native-svg pictures. Web app (the same code in the
// browser): whole-bubble moves are CSS (CSS_FX, one data-lvfx value set only while it plays, SendFx.tsx); the pictures over or behind a bubble
// and the letter and word effects run on the same Animated code there (JS driver). Near-twins share code: heavy is slam's landing with a crack and
// a short shake of the whole chat; drum_roll ends with slam's landing and ripple's ring; ember is the old glow, warm, with sparks.
// Who may move is decided before anything here is drawn (SendFx.tsx: Reduce Motion, the admin's motion master and areas, "Less motion").
import React, { createContext, useContext } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path, Polyline } from 'react-native-svg';
import { vfs } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { isBig, type EffectId } from '../lib/moodSet';
import { useSendFxOn } from '../lib/moodGates';
import { fxWords, steady, type FxUnit, fromRight } from '../lib/sendFxRule';
import { MoodEmoji } from '../components/MoodEmoji';
import { HideVeil, useHideFx, useHushed } from './SendFxHide';

export type Play = EffectId | 'jump';
/** What the bubble around a text is playing now (SendFx provides it; FxText reads it). */
export const FxCtx = createContext<{ play: Play | null; v: Animated.Value; w: number } | null>(null);
export const EMBER = '#ff7a3d';
const I = (v: Animated.Value, a: number[], b: any[]) => v.interpolate({ inputRange: a, outputRange: b, extrapolate: 'clamp' });

/** Whole-bubble moves done by CSS on the web app (SendFx.tsx sets data-lvfx); every other effect runs on Animated there too. */
export const CSS_FX: ReadonlySet<Play> = new Set<Play>(['ember', 'blink', 'drift', 'slam', 'post', 'pop', 'shake', 'ripple', 'jump', 'paper_plane', 'origami', 'rubber_stamp', 'heavy', 'jelly', 'heartline', 'ink_drop']);
const EASE = 'cubic-bezier(.2,.9,.25,1)';
export const PLAY_CSS = `
@keyframes lvfxember{25%{box-shadow:0 0 40px 10px rgba(255,122,61,.75)}60%{box-shadow:0 0 22px 4px rgba(255,122,61,.4)}}
@keyframes lvfxplane{0%,50%{opacity:0;transform:scale(.12,.6)}62%{opacity:1}80%{transform:none}}
@keyframes lvfxorigami{0%{transform:scale(.25,.25)}25%{transform:scale(.5,.25)}50%{transform:scale(.5,.5)}75%{transform:scale(1,.5)}}
@keyframes lvfxstamp{0%,34%{opacity:0;transform:scale(1.1) rotate(-4deg)}45%{opacity:1;transform:scale(.95) rotate(-2deg)}60%{transform:none}}
@keyframes lvfxheavy{0%{transform:scale(2.2);opacity:0}12%{opacity:1}35%{transform:scale(.92)}50%{transform:scale(1.03)}65%{transform:none}}
@keyframes lvfxjelly{15%{transform:scale(1.14,.88)}35%{transform:scale(.9,1.1)}55%{transform:scale(1.06,.95)}75%{transform:scale(.97,1.02)}}
@keyframes lvfxheart{8%,58%{transform:scale(1.07)}16%,66%{transform:none}24%,74%{transform:scale(1.05)}36%,86%{transform:none}}
@keyframes lvfxink{0%,35%{opacity:0}60%{opacity:1}}
[data-lvfx="ember"]{animation:lvfxember 2.2s ease-out}
[data-lvfx="paper_plane"]{animation:lvfxplane 1.7s ${EASE}}
[data-lvfx="origami"]{animation:lvfxorigami 1.5s ease-in-out}
[data-lvfx="rubber_stamp"]{animation:lvfxstamp 1.1s ease-out}
[data-lvfx="heavy"]{animation:lvfxheavy .9s cubic-bezier(.3,1.4,.4,1)}
[data-lvfx="jelly"]{animation:lvfxjelly .9s ease-out}
[data-lvfx="heartline"]{animation:lvfxheart 2s ease-in-out}
[data-lvfx="ink_drop"]{animation:lvfxink 1.5s ease-out}
`;
export const EASING: Partial<Record<Play, (t: number) => number>> = {
  ember: Easing.out(Easing.quad), drift: Easing.bezier(0.2, 0.9, 0.25, 1), post: Easing.bezier(0.2, 0.9, 0.25, 1), slam: Easing.out(Easing.cubic),
  pop: Easing.bezier(0.3, 1.7, 0.4, 1), ripple: Easing.out(Easing.quad), paper_plane: Easing.inOut(Easing.quad), magnet: Easing.out(Easing.cubic),
};

// ---------------------------------------------------------------- the bubble itself (phone; and the web app for effects outside CSS_FX)
const SHAKE_AT = [0, 0.15, 0.3, 0.45, 0.6, 0.8, 1];
export function bubbleLook(p: Play, v: Animated.Value): { outer?: any; halo?: any; ring?: any } {
  const i = (a: number[], b: any[]) => I(v, a, b);
  switch (p) {
    case 'ember': return { halo: { opacity: i([0, 0.25, 0.6, 1], [0, 0.6, 0.3, 0]), transform: [{ scale: i([0, 0.25, 1], [0.96, 1.05, 1]) }] } };
    case 'blink': return { outer: { opacity: i([0, 0.5, 1, 1.5, 2, 2.5, 3], [1, 0.3, 1, 0.3, 1, 0.3, 1]) } };
    case 'drift': return { outer: { opacity: i([0, 1], [0, 1]), transform: [{ translateX: i([0, 1], [60, 0]) }, { translateY: i([0, 1], [26, 0]) }, { rotate: i([0, 1], ['7deg', '0deg']) }] } };
    case 'slam': return { outer: { opacity: i([0, 0.3, 1], [0, 1, 1]), transform: [{ scale: i([0, 0.6, 1], [2.6, 0.93, 1]) }] } };
    case 'post': return { outer: { opacity: i([0, 1], [0, 1]), transformOrigin: 'top', transform: [{ perspective: 600 }, { rotateX: i([0, 1], ['-85deg', '0deg']) }] } };
    case 'pop': return { outer: { opacity: i([0, 0.4], [0, 1]), transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.2, 1] }) }] } };
    case 'shake': case 'jump': return { outer: { transform: [{ translateX: i(SHAKE_AT, [0, -11, 9, -7, 5, -2, 0]) }, { rotate: i(SHAKE_AT, ['0deg', '-2deg', '2deg', '0deg', '0deg', '0deg', '0deg']) }] } };
    case 'ripple': return { ring: { opacity: i([0, 1, 1.001, 2], [0.9, 0, 0.9, 0]), transform: [{ scale: i([0, 1, 1.001, 2], [1, 1.5, 1, 1.5]) }] } };
    case 'paper_plane': return { outer: { opacity: i([0, 0.5, 0.62], [0, 0, 1]), transform: [{ scaleX: i([0.5, 0.8], [0.12, 1]) }, { scaleY: i([0.5, 0.66], [0.6, 1]) }] } };
    case 'origami': return { outer: { opacity: i([0, 0.08], [0, 1]), transform: [{ scaleX: i([0, 0.25, 0.5, 0.75], [0.25, 0.5, 0.5, 1]) }, { scaleY: i([0, 0.25, 0.5, 0.75, 1], [0.25, 0.25, 0.5, 0.5, 1]) }] } };
    case 'rubber_stamp': return { outer: { opacity: i([0, 0.34, 0.36], [0, 0, 1]), transform: [{ scale: i([0.34, 0.45, 0.6], [1.1, 0.95, 1]) }, { rotate: i([0.34, 0.6], ['-4deg', '0deg']) }] } };
    case 'heavy': return { outer: { opacity: i([0, 0.12], [0, 1]), transform: [{ scale: i([0, 0.35, 0.5, 0.65], [2.2, 0.92, 1.03, 1]) }] } };
    case 'jelly': { const a = [0, 0.15, 0.35, 0.55, 0.75, 1]; return { outer: { transform: [{ scaleX: i(a, [1, 1.14, 0.9, 1.06, 0.97, 1]) }, { scaleY: i(a, [1, 0.88, 1.1, 0.95, 1.02, 1]) }] } }; }
    case 'heartline': { const a = [0, 0.08, 0.16, 0.24, 0.36, 0.5, 0.58, 0.66, 0.74, 0.86]; return { outer: { transform: [{ scale: i(a, [1, 1.07, 1, 1.05, 1, 1, 1.07, 1, 1.05, 1]) }] } }; }
    case 'ink_drop': return { outer: { opacity: i([0, 0.35, 0.6], [0, 0, 1]) } };
    case 'stage_light': return { outer: { opacity: i([0, 0.15, 0.6], [1, 0.35, 1]) } };
    case 'drum_roll': return { outer: { opacity: i([0, 0.6, 0.62], [0, 0, 1]), transform: [{ scale: i([0.6, 0.72, 0.82], [1.8, 0.95, 1]) }] }, ring: { opacity: i([0, 0.6, 0.61, 0.9], [0, 0, 0.9, 0]), transform: [{ scale: i([0.6, 0.9], [1, 1.6]) }] } };
    default: return {};
  }
}

// ---------------------------------------------------------------- pictures over the bubble (never touchable, never read out)
const A = Animated.View;
function Dots({ v, w, h, n, colour, from }: { v: Animated.Value; w: number; h: number; n: number; colour: string; from: 'up' | 'right' }) {
  return <>{Array.from({ length: n }, (_, k) => {
    const up = from === 'up', a = (up ? 0.1 : 0) + steady(k + 40) * (up ? 0.5 : 0.4), x = up ? steady(k) * w : w + 6 + steady(k) * 24, y = up ? h * (0.2 + steady(k + 20) * 0.6) : steady(k + 7) * h;
    const mv = up ? { translateY: I(v, [a, a + 0.4], [0, -30 - steady(k + 60) * 30]) } : { translateX: I(v, [a, a + 0.5], [0, -(w * 0.6 + steady(k + 3) * w * 0.5)]) };
    return <A key={k} style={{ position: 'absolute', left: x, top: y, width: up ? 4 : 3, height: up ? 4 : 3, borderRadius: 2, backgroundColor: colour, opacity: I(v, [a, a + 0.08, a + 0.4], [0, 1, 0]), transform: [mv] }} />;
  })}</>;
}
export function FxOver({ p, v, w, h, accent }: { p: Play; v: Animated.Value; w: number; h: number; accent: string }) {
  const i = (a: number[], b: any[]) => I(v, a, b);
  const fill = StyleSheet.absoluteFill;
  let out: React.ReactNode = null;
  switch (p) {
    case 'ember': out = <Dots v={v} w={w} h={h} n={10} colour="#ffb347" from="up" />; break;
    case 'sand': out = <Dots v={v} w={w} h={h} n={12} colour="#d9a55b" from="right" />; break;
    case 'paper_plane': out = <A style={{ position: 'absolute', left: w / 2 - 17, top: h / 2 - 17, opacity: i([0, 0.05, 0.48, 0.58], [0, 1, 1, 0]), transform: [{ translateX: i([0, 0.5], [-w / 2 - 120, 0]) }, { translateY: i([0, 0.25, 0.5], [-90, -40, 0]) }, { rotate: i([0, 0.5], ['-25deg', '0deg']) }, { scale: i([0.4, 0.55], [1, 0.4]) }] }}>
      <Svg width={34} height={34} viewBox="0 0 24 24"><Path d="M2 11 22 3 15 21 11 13z" fill="#fff" stroke="#5aa9e6" strokeWidth={1.4} strokeLinejoin="round" /><Path d="M11 13 22 3" stroke="#5aa9e6" strokeWidth={1.2} /></Svg></A>; break;
    case 'origami': out = <A style={[fill, { opacity: i([0, 0.75, 1], [0.6, 0.6, 0]) }]}><View style={{ position: 'absolute', left: 0, right: 0, top: h / 2, height: 1, backgroundColor: 'rgba(0,0,0,.18)' }} /><View style={{ position: 'absolute', top: 0, bottom: 0, left: w / 2, width: 1, backgroundColor: 'rgba(0,0,0,.18)' }} /></A>; break;
    case 'rubber_stamp': out = <>
      <A style={{ position: 'absolute', top: -4, left: -4, right: -4, bottom: -4, borderRadius: 22, borderWidth: 2, borderColor: 'rgba(214,40,57,.55)', opacity: i([0, 0.34, 0.36, 0.9, 1], [0, 0, 1, 1, 0]), transform: [{ scale: i([0.34, 0.5], [1.08, 1]) }] }} />
      <A style={{ position: 'absolute', left: w / 2 - 28, top: h / 2 - 50, opacity: i([0, 0.08, 0.7, 0.85], [0, 1, 1, 0]), transform: [{ translateY: i([0, 0.3, 0.45, 0.8], [-110, 0, 0, -120]) }, { scale: i([0, 0.3], [1.5, 1]) }] }}>
        <Svg width={56} height={56} viewBox="0 0 56 56"><Path d="M22 4h12v22H22z" fill="#7a4b2a" /><Path d="M14 26h28l4 10H10z" fill="#a0522d" /><Path d="M8 36h40v8H8z" fill="#d62839" /></Svg></A></>; break;
    case 'zip_open': out = <>
      <A style={{ position: 'absolute', left: 0, top: 0, width: w, height: h / 2, backgroundColor: '#d8e0f5', borderTopLeftRadius: 18, borderTopRightRadius: 18, opacity: i([0.55, 1], [1, 0]), transform: [{ translateY: i([0.55, 1], [0, -h / 2 - 6]) }] }} />
      <A style={{ position: 'absolute', left: 0, top: h / 2, width: w, height: h / 2, backgroundColor: '#d8e0f5', borderBottomLeftRadius: 18, borderBottomRightRadius: 18, opacity: i([0.55, 1], [1, 0]), transform: [{ translateY: i([0.55, 1], [0, h / 2 + 6]) }] }} />
      <A style={{ position: 'absolute', left: 0, top: h / 2 - 4, width: w, height: 8, opacity: i([0.5, 0.6], [1, 0]) }}><Svg width={w} height={8} viewBox={`0 0 ${Math.max(1, w)} 8`}><Polyline points={Array.from({ length: Math.ceil(w / 6) + 1 }, (_, k) => `${k * 6},${k % 2 ? 1 : 7}`).join(' ')} stroke="#8a93a8" strokeWidth={1.5} fill="none" /></Svg></A>
      <A style={{ position: 'absolute', left: 0, top: h / 2 - 9, width: 14, height: 18, borderRadius: 4, backgroundColor: '#5b6478', opacity: i([0.55, 0.65], [1, 0]), transform: [{ translateX: i([0, 0.55], [0, Math.max(0, w - 14)]) }] }} /></>; break;
    case 'stage_light': { const D = Math.max(w, h) * 1.2 + 20, B = 260; out = <A style={{ position: 'absolute', left: w / 2 - D / 2 - B, top: h / 2 - D / 2 - B, width: D + 2 * B, height: D + 2 * B, borderRadius: D / 2 + B, borderWidth: B, borderColor: 'rgba(6,4,16,.82)', opacity: i([0, 0.12, 0.75, 1], [0, 1, 1, 0]), transform: [{ translateX: i([0, 0.15, 0.55], [-w * 0.6, -w * 0.6, 0]) }, { scale: i([0, 0.15, 0.55], [0.35, 0.35, 1]) }] }} />; break; }
    case 'lift_doors': out = <>
      <A style={{ position: 'absolute', left: 0, top: 0, width: w / 2, height: h, backgroundColor: '#cfc6b8', borderRightWidth: 1, borderColor: '#8d8578', borderTopLeftRadius: 18, borderBottomLeftRadius: 18, opacity: i([0.85, 1], [1, 0]), transform: [{ translateX: i([0.55, 0.95], [0, -w / 2]) }] }} />
      <A style={{ position: 'absolute', left: w / 2, top: 0, width: w / 2, height: h, backgroundColor: '#cfc6b8', borderLeftWidth: 1, borderColor: '#8d8578', borderTopRightRadius: 18, borderBottomRightRadius: 18, opacity: i([0.85, 1], [1, 0]), transform: [{ translateX: i([0.55, 0.95], [0, w / 2]) }] }} />
      <A style={{ position: 'absolute', top: -26, left: w / 2 - 20, width: 40, height: 22, borderRadius: 11, backgroundColor: '#2b2620', alignItems: 'center', justifyContent: 'center', opacity: i([0, 0.05, 0.85, 1], [0, 1, 1, 0]) }}>
        {['3', '2', '1', 'G'].map((f, k) => <A key={f} style={{ position: 'absolute', opacity: i([k * 0.137, k * 0.137 + 0.01, k * 0.137 + 0.13, k * 0.137 + 0.137], [0, 1, 1, k === 3 ? 1 : 0]) }}><Text style={{ color: '#ffb000', fontWeight: '800', fontSize: 13 }}>{f}</Text></A>)}
      </A></>; break;
    case 'heavy': out = <A style={[fill, { opacity: i([0, 0.34, 0.36, 0.85, 1], [0, 0, 1, 1, 0]) }]}><Svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none"><Polyline points="0,72 14,58 24,74 38,52 50,64 62,40 74,55 86,30 100,38" stroke="rgba(30,20,40,.55)" strokeWidth={1.6} fill="none" /><Polyline points="38,52 34,30 42,18" stroke="rgba(30,20,40,.4)" strokeWidth={1.2} fill="none" /></Svg></A>; break;
    case 'heartline': out = <A style={{ position: 'absolute', left: 0, top: h / 2 - 10, width: w, height: 20, transformOrigin: 'left', opacity: i([0, 0.05, 0.85, 1], [0, 0.9, 0.9, 0]), transform: [{ scaleX: i([0, 0.7], [0, 1]) }] }}><Svg width="100%" height="100%" viewBox="0 0 100 20" preserveAspectRatio="none"><Polyline points="0,10 30,10 36,2 42,18 48,10 62,10 68,4 72,16 76,10 100,10" stroke="#ff4f8b" strokeWidth={2} fill="none" /></Svg></A>; break;
    case 'ink_drop': { const D = Math.max(w, h) * 1.3; out = <>
      <A style={{ position: 'absolute', left: w / 2 - 5, top: -40, width: 10, height: 12, borderRadius: 6, backgroundColor: '#1f3b57', opacity: i([0, 0.05, 0.3, 0.32], [0, 1, 1, 0]), transform: [{ translateY: i([0, 0.3], [0, 40 + h / 2]) }] }} />
      <A style={{ position: 'absolute', left: w / 2 - D / 2, top: h / 2 - D / 2, width: D, height: D, borderRadius: D / 2, backgroundColor: '#1f3b57', opacity: i([0.3, 0.4, 0.7, 1], [0, 0.55, 0.35, 0]), transform: [{ scale: i([0.3, 0.65], [0, 1]) }] }} /></>; break; }
    case 'kite_tail': out = <A style={{ position: 'absolute', left: 0, top: -24, opacity: i([0, 0.06, 0.85, 1], [0, 1, 1, 0]), transform: [{ translateX: i([0, 0.7, 1], [-80, w + 10, w + 40]) }, { translateY: i([0, 0.35, 0.7, 1], [-10, -26, -14, -40]) }, { rotate: i([0, 0.5, 1], ['-12deg', '8deg', '-6deg']) }] }}>
      <Svg width={30} height={44} viewBox="0 0 30 44"><Path d="M15 1 29 15 15 29 1 15z" fill="#ff4f8b" stroke="#fff" strokeWidth={1.5} /><Path d="M15 1v28M1 15h28" stroke="#fff" strokeWidth={1} /><Path d="M15 29q-4 4 0 7t0 7" stroke="#ffd23f" strokeWidth={2} fill="none" /></Svg></A>; break;
    case 'drum_roll': out = <View style={[fill, { alignItems: 'center', justifyContent: 'center' }]}>
      {['3', '2', '1'].map((n, k) => { const a = k * 0.2; return <A key={n} style={{ position: 'absolute', opacity: i([a, a + 0.03, a + 0.17, a + 0.2], [0, 1, 1, 0]), transform: [{ scale: i([a, a + 0.2], [1.4, 0.8]) }] }}><Text style={{ fontSize: 34, fontWeight: '900', color: accent }}>{n}</Text></A>; })}
    </View>; break;
    default: out = null;
  }
  return out ? <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[fill, { zIndex: 3 }]}>{out}</View> : null;
}
/** Behind the bubble: rangoli_burst's powder pattern, bigger than the bubble so it blooms around its edges. */
export function FxUnder({ p, v, w, h }: { p: Play; v: Animated.Value; w: number; h: number }) {
  if (p !== 'rangoli_burst' || !w) return null;
  const S = Math.max(w, h) * 1.5;
  return <A pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', left: w / 2 - S / 2, top: h / 2 - S / 2, width: S, height: S, opacity: I(v, [0, 0.05, 0.6, 1], [0, 1, 0.8, 0]), transform: [{ scale: I(v, [0, 0.45], [0, 1]) }, { rotate: I(v, [0, 0.6], ['-40deg', '30deg']) }] }}>
    <Svg width="100%" height="100%" viewBox="0 0 100 100">
      {Array.from({ length: 8 }, (_, k) => <Path key={k} d="M50 50C44 36 46 22 50 12 54 22 56 36 50 50z" fill={k % 2 ? '#ffb000' : '#ff4fa3'} transform={`rotate(${k * 45} 50 50)`} />)}
      {Array.from({ length: 16 }, (_, k) => <Circle key={`d${k}`} cx={50 + 44 * Math.cos((k * Math.PI) / 8)} cy={50 + 44 * Math.sin((k * Math.PI) / 8)} r={2.2} fill="#2ec4b6" />)}
      <Circle cx={50} cy={50} r={7} fill="#ff6b35" />
    </Svg>
  </A>;
}

// ---------------------------------------------------------------- letters and words
const LETTER_FX = new Set<Play>(['popcorn', 'key_clack', 'magnet', 'crowd_wave', 'slot_spin', 'sand', 'sign_shop', 'domino']);
const WORD_FX = new Set<Play>(['sky_lanterns', 'kite_tail', 'word_train']);
export const isLetterFx = (p: Play | null | undefined): boolean => !!p && (LETTER_FX.has(p) || WORD_FX.has(p));
/** One unit's move: unit k of n, in word j of W. */
function unitLook(p: Play, v: Animated.Value, k: number, n: number, j: number, W: number, w: number): any {
  const r = steady(k), f = n > 1 ? k / (n - 1) : 0, fw = W > 1 ? j / (W - 1) : 0;
  const i = (a: number[], b: any[]) => I(v, a, b);
  switch (p) {
    case 'popcorn': { const a = r * 0.6; return { opacity: i([a, a + 0.08], [0, 1]), transform: [{ translateY: i([a, a + 0.2, a + 0.35], [16, -10, 0]) }, { scale: i([a, a + 0.2, a + 0.35], [0.2, 1.25, 1]) }] }; }
    case 'key_clack': { const a = f * 0.8; return { opacity: i([a, a + 0.01], [0, 1]), transform: [{ translateY: i([a, a + 0.12], [3, 0]) }, { scale: i([a, a + 0.12], [0.7, 1]) }] }; }
    case 'magnet': { const a = r * 0.15, dx = (r * 2 - 1) * 80, dy = (steady(k + 9) * 2 - 1) * 40; return { opacity: i([a, a + 0.5], [0.25, 1]), transform: [{ translateX: i([a, a + 0.5, a + 0.7], [dx, dx * 0.1, 0]) }, { translateY: i([a, a + 0.5, a + 0.7], [dy, dy * 0.1, 0]) }, { rotate: i([a, a + 0.7], [`${Math.round((r * 2 - 1) * 50)}deg`, '0deg']) }] }; }
    case 'crowd_wave': { const c = 0.1 + 0.35 * f, d = c + 0.45; return { transform: [{ translateY: i([c - 0.07, c, c + 0.07, d - 0.07, d, d + 0.07], [0, -9, 0, 0, -9, 0]) }] }; }
    case 'slot_spin': { const lock = 0.35 + 0.55 * f; return { opacity: i([0, lock], [0.5, 1]), transform: [{ perspective: 300 }, { rotateX: i([0, lock], ['720deg', '0deg']) }] }; }
    case 'sand': { const a = f * 0.6; return { opacity: i([a, a + 0.35], [0, 1]), transform: [{ translateX: i([a, a + 0.35], [22, 0]) }, { translateY: i([a, a + 0.35], [(r - 0.5) * 16, 0]) }, { scale: i([a, a + 0.35], [0.5, 1]) }] }; }
    case 'sign_shop': { const a = r * 0.4, b = a + 0.15, c = b + 0.15; return { opacity: i([0, a, a + 0.03, b, b + 0.03, c, c + 0.03], [0, 0, 1, 0.15, 1, 0.3, 1]) }; }
    case 'domino': { const a = f * 0.7; return { opacity: i([a, a + 0.05], [0, 1]), transformOrigin: 'bottom', transform: [{ perspective: 300 }, { rotateX: i([a, a + 0.25], ['-90deg', '0deg']) }] }; }
    case 'sky_lanterns': { const a = fw * 0.5; return { opacity: i([a, a + 0.15], [0, 1]), transform: [{ translateY: i([a, a + 0.35], [30, 0]) }] }; }
    case 'kite_tail': { const a = 0.15 + fw * 0.4; return { opacity: i([0, a], [0, 1]), transform: [{ translateX: i([0, a + 0.3], [-(160 + j * 20), 0]) }, { translateY: i([0, (a + 0.3) / 2, a + 0.3], [-14, 10, 0]) }] }; }
    case 'word_train': { const a = fw * 0.35; return { transform: [{ translateX: i([a, a + 0.45], [-((w || 300) + 60), 0]) }] }; }
    default: return null;
  }
}
function Lantern({ v, a }: { v: Animated.Value; a: number }) {
  return <A pointerEvents="none" style={{ position: 'absolute', top: -18, alignSelf: 'center', opacity: I(v, [a, a + 0.1, 0.8, 1], [0, 1, 1, 0]), transform: [{ translateY: I(v, [a, a + 0.35, 1], [0, 0, -50]) }] }}>
    <Svg width={12} height={16} viewBox="0 0 12 16"><Path d="M2 3h8l1 9H1z" fill="#ff9f43" /><Path d="M4 12h4v2H4z" fill="#8a4b10" /><Circle cx={6} cy={8} r={2} fill="#fff3c4" /></Svg>
  </A>;
}
export function Letters({ p, v, lines, ink, size, line, w }: { p: Play; v: Animated.Value; lines: FxUnit[][][]; ink: string; size: number; line: number; w: number }) {
  const n = lines.flat(2).length, W = lines.flat().length; let k = -1, j = -1;
  const txt = [{ color: ink, fontSize: size, lineHeight: line, fontWeight: '500' as const }, p === 'sign_shop' ? { color: '#ffe9fb', textShadowColor: '#ff4fd8', textShadowRadius: 8, textShadowOffset: { width: 0, height: 0 } } : null];
  const unitBox = p === 'domino' ? { backgroundColor: 'rgba(255,255,255,.22)', borderRadius: 3, marginHorizontal: 0.5 } : p === 'word_train' ? { borderWidth: 1.5, borderColor: ink, borderRadius: 6, paddingHorizontal: 3, marginBottom: 4 } : null;
  const dot = { width: 5, height: 5, borderRadius: 3, backgroundColor: ink };
  const right = fromRight(lines.flat(2).map(u => (u.tok ? '' : u.s)).join('')), row = right ? 'row-reverse' as const : 'row' as const;      // an Urdu line begins on the right
  return <View style={{ flexDirection: row, flexWrap: 'wrap', alignItems: 'flex-end' }}>
    {lines.map((l, li) => <React.Fragment key={li}>
      {li ? <View style={{ width: '100%', height: 0 }} /> : null}
      {l.map((wd, wi) => { j++; const jj = j; return <View key={wi} style={{ flexDirection: row, ...(right ? { marginLeft: size * 0.3 } : { marginRight: size * 0.3 }) }}>
        {wd.map((u, ui) => { k++; return <A key={ui} style={[unitBox, unitLook(p, v, k, n, jj, W, w)]}>
          {u.tok ? <MoodEmoji tok={u.s} size={size * 1.3} hidden /> : <Text style={txt}>{u.s}</Text>}
          {p === 'crowd_wave' ? <View style={[dot, { position: 'absolute', bottom: -5, alignSelf: 'center', opacity: 0.45 }]} /> : null}
          {p === 'word_train' ? <View style={{ position: 'absolute', bottom: -4, left: 3, right: 3, flexDirection: 'row', justifyContent: 'space-between' }}><View style={dot} /><View style={dot} /></View> : null}
          {p === 'sky_lanterns' ? <Lantern v={v} a={(W > 1 ? jj / (W - 1) : 0) * 0.5} /> : null}
        </A>; })}
      </View>; })}
    </React.Fragment>)}
  </View>;
}

/** A text message's words inside its bubble: hidden under a veil (hide group), played as letters or words while a letter effect plays, or as
 *  they always are. The real words stay underneath (kept for size, read out by screen readers) while the letters play over them. */
export function FxText({ fx, id, text, ink, scale = 1, mine = false, children }: { fx?: string | null; id: string; text: string; ink: string; scale?: number; mine?: boolean; children: React.ReactNode }) {
  const on = useSendFxOn('hush'); const now = useContext(FxCtx); const hide = useHideFx(fx); const hushed = useHushed(fx, id, mine);
  if (!on) return <>{children}</>;
  if (hushed) return <HideVeil fx={fx as EffectId} id={id} text={text} ink={ink}>{children}</HideVeil>;
  if (hide && mine) return <View>{children}<Text style={{ color: ink, opacity: 0.8, fontSize: vfs(11), marginTop: 2 }}>{$t('app.chat.SendFx.hidden_mine', 'Hidden until they open it')}</Text></View>;      // my own: the words, no veil
  const p = now?.play;
  if (!now || !p || !isLetterFx(p) || isBig(text)) return <>{children}</>;
  const lines = fxWords(text, WORD_FX.has(p) ? 'word' : 'letter');
  if (!lines) return <>{children}</>;
  return <View>
    <View style={{ opacity: 0 }}>{children}</View>
    <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={StyleSheet.absoluteFill}>
      <Letters p={p} v={now.v} lines={lines} ink={ink} size={vfs(15) * scale} line={21 * scale} w={now.w} />
    </View>
  </View>;
}

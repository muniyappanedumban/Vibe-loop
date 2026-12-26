// Effects engine on the phone (owner yes 26 Dec): every effect of the catalogue played natively with React Native Animated and the native
// driver (transform + opacity only; 3D = perspective, rotateX, rotateY). No new package. Shared parts other screens may use:
//   useEffectFor(placeKey)  what plays at a motion place now (null = today's movement)        EffectPlay  plays one effect around children
//   AdEffect                the advertiser's entrance + highlight on a delivered ad             effectPlay  the same for an effect id
// Rules: lib/effectsRules.ts. Movements: lib/effects/<group>.json, loaded the first time one plays (lib/effectsLoad.ts).
// Effects never hide words (an entrance ends fully shown, a loop never fades below half), never take a tap (pointerEvents none on every layer),
// and stop for the phone's Reduce Motion, plain mode, the person's choice, low-end and low-battery phones (useMotion + engineOn).
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Platform, StyleProp, View, ViewStyle } from 'react-native';
import { useMotion, useReduceMotion } from './motion';
import { useMyPicks } from './motionPick';
import { useSession } from './api';
import { useConfig } from './config';
import { lowEndNow } from './deviceClass';
import { fxShouldRun } from './fxRule';
import { C } from '../theme/tokens';
import { channel, effectPick, effectsOf, engineOn, familyOf, groupOf, pickKey, RN_PROP, safeAt, timing, TRANSFORM_ORDER, type Ask, type Def, type Pick } from './effectsRules';
import { familyDef } from './effectsLoad';
import type { MotionMod } from './motionRules';

const ND = true;
const WEB = Platform.OS === 'web';
export type Played = { pick: Pick; def: Def; ms: number; k: number; bezier: [number, number, number, number] | null; times: number };

function played(key: string, p: Pick | null, cfg: any, lowEnd: boolean): Played | null {
  if (!p) return null;
  const d = familyDef(p.family);
  if (!d || !safeAt(key, d, lowEnd, cfg?.motion?.heavyLowEnd === true)) return null;
  return { pick: p, def: d, ...timing(d, p) };
}
function useAsk(): Ask & { here: MotionMod } {
  const picks = useMyPicks(); const here: MotionMod = useSession(s => (s.module === 'chat' ? 'chat' : 'social'));
  return { picks, here, web: WEB };
}

/** What plays at this motion place now: null while the place may not move (useMotion: Reduce Motion, plain mode, admin, the person's choice,
 *  heavy on low-end) or while the engine, the side, the effect or its assignment is off. Then the caller plays today's movement. */
export function useEffectFor(key: string): Played | null {
  const moves = useMotion(key); const ask = useAsk();
  const sig = useConfig(s => (moves ? pickKey(effectPick(s.cfg, key, { ...ask, lowEnd: lowEndNow(s.cfg) })) : ''));   // a string: re-renders only when the answer changes
  return useMemo(() => {
    if (!sig) return null;
    const cfg = useConfig.getState().cfg; const lowEnd = lowEndNow(cfg);
    return played(key, effectPick(cfg, key, { ...ask, lowEnd }), cfg, lowEnd);
  }, [sig, key]);   // eslint-disable-line react-hooks/exhaustive-deps
}

/** One effect id (a named effect, a family or family~preset) as a play, for a part that has no motion place (side given). Null when not allowed. */
export function effectPlay(cfg: any, id: string, preset: string | undefined, side: Pick['side'], ask: Ask, placeKey = `${side}.effect`): Played | null {
  if (!engineOn(cfg, side, ask)) return null;
  const e = effectsOf(cfg);
  return played(placeKey, { id, family: familyOf(id), group: groupOf(id), preset: preset ?? 'base-mid-smooth', side,
    speed: typeof e.speed === 'number' ? Math.min(2, Math.max(0.5, e.speed)) : 1, strength: typeof e.strength === 'number' ? Math.min(2, Math.max(0.3, e.strength)) : 1 }, cfg, !!ask.lowEnd);
}

type PlayProps = { play: Played; trigger?: unknown; /** play when `trigger` changes, never on mount */ changesOnly?: boolean; active?: boolean; delay?: number;
  style?: StyleProp<ViewStyle>; children?: React.ReactNode };
/** Plays one effect around its children. Same element whether it moves or not, so children never restart. */
export function EffectPlay({ play, trigger, changesOnly = false, active = true, delay = 0, style, children }: PlayProps) {
  const { def } = play; const loop = def.play === 'loop';
  const v = useRef(new Animated.Value(0)).current; const seen = useRef<{ mounted: boolean; prev: unknown }>({ mounted: false, prev: trigger });
  const [run, setRun] = useState(def.play === 'in' && active && !changesOnly);
  useEffect(() => {
    const go = fxShouldRun(changesOnly, seen.current.mounted, seen.current.prev, trigger); seen.current = { mounted: true, prev: trigger };
    if (!active || !go) { setRun(false); return; }
    v.setValue(0); setRun(true);
    const one = Animated.timing(v, { toValue: 1, duration: play.ms, easing: play.bezier ? Easing.bezier(...play.bezier) : Easing.linear, useNativeDriver: ND });
    const body = play.times > 1 ? Animated.loop(one, { iterations: play.times }) : one;
    const a = delay > 0 ? Animated.sequence([Animated.delay(delay), body]) : body;
    a.start(({ finished }) => { if (finished) setRun(false); });      // at rest again: no transform left behind
    return () => a.stop();
  }, [trigger, active, play.ms, play.k, play.pick.id, play.pick.preset]);   // eslint-disable-line react-hooks/exhaustive-deps
  const moving = useMemo(() => {
    const t: any[] = def.d3 ? [{ perspective: 800 }] : [];
    for (const c of TRANSFORM_ORDER) {
      const k = def.n[c] ? c : def.n[c + '!'] ? c + '!' : null;
      if (k) t.push({ [RN_PROP[c]]: v.interpolate({ ...channel(k, def.n[k], play.k, loop), extrapolate: 'extend' }) });
    }
    return { ...(t.length ? { transform: t } : null), ...(def.n.o ? { opacity: v.interpolate({ ...channel('o', def.n.o, play.k, loop), extrapolate: 'clamp' }) } : null),
      ...(def.origin ? { transformOrigin: def.origin } : null) } as any;
  }, [def, play.k, loop, v]);
  return (
    <Animated.View style={[style, run ? moving : null]}>
      {children}
      {run && def.ov ? <Layer kind={def.ov} v={v} k={play.k} /> : null}
    </Animated.View>
  );
}

const ABS = { position: 'absolute' as const, left: 0, right: 0, top: 0, bottom: 0 };
const CONFETTI = ['#6b4eff', '#ff6b4a', '#ffb020', '#1fb67a', '#e5006e', '#5b6cff', '#ff6b4a', '#ffb020'];
/** The drawn layer of an effect (rings, sweeps, light, particles): on top, never taking a tap, faint enough to read through. */
function Layer({ kind, v, k }: { kind: string; v: Animated.Value; k: number }) {
  const [box, setBox] = useState({ w: 0, h: 0 }); const { w, h } = box;
  const lerp = (a: number[], b: (number | string)[]) => v.interpolate({ inputRange: a, outputRange: b as any, extrapolate: 'clamp' });
  let body: React.ReactNode = null;
  if (kind === 'ring') body = <Animated.View style={[ABS, { borderRadius: 999, borderWidth: 2, borderColor: C.violet, opacity: lerp([0, 1], [0.8, 0]), transform: [{ scale: lerp([0, 1], [1, 1 + 0.5 * k]) }] }]} />;
  else if (kind === 'halo') body = <Animated.View style={[ABS, { borderRadius: 14, borderWidth: 2, borderColor: C.violet, opacity: lerp([0, 0.5, 1], [0, 0.7, 0]) }]} />;
  else if (kind === 'tint') body = <Animated.View style={[ABS, { backgroundColor: '#ffffff', opacity: lerp([0, 0.5, 1], [0, 0.16, 0]) }]} />;
  else if (kind === 'grain') body = <Animated.View style={[ABS, { backgroundColor: '#000000', opacity: lerp([0, 0.5, 1], [0.03, 0.09, 0.03]) }]} />;
  else if (kind === 'scrub') body = <Animated.View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 3, backgroundColor: C.violet, transformOrigin: 'left', transform: [{ scaleX: lerp([0, 1], [0.04, 1]) }] }} />;
  else if (w > 0 && kind === 'bar') body = <Animated.View style={{ position: 'absolute', left: 0, bottom: 0, height: 3, width: w * 0.35, backgroundColor: C.violet, transform: [{ translateX: lerp([0, 1], [-w * 0.35, w]) }] }} />;
  else if (w > 0 && kind === 'sweep') body = <Animated.View style={{ position: 'absolute', top: -h * 0.2, bottom: -h * 0.2, width: w * 0.3, backgroundColor: 'rgba(255,255,255,0.32)', transform: [{ translateX: lerp([0, 0.3, 1], [-w * 0.5, -w * 0.5, w * 1.3]) }, { rotate: '20deg' }] }} />;
  else if (w > 0 && kind === 'scan') body = <Animated.View style={{ position: 'absolute', left: 0, right: 0, height: 10, backgroundColor: C.violet, opacity: 0.18, transform: [{ translateY: lerp([0, 1], [-10, h]) }] }} />;
  else if (w > 0 && kind === 'grid') body = [0, 1, 2, 3, 4, 5].map(i => <Animated.View key={i} style={{ position: 'absolute', top: 0, bottom: 0, left: (i * w) / 5, width: 1, backgroundColor: C.violet, opacity: 0.14, transform: [{ translateX: lerp([0, 1], [0, w / 5]) }] }} />);
  else if (w > 0 && kind === 'blob') { const s = Math.max(w, h) * 0.8; body = <Animated.View style={{ position: 'absolute', width: s, height: s, borderRadius: s / 2, backgroundColor: C.violet, opacity: 0.16, left: w * 0.1, top: -s * 0.3, transform: [{ translateX: lerp([0, 0.5, 1], [-w * 0.15, w * 0.25, -w * 0.15]) }, { scale: lerp([0, 0.5, 1], [1, 1.2, 1]) }] }} />; }
  else if (w > 0 && kind === 'dots') body = [0, 1, 2, 3, 4].map(i => { const a = i * 0.12; return <Animated.View key={i} style={{ position: 'absolute', bottom: 0, left: w * (0.12 + i * 0.18), width: 5, height: 5, borderRadius: 3, backgroundColor: CONFETTI[i],
    opacity: lerp([0, a, a + 0.2, Math.min(1, a + 0.55), 1], [0, 0, 0.9, 0, 0]), transform: [{ translateY: lerp([0, a, Math.min(1, a + 0.55), 1], [0, 0, -h * 1.1, -h * 1.1]) }] }} />; });
  else if (w > 0 && kind === 'confetti') body = CONFETTI.map((c, i) => { const a = (i % 4) * 0.08; return <Animated.View key={i} style={{ position: 'absolute', top: 0, left: w * (0.08 + i * 0.11), width: 6, height: 10, borderRadius: 2, backgroundColor: c,
    opacity: lerp([0, a, 1], [0, 1, 0]), transform: [{ translateY: lerp([0, a, 1], [-10, -10, h + 30]) }, { rotate: lerp([0, 1], ['0deg', `${300 + i * 20}deg`]) }] }} />; });
  return <View pointerEvents="none" style={[ABS, { overflow: kind === 'ring' || kind === 'halo' ? 'visible' : 'hidden' }]} onLayout={e => setBox({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}>{body}</View>;
}

type AdPart = { id: string; family?: string; preset?: string } | null | undefined;
/** The advertiser's entrance, then their highlight, on a delivered ad (adEffects, OFF). Only what the server sent, and only while this phone
 *  lets effects play on the Ads side; otherwise the picture as today. */
export function AdEffect({ fx, children }: { fx?: { entrance?: AdPart; highlight?: AdPart } | null; children: React.ReactNode }) {
  const still = useReduceMotion(); const ask = useAsk();
  const sig = useConfig(s => (fx && !still && s.cfg?.features?.adEffects === true && engineOn(s.cfg, 'ads', { ...ask, lowEnd: lowEndNow(s.cfg) }) ? `${fx.entrance?.id ?? ''}|${fx.highlight?.id ?? ''}` : ''));
  const [ent, hi] = useMemo(() => {
    if (!sig || !fx) return [null, null];
    const cfg = useConfig.getState().cfg; const a = { ...ask, lowEnd: lowEndNow(cfg) };
    const one = (p: AdPart) => (p?.id ? effectPlay(cfg, p.id, p.preset, 'ads', a, 'ads.delivered_ad') : null);
    return [one(fx.entrance), one(fx.highlight)];
  }, [sig]);   // eslint-disable-line react-hooks/exhaustive-deps
  const inner = hi ? <EffectPlay play={hi} delay={ent ? ent.ms : 0}>{children}</EffectPlay> : <>{children}</>;
  return ent ? <EffectPlay play={ent}>{inner}</EffectPlay> : inner;
}

import { vsp } from '../theme/tokens';
import { motionStyle } from '../theme/designMotion';
import { design } from '../theme/designs';
import { t as $t } from './config';
import { DUR, SPRING } from '../theme/motionTokens';
// #103 Motion kit — one place for the app's movement. Built on React Native Animated with the native driver (60 fps,
// no extra native module). Every helper respects the system "Reduce Motion" setting: when it is on, things appear
// instantly and nothing bounces, pulses or shimmers.
import React, { useEffect, useRef, useState } from 'react';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Modal, ModalProps, AccessibilityInfo, Animated, Easing, Image, Platform, Pressable, PressableProps, Text, TextStyle, useWindowDimensions, View, ViewStyle, StyleProp } from 'react-native';
import { Icon, type IconName } from '../components/Icon';
import { C } from '../theme/tokens';
import { CC } from '../chat/theme';
import { buzz, isPlain, isStill, onPlainChange } from './comfort';
import { useKeyboardLift } from './useKeyboardLift';
import { sheetRoom } from './sheetRoom';
import { WEB_COL } from './webDesk';

let reduce = false; let osReduce = false; const subs = new Set<(v: boolean) => void>();
// EM-04 #360 motion token: an admin can switch app animations off (motion.enabled=false); the device's Reduce Motion
// setting still always wins. Theme tokens are applied before the app loads, so reading them once here is enough.
const adminOff = () => { try { return require('../theme/applyTheme').TOKENS.social?.motion?.enabled === false; } catch { return false; } };
// Curated #048: the person's plain mode stops animations too.
const recount = () => { const v = osReduce || adminOff() || isPlain() || isStill();   // isStill: the person's Less motion (Appearance)
   if (v === reduce) return; reduce = v; subs.forEach(f => f(v)); };
recount(); onPlainChange(recount);
AccessibilityInfo.isReduceMotionEnabled?.().then(v => { osReduce = !!v; recount(); }).catch(() => {});
AccessibilityInfo.addEventListener?.('reduceMotionChanged', (v: boolean) => { osReduce = !!v; recount(); });
const here = (m: unknown) => (m === 'chat' ? 'chat' as const : 'social' as const);
export const reduceMotion = () => safeMode() || allStill(useConfig.getState().cfg, here(useSession.getState().module), myPicks(), reduce);   // L1776 safe mode: still
/** The one setting every motion helper reads (motionRules.allStill). */
export function useReduceMotion(): boolean {
  const phone = usePhoneStill(); const picks = useMyPicks(); const side = useSession(s => here(s.module));
  return useConfig(s => allStill(s.cfg, side, picks, phone));
}
/** R165: an animation that played before the per-place switches existed. Still when useReduceMotion says so, and ALSO when the admin
    turned its own place off (cfg.motion.places[key] === false). With no admin entry this is exactly useReduceMotion(): today's behaviour. */
export function useStillFor(key: string): boolean {
  const rm = useReduceMotion(); const off = useConfig(s => adminStill(s.cfg, key));
  return rm || off;
}
/** The phone's Reduce Motion, plain mode or the theme's switch alone: useMotion adds the rest per place, by the place's own side. */
function usePhoneStill() {
  const [v, setV] = useState(reduce);
  useEffect(() => { subs.add(setV); return () => { subs.delete(setV); }; }, []);
  return v;
}
/** A page over the page: there at once when motion is off. */
export function MoModal({ low, typed, ...p }: ModalProps & { children?: React.ReactNode; /** a sheet that fades in at the bottom instead of sliding up */ low?: boolean; /** a whole page over the page with a box to type in */ typed?: boolean }) {
  const rm = useReduceMotion(); const ins = useSafeAreaInsets(); const over = p.transparent === true;
  // owner 20 Dec: a sheet (slides up over the page, or stands there: `low`) keeps its last button above the phone's own buttons; the band under it wears the sheet's ground. So a sheet never adds that room itself.
  // 26 Dec: and every pop-up rises with the phone's keyboard (it lay over the password box and the button under it). A pop-up never does that itself.
  const sheet = over && (low === true || p.animationType === 'slide'); const up = useKeyboardLift((over || typed === true) && p.visible !== false, !rm); const room = up || (sheet ? ins.bottom : 0);
  const at = sheetRoom(over ? p.children : null, useWindowDimensions().width, Platform.OS === 'web' ? WEB_COL : undefined);      // tablets and computers: a sheet keeps a readable width
  return <Modal {...p} animationType={rm ? 'none' : p.animationType ?? 'none'}>{over || typed ? <View style={{ flex: 1, paddingBottom: room }}>{over ? at.kids : p.children}{room > 0 ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: room, backgroundColor: over && !sheet ? 'rgba(0,0,0,.5)' : at.ground ?? C.bg }}>{sheet && at.width ? <View style={{ flex: 1, width: at.width, alignSelf: 'center', backgroundColor: C.bg }} /> : null}</View> : null}</View> : p.children}</Modal>;
}
const ND = true;  // native driver for transform / opacity

/** Tappable with a springy press (scale 0.96) — use for cards, tiles and big buttons. One element, so layout styles
 *  (flex, margins, width) behave exactly like a plain Pressable. */
const APressable = Animated.createAnimatedComponent(Pressable);
export function PressScale({ children, style, scaleTo = 0.96, dim = false, ...p }: Omit<PressableProps, 'style'> & { style?: StyleProp<ViewStyle>; scaleTo?: number; /** also fade a little while pressed (a motion place decides) */ dim?: boolean; children?: React.ReactNode }) {
  const s = useRef(new Animated.Value(1)).current; const rm = useReduceMotion();
  const to = (v: number) => { if (rm) return; Animated.spring(s, { toValue: v, useNativeDriver: ND, speed: SPRING.press.speed, bounciness: v === 1 ? SPRING.press.bounciness : 0 }).start(); };
  return (
    <APressable {...p} onPressIn={(e: any) => { to(scaleTo); p.onPressIn?.(e); }} onPressOut={(e: any) => { to(1); p.onPressOut?.(e); }} onPress={p.onPress ? (e: any) => { buzz(); p.onPress?.(e); } : undefined} style={[style as any, { transform: [{ scale: s }] }, dim ? { opacity: s.interpolate({ inputRange: [scaleTo, 1], outputRange: [0.7, 1], extrapolate: 'clamp' }) } : null]}>
      {children}
    </APressable>
  );
}

/** Mount animation: fade + rise. `index` staggers list items (capped so long lists don't wait). */
export function FadeInUp({ children, index = 0, delay = 0, distance = 14, style }: { children: React.ReactNode; index?: number; delay?: number; distance?: number; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(rm ? 1 : 0)).current;
  useEffect(() => { if (rm) { v.setValue(1); return; } Animated.timing(v, { toValue: 1, duration: DUR.base, delay: delay + Math.min(index, 8) * 45, easing: Easing.out(Easing.cubic), useNativeDriver: ND }).start(); }, []);
  return <Animated.View style={[style, { opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [distance, 0] }) }] }]}>{children}</Animated.View>;
}

/** Number that counts up to `value` (formats with `format`). Instant under Reduce Motion. */
export function CountUp({ value, format = (n: number) => String(Math.round(n)), duration = 900, style, fit }: { value: number; format?: (n: number) => string; duration?: number; style?: StyleProp<TextStyle>; fit?: boolean }) {
  const rm = useReduceMotion(); const [n, setN] = useState(rm ? value : 0); const from = useRef(0);
  useEffect(() => {
    if (rm || !Number.isFinite(value)) { setN(value); from.current = value; return; }
    const a = new Animated.Value(from.current); const id = a.addListener(({ value: x }) => setN(x));
    Animated.timing(a, { toValue: value, duration, easing: Easing.out(Easing.cubic), useNativeDriver: false }).start(() => { from.current = value; });
    return () => { a.removeListener(id); a.stopAnimation(); };
  }, [value, rm]);
  return <Text style={style} {...(fit ? { numberOfLines: 1, adjustsFontSizeToFit: true } : null)}>{format(n)}</Text>;
}

/** Skeleton block with a soft pulse — use instead of spinners while content loads. */
export function Skeleton({ w = '100%', h = 16, r = 10, hush, style }: { /** Hush's own colours: the two sides can be light and dark apart */ hush?: boolean; w?: number | `${number}%`; h?: number; r?: number; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(0.55)).current;
  useEffect(() => { if (rm) return; const loop = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 1, duration: DUR.gentle, useNativeDriver: ND }), Animated.timing(v, { toValue: 0.55, duration: DUR.gentle, useNativeDriver: ND })]), { iterations: 8 }); loop.start(); return () => loop.stop(); }, [rm]);   // owner 20 Dec: a few beats, never endless (battery, and the phone can rest)
  return <Animated.View accessibilityLabel={$t("app.lib.motion.loading", "Loading")} style={[{ width: w as any, height: h, borderRadius: r, backgroundColor: hush ? CC.line : C.line, opacity: v }, style]} />;
}
/** A card-shaped skeleton for feeds and lists. */
export function SkeletonCard({ media = true, hush }: { media?: boolean; hush?: boolean }) {
  return (
    <View style={{ backgroundColor: hush ? CC.surface : C.surface, borderRadius: 22, padding: vsp(14), marginBottom: 14, gap: 10 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Skeleton w={40} h={40} r={20} hush={hush} /><View style={{ flex: 1, gap: 6 }}><Skeleton w="50%" h={12} hush={hush} /><Skeleton w="30%" h={10} hush={hush} /></View></View>
      {media ? <Skeleton h={220} r={18} hush={hush} /> : null}
      <Skeleton w="80%" h={12} hush={hush} />
    </View>
  );
}

/** Gentle repeating pulse (e.g. an unseen story ring). */
export function Pulse({ children, active = true, style }: { children: React.ReactNode; active?: boolean; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (rm || !active) { v.setValue(1); return; } const loop = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 1.05, duration: DUR.long, easing: Easing.inOut(Easing.quad), useNativeDriver: ND }), Animated.timing(v, { toValue: 1, duration: DUR.long, easing: Easing.inOut(Easing.quad), useNativeDriver: ND })]), { iterations: 3 }); loop.start(); return () => loop.stop(); }, [rm, active]);
  return <Animated.View style={[style, { transform: [{ scale: v }] }]}>{children}</Animated.View>;
}

/** Springs in when `on` becomes true (dock tabs, badges, chips). */
export function PopIn({ on = true, children, style }: { on?: boolean; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(on ? 1 : 0.6)).current;
  useEffect(() => { if (!on) { v.setValue(0.6); return; } if (rm) { v.setValue(1); return; } v.setValue(0.6); Animated.spring(v, { toValue: 1, useNativeDriver: ND, speed: 14, bounciness: 12 }).start(); }, [on, rm]);
  return <Animated.View style={[style, { transform: [{ scale: v }] }]}>{children}</Animated.View>;
}

/** One-off celebration: a burst of our own icons that rises and fades (first Drop, wins, milestones). R135: no emojis. */
const PARTY: [IconName, string][] = [['trophy', '#E0A100'], ['star', '#E5006E'], ['spark', '#5B6CFF'], ['heart', '#E5484D'], ['gift', '#30A46C']];
export function Celebrate({ show, onDone }: { show: boolean; onDone?: () => void }) {
  const rm = useReduceMotion(); const shapeArt = useMotionArt('admin.confetti_shapes'); const shapeOn = useMotion('admin.confetti_shapes'); const shape = shapeOn ? shapeArt : null; const parts = useRef(Array.from({ length: 10 }, () => new Animated.Value(0))).current;
  useEffect(() => {
    if (!show) return;
    if (rm) { const t = setTimeout(() => onDone?.(), 600); return () => clearTimeout(t); }
    parts.forEach(p => p.setValue(0));
    Animated.stagger(40, parts.map(p => Animated.timing(p, { toValue: 1, duration: DUR.longer, easing: Easing.out(Easing.quad), useNativeDriver: ND }))).start(() => onDone?.());
  }, [show]);
  if (!show) return null;
  return (
    <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' }}>
      {rm ? <Icon name={PARTY[0][0]} color={PARTY[0][1]} size={48} /> : parts.map((p, i) => {
        const x = (i - 4.5) * 22; return (
          <Animated.View key={i} style={{ position: 'absolute', opacity: p.interpolate({ inputRange: [0, 0.7, 1], outputRange: [1, 1, 0] }),
            transform: [{ translateX: p.interpolate({ inputRange: [0, 1], outputRange: [0, x * 1.6] }) }, { translateY: p.interpolate({ inputRange: [0, 1], outputRange: [20, -160 - (i % 3) * 40] }) }, { scale: p.interpolate({ inputRange: [0, 0.2, 1], outputRange: [0.4, 1.2, 0.9] }) }] }}>{shape ? <Image source={{ uri: artUri(shape.url) }} style={{ width: 28, height: 28 }} /> : <Icon name={PARTY[i % PARTY.length][0]} color={PARTY[i % PARTY.length][1]} size={30} />}</Animated.View>); })}
    </View>
  );
}

/** List loading placeholder (owner 1 Dec design pass): rows shaped like the list that is coming, instead of a spinner.
 *  Announced once to screen readers; shimmer follows Reduce Motion through Skeleton. */
export function ListSkeleton({ rows = 4, label = 'Loading', hush }: { rows?: number; label?: string; hush?: boolean }) {
  return <View accessible accessibilityRole="progressbar" accessibilityLabel={label} style={{ marginTop: 8 }}>
    {Array.from({ length: Math.min(8, rows) }).map((_, i) => <SkeletonCard key={i} media={false} hush={hush} />)}
  </View>;
}

// ---------------- 266-place switches (owner approved 28 Nov 2026; .coord/MOTION_CATALOGUE_266.json) ----------------
// Every animated place asks useMotion('<key>'). It is false when: the admin master switch is off
// (Theme Studio → theme.<social|chat>.motion.enabled), the place's area or the place itself is switched off
// (config `motion`), or the phone's Reduce Motion is on. Unknown keys are off (typos never animate).
import CATALOGUE from './motionCatalogue.json';
import { placeAllowed, type Row } from './motionAllow';
import { lowEndNow } from './deviceClass';
import { allStill, type MotionPicks } from './motionRules';
import { useSession } from './api';
const ROWS: Record<string, Row> = Object.fromEntries((CATALOGUE as Row[]).map(r => [r.key, r]));
export function motionAllowed(cfg: any, key: string, reduced: boolean, picks?: MotionPicks): boolean { return placeAllowed(ROWS[key], cfg, key, reduced, picks, lowEndNow(cfg)); }
import { useConfig } from './config';
import { myPicks, useMyPicks } from './motionPick';
import { adminStill } from './motionAllow';
import { safeMode } from './recovery';
export function useMotion(key: string): boolean {
  const rm = usePhoneStill(); const picks = useMyPicks();
  return useConfig(s => motionAllowed(s.cfg, key, rm, picks));   // a boolean selector: a bubble re-renders only when ITS answer changes
}
/** Admin artwork for a slot (GET /motion/assets, cached for the session). null → use the built-in art. */
let assets: Record<string, { url: string; alt: string }> | null = null; let loading: Promise<void> | null = null; const aSubs = new Set<() => void>();
export function useMotionArt(key: string): { url: string; alt: string } | null {
  const [, tick] = useState(0);
  useEffect(() => {
    const f = () => tick(x => x + 1); aSubs.add(f);
    if (!assets && !loading) {
      const { call } = require('./api');
      loading = call('GET', '/motion/assets').then((a: any) => { assets = a ?? {}; }).catch(() => { assets = {}; }).finally(() => aSubs.forEach(g => g()));
    }
    return () => { aSubs.delete(f); };
  }, []);
  return assets?.[key] ?? null;
}

// ---------------- Place effects (vibeloop4 lane, vlq #360) ----------------
// One small effect wrapper for one-shot / looping place motions. The caller passes `on` from a LITERAL
// useMotion('<key>') so the key checker sees every key. `trigger` replays one-shot effects when it changes.
export type FxKind = 'pop' | 'rise' | 'drop' | 'wobble' | 'sway' | 'nudge' | 'spin' | 'float' | 'stamp' | 'slide' | 'shimmer' | 'fan';
/** changesOnly: animate when `trigger` changes after the first render, never on mount (a pop means "this just changed",
 *  not "this exists": opening a chat or scrolling older messages in must not pop every reaction/star/tick). Pure, tested. */
export { fxShouldRun } from './fxRule';
import { fxShouldRun } from './fxRule';
export function Fx({ on, kind, trigger, loop, changesOnly = false, children, style }: { on: boolean; kind: FxKind; trigger?: unknown; loop?: boolean; changesOnly?: boolean; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const v = useRef(new Animated.Value(on && !changesOnly ? 0 : 1)).current; const seen = useRef<{ mounted: boolean; prev: unknown }>({ mounted: false, prev: trigger });
  const looping = loop ?? (kind === 'sway' || kind === 'float' || kind === 'nudge');
  const ms = motionStyle(design());   // R110: how this design draws the motion (no design = today's)
  useEffect(() => {
    const run_ = fxShouldRun(changesOnly, seen.current.mounted, seen.current.prev, trigger); seen.current = { mounted: true, prev: trigger };
    if (!on || !run_) { v.setValue(1); return; }
    v.setValue(0);
    const run = kind === 'pop' || kind === 'stamp' ? Animated.spring(v, { toValue: 1, useNativeDriver: ND, speed: ms.speed, bounciness: kind === 'stamp' ? Math.min(6, ms.bounce) : ms.bounce })
      : Animated.timing(v, { toValue: 1, duration: looping ? DUR.story : kind === 'wobble' ? DUR.wobble : ms.ms ?? DUR.base, easing: looping ? Easing.inOut(Easing.sin) : Easing.out(Easing.cubic), useNativeDriver: ND });
    if (looping) { const l = Animated.loop(Animated.sequence([run, Animated.timing(v, { toValue: 0, duration: DUR.story, easing: Easing.inOut(Easing.sin), useNativeDriver: ND })]), { iterations: 3 }); l.start(); return () => l.stop(); }
    run.start();
  }, [on, trigger]);
  // Same element type when off: switching View ↔ Animated.View would unmount the children (videos restart, inputs lose focus).
  if (!on) return <Animated.View style={style}>{children}</Animated.View>;
  const t: any[] = []; let opacity: any = 1;
  switch (kind) {
    case 'pop': t.push({ scale: v.interpolate({ inputRange: [0, 1], outputRange: [ms.popFrom, 1] }) }); break;
    case 'stamp': t.push({ scale: v.interpolate({ inputRange: [0, 1], outputRange: [1.6, 1] }) }); opacity = v; break;
    case 'rise': t.push(ms.depth ? { scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.96, 1] }) } : { translateY: v.interpolate({ inputRange: [0, 1], outputRange: [ms.rise, 0] }) }); opacity = v; break;
    case 'drop': t.push({ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [-24, 0] }) }); opacity = v; break;
    case 'slide': t.push(ms.depth ? { scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.96, 1] }) } : { translateX: v.interpolate({ inputRange: [0, 1], outputRange: [ms.slide, 0] }) }); opacity = v; break;
    case 'wobble': t.push({ translateX: v.interpolate({ inputRange: [0, 0.25, 0.5, 0.75, 1], outputRange: [0, -6, 5, -3, 0] }) }); break;
    case 'sway': t.push({ rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['-8deg', '8deg'] }) }); break;
    case 'nudge': t.push({ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, -6] }) }); break;
    case 'float': t.push({ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, -8] }) }); break;
    case 'spin': t.push({ rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['-180deg', '0deg'] }) }); break;
    case 'fan': t.push({ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [-12, 0] }) }); opacity = v; break;
    case 'shimmer': opacity = v.interpolate({ inputRange: [0, 0.5, 1], outputRange: [1, 0.45, 1] }); break;
  }
  return <Animated.View style={[style, { opacity, transform: t }]}>{children}</Animated.View>;
}

export function artUri(url: string): string {
  if (/^https?:/.test(url)) return url;
  const { useSession } = require('./api'); return useSession.getState().apiUrl.replace(/\/+$/, '') + url;
}

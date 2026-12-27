// Choosing a look from the one list of 26 Dec (features.trueFilters, OFF): small live pictures of your own photo, groups, strength, and a swipe on the photo
// itself. The same in Create, the photo editor, both cameras and Studio. The admin says which looks are there (GET /filters); without a connection the phone's own list is used.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Image, PanResponder, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { useEngineValues } from '../lib/socialEngines';
import { GONE, LOOK_CATS, OFFERED, startsOff, forKind, letGo, newLook, swiped } from '../lib/newLooks';
import { reduceMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { useEngineRun } from '../lib/engineRun';
import { C, S, vfs } from '../theme/tokens';
import { Icon } from './Icon';
import { LensOverlay, Media } from './Lens';
import { SlideBar } from './SlideBar';
import { useTrueLooks } from './TrueLook';
import { ArtItem, ArtSheet, howFor } from './ArtSheet';
import { How, Pic, artTiles, madeOf } from '../lib/artStage';
import { ARTS, ART_GROUPS, artOf } from '../lib/photoArt';
import { LOOK_SAMPLE } from '../lib/looksSample';

export type LookItem = { key: string; name: string; cat: string; locked: boolean; /** one of the 30 photo filters: it makes a new photo */ art?: boolean; /** where it starts, set by the admin */ amt?: number; v?: number };
const OWN: LookItem[] = [...OFFERED.map(l => ({ key: l.id, name: l.name, cat: l.cat, locked: false })), ...ARTS.filter(a => !startsOff(a.group)).map(a => ({ key: a.id, name: a.name, cat: a.group as string, locked: false, art: true }))];
let kept: { at: number; by: Record<string, LookItem[]> } = { at: 0, by: {} };
useConfig.subscribe((a, b) => { if (a.cfg !== b.cfg) kept = { at: 0, by: {} }; });      // the admin changed something, or another person signed in
/** Everything on the one list this person may use, in the admin's order, Original first. */
function useAll(kind: 'photo' | 'video'): LookItem[] {
  const on = useTrueLooks(); const [list, setList] = useState<LookItem[]>(kept.by[kind] ?? OWN);
  useEffect(() => { if (!on || !online()) return; if (kept.by[kind] && Date.now() - kept.at < 120000) { setList(kept.by[kind]); return; } let live = true;
    call<any>('GET', `/filters?kind=${kind}&set=new`).then(r => { const hid = new Set<string>(r?.hidden ?? []); const l = (r?.items ?? []).filter((x: any) => (newLook(x.id, false) || artOf(x.id)) && !hid.has(x.id) && !GONE.includes(x.cat)).map((x: any) => ({ key: x.id, name: x.name, cat: x.cat, locked: !!x.locked, art: !!artOf(x.id), amt: x.amt, v: x.v }));
      const all = [OWN[0], ...l]; kept = { at: Date.now(), by: { ...kept.by, [kind]: all } }; if (live) setList(all); }).catch(() => {}); return () => { live = false; }; }, [on, kind]);
  return list;
}
/** The colour looks: drawn over the photo or video, nothing is made. */
export function useLookList(kind: 'photo' | 'video'): LookItem[] {
  const list = useAll(kind); return useMemo(() => list.filter(x => { if (x.art) return false; const l = newLook(x.key, false); return !l || forKind(l, kind); }), [list, kind]);
}
/** The 30 photo filters (features.artFilters, OFF). */
export function useArtList(): LookItem[] {
  const art = useConfig(c => (c.cfg.features as any)?.artFilters === true), looks = useTrueLooks(), on = art && looks; const list = useAll('photo'); return useMemo(() => (on ? list.filter(x => x.art) : []), [on, list]);
}
/** Your photo with each of these filters, small. Null until they are drawn. */
function useTiles(pic: Pic | null, ids: string[]) {
  const [t, setT] = useState<{ of: string; at: Record<string, number>; uri: string; cols: number; rows: number } | null>(null); const of = `${pic?.uri}|${ids.join()}`;
  useEffect(() => { if (!pic || !ids.length) return; let on = true; const w = setTimeout(() => { artTiles(pic, ids, () => on).then(r => { if (on && r) setT({ of, uri: r.uri, cols: r.cols, rows: r.rows, at: Object.fromEntries(ids.map((k, i) => [k, i])) }); }).catch(() => {}); }, 120); return () => { on = false; clearTimeout(w); }; }, [of]);   // eslint-disable-line react-hooks/exhaustive-deps
  return t && t.of.startsWith(`${pic?.uri}|`) ? t : null;
}
const LABELS = (): Record<string, string> => ({ Everyday: $t('app.components.LookPicker.everyday', 'Everyday'), Warm: $t('app.components.LookPicker.warm', 'Warm'), Cool: $t('app.components.LookPicker.cool', 'Cool'), Film: $t('app.components.LookPicker.film', 'Film'),
  Mono: $t('app.components.LookPicker.mono', 'Black and white'), Night: $t('app.components.LookPicker.night', 'Night'), Festival: $t('app.components.LookPicker.festival', 'Festival'), Food: $t('app.components.LookPicker.food', 'Food'),
  Travel: $t('app.components.LookPicker.travel', 'Travel'), Studio: $t('app.components.LookPicker.studio', 'Studio'), Cinema: $t('app.components.LookPicker.cinema', 'Cinema'), Effects: $t('app.components.LookPicker.effects', 'Effects'),
  Modern: $t('app.components.LookPicker.modern', 'Modern'), Light: $t('app.components.LookPicker.light', 'Light'), 'Film and print': $t('app.components.LookPicker.print', 'Film and print'), 'Drawn by hand': $t('app.components.LookPicker.drawn', 'Drawn by hand'), 'Bent worlds': $t('app.components.LookPicker.bent', 'Bent worlds') });

export function LookPicker({ uri, hue = 220, kind = 'photo', value, onPick, strength, onStrength, dark, only, art }: { /** your photo; without it one small sample picture shows the look */ uri?: string | null; hue?: number; kind?: 'photo' | 'video'; value: string; onPick: (key: string, amt?: number) => void;
  /** 0.2 to 1 */ strength?: number; onStrength?: (n: number) => void; dark?: boolean; only?: (key: string) => boolean;
  /** A photo on this phone: shows the 30 photo filters too. onMade gets the new photo, or your own one back. */ art?: { uri: string; w?: number; h?: number; onMade: (p: Pic) => void } | null }) {
  const looks = useLookList(kind); const arts = useArtList(); const L = LABELS(); const base = value.split('@')[0] || 'none'; const ink = dark ? '#fff' : C.ink;
  // the 30 photo filters always start from your own photo, also when the one on the page is already made with one of them
  const made = madeOf(art?.uri); const here = !!art && kind === 'photo' && arts.length > 0 && !/^https?:/.test(art.uri); const [size, setSize] = useState<{ uri: string; w: number; h: number } | null>(null);
  useEffect(() => { if (here && !made && !(art!.w && art!.h)) Image.getSize(art!.uri, (w, h) => setSize({ uri: art!.uri, w, h }), () => {}); }, [here, art?.uri]);   // eslint-disable-line react-hooks/exhaustive-deps
  const from: Pic | null = !here ? null : made ? made.from : art!.w && art!.h ? { uri: art!.uri, w: art!.w, h: art!.h } : size?.uri === art!.uri ? size : null;
  const list = [...(only ? looks.filter(x => only(x.key)) : looks), ...(from ? arts : [])]; const cats = [...(from ? ART_GROUPS : []), ...LOOK_CATS].filter(c => list.some(x => x.cat === c)); const [cat, setCat] = useState<string | null>(null); const [open, setOpen] = useState<How | null>(null);
  const [said, setSaid] = useState(false); const sayT = useRef<ReturnType<typeof setTimeout> | null>(null); useEffect(() => () => { if (sayT.current) clearTimeout(sayT.current); }, []);   // a locked look says why, instead of a tap that does nothing
  const shown = cat ? list.filter(x => x.cat === cat || x.key === 'none') : [...list.filter(x => x.key === 'none'), ...list.filter(x => x.art), ...list.filter(x => !x.art && x.key !== 'none')];
  const tiles = useTiles(from, shown.filter(x => x.art).map(x => x.key)); const ref = useRef<any>(null);
  useEffect(() => { const i = shown.findIndex(x => x.key === base); if (i > 2) ref.current?.scrollTo({ x: (i - 2) * 74, animated: !reduceMotion() }); }, [base]);      // a swipe on the photo moves the row along
  const isOn = (x: LookItem) => x.art ? made?.how.id === x.key : x.key === 'none' ? base === 'none' && !made : x.key === base;
  const tap = (x: LookItem) => { if (x.locked) { setSaid(true); if (sayT.current) clearTimeout(sayT.current); sayT.current = setTimeout(() => setSaid(false), 3500); return; } if (x.art) return setOpen(made?.how.id === x.key ? made.how : howFor(x)); if (x.key === 'none' && made) art!.onMade(made.from); onPick(x.key, x.amt); };
  return <View style={{ gap: S.xs }}>
    <ScrollView horizontal accessibilityRole="tablist" showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md, paddingHorizontal: dark ? S.lg : 0 }}>
      {[null, ...cats].map(c => <Pressable key={c ?? 'all'} onPress={() => { setCat(c); ref.current?.scrollTo({ x: 0, animated: false }); }} accessibilityRole="tab" accessibilityState={{ selected: cat === c }} style={{ minHeight: 44, justifyContent: 'center' }}>
        <Text style={{ color: ink, ...(dark ? shade : null), opacity: cat === c ? 1 : dark ? 0.85 : 0.65, fontWeight: cat === c ? '800' : '600', fontSize: vfs(13) }}>{c ? L[c] : $t('app.components.LookPicker.all', 'All')}</Text></Pressable>)}
    </ScrollView>
    <ScrollView ref={ref} horizontal style={{ direction: 'ltr' }} showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingHorizontal: dark ? S.lg : 0 }}>
      {shown.map(x => { const on = isOn(x); const n = x.art ? tiles?.at[x.key] : undefined; return <Pressable key={x.key} onPress={() => tap(x)} accessibilityRole="radio" accessibilityState={{ checked: on, disabled: x.locked }} accessibilityLabel={x.locked ? `${x.name}, ${$t('app.components.LookPicker.locked', 'locked')}` : x.name} accessibilityHint={x.art ? artOf(x.key)?.does : undefined} style={{ width: 66, alignItems: 'center', opacity: x.locked ? 0.55 : 1 }}>
        <View style={{ width: 64, height: 80, borderRadius: 14, overflow: 'hidden', borderWidth: 2, borderColor: on ? (dark ? '#fff' : C.violet) : 'transparent' }}>
          {n !== undefined && tiles ? <Image source={{ uri: tiles.uri }} accessible={false} style={{ position: 'absolute', width: 60 * tiles.cols, height: 76 * tiles.rows, left: -60 * (n % tiles.cols), top: -76 * Math.floor(n / tiles.cols) }} resizeMode="stretch" /> : <Media uri={x.art ? from?.uri : uri || LOOK_SAMPLE} hue={hue} lens={x.art ? 'none' : x.key} h={76} radius={12} city="CITY" />}
          {x.locked ? <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><Icon name="lock" size={16} color="#fff" /></View> : null}</View>
        <Text style={{ color: ink, ...(dark ? shade : null), opacity: on ? 1 : dark ? 0.9 : 0.75, fontSize: vfs(11), fontWeight: on ? '800' : '500', marginTop: S.xs }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.name}</Text></Pressable>; })}
    </ScrollView>
    {said ? <Text accessibilityLiveRegion="polite" style={{ color: ink, opacity: 0.85, fontSize: vfs(12), paddingHorizontal: dark ? S.lg : 0 }}>{$t('app.components.LookPicker.locked_why', 'This look isn’t open for you yet.')}</Text> : null}
    {onStrength && base !== 'none' ? <View style={{ paddingHorizontal: dark ? S.lg : 0 }}><SlideBar dark={dark} label={$t('app.components.LookPicker.strength', 'Strength')} min={20} max={100} step={5} value={Math.round((strength ?? 1) * 100)} onChange={v => onStrength(v / 100)} /></View> : null}
    {open && from ? <ArtSheet pic={from} list={arts as ArtItem[]} start={open} onClose={() => setOpen(null)} onUse={p => { setOpen(null); art!.onMade(p); }} /> : null}
  </View>;
}

/** The photo itself: a swipe pulls the next look in from the side, with its name. Give the picture as it is now as children, and `peek` to draw it with another look
 *  (the real picture for a still photo; a live camera only has the see-through colour, so without `peek` that is what slides in). */
export function SwipeLooks({ kind = 'photo', value, onPick, peek, children, off }: { kind?: 'photo' | 'video'; value: string; onPick: (key: string, amt?: number) => void; peek?: (key: string) => React.ReactNode; children: React.ReactNode; off?: boolean }) {
  const swipeOn = useEngineValues('trueFilters').lookSwipe; const on = useTrueLooks() && swipeOn && !off; const list = useLookList(kind); const keys = useMemo(() => list.filter(x => !x.locked).map(x => x.key), [list]);
  const { still } = useEngineRun('trueFilters'); const x = useRef(new Animated.Value(0)).current; const name = useRef(new Animated.Value(0)).current; const [w, setW] = useState(0); const [next, setNext] = useState<{ key: string; dir: 1 | -1 } | null>(null); const [said, setSaid] = useState('');
  const base = value.split('@')[0] || 'none'; const now = useRef({ w, keys, base, onPick, still }); now.current = { w, keys, base, onPick, still }; const from = useRef<1 | -1>(1); const busy = useRef(false);
  const label = (k: string) => list.find(i => i.key === k)?.name ?? '';
  const done = (key: string | null) => { busy.current = false; if (key) { now.current.onPick(key, list.find(i => i.key === key)?.amt); setSaid(label(key)); name.setValue(1); Animated.timing(name, { toValue: 0, duration: DUR.long, delay: DUR.base, useNativeDriver: true }).start(); } setNext(null); x.setValue(0); };
  const pan = useRef(PanResponder.create({
    onMoveShouldSetPanResponder: (_e, g) => !busy.current && g.numberActiveTouches === 1 && Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 1.6, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: (_e, g) => { from.current = g.dx < 0 ? 1 : -1; setNext({ key: swiped(now.current.keys, now.current.base, from.current), dir: from.current }); },
    onPanResponderMove: (_e, g) => { const d = g.dx < 0 ? 1 : -1; if (d !== from.current && Math.abs(g.dx) > 4) { from.current = d; setNext({ key: swiped(now.current.keys, now.current.base, d), dir: d }); } x.setValue(Math.max(-now.current.w, Math.min(now.current.w, g.dx))); },
    onPanResponderRelease: (_e, g) => { const go = letGo(g.dx, g.vx, now.current.w || 1); const key = go === from.current ? swiped(now.current.keys, now.current.base, go) : null; busy.current = true; const to = key ? -from.current * now.current.w : 0;
      if (now.current.still) return done(key); Animated.timing(x, { toValue: to, duration: DUR.micro, useNativeDriver: true }).start(() => done(key)); },
    onPanResponderTerminate: () => done(null),
  })).current;
  if (!on || keys.length < 2) return <>{children}</>;
  const right = next?.dir !== -1;      // it comes in from the right when the finger goes left
  const slide = x.interpolate(right ? { inputRange: [-(w || 1), 0], outputRange: [0, w || 1], extrapolate: 'clamp' } : { inputRange: [0, w || 1], outputRange: [-(w || 1), 0], extrapolate: 'clamp' });
  return <View {...pan.panHandlers} onLayout={e => setW(e.nativeEvent.layout.width)} style={{ overflow: 'hidden' }} accessibilityActions={[{ name: 'increment', label: $t('app.components.LookPicker.next', 'Next look') }, { name: 'decrement', label: $t('app.components.LookPicker.before', 'Look before') }]}
    onAccessibilityAction={e => onPick(swiped(keys, base, e.nativeEvent.actionName === 'increment' ? 1 : -1))}>
    {children}
    {next && w ? <Animated.View pointerEvents="none" style={[StyleSheet.absoluteFill, { overflow: 'hidden', transform: [{ translateX: slide }] }]}>
      <Animated.View style={[StyleSheet.absoluteFill, { transform: [{ translateX: Animated.multiply(slide, -1) }] }]}>{peek ? peek(next.key) : <LensOverlay lens={next.key} />}</Animated.View>
      <View style={{ position: 'absolute', top: 0, bottom: 0, width: 2, backgroundColor: '#fff', ...(right ? { left: 0 } : { right: 0 }) }} />
      <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><Text style={big}>{label(next.key)}</Text></View></Animated.View> : null}
    {said ? <Animated.View pointerEvents="none" style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center', opacity: name }]}><Text accessibilityLiveRegion="polite" style={big}>{said}</Text></Animated.View> : null}
  </View>;
}
const shade = { textShadowColor: 'rgba(0,0,0,.7)', textShadowRadius: 4, textShadowOffset: { width: 0, height: 1 } };
const big = { color: '#fff', fontSize: 30, fontWeight: '800' as const, textShadowColor: 'rgba(0,0,0,.45)', textShadowRadius: 8, textShadowOffset: { width: 0, height: 1 } };

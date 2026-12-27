// The day arc on Glow (features.dayArc, OFF): the stories of the last 24 hours stand on the ring of our logo at the hour when they were posted; the yellow dot is the sun.
// Pull the sun, tap a face, or use the arrows: the person of that hour comes to the middle, and a tap opens their story. The stories, their order and who may see them stay as they are;
// While a festival dresses the app, the sky has its colours in place of the hour's.
// whoever has no place on the ring is in the usual row below it. Rules: arcRules.ts.
import { LinearGradient } from 'expo-linear-gradient';
import { usePageWindow } from '../lib/pageWidth';
import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { Icon } from '../components/Icon';
import { TourSpot } from '../components/Tour';
import { Avatar } from '../components/UI';
import { t as $t } from '../lib/config';
import { clockTime } from '../lib/locale';
import { circles } from '../lib/storyRow';
import { creator, useSocial } from '../store/useSocial';
import { whiteOn } from '../theme/festivalLook';
import { wornFestival } from '../theme/festivalWear';
import { liveSheet } from '../theme/liveSheet';
import { S, T, vfs } from '../theme/tokens';
import { arcOf, near, pull, skyOf, spot } from './arcRules';
import { useMost } from './choice';

const K = 'app.engines.DayArc.', IST = 19_800_000, SUN = 34;
const hourOf = (t: number) => ((t + IST) % 86_400_000) / 3_600_000, dayOf = (t: number) => Math.floor((t + IST) / 86_400_000);

export function DayArc({ navigation, row }: { navigation: any; /** the usual row: when nobody posted, and for the people without a place on the ring */ row: React.ReactElement }) {
  const sparks = useSocial(s => s.sparks), seen = useSocial(s => s.seenSparks), most = useMost('dayArcPeople', 8), { width } = usePageWindow(), now = Date.now();
  const { on, left } = useMemo(() => arcOf(circles(sparks, seen).map(c => ({ ...c, at: c.x.at, start: c.at })), now, most), [sparks, seen, most, Math.floor(now / 60_000)]);
  const [f, setF] = useState<number | null>(null), box = useRef<any>(null), from = useRef({ x: 0, y: 0 });
  const w = Math.min(width - 40, 520), h = Math.round(Math.min(w * 0.92, 340));
  const live = useRef({ on, w, h }); live.current = { on, w, h };
  const pan = useMemo(() => {
    const to = (g: { moveX: number; moveY: number }) => { const l = live.current; setF(pull((g.moveX - from.current.x) / l.w, (g.moveY - from.current.y) / l.h)); };
    const rest = () => setF(v => { const l = live.current.on; return v === null || !l.length ? v : l[near(l, v)]!.f; });
    return PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: () => box.current?.measure((_x: number, _y: number, _w: number, _h: number, px: number, py: number) => { from.current = { x: px, y: py }; }), onPanResponderMove: (_, g) => { if (g.dx || g.dy) to(g); }, onPanResponderRelease: rest, onPanResponderTerminate: rest });
  }, []);
  if (!on.length) return row;
  const sunAt = f ?? on[on.length - 1]!.f, i = near(on, sunAt), cur = on[i]!, fest = wornFestival(), sky = fest ? whiteOn(fest) : skyOf(hourOf(cur.at)), who = (o: typeof cur) => creator(o.x.x.by, (o.x.x as any).authors), c = who(cur), sun = spot(sunAt);
  const when = (t: number) => (dayOf(t) === dayOf(now) ? clockTime(t) : $t(K + 'yesterday', 'Yesterday, {time}').replace('{time}', clockTime(t)));
  const open = () => navigation.navigate('Sparks', { start: cur.x.start }), step = (d: number) => setF(on[Math.max(0, Math.min(on.length - 1, i + d))]!.f);
  const line = (a: number, b: number) => { const [x1, y1] = spot(a), [x2, y2] = spot(b); return `M${x1 * w} ${y1 * h}A${0.41 * w} ${0.5 * h} 0 0 1 ${x2 * w} ${y2 * h}`; };
  const keys = Platform.OS === 'web' ? { onKeyDown: (e: any) => { const d = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : 0; if (d) { e.preventDefault(); step(d); } else if (e.key === 'Enter') open(); } } : {};
  const add = <Pressable onPress={() => navigation.navigate('NewPost', { mode: 'story' })} accessibilityRole="button" accessibilityLabel={$t('app.screens.Social.create_a_blink', 'Create a story')} style={s.add}><Icon name="plus" size={22} color="#1F4FD8" stroke={3} /></Pressable>;
  return <View style={{ gap: S.md }}>
    <View ref={box} collapsable={false} style={[s.box, { width: w, height: h }]}>
      <LinearGradient colors={sky} style={StyleSheet.absoluteFill} />
      <Svg width={w} height={h} style={StyleSheet.absoluteFill} pointerEvents="none"><Path d={line(0, 1)} fill="none" stroke="rgba(255,255,255,0.28)" strokeWidth={9} strokeLinecap="round" />{sunAt > 0.004 ? <Path d={line(0, sunAt)} fill="none" stroke="#FFFFFF" strokeWidth={9} strokeLinecap="round" /> : null}</Svg>
      <Pressable onPress={open} accessibilityRole="button" accessibilityLabel={$t(K + 'open', "Open {name}'s story, {time}").replace('{name}', c.name).replace('{time}', when(cur.at))} style={[s.big, { left: w / 2 - 62, top: h * 0.27 }]}><Avatar name={c.name} hue={c.hue} uri={c.avatar} size={124} /></Pressable>
      {on.map((o, k) => { if (k === i) return null; const p = who(o), [x, y] = spot(o.f); return <Pressable key={o.x.x.id} onPress={() => setF(o.f)} hitSlop={4} accessibilityRole="button" accessibilityLabel={`${p.name}, ${when(o.at)}${o.x.fresh ? `, ${$t(K + 'new', 'new')}` : ''}`} style={[s.face, { left: x * w - 20, top: y * h - 20, borderColor: o.x.fresh ? (o.x.x.close ? '#2FB67C' : '#FFFFFF') : 'rgba(255,255,255,0.35)', opacity: o.x.fresh ? 1 : 0.75 }]}><Avatar name={p.name} hue={p.hue} uri={p.avatar} size={34} /></Pressable>; })}
      <View {...pan.panHandlers} {...(keys as any)} accessible focusable accessibilityRole="adjustable" accessibilityLabel={$t(K + 'hour', 'Hour of the day')} accessibilityValue={{ min: 0, max: 23, now: Math.floor(hourOf(cur.at)), text: `${when(cur.at)}, ${c.name}` }} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }, { name: 'activate' }]} onAccessibilityAction={e => { const n = e.nativeEvent.actionName; if (n === 'activate') open(); else step(n === 'increment' ? 1 : -1); }}
        style={[s.sunBox, { left: sun[0] * w - 24, top: sun[1] * h - 24 }, Platform.OS === 'web' ? ({ touchAction: 'none', cursor: 'grab' } as any) : null]}><View style={s.sun} /></View>
      <LinearGradient colors={['rgba(5,8,24,0)', 'rgba(5,8,24,0.72)']} style={s.veil} pointerEvents="none" />
      <View style={s.words} pointerEvents="box-none"><View style={{ flex: 1 }} pointerEvents="none">
        <Text style={[T.h3, { color: '#FFFFFF' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name}</Text>
        <Text style={{ color: '#FFFFFF', fontSize: vfs(13) }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{when(cur.at)}{(cur.x.x as any).suggested ? ` · ${$t('app.screens.Social.suggested', 'Suggested')}` : ''}</Text>
        {cur.x.x.text ? <Text style={{ color: '#FFFFFF', fontSize: vfs(14) }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{cur.x.x.text}</Text> : null}</View>
        {left ? add : <TourSpot id="blinks.short">{add}</TourSpot>}</View>
    </View>{left ? row : null}</View>;
}
const s = liveSheet(() => StyleSheet.create({
  box: { alignSelf: 'center', borderRadius: 28, overflow: 'hidden' }, big: { position: 'absolute', width: 124, height: 124 }, face: { position: 'absolute', width: 40, height: 40, borderRadius: 20, borderWidth: 2, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
  sunBox: { position: 'absolute', width: 48, height: 48, alignItems: 'center', justifyContent: 'center' }, sun: { width: SUN, height: SUN, borderRadius: SUN / 2, backgroundColor: '#FFB21E', borderWidth: 3, borderColor: '#FFFFFF' },
  veil: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 120 }, words: { position: 'absolute', left: 18, right: 14, bottom: 14, flexDirection: 'row', alignItems: 'flex-end', gap: S.sm },
  add: { width: 48, height: 48, borderRadius: 24, backgroundColor: '#FFFFFF', alignItems: 'center', justifyContent: 'center' },
}));

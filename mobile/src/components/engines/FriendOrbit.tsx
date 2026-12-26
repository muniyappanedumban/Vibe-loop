// Friend orbit (features.friendOrbit, OFF): my friends circle round me, the ones I write with most on the inside. How close each is comes from the server (counts only, no words, never a locked chat).
// A tap pulls somebody closer on this phone and opens a way to write. With reduced motion, a low battery or another screen in front nothing moves.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import Svg, { Circle, Ellipse } from 'react-native-svg';
import { chat } from '../../chat/useChat';
import { call, useSession } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { chance } from '../../lib/crumbs';
import { keep, kept } from '../../lib/engineKept';
import { ME, RINGS, keepPulls, pulled, radius, roundSec } from '../../lib/friendRules';
import { useEngineRun } from '../../lib/engineRun';
import { useScreenFocused } from '../../lib/oneSound';
import { useEngineValues } from '../../lib/socialEngines';
import { usePulled } from '../../lib/usePulled';
import { S, T, vfs } from '../../theme/tokens';
import { Avatar, Btn, useToast } from '../UI';
import { ListLoading } from '../ListStates';
import { Floaters, type FloatRef } from './Floaters';
const K = 'app.components.engines.FriendOrbit.', TOP = 46, TALL = 292, N = 40, TURN = Math.PI * 2;      // the page's box is 220 wide; its empty top and bottom are left out
type One = { id: string; name: string; hue: number; avatar?: string | null; near: number; quiet: number | null };
const IN = Array.from({ length: N + 1 }, (_, i) => i / N); const wave = (back: number, f: (a: number) => number) => IN.map(u => f((u - back) * TURN));
/** One friend. `turn` runs from 0 to 1 once a round, `out` is the distance from the middle: both on the phone's own drawing thread. */
const Friend = React.memo(function Friend({ f, i, k, near, speed, move, trail, onTap }: { f: One; i: number; k: number; near: number; speed: number; move: boolean; trail: boolean; onTap: (f: One, x: number, y: number) => void }) {
  const start = (i * 0.382) % 1; const turn = useRef(new Animated.Value(start)).current, out = useRef(new Animated.Value(radius(near))).current; const at = useRef(start); const r = radius(near), sec = roundSec(r, speed), size = (10 + near * 9) * 2 * k;
  useEffect(() => { if (move) Animated.spring(out, { toValue: r, speed: 4, bounciness: 6, useNativeDriver: true }).start(); else out.setValue(r); }, [r, move, out]);
  useEffect(() => { if (!move || !sec) return; let live = true; const go = (from: number) => { turn.setValue(from); Animated.timing(turn, { toValue: 1, duration: sec * 1000 * (1 - from), easing: Easing.linear, useNativeDriver: true }).start(({ finished }) => { if (finished && live) go(0); }); }; go(at.current);
    return () => { live = false; turn.stopAnimation(v => { at.current = v % 1; }); }; }, [move, sec, turn]);
  const put = (back: number) => ({ transform: [{ translateX: Animated.multiply(out, turn.interpolate({ inputRange: IN, outputRange: wave(back, a => Math.cos(a) * 0.88 * k) })) }, { translateY: Animated.multiply(out, turn.interpolate({ inputRange: IN, outputRange: wave(back, a => Math.sin(a) * 1.22 * k) })) }] }); const spot = useMemo(() => [0, 1, 2, 3, 4, 5].map(q => put(q * 0.022)), [k]);   // eslint-disable-line react-hooks/exhaustive-deps
  const x0 = ME.x * k, y0 = (ME.y - TOP) * k;
  return <>{trail && move && sec ? [5, 4, 3, 2, 1].map(q => { const d = size * 0.5 * (1 - q * 0.15); return <Animated.View key={q} pointerEvents="none" style={[{ position: 'absolute', left: x0 - d / 2, top: y0 - d / 2, width: d, height: d, borderRadius: d / 2, backgroundColor: `hsl(${f.hue}, 75%, 62%)`, opacity: 0.34 * (1 - q / 6) }, spot[q]]} />; }) : null}
    <Animated.View style={[{ position: 'absolute', left: x0 - 45, top: y0 - size / 2, width: 90, alignItems: 'center' }, spot[0]]} pointerEvents="box-none"><Pressable hitSlop={Math.max(4, (44 - size) / 2)} accessibilityRole="button" accessibilityLabel={near > 0.6 ? $t(K + 'close', '{name}, close to you').replace('{name}', f.name) : f.name} accessibilityHint={$t(K + 'hint', 'Pulls them closer')} onPress={e => onTap(f, e.nativeEvent.pageX, e.nativeEvent.pageY)}
      style={{ borderRadius: size, borderWidth: 2, borderColor: `hsl(${f.hue}, 75%, 62%)` }}><Avatar name={f.name} hue={f.hue} uri={f.avatar ?? undefined} size={size} /></Pressable>{near > 0.5 ? <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} importantForAccessibility="no" style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12), marginTop: 2 }}>{f.name.split(' ')[0]}</Text> : null}</Animated.View></>;
});
export function FriendOrbit({ navigation }: any) {
  const { ringSpeed, ringTrail } = useEngineValues('friendOrbit'); const win = useWindowDimensions(); const me = useSession(s => s.accounts.find((a: any) => a.id === s.activeId)); const { still, save } = useEngineRun('friendOrbit'), here = useScreenFocused(); const { show, toast } = useToast();
  const [d, setD] = useState<{ friends: One[]; all: number } | null>(null); const [err, setErr] = useState<string | null>(null); const [pulls, setPulls] = useState<Record<string, number>>({}); const [sel, setSel] = useState<string | null>(null); const box = useRef<React.ComponentRef<typeof View>>(null), fly = useRef<FloatRef>(null);
  const load = useCallback(() => { call<{ friends: One[]; all: number }>('GET', '/me/friend-orbit').then(r => { setD(r); setErr(null); }).catch(e => setErr(e.message)); kept<Record<string, number>>('pulls').then(p => setPulls(keepPulls(p ?? {}, Date.now()))); }, []); useFocusEffect(load); usePulled(load);
  const w = Math.min(win.width - S.lg * 2, 420, ((win.height - 260) * 220) / TALL), k = Math.max(200, w) / 220, h = TALL * k, now = Date.now(); const list = (d?.friends ?? []).map(f => ({ f, near: pulled(f.near, pulls[f.id], now) })); const top = [...list].sort((a, b) => b.near - a.near)[0], cur = list.find(x => x.f.id === sel);
  const tap = useCallback((f: One, x: number, y: number) => { setSel(f.id); setPulls(p => { const q = keepPulls({ ...p, [f.id]: Date.now() }, Date.now()); keep('pulls', q); return q; }); box.current?.measureInWindow((x0: number, y0: number) => fly.current?.add(x - (x0 || 0), y - (y0 || 0), { n: 8, size: 16, up: 70, side: 45 })); }, []);
  const write = async (f: One) => { try { const cv = await chat.newConv([f.id]); navigation.navigate('ChatRoom', { id: cv.id }); } catch (e: any) { show(e?.message ?? $t(K + 'no_chat', 'The chat did not open. Try again.'), 'err'); } };
  if (err && !d) return <View style={{ gap: S.sm }}><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} /></View>; if (!d) return <ListLoading />;
  if (!list.length) return <Text style={T.body}>{$t(K + 'empty', 'Your friends will circle here. Add a friend in Hush first.')}</Text>;
  return <View style={{ gap: S.md }}><View ref={box} collapsable={false} style={{ alignSelf: 'center', width: 220 * k, height: h, borderRadius: 24, overflow: 'hidden', backgroundColor: '#1B1148' }}>
    <Svg width={220 * k} height={h} viewBox={`0 ${TOP} 220 ${TALL}`} style={StyleSheet.absoluteFill}>{Array.from({ length: 60 }, (_, i) => <Circle key={i} cx={chance(i, 11) * 220} cy={TOP + chance(i, 12) * TALL} r={chance(i, 13) * 1.2 + 0.2} fill="#fff" opacity={0.35 + 0.4 * chance(i, 14)} />)}
      {RINGS.map(r => <Ellipse key={r} cx={ME.x} cy={ME.y} rx={r * 0.88} ry={r * 1.22} fill="none" stroke="rgba(190,170,255,.25)" strokeWidth={1.2} />)}<Circle cx={ME.x} cy={ME.y} r={36} fill="rgba(255,210,63,.2)" /></Svg>
    <View pointerEvents="none" style={{ position: 'absolute', left: ME.x * k - 27 * k, top: (ME.y - TOP) * k - 27 * k, borderRadius: 40 * k, borderWidth: 2 * k, borderColor: '#FFD23F' }}><Avatar name={me?.name ?? $t(K + 'you', 'You')} hue={(me as any)?.hue ?? 45} size={50 * k} /></View>
    {list.map((x, i) => <Friend key={x.f.id} f={x.f} i={i} k={k} near={x.near} speed={ringSpeed} move={here && !still && !save} trail={ringTrail} onTap={tap} />)}<Floaters ref={fly} engine="friendOrbit" most={24} /></View>
    {cur ? <View accessibilityLiveRegion="polite" style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Avatar name={cur.f.name} hue={cur.f.hue} uri={cur.f.avatar ?? undefined} size={42} /><View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{cur.f.name}</Text><Text style={T.small}>{cur.f.quiet == null ? $t(K + 'never', 'You haven’t written lately') : cur.f.quiet < 1 ? $t(K + 'today', 'You wrote today') : cur.f.quiet === 1 ? $t(K + 'yesterday', 'You wrote yesterday') : $t(K + 'days', 'Quiet for {n} days').replace('{n}', String(cur.f.quiet))}</Text></View><Btn small title={$t(K + 'write', 'Write')} onPress={() => write(cur.f)} /></View>
      : <Text style={[T.body, { textAlign: 'center' }]}>{top && top.near > 0.05 ? $t(K + 'closest', '{name} is closest').replace('{name}', top.f.name) : $t(K + 'start', 'Write to a friend and they move closer.')}</Text>}
    <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'why', 'The more you two write, the closer they are. Quiet weeks let them drift. Tap a friend to pull them in. Only you see this.')}{d.all > list.length ? ` ${$t(K + 'some', 'Your closest {n} are shown.').replace('{n}', String(list.length))}` : ''}</Text>{toast}</View>;
}

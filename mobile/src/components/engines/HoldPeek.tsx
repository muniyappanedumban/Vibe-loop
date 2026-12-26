// Hold to peek (features.peekHold, OFF): a view-once photo or video shows only while a finger holds the screen. A view is counted when it is seen, not when the
// page opens, and before that nothing of the photo is on this phone: the cover is only a pattern. The server counts and closes (POST /messages/{id}/open).
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Defs, RadialGradient, Rect, Stop } from 'react-native-svg';
import { t as $t } from '../../lib/config';
import { topEdge } from '../../lib/topEdge';
import { chance, ringPart } from '../../lib/crumbs';
import { useEngineRun } from '../../lib/engineRun';
import { vfs, vsp } from '../../theme/tokens';
import { Icon } from '../Icon';
const K = 'app.components.engines.HoldPeek.';
const INK = ['#FF7AA8', '#7A5CFF', '#23C7A8', '#FFB84D', '#4DA3FF', '#FF6B6B'];
export type Opened = { url: string; showSec: number; left: number; look?: any };

function Cover({ kind, seed }: { kind: string; seed: string }) {
  const { width: w, height: h } = useWindowDimensions(); const n = useMemo(() => [...seed].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7), [seed]);
  if (kind === 'Tiles') { const cols = 9, s = w / cols, rows = Math.ceil(h / s); return <View style={{ flexDirection: 'row', flexWrap: 'wrap', width: w }}>{Array.from({ length: cols * rows }, (_, i) => { const x = i % cols, y = Math.floor(i / cols); return <View key={i} style={{ width: s, height: s, backgroundColor: INK[Math.floor(chance(Math.floor(x / 3) + n, Math.floor(y / 4)) * 6)], opacity: 0.55 + chance(x + n, y) * 0.45 }} />; })}</View>; }
  return <><LinearGradient colors={kind === 'Frost' ? ['#DCEBFA', '#A9C6E6', '#E8F3FF'] : ['#3B1E5E', '#B0476F', '#F0A35A']} style={StyleSheet.absoluteFill} />
    <Svg width={w} height={h} style={StyleSheet.absoluteFill}><Defs>{[0, 1, 2, 3].map(i => <RadialGradient key={i} id={`pk${i}`} cx="50%" cy="50%" r="50%"><Stop offset="0" stopColor={INK[(n + i) % 6]} stopOpacity={kind === 'Frost' ? 0.35 : 0.8} /><Stop offset="1" stopColor={INK[(n + i) % 6]} stopOpacity={0} /></RadialGradient>)}</Defs>
      {[0, 1, 2, 3].map(i => { const r = w * (0.5 + chance(n, i) * 0.3); return <Circle key={i} cx={chance(n + i, 1) * w} cy={chance(n + i, 2) * h} r={r} fill={`url(#pk${i})`} />; })}
      {kind === 'Frost' ? <><Rect x={0} y={0} width={w} height={h} fill="#fff" opacity={0.18} />{Array.from({ length: 160 }, (_, i) => <Circle key={i} cx={chance(i, n) * w} cy={chance(n, i + 0.5) * h} r={1 + chance(i, 9) * 3} fill="#fff" opacity={0.15 + chance(i, 4) * 0.4} />)}</> : null}</Svg></>;
}

export function HoldPeek({ cover, seed, open, draw, onClose }: { cover: string; seed: string; /** spends one view and gives the link */ open: () => Promise<Opened>; draw: (o: Opened, on: { ready: () => void; bad: () => void; play: boolean }) => React.ReactNode; onClose: () => void }) {
  const [hold, setHold] = useState(false), [now, setNow] = useState<Opened | null>(null), [ready, setReady] = useState(false), [used, setUsed] = useState(0), [left, setLeft] = useState<number | null>(null), [gone, setGone] = useState(false), [err, setErr] = useState<string | null>(null), [reader, setReader] = useState(false);
  const { still, gap } = useEngineRun('peekHold'); const veil = useRef(new Animated.Value(1)).current; const st = useRef({ hold: false, busy: false, live: true, view: null as Opened | null }).current; const pic = useRef<string | null>(null);
  useEffect(() => { st.live = true; AccessibilityInfo.isScreenReaderEnabled().then(v => { if (st.live) setReader(v); }).catch(() => {}); return () => { st.live = false; }; }, []);
  const seen = hold && ready && !!now;
  useEffect(() => { Animated.timing(veil, { toValue: seen ? 0 : 1, duration: still ? 0 : 110, useNativeDriver: true }).start(); }, [seen]);
  const over = () => { const v = st.view; if (!v) return; st.view = null; setUsed(0); setNow(null); st.hold = false; setHold(false); if (v.left <= 0) { setGone(true); pic.current = null; } };
  useEffect(() => { if (!seen || !now) return; const from = Date.now() - used * 1000; const t = setInterval(() => { const u = (Date.now() - from) / 1000; if (u >= now.showSec) over(); else setUsed(u); }, gap(80)); return () => clearInterval(t); }, [seen, now]);
  const press = async () => {
    if (gone || st.hold) return; st.hold = true; setHold(true); setErr(null); if (st.view || st.busy) return; st.busy = true;
    try { const o = await open(); if (!st.live) return; if (pic.current) o.url = pic.current; else { pic.current = o.url; setReady(false); } st.view = o; setNow(o); setLeft(o.left); }      // the same photo again: the picture that is here already, but a new view
    catch (e: any) { if (!st.live) return; st.hold = false; setHold(false); if (e?.status === 409 || e?.status === 410) setGone(true); else setErr(e?.message ?? $t(K + 'cant', 'It could not be opened. Try again.')); }
    finally { st.busy = false; }
  };
  const letGo = () => { st.hold = false; setHold(false); if (st.view && ready) over(); };      // still loading: this view isn't spent on nothing
  if (gone) return <Pressable onPress={onClose} accessibilityRole="button" style={{ flex: 1 }}><LinearGradient colors={['#241B38', '#4A2A5E']} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', gap: 10 }}><View style={{ width: 76, height: 76, borderRadius: 38, borderWidth: 4, borderColor: '#fff', alignItems: 'center', justifyContent: 'center' }}><Icon name="check" size={34} color="#fff" /></View><Text style={{ color: '#fff', fontSize: vfs(21), fontWeight: '800' }}>{$t(K + 'gone', 'Seen and gone')}</Text><Text style={{ color: '#D9CDF0' }}>{$t(K + 'nothing', 'Nothing is left to open')}</Text></LinearGradient></Pressable>;
  const secs = now ? Math.max(1, Math.ceil(now.showSec - used)) : 0, round = 2 * Math.PI * 17;
  return <View style={{ flex: 1, backgroundColor: '#000' }}><Pressable onPressIn={reader ? undefined : press} onPressOut={reader ? undefined : letGo} onPress={reader ? () => (hold ? letGo() : press()) : undefined} accessibilityRole="button" accessibilityLabel={hold ? $t(K + 'showing', 'Showing. Tap to cover it again.') : $t(K + 'tap', 'Tap twice to show it')} onAccessibilityEscape={onClose} style={{ flex: 1, backgroundColor: '#000' }}>
    {now ? <View style={StyleSheet.absoluteFill}>{draw(now, { ready: () => setReady(true), bad: () => { setErr($t(K + 'cant', 'It could not be opened. Try again.')); }, play: seen })}</View> : null}
    <Animated.View pointerEvents="none" style={[StyleSheet.absoluteFill, { opacity: veil }]}><Cover kind={cover} seed={seed} />
      <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center', gap: 12 }]}><View style={{ width: 84, height: 84, borderRadius: 42, backgroundColor: 'rgba(20,8,30,.62)', borderWidth: 9, borderColor: 'rgba(255,255,255,.22)', alignItems: 'center', justifyContent: 'center' }}><Icon name="eye" size={34} color="#fff" /></View>
        <View style={{ backgroundColor: 'rgba(20,8,30,.62)', borderRadius: 18, paddingHorizontal: vsp(18), paddingVertical: vsp(8), alignItems: 'center' }}><Text style={{ color: '#fff', fontSize: vfs(20), fontWeight: '800' }}>{hold ? $t(K + 'opening', 'Opening…') : $t(K + 'hold', 'Hold to peek')}</Text><Text style={{ color: '#fff' }}>{err ?? (left === null ? $t(K + 'counts', 'A view counts when you see it') : left === 1 ? $t(K + 'one_left', '1 view left') : $t(K + 'n_left', '{n} views left').replace('{n}', String(left)))}</Text></View></View></Animated.View>
    {seen && now ? <View pointerEvents="none" style={{ position: 'absolute', bottom: 48, alignSelf: 'center', width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Svg width={44} height={44} style={StyleSheet.absoluteFill}><Circle cx={22} cy={22} r={17} stroke="rgba(255,255,255,.35)" strokeWidth={5} fill="none" /><Circle cx={22} cy={22} r={17} stroke="#FFE04A" strokeWidth={5} fill="none" strokeLinecap="round" strokeDasharray={`${round * ringPart(now.showSec - used, now.showSec)} ${round}`} transform="rotate(-90 22 22)" /></Svg><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(16) }}>{secs}</Text></View> : null}
    </Pressable>
    <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close')} hitSlop={12} style={{ position: 'absolute', top: topEdge(54), left: 18, width: 40, height: 40, borderRadius: 20, backgroundColor: 'rgba(0,0,0,.4)', alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={20} color="#fff" /></Pressable>
  </View>;
}

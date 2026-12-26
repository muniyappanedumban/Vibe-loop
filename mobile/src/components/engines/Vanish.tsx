// Vanishing chat (features.vanishLook, OFF): once a message is read a ring runs down beside it, and then the bubble turns to dust, melts or burns, for both.
// The server hides and deletes it (engine_chat.py); this is only how it looks. Tap the ring to let it go now.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Pressable, Text, View, type ViewStyle } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { call } from '../../lib/api';
import { t as $t, useSwitch } from '../../lib/config';
import { LASTS, WAYS, between, crumb, grid, ringPart, type Way } from '../../lib/crumbs';
import { useEngineRun } from '../../lib/engineRun';
import { onEvent } from '../../lib/realtime';
import { useEngineValues } from '../../lib/socialEngines';
import { S } from '../../theme/tokens';
import { CC } from '../../chat/theme';
import { CChip, ct } from '../../chat/ui';
import { chat, type Conv } from '../../chat/useChat';
import { SlideBar } from '../SlideBar';
const LIMIT: ViewStyle = { maxWidth: '82%' }; const LONGEST = 700_000;      // the longest a read message can stay; what fades in days has no ring
let skew = 0; onEvent('conv.vanish', (ev: any) => { if (typeof ev?.now === 'number') skew = ev.now - Date.now(); });      // the server's clock, not the phone's

function Ring({ part }: { part: number }) { const r = 7, round = 2 * Math.PI * r; return <Svg width={20} height={20}><Circle cx={10} cy={10} r={r} stroke="rgba(128,128,150,.35)" strokeWidth={2.4} fill="none" /><Circle cx={10} cy={10} r={r} stroke="#FFB800" strokeWidth={2.4} fill="none" strokeDasharray={`${round * part} ${round}`} transform="rotate(-90 10 10)" /></Svg>; }
function Crumbs({ w, h, way, from, to, onEnd }: { w: number; h: number; way: Way; from: string; to: string; onEnd: () => void }) {
  const g = useRef(new Animated.Value(0)).current; const { cols, rows } = useMemo(() => grid(w, h, way === 'Burn' ? 40 : 60), []); const sw = w / cols, sh = h / rows;
  const all = useMemo(() => Array.from({ length: cols * rows }, (_, i) => { const x = i % cols, y = Math.floor(i / cols); return { x, y, c: crumb(way, (x + 0.5) / cols, (y + 0.5) / rows, i), f: between(from, to, (x / cols + y / rows) / 2) }; }), []);
  useEffect(() => { Animated.timing(g, { toValue: 1, duration: LASTS, easing: Easing.linear, useNativeDriver: true }).start(({ finished }) => { if (finished) onEnd(); }); }, []);
  const go = (at: number[], v: number[]) => g.interpolate({ inputRange: at, outputRange: v, extrapolate: 'clamp' });
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, width: w, height: h }}>{all.map(({ x, y, c, f }, i) => <Animated.View key={i} style={{ position: 'absolute', left: x * sw, top: y * sh, width: sw + 0.6, height: sh + 0.6, backgroundColor: f, opacity: go(c.at, c.alpha), transform: [{ translateX: go(c.at, c.x) }, { translateY: go(c.at, c.y) }, { scale: go(c.at, c.size) }] }}>
    {way === 'Burn' ? <><Animated.View style={{ flex: 1, backgroundColor: '#FF9628', opacity: go(c.at, [0, 0.8, 1, 0.4, 0]) }} /><Animated.View style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0, backgroundColor: '#3C1E28', opacity: go(c.at, [0, 0, 0.1, 0.9, 1]) }} /></> : null}</Animated.View>)}</View>;
}

export function Vanishing({ id, expiresAt, vanish, me, from, to, onGone, children }: { id: string; expiresAt?: number | null; vanish?: { sec: number; how: string } | null; me: boolean; /** the bubble's two colours */ from: string; to: string; onGone: () => void; children: React.ReactNode }) {
  const on = useSwitch('vanishLook') && !!vanish; const { still } = useEngineRun('vanishLook'); const [box, setBox] = useState({ w: 0, h: 0 }); const [, tick] = useState(0); const [end, setEnd] = useState(false); const first = useRef(0);
  const left = on && expiresAt ? expiresAt - Date.now() - skew : Infinity; const runs = left < LONGEST; if (runs && !first.current) first.current = Math.max(left, 1);
  useEffect(() => { if (!runs || end) return; const gone = setTimeout(() => setEnd(true), Math.max(0, left)); const t = setInterval(() => tick(n => n + 1), 200); return () => { clearTimeout(gone); clearInterval(t); }; }, [runs, end, expiresAt]);
  useEffect(() => { if (!end || (box.w && !still)) return; const t = setTimeout(onGone, still ? 200 : 0); return () => clearTimeout(t); }, [end, still]);
  if (!on) return <View style={LIMIT}>{children}</View>;
  return <View style={{ alignSelf: 'stretch', flexDirection: me ? 'row-reverse' : 'row', alignItems: 'center' }}>
    <View style={LIMIT} onLayout={e => { const { width, height } = e.nativeEvent.layout; if (!end) setBox({ w: width, h: height }); }}><View style={end ? { opacity: 0 } : null} accessibilityElementsHidden={end} importantForAccessibility={end ? 'no-hide-descendants' : 'auto'}>{children}</View>{end && !still && box.w ? <Crumbs w={box.w} h={box.h} way={vanish!.how as Way} from={from} to={to} onEnd={onGone} /> : null}</View>
    {runs && !end ? <Pressable accessibilityRole="button" accessibilityLabel={$t('app.components.engines.Vanish.now', 'Let this message go now. It goes by itself in {n} seconds.').replace('{n}', String(Math.max(0, Math.ceil(left / 1000))))} hitSlop={12} onPress={() => { setEnd(true); call('POST', `/messages/${encodeURIComponent(id)}/vanish`).catch(() => {}); }} style={{ marginHorizontal: 6 }}><Ring part={ringPart(left, first.current)} /></Pressable> : null}
  </View>;
}

/** In a chat's settings: on or off, how soon, and how it looks. For both people of the chat; a line in the chat says who changed it. */
export function VanishRow({ c, show }: { c: Conv; show: (m: string, bad?: boolean) => void }) {
  const on = useSwitch('vanishLook'), own = useEngineValues('vanishLook'); const [sec, setSec] = useState(c.vanish?.sec ?? own.vanishSec); const [busy, setBusy] = useState(false); useEffect(() => { if (c.vanish) setSec(c.vanish.sec); }, [c.vanish?.sec]);
  if (c.group || (c as any).self || (c as any).shopOrder || (!on && !c.vanish)) return null; const K = 'app.components.engines.Vanish.';
  const put = async (n: number, how?: Way) => { if (busy) return; setBusy(true); try { await call('PUT', `/conv/${encodeURIComponent(c.id)}/vanish`, { sec: n, how: how ?? c.vanish?.how ?? own.vanishHow }); await chat.refreshConvs(); } catch (e: any) { show(e?.message ?? $t(K + 'cant', 'That did not work. Please try again.'), true); } finally { setBusy(false); } };
  const names: Record<Way, string> = { Dust: $t(K + 'dust', 'Turn to dust'), Melt: $t(K + 'melt', 'Melt away'), Burn: $t(K + 'burn', 'Burn up') };
  return <View style={{ marginVertical: S.sm, gap: 6 }}>
    <Text style={ct.tiny}>{$t(K + 'title', 'VANISHING MESSAGES')}</Text>
    <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap' }}><CChip label={$t(K + 'off', 'Off')} active={!c.vanish} onPress={() => { if (c.vanish) put(0); }} />{on ? WAYS.map(w => <CChip key={w} label={names[w]} active={c.vanish?.how === w} onPress={() => put(sec, w)} />) : null}</View>
    {on && c.vanish ? <SlideBar label={$t(K + 'after', 'Seconds')} min={2} max={15} step={1} unit="" color={CC.teal} value={sec} onChange={setSec} onDone={v => put(v)} /> : null}
    <Text style={ct.small}>{$t(K + 'why', 'Each message goes for both of you a few seconds after it is read. Somebody can still take a photo of the screen.')}</Text>
  </View>;
}

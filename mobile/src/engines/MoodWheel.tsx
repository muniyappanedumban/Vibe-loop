// The mood wheel on the search page (features.moodWheel, OFF; it needs moodSearch): the moods staff offer stand on a ring, the one at the top is asked for when the finger lets go.
// It is another handle on the same search (components/MoodSearch.tsx, /search/mood): the same posts, the same safe search. The faces are the people who made the posts found.
import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, Pressable, Text, useWindowDimensions, View } from 'react-native';
import Svg, { G, Path } from 'react-native-svg';
import { Avatar } from '../components/UI';
import { t as $t } from '../lib/config';
import { creator, type Post } from '../store/useSocial';
import { C, S, vfs } from '../theme/tokens';
import { angle, atTop, piece, tint, turnTo, went } from './feelRules';

const K = 'app.engines.MoodWheel.';
export type Maker = { id: string; name: string; hue?: number; avatar?: string | null };
/** The first six people of a page of posts, each once. */
export const makers = (items: Post[]): Maker[] => { const m = new Map<string, Maker>(); for (const p of items) if (m.size < 6 && !m.has(p.by)) { const c = creator(p.by, (p as any).authors); if (c.handle !== '@unknown') m.set(p.by, { id: p.by, name: c.name, hue: c.hue, avatar: c.avatar }); } return [...m.values()]; };

export function MoodWheel({ moods, picked, onPick, people, onPerson }: { moods: { key: string; label: string }[]; picked: string | null; onPick: (k: string) => void; people: Maker[]; onPerson: (id: string) => void }) {
  const n = moods.length, { width } = useWindowDimensions(), size = Math.min(width - 72, 300), mid = size / 2, r = size * 0.38, w = size * 0.16;
  const [deg, setDeg] = useState(0), box = useRef<any>(null), from = useRef({ x: 0, y: 0, a: 0 }), live = useRef({ deg, n, moods, onPick, size }); live.current = { deg, n, moods, onPick, size };
  const rest = (i: number) => { const l = live.current; setDeg(turnTo(l.deg, i, l.n)); l.onPick(l.moods[i]!.key); };
  const pan = useMemo(() => {
    const at = (g: { x0: number; y0: number; dx: number; dy: number }) => angle(g.x0 + g.dx - from.current.x, g.y0 + g.dy - from.current.y);
    const done = () => rest(atTop(live.current.deg, live.current.n));
    return PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6, onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: (_, g) => { from.current.a = NaN; box.current?.measure((_x: number, _y: number, _w: number, _h: number, px: number, py: number) => { const h = live.current.size / 2; from.current.x = px + h; from.current.y = py + h; from.current.a = at(g); }); },
      onPanResponderMove: (_, g) => { if (Number.isNaN(from.current.a)) return; const a = at(g), d = went(from.current.a, a); from.current.a = a; setDeg(x => x + d); }, onPanResponderRelease: done, onPanResponderTerminate: done });
  }, []);
  const i = atTop(deg, n), cur = moods[i]!, one = 360 / n, step = (d: number) => rest((i + d + n) % n);
  const keys = Platform.OS === 'web' ? { onKeyDown: (e: any) => { const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0; if (d) { e.preventDefault(); step(d); } } } : {};
  return <View style={{ alignItems: 'center', marginVertical: S.sm }}><View ref={box} collapsable={false} {...pan.panHandlers} style={[{ width: size, height: size }, Platform.OS === 'web' ? ({ touchAction: 'none', cursor: 'grab', userSelect: 'none' } as any) : null]}>
    <Svg width={size} height={size} pointerEvents="none" style={{ position: 'absolute' }}><G transform={`rotate(${deg} ${mid} ${mid})`}>{moods.map((m, k) => <Path key={m.key} d={piece(mid, r, (k - 0.5) * one + 1.5, (k + 0.5) * one - 1.5)} fill="none" stroke={tint(k, n)} strokeWidth={k === i ? w * 1.25 : w} />)}</G></Svg>
    <Pressable onPress={() => rest(i)} {...(keys as any)} accessibilityRole="adjustable" accessibilityLabel={$t(K + 'mood', 'Mood')} accessibilityValue={{ text: cur.label }} accessibilityHint={$t(K + 'hint', 'Turn it to change the mood')} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }, { name: 'activate' }]} onAccessibilityAction={e => { const a = e.nativeEvent.actionName; if (a === 'activate') rest(i); else step(a === 'increment' ? 1 : -1); }}
      style={{ position: 'absolute', left: mid - size * 0.25, top: mid - size * 0.25, width: size * 0.5, height: size * 0.5, borderRadius: size * 0.25, backgroundColor: tint(i, n), alignItems: 'center', justifyContent: 'center', padding: S.sm }}>
      <Text style={{ color: '#FFFFFF', fontSize: vfs(20), fontWeight: '800', textAlign: 'center' }} numberOfLines={2} adjustsFontSizeToFit minimumFontScale={0.6}>{cur.label}</Text>
      <Text style={{ color: '#FFFFFF', fontSize: vfs(12), textAlign: 'center' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{picked === cur.key ? $t(K + 'turn', 'Turn me') : $t(K + 'show', 'Show posts')}</Text></Pressable>
    {picked === cur.key ? people.map((p, k) => { const a = (k + 0.5) * 2 * Math.PI / people.length; return <Pressable key={p.id} onPress={() => onPerson(p.id)} accessibilityRole="button" accessibilityLabel={p.name} style={{ position: 'absolute', left: mid + r * Math.sin(a) - 22, top: mid - r * Math.cos(a) - 22, width: 44, height: 44, borderRadius: 22, borderWidth: 2, borderColor: C.surface, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' }}><Avatar name={p.name} hue={p.hue} uri={p.avatar} size={40} /></Pressable>; }) : null}
  </View></View>;
}

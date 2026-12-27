// Town wall (features.townWall, OFF; owner yes 26 Dec 2026): one picture that a whole town makes, a few tiles for each person each day. The big picture on top, a magnifier under it to choose the exact tile.
// No name is shown on a tile. Server: backend/app/town_mural.py; the sums: wallRules.ts.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { usePageWindow } from '../lib/pageWidth';
import { Animated, AppState, Easing, Pressable, Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import Svg, { Path, Rect } from 'react-native-svg';
import { call, online, useSession } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t } from '../lib/config';
import { useReduceMotion } from '../lib/motion';
import { savePng } from '../lib/savePng';
import { speakUp } from '../lib/speakUp';
import { IconBtn, Btn, Card, Chip, LoadState } from '../components/UI';
import { Head, line, Note, Page, useDo, useRead, wrap } from '../ideas/kit';
import { DUR } from '../theme/motionTokens';
import { C, S, T } from '../theme/tokens';
import { leftWords } from './Draw';
import { change, colourOf, corner, filled, inkOn, pathsOf, tileAt, type Tile } from './wallRules';

const K = 'app.engines.Wall.', R9 = 4;      // the magnifier shows nine tiles in a row
type Wall = { id: string; title: string; size: number; colours: string[]; ends: number; open: boolean; tiles: string; at: number; left: number; each: number; done: number };
type Small = { id: string; title: string; ends: number; size: number; colours: string[]; tiles: string };

/** A whole wall as one picture. */
export const WallArt = React.memo(function WallArt({ w, size, svg, children }: { w: Pick<Wall, 'tiles' | 'size' | 'colours'>; size: number; svg?: React.RefObject<any>; children?: React.ReactNode }) {
  const paths = useMemo(() => pathsOf(w.tiles, w.size), [w.tiles, w.size]);
  return <Svg ref={svg} width={size} height={size} viewBox={`0 0 ${w.size} ${w.size}`}><Rect x={0} y={0} width={w.size} height={w.size} fill="#F4F1EA" />{paths.map(([c, d]) => <Path key={c} d={d} fill={colourOf(w.colours, c) ?? '#F4F1EA'} />)}{children}</Svg>;
});

export function TownWall({ route, navigation }: any) {
  const id: string | undefined = route?.params?.id; const all = useRead<{ wall: Wall | null; others: { id: string; title: string }[]; gallery: Small[] }>(id ? null : '/wall'), one = useRead<Wall>(id ? `/wall/${encodeURIComponent(id)}` : null);
  const read = id ? one : all, w = id ? one.d : all.d?.wall ?? null; const open = (x: string) => navigation.push('TownWall', { id: x });
  return <Page title={w?.title ?? $t(K + 'title', 'Town wall')} sub={w ? w.open ? $t(K + 'left', '{t} left').replace('{t}', leftWords(w.ends - Date.now())) : $t(K + 'finished', 'This wall is finished') : undefined} read={read as any}>
    {w ? <Board key={w.id} w={w} /> : read.d ? <LoadState empty={$t(K + 'none', 'There is no wall for your town now. When one opens, you see it here.')} /> : null}
    {!id && all.d?.others.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'more', 'More walls')}</Head><View style={wrap}>{all.d.others.map(x => <Chip key={x.id} label={x.title} onPress={() => open(x.id)} />)}</View></Card> : null}
    {!id && all.d?.gallery.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'gallery', 'Finished walls')}</Head><View style={wrap}>{all.d.gallery.map(x => <Pressable key={x.id} accessibilityRole="button" accessibilityLabel={x.title} onPress={() => open(x.id)} style={{ width: 104, gap: 4 }}><View style={{ borderRadius: 12, overflow: 'hidden' }}><WallArt w={x} size={104} /></View><Text style={[T.small, { color: C.ink, fontWeight: '700' }]}>{x.title}</Text></Pressable>)}</View></Card> : null}</Page>;
}

function Board({ w }: { w: Wall }) {
  const { width } = usePageWindow(), size = Math.min(width - 2 * S.lg, 520), n = w.size, rm = useReduceMotion(), here = useIsFocused(), me = useSession(s => s.activeId); const { run, busy, toast, show } = useDo(); const svg = useRef<any>(null);
  const [tiles, setTiles] = useState(w.tiles), [left, setLeft] = useState(w.left), [at, setAt] = useState<[number, number]>([n >> 1, n >> 1]), [c, setC] = useState('c' <= String.fromCharCode(96 + w.colours.length) ? 'c' : 'a'), [fresh, setFresh] = useState<Tile[]>([]); const seen = useRef(w.at), glow = useRef(new Animated.Value(0)).current;
  const flash = (list: Tile[]) => { if (rm || !list.length) return; setFresh(list); glow.setValue(1); Animated.timing(glow, { toValue: 0, duration: DUR.longer, easing: Easing.out(Easing.quad), useNativeDriver: true }).start(); };
  // others draw at the same time: what is new comes every five seconds while the page is in front, and lights up for a moment
  useEffect(() => { if (!w.open || !here) return; let live = true, asking = false; const t = setInterval(async () => { if (asking || !online() || AppState.currentState !== 'active') return; asking = true; try { const r = await call<{ at: number; tiles: Tile[]; all?: string }>('GET', `/wall/${encodeURIComponent(w.id)}/since?at=${seen.current}`); if (!live) return; seen.current = Math.max(seen.current, r.at); if (r.all) setTiles(r.all); else if (r.tiles.length) { setTiles(x => change(x, n, r.tiles)); flash(r.tiles); } } catch { /* the next look asks again */ } finally { asking = false; } }, 5000); return () => { live = false; clearInterval(t); }; }, [w.id, w.open, here]);
  const [x, y] = at, cx = corner(x, n, R9), cy = corner(y, n, R9), many = Math.min(n, 2 * R9 + 1), cell = Math.floor(Math.min(size, 396) / many), done = filled(tiles); const go = (dx: number, dy: number) => setAt([Math.max(0, Math.min(n - 1, x + dx)), Math.max(0, Math.min(n - 1, y + dy))]);
  const point = (e: any) => setAt([tileAt(e.nativeEvent.locationX, size, n), tileAt(e.nativeEvent.locationY, size, n)]);
  const put = () => { const was = tiles[y * n + x], tile: Tile = [x, y, c]; if (was === c) return; setTiles(v => change(v, n, [tile])); buzz(); void run(async () => { try { return await call<{ at: number; left: number }>('PUT', `/wall/${encodeURIComponent(w.id)}`, { x, y, c }); } catch (e) { setTiles(v => (v[y * n + x] === c ? change(v, n, [[x, y, was]]) : v)); throw e; } }, undefined, r => { setLeft(r.left); flash([tile]); }); };
  const save = () => run(async () => { const b = await new Promise<string>((ok, no) => { const bad = () => no(new Error($t(K + 'no_pic', 'The picture could not be made here.'))); if (!svg.current?.toDataURL) return bad(); const t = setTimeout(bad, 10_000); svg.current.toDataURL((s: string) => { clearTimeout(t); s ? ok(s.replace(/^data:image\/png;base64,/, '').replace(/\s/g, '')) : bad(); }, { width: 1080, height: 1080 }); }); if (await savePng(b, 'loopvib-wall')) show($t(K + 'saved', 'Picture saved')); });
  return <View style={{ gap: S.md }}>
    <View accessible accessibilityRole="image" accessibilityLabel={$t(K + 'about', '{a} of {b} tiles are coloured').replace('{a}', String(done)).replace('{b}', String(n * n))} onStartShouldSetResponder={() => w.open} onMoveShouldSetResponder={() => w.open} onResponderTerminationRequest={() => false} onResponderGrant={point} onResponderMove={point} style={{ alignSelf: 'center', width: size, height: size, borderRadius: 16, overflow: 'hidden', borderWidth: 1, borderColor: C.line }}>
      <View pointerEvents="none"><WallArt w={{ ...w, tiles }} size={size} svg={svg} />
        {fresh.length ? <Animated.View style={{ position: 'absolute', left: 0, top: 0, opacity: glow }}><Svg width={size} height={size} viewBox={`0 0 ${n} ${n}`}>{fresh.slice(0, 200).map(([a, b], i) => <Rect key={i} x={a - 0.35} y={b - 0.35} width={1.7} height={1.7} rx={0.4} fill="none" stroke="#6A4DFF" strokeWidth={0.45} />)}</Svg></Animated.View> : null}
        {w.open ? <View style={{ position: 'absolute', left: cx / n * size, top: cy / n * size, width: many / n * size, height: many / n * size, borderWidth: 2, borderColor: '#0E1838', borderRadius: 4 }}><View style={{ flex: 1, borderWidth: 1, borderColor: '#fff', borderRadius: 2 }} /></View> : null}</View></View>
    <View accessible accessibilityLabel={$t(K + 'about', '{a} of {b} tiles are coloured').replace('{a}', String(done)).replace('{b}', String(n * n))} style={{ height: 8, borderRadius: 4, backgroundColor: C.track, overflow: 'hidden' }}><View style={{ width: `${Math.round(done / (n * n) * 100)}%`, height: 8, backgroundColor: C.violet }} /></View>
    {w.open ? <Card style={{ gap: S.sm, alignItems: 'center' }}>
      <View style={line}><IconBtn name="back" label={$t(K + 'to_left', 'One tile to the left')} onPress={() => go(-1, 0)} />
        <View style={{ width: cell * many, height: cell * many, borderRadius: 12, overflow: 'hidden', flexDirection: 'row', flexWrap: 'wrap' }}>{Array.from({ length: many * many }, (_, i) => { const tx = cx + i % many, ty = cy + Math.floor(i / many), me = tx === x && ty === y, col = colourOf(w.colours, tiles[ty * n + tx]); return <Pressable key={i} accessible={false} onPress={() => setAt([tx, ty])} style={{ width: cell, height: cell, backgroundColor: col ?? '#F4F1EA', borderWidth: me ? 3 : 0.5, borderColor: me ? inkOn(col ?? '#F4F1EA') : 'rgba(14,24,56,.10)' }} />; })}</View>
        <IconBtn name="chevron" label={$t(K + 'to_right', 'One tile to the right')} onPress={() => go(1, 0)} /></View>
      <View style={line}><Btn small kind="ghost" title={$t(K + 'up', 'Up')} onPress={() => go(0, -1)} /><Text accessibilityLiveRegion="polite" style={T.small}>{$t(K + 'where', 'Row {r}, column {c}').replace('{r}', String(y + 1)).replace('{c}', String(x + 1))}</Text><Btn small kind="ghost" title={$t(K + 'down', 'Down')} onPress={() => go(0, 1)} /></View>
      <View style={[wrap, { justifyContent: 'center', gap: 6 }]}>{w.colours.map((h, i) => { const k = String.fromCharCode(97 + i); return <Pressable key={k} accessibilityRole="radio" accessibilityState={{ checked: c === k }} accessibilityLabel={$t(K + 'colour', 'Colour {n}').replace('{n}', String(i + 1))} onPress={() => setC(k)} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: c === k ? 40 : 32, height: c === k ? 40 : 32, borderRadius: 20, backgroundColor: h, borderWidth: c === k ? 3 : 1, borderColor: c === k ? C.violet : C.line }} /></Pressable>; })}</View>
      <Btn title={$t(K + 'put', 'Put my tile here')} disabled={busy || left < 1 || tiles[y * n + x] === c} onPress={put} style={{ alignSelf: 'stretch' }} />
      <Note>{left > 0 ? $t(K + 'you_have', 'You can put {n} more tiles today').replace('{n}', String(left)) : $t(K + 'no_more', 'Your tiles for today are on the wall. New ones come tomorrow.')}</Note>
      <Note>{$t(K + 'private', 'Nobody sees who put which tile.')}</Note><Btn small kind="ghost" icon="flag" title={$t(K + 'flag', 'Report the drawing here')} disabled={busy} onPress={() => run(() => speakUp(call, me, { category: 'violation', targetType: 'wall', targetId: w.id, details: `Row ${y + 1}, column ${x + 1}` }), $t(K + 'flagged', 'Reported. Our team looks at it.'))} /></Card>
      : <Btn icon="download" title={$t(K + 'save', 'Save the picture')} disabled={busy} onPress={save} />}{toast}</View>;
}

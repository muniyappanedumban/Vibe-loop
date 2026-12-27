// The way to a place, inside the map (owner yes 14 Dec 2026; off). Start: the person's own place, asked for only on their tap, or the middle of the map.
// The two points go to our own server for the answer and are not kept. No traffic: the card says so.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import Svg, { Circle, Polyline } from 'react-native-svg';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip } from './UI';
import { useMapLook, WayFacts } from './MapLook';
import { call } from '../lib/api';
import { At, pinAt } from '../lib/cityMap';
import type { MyPlace } from '../lib/myPlaces';
import { WayDoors } from './engines/live27/roadRide';
import { BY, By, Way, linePoints, metres, minutes, reachAt } from '../lib/tripRoute';

const K = 'app.components.MapRoute.';
const SIGN: Record<string, string> = { start: '●', left: '←', right: '→', straight: '↑', turnback: '↶', circle: '↻', ferry: '≈', end: '◎' };

const MOST_STOPS = 8;      // as the server takes
export function RouteLine({ pts, mid, z, w, h, via }: { via?: At[]; pts: At[]; mid: At; z: number; w: number; h: number }) {
  if (pts.length < 2 || !w) return null; const p = linePoints(pts, mid, z, w, h), a = pinAt(pts[0], mid, z, w, h), b = pinAt(pts[pts.length - 1], mid, z, w, h);
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0 }}><Svg width={w} height={h}>
    <Polyline points={p} fill="none" stroke="#fff" strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" /><Polyline points={p} fill="none" stroke={C.violet} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
    {via?.map((s, i) => { const q = pinAt(s, mid, z, w, h); return <Circle key={i} cx={q.left} cy={q.top} r={7} fill={C.violet} stroke="#fff" strokeWidth={3} />; })}
    <Circle cx={a.left} cy={a.top} r={7} fill="#fff" stroke={C.violet} strokeWidth={4} /><Circle cx={b.left} cy={b.top} r={8} fill={C.pink} stroke="#fff" strokeWidth={3} /></Svg></View>;
}

export function RoutePanel({ side, to, middle, myPlace, onWay, onCost, stopsOn, places, onKeep }: { /** opened from a booking: keep this way with it */ onKeep?: (w: Way, by: By) => Promise<void>; side: string; to: { name: string; lat: number; lng: number }; middle: At; myPlace: () => Promise<At | null>; onWay: (w: Way | null, via?: At[]) => void; stopsOn?: boolean; places?: MyPlace[]; onCost?: (km: number, by: By) => void }) {
  const [from, setFrom] = useState<{ at: At; mine: boolean } | null>(null); const [by, setBy] = useState<By>('car'); const [ways, setWays] = useState<Way[] | null>(null); const [n, setN] = useState(0);
  const [noToll, setNoToll] = useState(false); const [via, setVia] = useState<(At & { name: string })[]>([]); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [all, setAll] = useState(false); const [kept, setKept] = useState<Way | null>(null); const live = useRef(0);
  useEffect(() => () => { live.current = -1; onWay(null); }, []);
  useEffect(() => { if (!from) return; const me = ++live.current; setBusy(true); setErr(''); setAll(false);
    call<{ ways: Way[] }>('POST', '/travel/route', { start: from.at, to: { lat: to.lat, lng: to.lng }, by, avoidTolls: noToll, side, ...(via.length ? { via: via.map(s => ({ lat: s.lat, lng: s.lng })) } : {}) })
      .then(r => { if (me !== live.current) return; setWays(r.ways); setN(0); onWay(r.ways[0] ?? null, via); })
      .catch(e => { if (me !== live.current) return; setWays(null); onWay(null); setErr(e?.message ?? $t(K + 'fail', "Directions aren't available right now.")); })
      .finally(() => { if (me === live.current) setBusy(false); }); }, [from, by, noToll, to.lat, to.lng, via]);
  const add = (p: At & { name: string }) => { if (via.length < MOST_STOPS) setVia([...via, { lat: p.lat, lng: p.lng, name: p.name }]); };
  const mine = async () => { setBusy(true); const at = await myPlace(); setBusy(false); if (at) setFrom({ at, mine: true }); };
  const w = ways?.[n], look = useMapLook();
  const keep = async () => { if (!w || !onKeep || busy) return; setBusy(true); setErr(''); try { await onKeep(w, by); if (live.current >= 0) setKept(w); } catch (e: any) { if (live.current >= 0) setErr(e?.message ?? $t(K + 'not_kept', 'Not kept. Try again.')); } finally { if (live.current >= 0) setBusy(false); } };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t(K + 'title', "Directions")}</Text>
    <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'from', "Start from")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
      <Chip icon="pin" label={$t(K + 'mine', "My place")} active={!!from?.mine} onPress={mine} /><Chip icon="compass" label={$t(K + 'middle', "Middle of the map")} active={!!from && !from.mine} onPress={() => setFrom({ at: middle, mine: false })} /></View>
    {stopsOn ? <><Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'stops', 'Stops on the way')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        {via.map((s, i) => <Chip key={i} icon="close" active label={`${i + 1}. ${s.name}`} onPress={() => setVia(via.filter((_, j) => j !== i))} />)}
        {via.length < MOST_STOPS ? <Chip icon="plus" label={$t(K + 'add_middle', 'Middle of the map')} onPress={() => add({ ...middle, name: `${$t(K + 'stop', 'Stop')} ${via.length + 1}` })} /> : null}
        {via.length < MOST_STOPS ? places?.map(p => <Chip key={p.id} icon="plus" label={p.kind === 'home' ? $t('app.components.PlaceTools.home', 'Home') : p.kind === 'work' ? $t('app.components.PlaceTools.work', 'Work') : p.name} onPress={() => add(p)} />) : null}</View>
      <Text style={[T.small, { marginTop: 4 }]}>{via.length ? $t(K + 'stops_drop', 'Tap a stop to take it off.') : $t(K + 'stops_help', 'Drag the map to a place, then add its middle as a stop.')}</Text></> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'by', "Going by")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{BY.map(b => <Chip key={b.key} label={$t(K + b.key, b.name)} active={by === b.key} onPress={() => setBy(b.key)} />)}
      {by !== 'walk' ? <Chip label={$t(K + 'no_toll', "Avoid tolls")} active={noToll} onPress={() => setNoToll(!noToll)} /> : null}</View>
    <View accessibilityLiveRegion="polite">
      {busy ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'finding', "Finding the way…")}</Text> : null}
      {err ? <Text style={[T.body, { marginTop: S.sm, color: C.danger }]}>{err}</Text> : null}
      {w && !busy ? <>{look ? <WayFacts facts={[[`${w.km} km`, $t(K + 'by_road', 'By road')], [minutes(w.min), $t(K + 'about', 'About')], [reachAt(w.min, new Date()), $t(K + 'there_at', 'There at')]]} /> : <Text style={[T.h2, { marginTop: S.sm }]}>{`${minutes(w.min)} · ${w.km} km`}</Text>}
        <Text style={T.small}>{[look ? '' : `${$t(K + 'reach', "Reach about")} ${reachAt(w.min, new Date())}`, w.toll ? $t(K + 'toll', "toll on the way") : '', w.ferry ? $t(K + 'ferry', "has a ferry") : ''].filter(Boolean).join(' · ')}</Text></> : null}
    </View>
    {w?.stops && !busy ? w.stops.map((p, i) => <Text key={i} style={[T.small, { marginTop: 4 }]}>{`${via[i]?.name ? `${i + 1}. ${via[i].name}` : to.name}: ${p.km} km, ${minutes(p.min)}`}</Text>) : null}
    {ways && ways.length > 1 && !busy ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{ways.map((x, i) => <Chip key={i} label={`${$t(K + 'way', "Way")} ${i + 1} · ${minutes(x.min)}`} active={i === n} onPress={() => { setN(i); setAll(false); onWay(x); }} />)}</View> : null}
    {w && !busy ? <View style={{ marginTop: S.sm }}>
      {(all ? w.steps : w.steps.slice(0, 6)).map((s, i) => <View key={i} style={{ flexDirection: 'row', gap: 10, paddingVertical: vsp(8), borderTopWidth: i ? 1 : 0, borderTopColor: C.line }}>
        <Text accessible={false} style={[T.h3, { width: 22, textAlign: 'center', color: C.violet }]}>{SIGN[s.turn] ?? '↑'}</Text><Text style={[T.body, { flex: 1 }]}>{s.text}</Text>{s.m ? <Text style={T.small}>{metres(s.m)}</Text> : null}</View>)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
        {w.steps.length > 6 ? <Btn small kind="ghost" title={all ? $t(K + 'less', "Show fewer turns") : `${$t(K + 'more', "Show all turns")} (${w.steps.length})`} onPress={() => setAll(!all)} /> : null}
        {onCost && by !== 'walk' ? <Btn small kind="ghost" icon="cash" title={$t(K + 'cost', "Trip cost")} onPress={() => onCost(w.km, by)} /> : null}</View>
      {onKeep ? kept === w ? <Text style={[T.small, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{$t(K + 'kept', 'Kept. Your booking says when to leave.')}</Text> : <Btn small icon="check" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'keep', 'Keep with my booking')} onPress={keep} /> : null}<WayDoors to={to} by={by} side={side} />
      <Text style={[T.small, { marginTop: S.sm, color: C.inkSoft }]}>{$t(K + 'note', "From open map data. It doesn't know traffic, road work or weather. Follow the signs on the road.")}</Text></View> : null}
  </Card>;
}

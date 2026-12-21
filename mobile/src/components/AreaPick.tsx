// Ads: small areas drawn on the admin's map background (adsSmallZones, OFF). Tap the map for a corner, or move the map and press "Corner here".
// Nothing here asks for the person's location; without a background there is no map to draw on, so the part says so.
import { vfs, vsp } from '../theme/tokens';
import React, { useMemo, useRef, useState } from 'react';
import { Image, PanResponder, Pressable, Text, View } from 'react-native';
import Svg, { Circle, Polygon, Polyline } from 'react-native-svg';
import { C, S, T } from '../theme/tokens';
import { Btn, Row } from './UI';
import { LocationPicker } from './LocationPicker';
import { t as $t } from '../lib/config';
import { INDIA, TILE, pan, pinAt, tilesFor, tileUrl, zoomBy, type At } from '../lib/cityMap';
import { areaProblem, type Area } from '../lib/shopAd';

const K = 'app.components.AreaPick.', H = 300;
export function AreaPick({ areas, onChange, max, minKm, bg }: { areas: Area[]; onChange: (a: Area[]) => void; max: number; minKm: number; bg?: { url: string; credit?: string } | null }) {
  const [w, setW] = useState(0), [mid, setMid] = useState<At>(areas[0] ? { lat: areas[0].points[0][0], lng: areas[0].points[0][1] } : INDIA), [z, setZ] = useState(areas[0] ? 12 : 4);
  const [pts, setPts] = useState<[number, number][]>([]), [find, setFind] = useState(false), [tried, setTried] = useState(false);
  const now = useRef({ mid, z }); now.current = { mid, z }; const from = useRef(mid);
  const drag = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6, onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { from.current = now.current.mid; },
    onPanResponderMove: (_, g) => setMid(pan(from.current, now.current.z, g.dx, g.dy)) }), []);
  const corner = (p: At) => { if (pts.length < 50) setPts(l => [...l, [+p.lat.toFixed(4), +p.lng.toFixed(4)]]); setTried(false); };
  const xy = (l: [number, number][]) => l.map(([lat, lng]) => { const p = pinAt({ lat, lng }, mid, z, w, H); return `${p.left},${p.top}`; }).join(' ');
  const no = areaProblem(pts, minKm), full = areas.length >= max;
  const add = () => { if (no) return setTried(true); let n = 1; while (areas.some(a => a.name === `Area ${n}`)) n++; onChange([...areas, { name: `Area ${n}`, points: pts }]); setPts([]); };
  if (!bg?.url) return <View style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'title', 'Small areas on the map')}</Text><Text style={T.small}>{$t(K + 'no_map', 'The map isn’t set up yet, so areas can’t be drawn.')}</Text></View>;
  return <View style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t(K + 'title', 'Small areas on the map')}</Text><Text style={T.small}>{$t(K + 'sub', 'Up to {n}. People inside any of them see the ad.').replace('{n}', String(max))}</Text>
    {areas.map((a, i) => <Row key={a.name} icon="pin" title={a.name} sub={$t(K + 'corners', '{n} corners').replace('{n}', String(a.points.length))} right={<Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => onChange(areas.filter((_, n) => n !== i))} />} />)}
    {full ? null : <><Btn small kind="ghost" icon="search" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'find', 'Find a town')} onPress={() => setFind(true)} />
      <LocationPicker visible={find} onClose={() => setFind(false)} onPick={p => { if (p?.lat != null && p.lng != null) { setMid({ lat: p.lat, lng: p.lng }); setZ(13); } }} /></>}
    <View onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} {...drag.panHandlers} style={{ height: H, borderRadius: 16, overflow: 'hidden', backgroundColor: C.line, marginTop: S.sm }}>
      {(w ? tilesFor(mid, z, w, H) : []).map(t => <Image key={`${t.z}/${t.x}/${t.y}/${t.left}`} source={{ uri: tileUrl(bg.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />)}
      {w ? <Svg width={w} height={H} style={{ position: 'absolute' }} pointerEvents="none">
        {areas.map(a => <Polygon key={a.name} points={xy(a.points)} fill={C.violet + '33'} stroke={C.violet} strokeWidth={2} />)}
        {pts.length > 2 ? <Polygon points={xy(pts)} fill={C.violet + '26'} stroke={C.violet} strokeWidth={2} strokeDasharray="6 4" /> : pts.length ? <Polyline points={xy(pts)} fill="none" stroke={C.violet} strokeWidth={2} /> : null}
        {pts.map(([lat, lng], i) => { const p = pinAt({ lat, lng }, mid, z, w, H); return <Circle key={i} cx={p.left} cy={p.top} r={6} fill={C.violet} stroke={C.surface} strokeWidth={2} />; })}
        {full ? null : <Circle cx={w / 2} cy={H / 2} r={9} fill="none" stroke={C.ink} strokeWidth={2} />}
      </Svg> : null}
      {full ? null : <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'map', 'Map. Tap for a corner, or use Corner here.')} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }} onPress={e => { const n = e.nativeEvent as any, x = n.locationX ?? n.offsetX, y = n.locationY ?? n.offsetY; if (Number.isFinite(x) && Number.isFinite(y)) corner(pan(mid, z, w / 2 - x, H / 2 - y)); }} />}
      {bg.credit ? <Text pointerEvents="none" style={{ position: 'absolute', left: 6, bottom: 4, fontSize: vfs(10), color: C.ink, backgroundColor: C.surface + 'CC', paddingHorizontal: vsp(4), borderRadius: 4 }}>{bg.credit}</Text> : null}
    </View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
      <Btn small kind="ghost" title={$t(K + 'closer', 'Closer')} onPress={() => setZ(zoomBy(z, 1))} /><Btn small kind="ghost" title={$t(K + 'wider', 'Wider')} onPress={() => setZ(zoomBy(z, -1))} />
      {full ? null : <><Btn small kind="ghost" title={$t(K + 'here', 'Corner here')} onPress={() => corner(mid)} />{pts.length ? <><Btn small kind="ghost" title={$t(K + 'undo', 'Undo corner')} onPress={() => setPts(pts.slice(0, -1))} /><Btn small title={$t(K + 'add', 'Add this area')} onPress={add} /></> : null}</>}
    </View>
    {tried && no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{no}</Text> : pts.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'not_yet', 'This area isn’t added yet.')}</Text> : null}
  </View>;
}

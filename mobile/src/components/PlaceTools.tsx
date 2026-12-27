// Parts of the one place picker (LocationPicker, `exact` pages only): the person's own places, and a map that moves under a pin that stands still.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Image, PanResponder, Pressable, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { useSession } from '../lib/api';
import { pan, TILE, tilesFor, tileUrl, zoomBy, type At } from '../lib/cityMap';
import { dropPlace, keepPlace, loadPlaces, useMyPlaces, type Kind, type MyPlace } from '../lib/myPlaces';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Chip } from './UI';
import { Icon } from './Icon';
import { MAP_CORNER, MapMark, MapRound, useMapLook } from './MapLook';

const K = 'app.components.PlaceTools.', H = 230;
/** Asked once when a picker opens; both switches off and nothing is asked. */
export function usePlaceTools(visible: boolean) {
  const own = useSwitch('myPlaces'), pin = useSwitch('pinMove'), of = useSession(s => s.activeId), m = useMyPlaces(); const on = visible && (own || pin);
  useEffect(() => { if (on) void loadPlaces(); }, [on, of]);
  const d = m.of === of ? m.d : null;
  return { places: own && d?.open ? d : null, map: pin ? d?.map ?? null : null };
}

export function MyPlaceChips({ items, onPick, onErr }: { items: MyPlace[]; onPick: (p: MyPlace) => void; onErr: (m: string) => void }) {
  const [edit, setEdit] = useState(false), [busy, setBusy] = useState(false); if (!items.length) return null;
  const drop = async (id: string) => { if (busy) return; setBusy(true); try { await dropPlace(id); } catch (e: any) { onErr(e.message); } finally { setBusy(false); } };
  const word = (p: MyPlace) => (p.kind === 'home' ? $t(K + 'home', 'Home') : p.kind === 'work' ? $t(K + 'work', 'Work') : p.name);
  return <View style={{ gap: S.sm }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{items.map(p => <Chip key={p.id} label={edit && p.from === 'mine' ? `${word(p)} ×` : word(p)} onPress={() => (edit ? (p.from === 'mine' ? drop(p.id) : undefined) : onPick(p))} />)}
      {items.some(p => p.from === 'mine') ? <Chip label={edit ? $t(K + 'ready', 'Ready') : $t(K + 'take_away', 'Take one away')} active={edit} onPress={() => setEdit(!edit)} /> : null}</View>
    {edit ? <Text style={T.small}>{$t(K + 'edit_help', 'Tap a place to take it off your list. Shop addresses are taken away in the Shop.')}</Text> : null}
  </View>;
}

/** Under a chosen place: keep it for next time. */
export function KeepPlace({ name, at, onErr }: { name: string; at: At; onErr: (m: string) => void }) {
  const [done, setDone] = useState<Kind | null>(null), [busy, setBusy] = useState(false); useEffect(() => setDone(null), [name, at.lat, at.lng]);
  const keep = async (kind: Kind) => { if (busy) return; setBusy(true); try { await keepPlace({ kind, name: name.slice(0, 60), ...at }); setDone(kind); } catch (e: any) { onErr(e.message); } finally { setBusy(false); } };
  if (done) return <Text style={T.small} accessibilityLiveRegion="polite">{$t(K + 'kept', 'Kept. Only you see your list.')}</Text>;
  return <View style={{ gap: S.xs }}><Text style={T.small}>{$t(K + 'keep_as', 'Keep this place as')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
    <Chip label={$t(K + 'home', 'Home')} onPress={() => keep('home')} /><Chip label={$t(K + 'work', 'Work')} onPress={() => keep('work')} /><Chip label={$t(K + 'other', 'Other')} onPress={() => keep('other')} /></View></View>;
}

/** The pin stands in the middle; the map is dragged under it. onMove is told only after a drag by hand. */
export function PinMove({ at, map, onMove }: { at: At; map: { url: string; credit?: string }; onMove: (p: At) => void }) {
  const look = useMapLook(); const [mid, setMid] = useState(at), [z, setZ] = useState(16), [w, setW] = useState(0); const now = useRef({ mid: at, z: 16 }), from = useRef(at), told = useRef(onMove); told.current = onMove; now.current = { mid, z };
  useEffect(() => { if (at.lat !== now.current.mid.lat || at.lng !== now.current.mid.lng) setMid(at); }, [at.lat, at.lng]);
  const hand = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => false, onMoveShouldSetPanResponderCapture: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 4, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: () => { from.current = now.current.mid; }, onPanResponderMove: (_, g) => setMid(pan(from.current, now.current.z, g.dx, g.dy)),
    onPanResponderRelease: (_, g) => { const p = pan(from.current, now.current.z, g.dx, g.dy); setMid(p); told.current(p); } }), []);
  const step = (dx: number, dy: number) => { const p = pan(mid, z, dx, dy); setMid(p); onMove(p); };      // also without dragging: screen readers and one hand
  return <View style={{ gap: S.xs }}>
    <View {...hand.panHandlers} onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} accessible accessibilityRole="adjustable" accessibilityLabel={$t(K + 'map', 'Map. Move it until the pin stands on the right spot')}
      accessibilityActions={[['north', $t(K + 'north', 'Pin to the north')], ['south', $t(K + 'south', 'Pin to the south')], ['west', $t(K + 'west', 'Pin to the west')], ['east', $t(K + 'east', 'Pin to the east')]].map(([name, label]) => ({ name, label }))}
      onAccessibilityAction={e => { const a = e.nativeEvent.actionName; step(a === 'west' ? 24 : a === 'east' ? -24 : 0, a === 'north' ? 24 : a === 'south' ? -24 : 0); }}
      style={{ height: H, borderRadius: look ? MAP_CORNER : R.lg, overflow: 'hidden', backgroundColor: C.violetSoft }}>
      {w ? tilesFor(mid, z, w, H, 24).map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(map.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />) : null}
      <View pointerEvents="none" style={{ position: 'absolute', left: w / 2 - 17, top: H / 2 - 34 }}><Icon name="pin" size={34} color="#C2253C" /></View>
      {look ? <View pointerEvents="none" style={{ position: 'absolute', left: 12, bottom: 12 }}><MapMark name="VibeMap" /></View> : null}
      {map.credit ? <Text pointerEvents="none" style={{ position: 'absolute', ...(look ? { right: 14, bottom: 14 } : { left: 6, bottom: 4 }), fontSize: vfs(10), color: '#14161c', backgroundColor: '#ffffffcc', paddingHorizontal: vsp(4), borderRadius: 4 }}>{map.credit}</Text> : null}
    </View>
    {look ? <View style={{ position: 'absolute', right: 10, top: H - 140, gap: 8 }}><MapRound icon="plus" label={$t(K + 'nearer', 'Nearer')} onPress={() => setZ(zoomBy(z, 1))} /><MapRound icon={'minus' as any} label={$t(K + 'farther', 'Farther')} onPress={() => setZ(zoomBy(z, -1))} /></View> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.small, { flex: 1 }]}>{$t(K + 'move', 'Move the map until the pin stands on the right spot.')}</Text>
      {look ? null : <><Btn small kind="ghost" title={$t(K + 'nearer', 'Nearer')} onPress={() => setZ(zoomBy(z, 1))} /><Btn small kind="ghost" title={$t(K + 'farther', 'Farther')} onPress={() => setZ(zoomBy(z, -1))} /></>}</View>
  </View>;
}

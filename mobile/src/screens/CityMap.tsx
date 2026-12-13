// City view (maps, owner 13 Dec 2026; off). A map of public places inside Places and travel: drag to move, + and - to zoom, tap a pin.
// The background is the one the admin chose for every map; none chosen = a plain ground with the pins. Layers (metro, buses, airports) each
// have their own admin switch. Only imported public places are shown: never a person, and the phone's own position is never asked for.
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Image, PanResponder, Pressable, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Screen, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { Side, TravelItem, far, mapLink, useTravelOn } from '../lib/travel';
import { At, INDIA, LAYER_NAMES, MapInfo, TILE, pan, pinsIn, tileUrl, tilesFor, zoomBy } from '../lib/cityMap';
import { word } from './Travel';

const H = 420;
export function CityMap({ route, navigation }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const open = useTravelOn('travelMap', side); const canSave = useTravelOn('travelList', side);
  const [info, setInfo] = useState<MapInfo | null>(null); const [err, setErr] = useState<string | null>(null); const [w, setW] = useState(0);
  const start: At | null = route?.params?.lat != null && route?.params?.lng != null ? { lat: Number(route.params.lat), lng: Number(route.params.lng) } : null;
  const [mid, setMid] = useState<At>(start ?? INDIA); const [z, setZ] = useState(start ? 14 : 5); const [layer, setLayer] = useState('places');
  const [items, setItems] = useState<TravelItem[]>([]); const [sel, setSel] = useState<TravelItem | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = () => { setErr(null); call<MapInfo>('GET', `/travel/map?side=${side}`).then(setInfo).catch(e => setErr(e?.message ?? 'Could not load the map')); };
  useEffect(() => { if (open) load(); }, [open]);
  // places are asked for only when the map has come to rest, and only from a zoom where they can be told apart
  const at = `${mid.lat.toFixed(3)},${mid.lng.toFixed(3)}`;
  useEffect(() => {
    if (!info || z < 11) { setItems([]); return; }
    let live = true; const id = setTimeout(() => call<{ places: TravelItem[] }>('GET', `/travel/map/places?side=${side}&layer=${layer}&lat=${mid.lat.toFixed(4)}&lng=${mid.lng.toFixed(4)}`)
      .then(r => { if (live) setItems(r.places); }).catch(() => { if (live) setItems([]); }), 350);
    return () => { live = false; clearTimeout(id); };
  }, [info, at, layer, z >= 11]);
  const from = useRef(mid); const zr = useRef(z); zr.current = z; const midR = useRef(mid); midR.current = mid;
  const drag = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6,
    onPanResponderGrant: () => { from.current = midR.current; },
    onPanResponderMove: (_, g) => setMid(pan(from.current, zr.current, g.dx, g.dy)),
  }), []);
  if (!open) return <Screen><Header title={$t("app.screens.CityMap.title", "City view")} /><Text style={T.small}>{$t("app.screens.CityMap.off", "The map isn't available right now.")}</Text></Screen>;
  const tiles = info?.tiles && w ? tilesFor(mid, z, w, H) : []; const pins = w ? pinsIn(items, mid, z, w, H) : [];
  const layers = ['places', ...(info?.layers ?? [])];
  const save = (p: TravelItem) => { if (busy) return; setBusy(true); call('POST', `/travel/list?side=${side}`, { place: p.name })
    .then(() => show($t("app.screens.CityMap.saved", "Saved to your travel list"))).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.CityMap.title", "City view")} sub={$t("app.screens.CityMap.sub", "Public places on a map. Drag to move.")} />
    <LoadState loading={!info && !err} err={err} onRetry={load} />
    {info ? <>
      {info.cities.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}>
        {layers.map(l => <Chip key={l} label={LAYER_NAMES[l] ?? l} icon={l === 'places' ? 'pin' : 'layers'} active={layer === l} onPress={() => { setLayer(l); setSel(null); }} />)}
      </View> : null}
      <View onLayout={e => setW(e.nativeEvent.layout.width)} {...drag.panHandlers} accessibilityLabel={$t("app.screens.CityMap.map", "Map")}
        style={{ height: H, borderRadius: R.md, overflow: 'hidden', backgroundColor: C.violet + '14', borderWidth: 1, borderColor: C.line }}>
        {tiles.map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(info.tiles!.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />)}
        {pins.map(p => <Pressable key={p.i.id} onPress={() => setSel(p.i)} accessibilityRole="button" accessibilityLabel={`${p.i.name}, ${word(p.i.kind)}`} hitSlop={8}
          style={{ position: 'absolute', left: p.left - 15, top: p.top - 30, width: 30, height: 30, borderRadius: 15, alignItems: 'center', justifyContent: 'center', backgroundColor: sel?.id === p.i.id ? C.pink : C.violet, borderWidth: 2, borderColor: '#fff' }}>
          <Icon name="pin" size={15} color="#fff" /></Pressable>)}
        <View style={{ position: 'absolute', right: 10, top: 10, gap: 8 }}>
          {([['plus', 1, 'Zoom in'], ['minus', -1, 'Zoom out']] as const).map(([n, d, l]) => <Pressable key={n} onPress={() => setZ(zoomBy(z, d))} accessibilityRole="button" accessibilityLabel={l}
            style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
            {n === 'plus' ? <Icon name="plus" size={20} color={C.ink} /> : <View style={{ width: 14, height: 2, borderRadius: 1, backgroundColor: C.ink }} />}</Pressable>)}
        </View>
        {info.tiles?.credit ? <Text style={{ position: 'absolute', left: 6, bottom: 4, fontSize: 10, color: C.ink, backgroundColor: C.surface + "CC", paddingHorizontal: 4, borderRadius: 4 }}>{info.tiles.credit}</Text> : null}
      </View>
      {!info.tiles ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CityMap.no_ground", "The map background isn't set yet, so only the places are shown.")}</Text> : null}
      {z < 11 ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CityMap.zoom_in", "Zoom in, or pick a city, to see places.")}</Text>
        : !pins.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CityMap.none_here", "No places here yet.")}</Text> : null}
      {sel ? <Card style={{ marginTop: S.md }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={2}>{sel.name}</Text>
          <Text style={T.small}>{[word(sel.kind), sel.hours, far(sel.km)].filter(Boolean).join(' · ')}</Text></View>
          <Pressable onPress={() => setSel(null)} accessibilityRole="button" accessibilityLabel="Close" hitSlop={10}><Icon name="close" size={20} color={C.ink} /></Pressable></View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
          {info.googleLink ? <Btn small kind="ink" icon="compass" title={$t("app.screens.CityMap.google", "Open in Google Maps")} onPress={() => openLinkSafely(mapLink(sel.lat, sel.lng))} /> : null}
          {info.sendPlace ? <Btn small kind="ink" icon="send" title={$t("app.screens.CityMap.send", "Send in Hush")} onPress={() => navigation.navigate('ShareToChat', { type: 'place', id: sel.id, title: sel.name, lat: sel.lat, lng: sel.lng })} /> : null}
          {canSave ? <Btn small kind="ghost" icon="bookmark" disabled={busy} title={$t("app.screens.CityMap.save", "Save")} onPress={() => save(sel)} /> : null}
        </View></Card> : null}
      {info.cities.length ? <View style={{ marginTop: S.md }}><Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.CityMap.cities", "Cities")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{info.cities.map(c => <Chip key={c.area} label={c.area} icon="pin" onPress={() => go(c)} />)}</View></View>
        : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.CityMap.no_cities", "No city has been added yet.")}</Text>}
    </> : null}
  </Screen>{toast}</View>;
  function go(c: At) { setMid({ lat: c.lat, lng: c.lng }); setZ(13); setSel(null); }
}

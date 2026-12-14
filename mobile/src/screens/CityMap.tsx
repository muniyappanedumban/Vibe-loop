// City view (maps, owner 13 Dec 2026; off). A map of public places inside Places and travel: drag to move, + and - to zoom, tap a pin.
// The background is the one the admin chose for every map; none chosen = a plain ground with the pins. Layers (metro, buses, airports) each
// have their own admin switch. Only imported public places are shown: never a person, and the phone's own position is never asked for.
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Image, PanResponder, Pressable, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { PlaceReviews } from '../components/PlaceReviews';
import { AddPlace, ReportPlace } from '../components/PlaceSuggest';
import { addSeen, clearSeen, loadSeen } from '../lib/placeHistory';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { Side, TravelItem, far, mapLink, useTravelOn } from '../lib/travel';
import { At, INDIA, LAYER_NAMES, MapInfo, NEAR_ICON, NEAR_ZOOM, nearLayer, SavedMap, Seen, TILE, Village, VILLAGE_ZOOM, findable, villageLine, holderOf, packMb, pan, pinsIn, savedPlacesNear, tileUrl, tilesFor, zoomBy } from '../lib/cityMap';
import { localTile, removeCity, saveCity, savedMaps } from '../lib/offlineMap';
import { word } from './Travel';

const H = 420;
export function CityMap({ route, navigation }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const open = useTravelOn('travelMap', side); const canSave = useTravelOn('travelList', side);
  const [info, setInfo] = useState<MapInfo | null>(null); const [err, setErr] = useState<string | null>(null); const [w, setW] = useState(0);
  const start: At | null = route?.params?.lat != null && route?.params?.lng != null ? { lat: Number(route.params.lat), lng: Number(route.params.lng) } : null;
  const [mid, setMid] = useState<At>(start ?? INDIA); const [z, setZ] = useState(start ? 14 : 5); const [layer, setLayer] = useState('places');
  const [items, setItems] = useState<TravelItem[]>([]); const [sel, setSel] = useState<TravelItem | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  // VibeMap offline: cities kept on this phone. With no network the map opens from them (pictures and places), marked "Offline".
  const [kept, setKept] = useState<SavedMap[]>([]); const [city, setCity] = useState<string | null>(null); const [prog, setProg] = useState<[number, number] | null>(null); const [off, setOff] = useState(false); const stop = useRef(false);
  useEffect(() => { savedMaps().then(setKept).catch(() => {}); return () => { stop.current = true; }; }, []);
  const load = () => { setErr(null); call<MapInfo>('GET', `/travel/map?side=${side}`).then(i => { setOff(false); setInfo(i); }).catch(async e => {
    const k = await savedMaps().catch(() => [] as SavedMap[]);
    if (k.length && e?.status == null) { setKept(k); setOff(true); setInfo({ tiles: null, cities: k.map(s => ({ area: s.area, places: s.places.length, lat: s.mid.lat, lng: s.mid.lng })), layers: [], sendPlace: false, googleLink: false, googleMap: false, offline: false }); }
    else setErr(e?.message ?? 'Could not load the map'); }); };
  const keepCity = (area: string) => { if (prog) return; stop.current = false; setProg([0, 0]);
    saveCity(side, area, (d, n) => setProg([d, n]), () => stop.current).then(k => { setKept(k); if (k.some(s => s.area === area)) show($t("app.screens.CityMap.kept", "Saved on this phone. It opens without internet.")); })
      .catch(e => show(e?.message ?? 'Not saved', 'err')).finally(() => setProg(null)); };
  useEffect(() => { if (open) load(); }, [open]);
  // Near me: asks the phone once, with the phone's own permission box, and only moves the map there. Nothing is sent but the map's middle, as for any place search.
  const [locating, setLocating] = useState(false);
  const [seen, setSeen] = useState<Seen[]>([]); const histOn = info?.history === true;      // on this phone only; never sent
  useEffect(() => { if (histOn) loadSeen().then(setSeen); else setSeen([]); }, [histOn]);
  const [picks, setPicks] = useState<{ label: string; picks: (TravelItem & { line: string })[] } | null>(null);      // staff picks near the map's middle; not advertisements
  const pickPin = (p: TravelItem) => { setSel(p); if (histOn) addSeen(p).then(setSeen); };
  const [vq, setVq] = useState(''); const [found, setFound] = useState<Village[] | null>(null); const [finding, setFinding] = useState(false);
  const findVillage = () => { if (!findable(vq) || finding) return; setFinding(true);
    call<{ found: Village[] }>('GET', `/travel/map/find?side=${side}&q=${encodeURIComponent(vq.trim())}`).then(r => setFound(r.found)).catch(e => { setFound(null); show(e?.message ?? 'Not found', 'err'); }).finally(() => setFinding(false)); };
  const toMe = async () => { setLocating(true);
    try { const Location = require('expo-location'); const perm = await Location.requestForegroundPermissionsAsync();
      if (!perm.granted) { show($t("app.screens.CityMap.no_perm", "Location is off for LoopVib. Drag the map to your area instead."), 'err'); return; }
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }); setMid({ lat: c.coords.latitude, lng: c.coords.longitude }); setZ(NEAR_ZOOM);
    } catch { show($t("app.screens.CityMap.no_fix", "Couldn't find your place. Drag the map to your area instead."), 'err'); } finally { setLocating(false); } };
  // places are asked for only when the map has come to rest, and only from a zoom where they can be told apart
  const at = `${mid.lat.toFixed(3)},${mid.lng.toFixed(3)}`;
  useEffect(() => {
    if (!info || z < 11) { setItems([]); return; }
    if (off) { setItems(savedPlacesNear(kept, mid)); return; }
    let live = true; const id = setTimeout(() => call<{ places: TravelItem[] }>('GET', `/travel/map/places?side=${side}&layer=${layer}&lat=${mid.lat.toFixed(4)}&lng=${mid.lng.toFixed(4)}`)
      .then(r => { if (live) setItems(r.places); }).catch(() => { if (live) setItems([]); }), 350);
    return () => { live = false; clearTimeout(id); };
  }, [info, at, layer, z >= 11, off]);
  useEffect(() => {
    if (!info?.picks || off || z < 11) { setPicks(null); return; }
    let live = true; const id = setTimeout(() => call<any>('GET', `/travel/map/picks?side=${side}&lat=${mid.lat.toFixed(3)}&lng=${mid.lng.toFixed(3)}`).then(r => { if (live) setPicks(r); }).catch(() => { if (live) setPicks(null); }), 500);
    return () => { live = false; clearTimeout(id); };
  }, [info, at, z >= 11, off]);
  const from = useRef(mid); const zr = useRef(z); zr.current = z; const midR = useRef(mid); midR.current = mid;
  const drag = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6,
    onPanResponderGrant: () => { from.current = midR.current; },
    onPanResponderMove: (_, g) => setMid(pan(from.current, zr.current, g.dx, g.dy)),
  }), []);
  if (!open) return <Screen><Header title={$t("app.screens.CityMap.title", "City view")} /><Text style={T.small}>{$t("app.screens.CityMap.off", "The map isn't available right now.")}</Text></Screen>;
  const tiles = (info?.tiles || kept.length) && w ? tilesFor(mid, z, w, H) : []; const src = (t: { z: number; x: number; y: number; left: number; top: number }) => { const h = holderOf(kept, t); return h ? localTile(h.area, t) : info?.tiles ? tileUrl(info.tiles.url, t) : null; };
  const credit = info?.tiles?.credit || (off ? kept[0]?.credit : ''); const pins = w ? pinsIn(items, mid, z, w, H) : [];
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
      {info.villages && !off ? <View style={{ marginBottom: S.sm }}>
        <Field placeholder={$t("app.screens.CityMap.find", "Town, village or PIN code")} value={vq} onChangeText={(v: string) => { setVq(v); setFound(null); }} onSubmitEditing={findVillage} returnKeyType="search" />
        {findable(vq) && !found ? <Btn small kind="ghost" icon="search" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={finding ? '…' : $t("app.screens.CityMap.find_go", "Find")} disabled={finding} onPress={findVillage} /> : null}
        {found ? found.length ? <Card style={{ paddingVertical: 4, marginTop: 6 }}>{found.map(v => <Row key={v.pin} icon="pin" title={v.name} sub={villageLine(v)} onPress={() => { setMid({ lat: v.lat, lng: v.lng }); setZ(VILLAGE_ZOOM); setFound(null); setVq(v.name); setSel(null); }} />)}</Card>
          : <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.CityMap.find_none", "Not in the list. Try the PIN code, or drag the map there.")}</Text> : null}
      </View> : null}
      {info.near?.length && !off ? <View style={{ marginBottom: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 6 }}><Text style={[T.small, { flex: 1 }]}>{$t("app.screens.CityMap.near_me", "Near me")}</Text>
          <Btn small kind="ghost" icon="pin" disabled={locating} title={locating ? $t("app.screens.CityMap.finding", "Finding…") : $t("app.screens.CityMap.my_place", "Go to my place")} onPress={toMe} /></View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          {info.near.map(g => <Chip key={g.key} label={g.name} icon={(NEAR_ICON[g.key] ?? 'pin') as any} active={layer === nearLayer(g.key)} onPress={() => { setLayer(nearLayer(g.key)); setSel(null); if (z < 11) setZ(NEAR_ZOOM); }} />)}</View>
        {info.drive && layer === nearLayer('road') ? <Btn small kind="ghost" icon="bolt" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={$t("app.screens.CityMap.drive", "Drive alerts")} onPress={() => navigation.navigate('DriveAlerts', { side })} /> : null}
        {layer === nearLayer('road') ? <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{$t("app.screens.CityMap.road_note", "Road alerts come from open map data. They show only where the data has them, so a road with none marked may still have one.")}</Text> : null}
        <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{$t("app.screens.CityMap.near_note", "Places within 5 km of the middle of the map. Your place is used only to move the map; it is not saved or shown to anyone.")}</Text>
      </View> : null}
      <View onLayout={e => setW(e.nativeEvent.layout.width)} {...drag.panHandlers} accessibilityLabel={$t("app.screens.CityMap.map", "Map")}
        style={{ height: H, borderRadius: R.md, overflow: 'hidden', backgroundColor: C.violet + '14', borderWidth: 1, borderColor: C.line }}>
        {tiles.map(t => { const u = src(t); return u ? <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: u }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} /> : null; })}
        {pins.map(p => <Pressable key={p.i.id} onPress={() => pickPin(p.i)} accessibilityRole="button" accessibilityLabel={`${p.i.name}, ${word(p.i.kind)}`} hitSlop={8}
          style={{ position: 'absolute', left: p.left - 15, top: p.top - 30, width: 30, height: 30, borderRadius: 15, alignItems: 'center', justifyContent: 'center', backgroundColor: sel?.id === p.i.id ? C.pink : C.violet, borderWidth: 2, borderColor: '#fff' }}>
          <Icon name="pin" size={15} color="#fff" /></Pressable>)}
        <View style={{ position: 'absolute', right: 10, top: 10, gap: 8 }}>
          {([['plus', 1, 'Zoom in'], ['minus', -1, 'Zoom out']] as const).map(([n, d, l]) => <Pressable key={n} onPress={() => setZ(zoomBy(z, d))} accessibilityRole="button" accessibilityLabel={l}
            style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
            {n === 'plus' ? <Icon name="plus" size={20} color={C.ink} /> : <View style={{ width: 14, height: 2, borderRadius: 1, backgroundColor: C.ink }} />}</Pressable>)}
        </View>
        {credit ? <Text style={{ position: 'absolute', left: 6, bottom: 4, fontSize: 10, color: C.ink, backgroundColor: C.surface + "CC", paddingHorizontal: 4, borderRadius: 4 }}>{credit}</Text> : null}
        {off ? <View style={{ position: 'absolute', left: 10, top: 10, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: C.surface, borderRadius: 14, paddingHorizontal: 10, height: 28, borderWidth: 1, borderColor: C.line }}><Icon name="download" size={14} color={C.ink} /><Text style={{ color: C.ink, fontSize: 12, fontWeight: '700' }}>{$t("app.screens.CityMap.offline", "Offline")}</Text></View> : null}
      </View>
      {!info.tiles && !off ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CityMap.no_ground", "The map background isn't set yet, so only the places are shown.")}</Text> : null}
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
        </View>
        {info.reviews ? <PlaceReviews placeId={sel.id} side={side} /> : null}
        {info.suggest?.length && !off ? <ReportPlace key={sel.id} side={side} place={sel} /> : null}</Card> : null}
      {info.suggest?.length && !off && z >= 14 ? <AddPlace side={side} kinds={info.suggest} at={mid} /> : null}
      {picks?.picks.length ? <Card style={{ marginTop: S.md, paddingVertical: 4 }}><Text style={[T.small, { marginTop: 8, marginHorizontal: 12 }]}>{$t("app.screens.CityMap.picks", "Picked by our team · not an advertisement")}</Text>
        {picks.picks.map(p => <Row key={p.id} icon="star" title={p.name} sub={[p.line, far(p.km)].filter(Boolean).join(' · ')} onPress={() => { setMid({ lat: p.lat, lng: p.lng }); setZ(16); pickPin(p); }} />)}</Card> : null}
      {histOn && seen.length && !off ? <View style={{ marginTop: S.md }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 6 }}><Text style={[T.small, { flex: 1 }]}>{$t("app.screens.CityMap.seen", "Looked at before · kept on this phone only")}</Text>
          <Btn small kind="ghost" icon="trash" title={$t("app.screens.CityMap.seen_clear", "Clear")} onPress={() => clearSeen().then(() => setSeen([]))} /></View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{seen.slice(0, 8).map(p => <Chip key={p.id} label={p.name} icon="pin" onPress={() => { setMid({ lat: p.lat, lng: p.lng }); setZ(16); setSel(null); }} />)}</View>
      </View> : null}
      {info.cities.length ? <View style={{ marginTop: S.md }}><Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.CityMap.cities", "Cities")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{info.cities.map(c => <Chip key={c.area} label={c.area} icon={kept.some(s => s.area === c.area) ? 'download' : 'pin'} active={city === c.area} onPress={() => { go(c); setCity(c.area); }} />)}</View>
        {city && (info.offline || kept.some(s => s.area === city)) ? <Card style={{ marginTop: S.md }}>
          {kept.some(s => s.area === city) ? <>
            <Text style={T.h3}>{city}</Text><Text style={T.small}>{$t("app.screens.CityMap.kept_note", "Saved on this phone. The map and its places open without internet.")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
              {info.offline && !prog ? <Btn small kind="ink" icon="download" title={$t("app.screens.CityMap.again", "Save again")} onPress={() => keepCity(city)} /> : null}
              {!prog ? <Btn small kind="ghost" icon="trash" title={$t("app.screens.CityMap.remove", "Remove from phone")} onPress={() => removeCity(city).then(setKept).catch(() => {})} /> : null}</View></>
            : <><Text style={T.h3}>{$t("app.screens.CityMap.keep_title", "Use this city without internet")}</Text>
              <Text style={T.small}>{$t("app.screens.CityMap.keep_note", "Saves the map of the city and its places on this phone. Uses storage and data while saving; Wi-Fi is better.")}</Text>
              {!prog ? <Btn small icon="download" title={$t("app.screens.CityMap.keep", "Save for offline")} onPress={() => keepCity(city)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : null}</>}
          {prog ? <View style={{ marginTop: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{prog[1] ? `${$t("app.screens.CityMap.saving", "Saving")} ${prog[0]} / ${prog[1]} · ${$t("app.screens.CityMap.about", "about")} ${packMb(prog[1])} MB` : $t("app.screens.CityMap.starting", "Getting ready…")}</Text>
            <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 6, overflow: 'hidden' }}><View style={{ height: 6, borderRadius: 3, backgroundColor: C.violet, width: `${prog[1] ? Math.round(prog[0] / prog[1] * 100) : 0}%` }} /></View>
            <Btn small kind="ghost" title={$t("app.screens.CityMap.stop", "Stop")} onPress={() => { stop.current = true; }} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></View> : null}
        </Card> : null}</View>
        : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.CityMap.no_cities", "No city has been added yet.")}</Text>}
    </> : null}
  </Screen>{toast}</View>;
  function go(c: At) { setMid({ lat: c.lat, lng: c.lng }); setZ(13); setSel(null); }
}

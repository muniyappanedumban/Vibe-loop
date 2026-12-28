// City view (maps, owner 13 Dec 2026; off). A map of public places inside Places and travel: drag to move, + and - to zoom, tap a pin.
// The background is the one the admin chose for every map; none chosen = a plain ground with the pins. Layers (metro, buses, airports) each
// have their own admin switch. Only imported public places are shown: never a person, and the phone's own position is never asked for.
import { inkOn } from '../lib/contrast';
import { sayWith } from '../lib/sayWith';
import { MAP_CORNER, MapMark, MapPin, MapRound, pinSize, signOf, useMapLook } from '../components/MapLook';
import { MapMore } from '../components/MapMore';
import { KeepPlace, usePlaceTools } from '../components/PlaceTools';
import { AskRajiBtn } from '../components/AskRajiBtn';
import { TourSpot } from '../components/Tour';
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Image, Linking, PanResponder, Pressable, ScrollView, Text, TextInput, View, useColorScheme } from 'react-native';
import { useSpeedAlert } from '../lib/speedAlert';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { PlaceFind, PlaceWords, PlacesForYou } from '../components/PlaceFind';
import { Found, hasCard } from '../lib/placeFind';
import { PlaceReviews } from '../components/PlaceReviews';
import { AddPlace, ReportPlace } from '../components/PlaceSuggest';
import { RoadReports } from '../components/RoadReports';
import { RouteLine, RoutePanel } from '../components/MapRoute';
import { TransitLines } from '../components/TransitLines';
import { TRANSIT_LAYERS } from '../lib/transit';
import { Way, decodeLine, fitWay } from '../lib/tripRoute';
import { addSeen, clearSeen, loadSeen } from '../lib/placeHistory';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { linkKey } from '../lib/linkKey';
import { MistLayer, useMist } from '../engines/Mist';
import { Side, TravelItem, far, mapLink, useTravelOn } from '../lib/travel';
import { TravelOff } from '../components/TravelOff';
import { MAP_LICENCE, activeFirst, emptyKey, pinShadow, skyLayers, startLayer } from '../lib/cityMap';
import { CLUSTER_FROM, CREDIT_MS, FUEL_NAMES, KM_STEPS, MORE_ICON, MapFilter, PLUG_NAMES, SavedFilter, clusterPins, filterFor, filterOn, filterParts, filterQuery, mapName, moreLines, sameFilter, savedFor, screenAt, wheelName } from '../lib/cityMap';
import { dropFilter, saveFilter, savedFilters } from '../lib/mapSavedFilters';
import { DrawnGround } from '../components/DrawnGround';
import { At, INDIA, LAYER_NAMES, MapInfo, TILT, plane, NEAR_ICON, NEAR_ZOOM, nearLayer, SavedMap, Seen, TILE, Village, VILLAGE_ZOOM, findable, villageLine, holderOf, packMb, pan, pinsIn, savedPlacesNear, tileUrl, tilesFor, zoomBy } from '../lib/cityMap';
import { localTile, removeCity, saveCity, savedMaps } from '../lib/offlineMap';
import { word } from './Travel';
import { City3dView, useFlatWhy } from '../components/City3dView';
import { LookPrefs, cityAt, middleOf } from '../lib/city3d';
import { openMapApp, type Goal } from '../lib/openMapApp';
import { keepWay } from '../shop/Arrive';
import { loadLook } from '../lib/city3dKeep';

const H = 420;
export function CityMap({ route, navigation }: any) {
  const look = useMapLook(), own = usePlaceTools(look).places;
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const open = useTravelOn('travelMap', side); const gHome = useSwitch('shopHome'), gGuide = useSwitch('shopHomeGuide'), guides = gHome && gGuide; const canSave = useTravelOn('travelList', side); const shopRent = useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).shopVehicles === true); const listed = useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).travelListings === true);
  const [info, setInfo] = useState<MapInfo | null>(null); const [err, setErr] = useState<string | null>(null); const [w, setW] = useState(0); const [tilt, setTilt] = useState(false);
  const start: At | null = route?.params?.lat != null && route?.params?.lng != null ? { lat: Number(route.params.lat), lng: Number(route.params.lng) } : null;
  const [mid, setMid] = useState<At>(start ?? INDIA); const [z, setZ] = useState(start ? (Number(route?.params?.zoom) || 14) : 5); const [layer, setLayer] = useState('places');
  // next phase #2/#12/#51 (owner 21 Dec, all OFF): my posts as pins, my trip as a story, rain and road notes from real public posts nearby. Server: map_notes.py
  const memOn = useSwitch('mapMemories'), tripOn = useSwitch('tripStory'), rainOn = useSwitch('monsoonAlerts'), makerOn = useSwitch('routeStory'), marksOn = useSwitch('peopleMarks');
  const crowdOn = useSwitch('mapCrowds'), hoursOn = useSwitch('mapHours'), sizeOn = useSwitch('mapOfflineSize'), speedOn = useSwitch('speedAlert');      // vl9 22 Dec, each OFF
  const [markNote, setMarkNote] = useState(''); const [drop, setDrop] = useState(0);
  /* speedAlert (OFF): lib/speedAlert watches only after a limit is picked; never sent */
  const [limit, setLimit] = useState(0);
  useSpeedAlert(speedOn ? limit : 0, kmh => show(`${$t('app.screens.CityMap.too_fast', 'Slow down')}: ${Math.round(kmh)} km/h`, 'err'));
  const MARK_WORDS: Record<string, string> = { ramp: $t('app.screens.CityMap.mark_ramp', 'Ramp'), litStreet: $t('app.screens.CityMap.mark_lit', 'Lit street'), shade: $t('app.screens.CityMap.mark_shade', 'Shade'), toiletClean: $t('app.screens.CityMap.mark_toilet', 'Clean toilet'), water: $t('app.screens.CityMap.mark_water', 'Drinking water') };
  const markKinds: string[] = useConfig(c => (c.cfg as any).defaults?.map?.markKinds) ?? Object.keys(MARK_WORDS); const [marking, setMarking] = useState(false);
  const addMark = (kind: string) => call('POST', '/map/marks', { lat: mid.lat, lng: mid.lng, kind, note: kind === 'hours' ? markNote : '' }).then(() => { setMarking(false); show($t('app.screens.CityMap.marked', 'Marked. Others nearby can confirm it.')); showExtra('marks', true); }).catch(e => show(e?.message ?? 'Not marked', 'err'));
  const voteMark = (key: string, yes: boolean) => call<any>('POST', `/map/marks/${key}/vote`, { yes }).then(r => show(`${r.yes} yes · ${r.no} no`)).catch(e => show(e?.message ?? 'Not saved', 'err')); const [extra, setExtra] = useState<{ k: string; pins: TravelItem[] } | null>(null);
  const asPin = (p: any, kind: string): TravelItem => ({ id: kind === 'mark' ? `mark:${p.id}` : `post:${p.id}`, name: (p.text || p.place || '').slice(0, 60), kind, hours: '', phone: '', site: '', lat: p.lat, lng: p.lng, km: p.km });
  const showExtra = (k: string, again = false) => { if (extra?.k === k && !again) return setExtra(null);
    const q = k === 'mine' ? call<any>('GET', '/me/map-memories').then(r => r.pins) : k === 'trip' ? call<any>('POST', '/me/trip-story', { fromAt: Date.now() - 3 * 86400000, toAt: Date.now() }).then(r => { show($t('app.screens.CityMap.trip_km', 'Your trip: {n} stops, {km} km').replace('{n}', String(r.stops.length)).replace('{km}', String(r.km))); return r.stops; })
      : k === 'marks' ? call<any>('GET', `/map/marks?lat=${mid.lat}&lng=${mid.lng}&km=3`).then(r => r.marks.map((m: any) => ({ ...m, id: m.key, text: [(m.kind === 'crowd' ? $t('app.screens.CityMap.mark_crowd', 'Crowded now') : m.kind === 'hours' ? $t('app.screens.CityMap.hours', 'Opening hours') : MARK_WORDS[m.kind] ?? m.kind), m.note].filter(Boolean).join(' · ') })))
      : call<any>('GET', `/map/road-notes?lat=${mid.lat}&lng=${mid.lng}&km=10`).then(r => r.notes);
    q.then((ps: any[]) => { setExtra({ k, pins: ps.map(p => asPin(p, k === 'rain' ? 'alert' : k === 'marks' ? 'mark' : 'post')) }); if (!ps.length && k !== 'marks') show(k === 'rain' ? $t('app.screens.CityMap.no_rain', 'No rain or road posts nearby in the last day.') : $t('app.screens.CityMap.no_mine', 'None of your posts have a place yet.')); }).catch(e => show(e?.message ?? 'Could not load', 'err')); };
  const [items, setItems] = useState<TravelItem[]>([]); const [sel, setSel] = useState<TravelItem | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  // cities in 3D (16 Dec, travelCity3d): the same map drawn as a model city. Off, an old phone or a place without it = the flat map as before.
  const [three, setThree] = useState(route?.params?.three === true); const [look3, setLook3] = useState<LookPrefs | null>(null); useEffect(() => { loadLook().then(setLook3); }, []); const flatWhy = useFlatWhy(look3);
  // VibeMap offline: cities kept on this phone. With no network the map opens from them (pictures and places), marked "Offline".
  const [kept, setKept] = useState<SavedMap[]>([]); const [city, setCity] = useState<string | null>(null); const [prog, setProg] = useState<[number, number] | null>(null); const [off, setOff] = useState(false); const stop = useRef(false);
  useEffect(() => { savedMaps().then(setKept).catch(() => {}); return () => { stop.current = true; }; }, []);
  const load = () => { setErr(null); let done = false; setTimeout(() => { if (!done && !stop.current) setErr($t('app.screens.CityMap.slow', 'The map is taking too long. Check your connection and try again.')); }, 20000);
    call<MapInfo>('GET', `/travel/map?side=${side}`).finally(() => { done = true; }).then(i => { setOff(false); setErr(null); setInfo(i); }).catch(async e => {
    const k = await savedMaps().catch(() => [] as SavedMap[]);
    if (k.length && e?.status == null) { setKept(k); setOff(true); setInfo({ tiles: null, cities: k.map(s => ({ area: s.area, places: s.places.length, lat: s.mid.lat, lng: s.mid.lng })), layers: [], sendPlace: false, googleLink: false, googleMap: false, offline: false }); }
    else setErr(e?.message ?? $t('app.screens.CityMap.could_not_load_the_map', 'Could not load the map')); }); };
  const keepCity = (area: string) => { if (prog) return; stop.current = false; setProg([0, 0]);
    saveCity(side, area, (d, n) => setProg([d, n]), () => stop.current, sizeOn ? drop : 0).then(k => { setKept(k); if (k.some(s => s.area === area)) show($t("app.screens.CityMap.kept", "Saved on this phone. It opens without internet.")); })
      .catch(e => show(e?.message ?? $t('app.screens.CityMap.not_saved', 'Not saved'), 'err')).finally(() => setProg(null)); };
  useEffect(() => { if (open) load(); }, [open]);
  // Near me: asks the phone once, with the phone's own permission box, and only moves the map there. Nothing is sent but the map's middle, as for any place search.
  const [locating, setLocating] = useState(false); const [permGone, setPermGone] = useState(false);      // 28 Dec: location refused for good, so the phone's own settings are the only way
  const clustersOn = useSwitch('mapClusters'), savedOn = useSwitch('mapSavedFilters');
  const [kept2, setKept2] = useState<SavedFilter[]>([]); useEffect(() => { if (savedOn) savedFilters().then(setKept2).catch(() => {}); }, [savedOn]);
  const [seen, setSeen] = useState<Seen[]>([]); const histOn = info?.history === true;      // on this phone only; never sent
  useEffect(() => { if (histOn) loadSeen().then(setSeen); else setSeen([]); }, [histOn]);
  const [flt, setFlt] = useState<MapFilter>({}); const [notKnown, setNotKnown] = useState(0); const [noKinds, setNoKinds] = useState(false); const realOn = useSwitch('photorealStyle'), dark = useColorScheme() === 'dark';      /* owner 29 Dec: the photoreal style on the 3D look: sky, horizon glow, haze and pin shadows */ const [creditOpen, setCreditOpen] = useState(true);      // owner 14 Dec: one filter; the credit waits behind the small i
  useEffect(() => { if (!info) return; setCreditOpen(true); const id = setTimeout(() => setCreditOpen(false), CREDIT_MS); return () => clearTimeout(id); }, [!!info]);
  useEffect(() => { const l = info ? startLayer(route?.params?.layer, info) : null; if (l) { setLayer(l); setFlt(f => filterFor(f, l)); setSel(null); } }, [!!info, route?.params?.layer]);      // Travel home opens the map on a group
  const pickLayer = (l: string) => { setLayer(l); setFlt(f => filterFor(f, l)); setSel(null); if (z < 11) setZ(NEAR_ZOOM); };
  const fq = info?.filter && filterOn(flt) ? filterQuery(flt) : '';
  const [picks, setPicks] = useState<{ label: string; picks: (TravelItem & { line: string })[] } | null>(null);      // staff picks near the map's middle; not advertisements
  const pickPin = (p: TravelItem) => { setSel(p); if (histOn) addSeen(p).then(setSeen); };
  // a place found by name (15 Dec): the map moves there and its card opens; an area only moves the map
  const toFound = (f: Found) => { setMid({ lat: f.lat, lng: f.lng }); setZ(hasCard(f) ? 17 : VILLAGE_ZOOM); setDir(false);
    if (!hasCard(f)) { setSel(null); return; } pickPin({ id: f.id, name: f.name, kind: f.kind || f.what.toLowerCase(), hours: f.hours ?? '', phone: '', site: '', lat: f.lat, lng: f.lng, km: f.km });
    if (info?.forYou) call('POST', `/travel/foryou/looked?side=${side}`, { id: f.id }).catch(() => {}); };
  useEffect(() => { const f = route?.params?.place as Found | undefined; if (info && !off && f?.id) toFound(f); }, [!!info, route?.params?.place?.id]);
  const [vq, setVq] = useState(''); const [found, setFound] = useState<Village[] | null>(null); const [finding, setFinding] = useState(false);
  const findVillage = () => { if (!findable(vq) || finding) return; setFinding(true);
    call<{ found: Village[] }>('GET', `/travel/map/find?side=${side}&q=${encodeURIComponent(vq.trim())}`).then(r => setFound(r.found)).catch(e => { setFound(null); show(e?.message ?? $t('app.screens.CityMap.not_found', 'Not found'), 'err'); }).finally(() => setFinding(false)); };
  const goWay = useRef(false); const [dir, setDir] = useState(false); const [way, setWay] = useState<At[]>([]), [via, setVia] = useState<At[]>([]);      // directions inside the map (travelRoute, OFF)
  useEffect(() => { setDir(goWay.current); goWay.current = false; }, [sel?.id]);
  // "Show me the way" (WayButton, RAJI) opens this map on one place: its card is there at once, with the way when the map can draw it. It can be a person's home, so it is not
  // kept in the places looked at, and its card offers only the way there.
  const goal = route?.params?.routeTo as Goal | undefined; const isGoal = !!sel?.id.startsWith('goal:'); const forVisit = route?.params?.booking as string | undefined, keepOn = useSwitch('bookingWay');
  useEffect(() => { if (!info || goal?.lat == null || goal?.lng == null) return; const at = { lat: Number(goal.lat), lng: Number(goal.lng) }; goWay.current = !!info.route && !off;
    setMid(at); setZ(15); setSel({ id: `goal:${at.lat},${at.lng}`, name: goal.name || $t('app.screens.CityMap.goal', 'Where you are going'), kind: '', hours: '', phone: '', site: '', ...at }); }, [!!info, goal?.lat, goal?.lng]);
  const onWay = (x: Way | null, v?: At[]) => { setVia(x ? v ?? [] : []); const pts = x ? decodeLine(x.line) : []; setWay(pts); const f = fitWay(pts, w, H); if (f) { setMid(f.mid); setZ(f.z); } };
  const fogOn = useSwitch('exploreFog'), [fog, setFog] = useState(false), mist = useMist(fogOn && fog);      // squares that clear where one has been: on this phone only (engines/Mist.tsx, OFF)
  const toMe = async () => { const c = await myPlace(); if (c) { setMid(c); setZ(NEAR_ZOOM); } };
  const myPlace = async (): Promise<At | null> => { setLocating(true);
    try { const Location = require('expo-location'); const perm = await askPlace(Location);
      if (!perm.granted) { setPermGone(perm.canAskAgain === false); show($t("app.screens.CityMap.no_perm", "Location is off for LoopVib. Drag the map to your area instead."), 'err'); return null; }
      setPermGone(false);
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }); return { lat: c.coords.latitude, lng: c.coords.longitude };
    } catch { show($t("app.screens.CityMap.no_fix", "Couldn't find your place. Drag the map to your area instead."), 'err'); return null; } finally { setLocating(false); } };
  // places are asked for only when the map has come to rest, and only from a zoom where they can be told apart
  const at = `${mid.lat.toFixed(3)},${mid.lng.toFixed(3)}`;
  useEffect(() => {
    if (!info || z < 11) { setItems([]); return; }
    if (off) { setItems(savedPlacesNear(kept, mid)); return; }
    let live = true; const id = setTimeout(() => call<{ places: TravelItem[]; notKnown?: number; noKinds?: boolean }>('GET', `/travel/map/places?side=${side}&layer=${layer}&lat=${mid.lat.toFixed(4)}&lng=${mid.lng.toFixed(4)}${fq}`)
      .then(r => { if (live) { setItems(r.places); setNotKnown(r.notKnown ?? 0); setNoKinds(r.noKinds === true); } }).catch(() => { if (live) { setItems([]); setNotKnown(0); setNoKinds(false); } }), 350);
    return () => { live = false; clearTimeout(id); };
  }, [info, at, layer, z >= 11, off, fq]);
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
  if (!open) return <TravelOff of="travelMap" side={side} title={$t("app.screens.CityMap.title", "VibeMap")} words={$t("app.screens.CityMap.off", "The map isn't available right now.")} />;
  const up = tilt && !!info?.tilt; const pl = plane(w, H, up);
  const tiles = (info?.tiles || kept.length) && w ? tilesFor(mid, z, pl.w, pl.h) : []; const src = (t: { z: number; x: number; y: number; left: number; top: number }) => { const h = holderOf(kept, t); return h ? localTile(h.area, t) : info?.tiles ? tileUrl(info.tiles.url, t) : null; };
  const credit = info?.tiles?.credit || (off ? kept[0]?.credit : ''); const all = extra ? [...items, ...extra.pins] : items; const pins = w ? pinsIn(sel && !all.some(i => i.id === sel.id) ? [...all, sel] : all, mid, z, pl.w, pl.h) : [];
  // mapClusters (OFF): with many pins close together, one round pin with the count; the chosen pin always stays on its own
  const grouped = clustersOn && pins.length >= CLUSTER_FROM ? clusterPins(pins.filter(p => p.i.id !== sel?.id), 28) : { single: pins, groups: [] }; const shown = clustersOn && sel ? [...grouped.single, ...pins.filter(p => p.i.id === sel.id)] : grouped.single;
  const in3 = info?.city3d && !flatWhy ? cityAt(info.city3d, mid) : null; const show3 = three && !!in3 && !!look3;
  const to3 = (a: At) => { setMid(a); if (z < 14) setZ(15); setThree(true); setTilt(false); };
  const layers = ['places', ...(info?.layers ?? [])]; const fp = filterParts(layer); const groups = activeFirst([...(info?.near ?? []), ...(info?.more ?? [])], layer);      // the chosen group leads the row, so it is never off the screen
  const pinIcon = ((layer.startsWith('near:') ? NEAR_ICON[layer.slice(5)] ?? MORE_ICON[layer.slice(5)] : null) ?? 'pin') as any;
  const save = (p: TravelItem) => { if (busy) return; setBusy(true); call('POST', `/travel/list?side=${side}`, { place: p.name })
    .then(() => show($t("app.screens.CityMap.saved", "Saved to your travel list"))).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  // the LoopVib look puts the search and the map first and these tools under the map
  const tools = <>
        {memOn ? <Chip label={$t('app.screens.CityMap.my_posts', 'My posts')} icon="pin" active={extra?.k === 'mine'} onPress={() => showExtra('mine')} /> : null}
        {tripOn ? <Chip label={$t('app.screens.CityMap.trip_story', 'Trip story')} icon="layers" active={extra?.k === 'trip'} onPress={() => showExtra('trip')} /> : null}
        {marksOn ? <Chip label={$t('app.screens.CityMap.marks', "People's marks")} icon="pin" active={extra?.k === 'marks'} onPress={() => showExtra('marks')} /> : null}
        {marksOn ? <Chip label={$t('app.screens.CityMap.mark_here', 'Mark this spot')} icon="pin" active={marking} onPress={() => setMarking(!marking)} /> : null}
        {marking ? markKinds.filter(k => MARK_WORDS[k]).map(k => <Chip key={k} label={MARK_WORDS[k]} onPress={() => addMark(k)} />) : null}
        {speedOn ? <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}><Text style={T.small}>{$t('app.screens.CityMap.speed', 'Speed alert')}</Text>
          {[0, 40, 60, 80].map(k => <Chip key={`s${k}`} label={k ? `${k} km/h` : $t('app.screens.CityMap.speed_off', 'Off')} active={limit === k} onPress={() => setLimit(k)} />)}</View> : null}
        {marking && crowdOn ? <Chip label={$t('app.screens.CityMap.mark_crowd', 'Crowded now')} onPress={() => addMark('crowd')} /> : null}
        {marking && hoursOn ? <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}><TextInput value={markNote} onChangeText={setMarkNote} maxLength={120} placeholder={$t('app.screens.CityMap.hours_hint', 'Temple or market hours, e.g. 6am-12pm, 4pm-9pm')} accessibilityLabel={$t('app.screens.CityMap.hours', 'Opening hours')} style={{ flex: 1, minWidth: 180, borderWidth: 1, borderColor: C.line, borderRadius: 8, padding: 8, color: C.ink }} />
          <Chip label={$t('app.screens.CityMap.mark_hours', 'Save hours')} onPress={() => markNote.trim() && addMark('hours')} /></View> : null}
        <AskRajiBtn about={$t('app.screens.CityMap.raji', 'Help me with the map: places, marks and routes near me')} />
        {makerOn ? <Chip label={$t('app.screens.TripStory.make', 'Make trip story')} icon="play" onPress={() => navigation.navigate('TripStory')} /> : null}
        {fogOn ? <Chip label={$t('app.engines.Mist.chip', 'My map in the mist')} icon="eye" active={fog && mist.k.on} onPress={() => (mist.k.on ? setFog(!fog) : navigation.navigate('MistMap', { side }))} /> : null}
        {rainOn ? <Chip label={$t('app.screens.CityMap.rain_roads', 'Rain and roads')} icon="pin" active={extra?.k === 'rain'} onPress={() => showExtra('rain')} /> : null}
  </>;
  const layerChips = layers.map(l => <Chip key={l} label={LAYER_NAMES[l] ?? l} icon={l === 'places' ? 'pin' : 'layers'} active={layer === l} onPress={() => { setLayer(l); setFlt({}); setSel(null); }} />);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.CityMap.title", "VibeMap")} sub={$t("app.screens.CityMap.sub", "Public places on a map. Drag to move.")} />
    <LoadState loading={!info && !err} err={err} onRetry={load} />
    {info ? <>
      {info.cities.length ? look ? layers.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}>{layerChips}</View> : null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}>{tools}{layerChips}</View> : null}
      {info.streets && !off ? <PlaceFind side={side} at={z >= 9 ? mid : null} ask={!!info.ask} onPick={toFound} onErr={m => show(m, 'err')} />
      : info.villages && !off ? <View style={{ marginBottom: S.sm }}>
        <TourSpot id="map.search"><Field placeholder={$t("app.screens.CityMap.find", "Town, village or PIN code")} value={vq} onChangeText={(v: string) => { setVq(v); setFound(null); }} onSubmitEditing={findVillage} returnKeyType="search" /></TourSpot>
        {findable(vq) && !found ? <Btn small kind="ghost" icon="search" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={finding ? '…' : $t("app.screens.CityMap.find_go", "Find")} disabled={finding} onPress={findVillage} /> : null}
        {found ? found.length ? <Card style={{ paddingVertical: vsp(4), marginTop: 6 }}>{found.map(v => <Row key={v.pin} icon="pin" title={v.name} sub={villageLine(v)} onPress={() => { setMid({ lat: v.lat, lng: v.lng }); setZ(VILLAGE_ZOOM); setFound(null); setVq(v.name); setSel(null); }} />)}</Card>
          : <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.CityMap.find_none", "Not in the list. Try the PIN code, or drag the map there.")}</Text> : null}
      </View> : null}
      {/* owner fault seen at 360 wide (14 Dec): the groups and the filter each took many rows and pushed the map off the screen. One row each, swiped sideways; the notes sit under the map. */}
      {groups.length && !off ? <View style={{ marginBottom: S.sm }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginBottom: 6 }}><Text style={[T.small, { flexGrow: 1, flexShrink: 1 }]}>{$t("app.screens.CityMap.near_me", "Near me")}</Text>
          {guides && side === 'glow' ? <Btn small kind="ghost" icon="user" title={$t("app.screens.CityMap.guide", "Guides here")} onPress={() => navigation.navigate('HomeServices', { kind: 'city', lat: mid.lat, lng: mid.lng })} /> : null}
          {info.near?.length && !look ? <Btn small kind="ghost" icon="pin" disabled={locating} title={locating ? $t("app.screens.CityMap.finding", "Finding…") : $t("app.screens.CityMap.my_place", "Go to my place")} onPress={toMe} /> : null}</View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingRight: vsp(8) }}>
          {groups.map(g => <Chip key={g.key} label={g.name} icon={(NEAR_ICON[g.key] ?? MORE_ICON[g.key] ?? 'pin') as any} active={layer === nearLayer(g.key)} onPress={() => pickLayer(nearLayer(g.key))} />)}
          {info.emergency ? <Chip label={$t("app.screens.CityMap.emergency", "Emergency help")} icon="shield" onPress={() => navigation.navigate('Emergency', { side })} /> : null}</ScrollView>
      </View> : info.emergency ? <Btn small kind="ghost" icon="shield" style={{ alignSelf: 'flex-start', marginBottom: S.sm }} title={$t("app.screens.CityMap.emergency", "Emergency help")} onPress={() => navigation.navigate('Emergency', { side })} /> : null}
      {info.filter && !off && fp.ok ? <View style={{ marginBottom: S.sm }}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingRight: vsp(8) }} accessibilityLabel={$t("app.screens.CityMap.filter", "Filter")}>
          {filterOn(flt) ? <Chip label={$t("app.screens.CityMap.f_clear", "Clear")} icon="close" onPress={() => setFlt({})} /> : null}
          {savedOn ? savedFor(kept2, layer).map(sf => <Chip key={`sf${sf.name}`} label={sf.name} icon="bookmark" active={sameFilter(sf.flt, flt)} onPress={() => setFlt(filterFor(sf.flt, layer))} onLongPress={() => dropFilter(layer, sf.flt).then(setKept2).then(() => show($t("app.screens.CityMap.f_dropped", "Saved filter removed"))).catch(() => {})} />) : null}
          {savedOn && filterOn(flt) && !kept2.some(sf => sf.layer === layer && sameFilter(sf.flt, flt)) ? <Chip label={$t("app.screens.CityMap.f_save", "Save this filter")} icon="bookmark" onPress={() => saveFilter(layer, flt).then(setKept2).then(() => show($t("app.screens.CityMap.f_saved", "Filter saved on this phone"))).catch(() => {})} /> : null}
          {KM_STEPS.map(k => <Chip key={`k${k}`} label={`${k} km`} active={flt.km === k} onPress={() => setFlt({ ...flt, km: flt.km === k ? undefined : k })} />)}
          <Chip label={$t("app.screens.CityMap.f_open", "Open now")} icon="clock" active={!!flt.open} onPress={() => setFlt({ ...flt, open: !flt.open })} />
          <Chip label={$t("app.screens.CityMap.f_24", "24 hours")} active={!!flt.h24} onPress={() => setFlt({ ...flt, h24: !flt.h24 })} />
          {fp.vehicle ? info.filter.wheels.map(n => <Chip key={`w${n}`} label={wheelName(n)} active={flt.wheels === n} onPress={() => setFlt({ ...flt, wheels: flt.wheels === n ? undefined : n })} />) : null}
          {fp.fuel ? info.filter.fuel.map(x => <Chip key={`f${x}`} label={FUEL_NAMES[x] ?? x} active={flt.fuel === x} onPress={() => setFlt({ ...flt, fuel: flt.fuel === x ? undefined : x })} />) : null}
          {fp.plug ? info.filter.plugs.map(x => <Chip key={`p${x}`} label={PLUG_NAMES[x] ?? x} active={flt.plug === x} onPress={() => setFlt({ ...flt, plug: flt.plug === x ? undefined : x })} />) : null}
          {fp.rent ? <Chip label={$t("app.screens.CityMap.f_rent", "Rent given")} icon="cash" active={!!flt.rent} onPress={() => setFlt({ ...flt, rent: !flt.rent })} /> : null}
</ScrollView>
        {filterOn(flt) && notKnown ? <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]} accessibilityLiveRegion="polite">{notKnown} {$t("app.screens.CityMap.f_unknown", "more left out: the map data doesn't say. Clear the filter to see them.")}</Text> : null}
      </View> : null}
      {z < 11 && info.cities.length && !sel ? <View style={{ marginBottom: S.sm }}>
        <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.CityMap.pick_city", "Pick a city to see places, or zoom in")}</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingRight: vsp(8) }}>
          {info.cities.map(c => <Chip key={c.area} label={c.area} icon="pin" onPress={() => { go(c); setCity(c.area); }} />)}</ScrollView>
      </View> : null}
      {info.city3d?.cities.length ? <View style={{ marginBottom: S.sm }}>
        {flatWhy ? <Text style={T.small}>{flatWhy === 'old' ? $t("app.screens.CityMap.flat_old", "This phone keeps the flat map. The 3D map needs a newer phone.") : $t("app.screens.CityMap.flat_low", "Your battery is low, so the flat map is used.")}</Text>
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{in3 ? <Chip label={$t("app.screens.CityMap.three", "3D city")} icon="layers" active={show3} onPress={() => (show3 ? setThree(false) : to3(mid))} /> : info.city3d.cities.map(c => <Chip key={c.name} label={`3D · ${c.name}`} icon="layers" onPress={() => to3(middleOf(c.box))} />)}</View>}
      </View> : null}
      {show3 ? <City3dView side={side} at={mid} look={look3!} setLook={setLook3} name={in3!.name} moving={info.city3d!.moving} height={H} places={items} onPlace={pickPin} onMove={setMid} onFlat={() => setThree(false)} mapName={mapName(info)}
        onVideo={info.city3d!.video && !off ? a => navigation.navigate('StoryMaker', { mapVideo: { ...a, name: sel?.name ?? in3!.name } }) : undefined} /> :
      <View onLayout={e => setW(e.nativeEvent.layout.width)} {...drag.panHandlers} accessibilityLabel={$t("app.screens.CityMap.map", "Map")}
        style={{ height: H, borderRadius: look ? MAP_CORNER : R.md, overflow: 'hidden', backgroundColor: C.violet + '14', borderWidth: look ? 0 : 1, borderColor: C.line }}>
        <View pointerEvents="box-none" style={{ position: 'absolute', left: pl.left, top: pl.top, width: pl.w, height: pl.h, transform: up ? [{ perspective: TILT.perspective }, { rotateX: `${TILT.deg}deg` }] : undefined }}>
        {!info.tiles && !off && info.ground === 'drawn' ? <DrawnGround mid={mid} z={z} w={pl.w} h={pl.h} /> : null}
        {tiles.map(t => { const u = src(t); return u ? <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: u }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} /> : null; })}
        {up && realOn ? skyLayers(dark).map((b, i) => <View key={`sky${i}`} pointerEvents="none" style={{ position: 'absolute', left: 0, top: Math.round(pl.h * b.top), width: pl.w, height: Math.round(pl.h * b.height) + 1, backgroundColor: b.colour, opacity: b.alpha }} />) : null}
        <RouteLine pts={way} via={via} mid={mid} z={z} w={w} h={H} />
        {fog && mist.k.on ? <MistLayer seen={mist.k.seen} mid={mid} z={z} w={pl.w} h={pl.h} me={mist.me} pulse={mist.fresh.at} /> : null}
        {grouped.groups.map(g => <Pressable key={g.key} onPress={() => { setMid(screenAt(mid, z, pl.w, pl.h, g.left, g.top)); setZ(zoomBy(z, 2)); setSel(null); }} accessibilityRole="button" accessibilityLabel={`${g.n} ${$t("app.screens.CityMap.group_pins", "places here, tap to look closer")}`}
          style={{ position: 'absolute', left: g.left - 19, top: g.top - 19, width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 2, borderColor: C.violet, transform: up ? [{ rotateX: `-${TILT.deg}deg` }] : undefined }}>
          <Text maxFontSizeMultiplier={1.2} style={{ fontWeight: '800', fontSize: vfs(13), color: C.ink }}>{g.n}</Text></Pressable>)}
        {look ? shown.map(p => { const s = pinSize(pins.length); const sh = pinShadow(s); return <React.Fragment key={p.i.id}>{up && realOn ? <View pointerEvents="none" style={{ position: 'absolute', left: p.left - sh.width / 2, top: p.top + s / 2 - sh.height / 2, width: sh.width, height: sh.height, borderRadius: sh.radius, backgroundColor: '#000', opacity: sh.alpha }} /> : null}<Pressable onPress={() => pickPin(p.i)} accessibilityRole="button" accessibilityLabel={`${p.i.name}, ${word(p.i.kind)}`} accessibilityState={{ selected: sel?.id === p.i.id }} hitSlop={s < 44 ? 6 : 0}
          style={{ position: 'absolute', left: p.left - s / 2, top: p.top - s / 2, zIndex: sel?.id === p.i.id ? 1 : 0, transform: up ? [{ rotateX: `-${TILT.deg}deg` }] : undefined }}><MapPin icon={signOf(p.i.kind) === 'pin' ? pinIcon : signOf(p.i.kind)} size={s} chosen={sel?.id === p.i.id} /></Pressable></React.Fragment>; })
        : shown.map(p => <Pressable key={p.i.id} onPress={() => pickPin(p.i)} accessibilityRole="button" accessibilityLabel={`${p.i.name}, ${word(p.i.kind)}`} hitSlop={8}
          style={{ position: 'absolute', left: p.left - 15, top: p.top - 30, width: 30, height: 30, borderRadius: 15, alignItems: 'center', justifyContent: 'center', backgroundColor: sel?.id === p.i.id ? C.pink : C.violet, borderWidth: 2, borderColor: '#fff', transform: up ? [{ rotateX: `-${TILT.deg}deg` }] : undefined }}>
          <Icon name="pin" size={15} color={inkOn(sel?.id === p.i.id ? C.pink : C.violet)} /></Pressable>)}
        </View>
        {look ? <View style={{ position: 'absolute', right: 10, bottom: 44, gap: 8 }}>
          {info.tilt ? <MapRound words={tilt ? '2D' : '3D'} active={tilt} label={tilt ? $t('app.screens.CityMap.flat', 'Flat map') : $t('app.screens.CityMap.tilt', '3D look')} onPress={() => setTilt(!tilt)} /> : null}
          <MapRound icon="plus" label={$t('app.components.PlaceTools.nearer', 'Nearer')} onPress={() => setZ(zoomBy(z, 1))} /><MapRound icon={'minus' as any} label={$t('app.components.PlaceTools.farther', 'Farther')} onPress={() => setZ(zoomBy(z, -1))} />
          {info.near?.length ? <MapRound icon={'target' as any} disabled={locating} label={$t('app.screens.CityMap.my_place', 'Go to my place')} onPress={toMe} /> : null}
        </View> : <View style={{ position: 'absolute', right: 10, top: 10, gap: 8 }}>
          {([['plus', 1, 'Zoom in'], ['minus', -1, 'Zoom out']] as const).map(([n, d, l]) => <Pressable key={n} onPress={() => setZ(zoomBy(z, d))} accessibilityRole="button" accessibilityLabel={l}
            style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
            {n === 'plus' ? <Icon name="plus" size={20} color={C.ink} /> : <View style={{ width: 14, height: 2, borderRadius: 1, backgroundColor: C.ink }} />}</Pressable>)}
          {info.tilt ? <Pressable onPress={() => setTilt(!tilt)} accessibilityRole="button" accessibilityState={{ selected: tilt }} accessibilityLabel={tilt ? $t('app.screens.CityMap.flat', 'Flat map') : $t('app.screens.CityMap.tilt', '3D look')}
            style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: tilt ? C.violet : C.surface, borderWidth: 1, borderColor: C.line }}>
            <Text style={{ fontWeight: '800', fontSize: vfs(13), color: tilt ? '#fff' : C.ink }}>{tilt ? '2D' : '3D'}</Text></Pressable> : null}
        </View>}
        <View style={{ position: 'absolute', left: look ? 12 : 6, bottom: look ? 12 : 4, right: look ? 12 : 6, flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          {look ? <MapMark name={mapName(info)} /> : <Text maxFontSizeMultiplier={1.3} style={{ flexShrink: 1, fontSize: vfs(12), fontWeight: '700', color: C.ink, backgroundColor: C.surface + "E6", paddingHorizontal: vsp(6), paddingVertical: vsp(2), borderRadius: 6, overflow: 'hidden' }}>{mapName(info)}</Text>}{look ? <View style={{ flex: 1 }} /> : null}
          {credit ? <Pressable onPress={() => setCreditOpen(!creditOpen)} accessibilityRole="button" accessibilityLabel={$t("app.screens.CityMap.credit", "Map data credit")} accessibilityState={{ expanded: creditOpen }} hitSlop={12}
            style={{ width: 22, height: 22, borderRadius: 11, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface + "E6", borderWidth: 1, borderColor: C.line }}><Text style={{ fontSize: vfs(12), fontWeight: '700', color: C.ink }}>i</Text></Pressable> : null}
          {credit && creditOpen ? <Text numberOfLines={2} accessibilityRole="link" onPress={() => openLinkSafely(MAP_LICENCE)} {...linkKey(() => openLinkSafely(MAP_LICENCE))} style={{ flexShrink: 1, fontSize: vfs(10), color: C.ink, backgroundColor: C.surface + "E6", paddingHorizontal: vsp(4), paddingVertical: vsp(2), borderRadius: 4, overflow: 'hidden' }}>{credit}</Text> : null}
        </View>
        {off ? <View style={{ position: 'absolute', left: 10, top: 10, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: C.surface, borderRadius: 14, paddingHorizontal: vsp(10), height: 28, borderWidth: 1, borderColor: C.line }}><Icon name="download" size={14} color={C.ink} /><Text style={{ color: C.ink, fontSize: vfs(12), fontWeight: '700' }}>{$t("app.screens.CityMap.offline", "Offline")}</Text></View> : null}
      </View>}
      {look && info.cities.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>{tools}</View> : null}
      {!off && layer.startsWith('near:') ? <View style={{ marginTop: S.sm }}>
        {shopRent && layer === nearLayer('rental') ? <Btn small kind="ghost" icon="shop" style={{ alignSelf: 'flex-start', marginBottom: 6 }} title={$t("app.screens.CityMap.shop_rent", "Vehicles from checked shops")} onPress={() => navigation.navigate('RentVehicles', { lat: mid.lat, lng: mid.lng })} /> : null}
        {listed && layer === nearLayer('parking') ? <Btn small kind="ghost" icon="shop" style={{ alignSelf: 'flex-start', marginBottom: 6 }} title={$t("app.screens.CityMap.listed_parking", "Parking you can ask for")} onPress={() => navigation.navigate('StayFind', { kind: 'parking', lat: mid.lat, lng: mid.lng })} /> : null}
        {info.drive && layer === nearLayer('road') ? <Btn small kind="ghost" icon="bolt" style={{ alignSelf: 'flex-start', marginBottom: 6 }} title={$t("app.screens.CityMap.drive", "Drive alerts")} onPress={() => navigation.navigate('DriveAlerts', { side })} /> : null}
        {permGone ? <Btn small kind="ghost" icon="shield" style={{ alignSelf: 'flex-start', marginBottom: 6 }} title={$t("app.screens.CityMap.open_settings", "Open phone settings for location")} onPress={() => { void Linking.openSettings(); }} /> : null}
        <Text style={[T.small, { color: C.inkSoft }]}>{layer === nearLayer('road') ? $t("app.screens.CityMap.road_note", "Road alerts come from open map data. They show only where the data has them, so a road with none marked may still have one.")
          : layer === nearLayer('rental') ? $t("app.screens.CityMap.rental_note", "Rental places from open map data. Rent shows only when the shop gave it. You pay at the shop: LoopVib takes no booking money.")
          : layer === nearLayer('charge') ? $t("app.screens.CityMap.charge_note", "Charging places from open map data. We can't tell if a charger is free or working right now.")
          : $t("app.screens.CityMap.near_note", "Places within 5 km of the middle of the map. Your place is used only to move the map; it is not saved or shown to anyone.")}</Text>
      </View> : null}
      {!off && TRANSIT_LAYERS.includes(layer) ? <TransitLines side={side} layer={layer} at={mid} on={info.lines === true && z >= 11}
        onLine={ps => { setWay(ps.map(p => ({ lat: p.lat, lng: p.lng }))); const f = ps.length ? fitWay(ps, w, H) : null; if (f) { setMid(f.mid); setZ(Math.max(11, f.z)); } }} onStop={p => { setMid({ lat: p.lat, lng: p.lng }); if (z < 14) setZ(14); }} /> : null}
      {!info.tiles && !off && !show3 && info.ground !== 'drawn' ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CityMap.no_ground", "The map background isn't set yet, so only the places are shown.")}</Text> : null}
      {z < 11 ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CityMap.zoom_in", "Zoom in, or pick a city, to see places.")}</Text>
        : !pins.length && !show3 ? <Text style={[T.small, { marginTop: S.sm }]}>{emptyKey(noKinds) === 'no_kinds' ? $t("app.screens.CityMap.no_kinds", "No kinds of place are switched on yet.") : $t("app.screens.CityMap.none_here", "No places here yet.")}</Text> : null}
      {sel ? <Card style={{ marginTop: S.md }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={2}>{sel.name}</Text>
          <Text style={T.small}>{[word(sel.kind), sel.hours, far(sel.km)].filter(Boolean).join(' · ')}</Text>
          {info.streets && !off && !isGoal ? <PlaceWords id={sel.id} side={side} /> : null}
          {sel.id.startsWith('mark:') ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.xs }}><Btn small kind="ink" title={$t('app.screens.CityMap.still_there', 'Still there')} onPress={() => voteMark(sel.id.slice(5), true)} /><Btn small kind="ghost" title={$t('app.screens.CityMap.not_there', 'Not there')} onPress={() => voteMark(sel.id.slice(5), false)} /></View> : null}
          {moreLines(sel.kind, sel.more).map(l => <Text key={l} style={[T.small, { color: C.inkSoft }]}>{l}</Text>)}</View>
          <Pressable onPress={() => setSel(null)} accessibilityRole="button" accessibilityLabel={$t("app.screens.CityMap.close", "Close")} hitSlop={12}><Icon name="close" size={20} color={C.ink} /></Pressable></View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
          {info.route && !off ? <Btn small kind="ink" icon="compass" title={dir ? $t("app.screens.CityMap.dir_close", "Close directions") : $t("app.components.MapRoute.title", "Directions")} onPress={() => setDir(!dir)} /> : null}
          {(isGoal ? !info.route || off : info.go && !info.route) ? <Btn small kind="ink" icon="compass" title={$t('app.screens.WaysToGo.own_map', "Directions in your map app")} onPress={() => openMapApp(sel)} /> : null}
          {info.googleLink ? <Btn small kind="ink" icon="compass" title={$t("app.screens.CityMap.google", "Open in another map")} onPress={() => openLinkSafely(mapLink(sel.lat, sel.lng))} /> : null}
          {info.sendPlace && !isGoal ? <Btn small kind="ink" icon="send" title={$t("app.screens.CityMap.send", "Send in Hush")} onPress={() => navigation.navigate('ShareToChat', { type: 'place', id: sel.id, title: sel.name, lat: sel.lat, lng: sel.lng })} /> : null}
          {canSave && !isGoal ? <Btn small kind="ghost" icon="bookmark" disabled={busy} title={$t("app.screens.CityMap.save", "Save")} onPress={() => save(sel)} /> : null}
        </View>
        {own && !isGoal && !/^(mark|post):/.test(sel.id) ? <View style={{ marginTop: S.sm }}><KeepPlace name={sel.name} at={{ lat: sel.lat, lng: sel.lng }} onErr={m => show(m, 'err')} /></View> : null}
        {dir && info.route && !off ? <RoutePanel key={`way-${sel.id}`} side={side} to={sel} middle={mid} myPlace={myPlace} onWay={onWay} stopsOn={info.stops === true} places={own?.items} onKeep={isGoal && forVisit && keepOn ? (x, by) => keepWay(forVisit, x, by) : undefined} onCost={info.cost ? (km, by) => navigation.navigate('TripCost', { side, km, by }) : undefined} /> : null}
        {info.reviews && !isGoal ? <PlaceReviews placeId={sel.id} side={side} /> : null}
        {info.suggest?.length && !off && !isGoal ? <ReportPlace key={sel.id} side={side} place={sel} /> : null}</Card> : null}
      {look ? <MapMore onGo={a => { setMid(a); setZ(16); setSel(null); }} onErr={m => show(m, 'err')} /> : null}
      {info.roadNotes && !off && z >= 9 ? <RoadReports side={side} at={mid} onGo={a => { setMid(a); setZ(14); }} /> : null}
      {info.suggest?.length && !off && z >= 14 ? <AddPlace side={side} kinds={info.suggest} at={mid} /> : null}
      {picks?.picks.length ? <Card style={{ marginTop: S.md, paddingVertical: vsp(4) }}><Text style={[T.small, { marginTop: 8, marginHorizontal: 12 }]}>{$t("app.screens.CityMap.picks", "Picked by our team · not an advertisement")}</Text>
        {picks.picks.map(p => <Row key={p.id} icon="star" title={p.name} sub={[p.line, far(p.km)].filter(Boolean).join(' · ')} onPress={() => { setMid({ lat: p.lat, lng: p.lng }); setZ(16); pickPin(p); }} />)}</Card> : null}
      {info.forYou && !off && z >= 11 ? <PlacesForYou side={side} at={mid} onPick={toFound} onErr={m => show(m, 'err')} /> : null}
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
              {!prog ? <Btn small kind="ghost" icon="trash" title={$t("app.screens.CityMap.remove", "Remove from phone")} onPress={() => removeCity(city).then(setKept).catch(() => show($t("app.screens.CityMap.remove_failed", "Couldn't remove it. Try again."), 'err'))} /> : null}</View></>
            : <><Text style={T.h3}>{$t("app.screens.CityMap.keep_title", "Use this city without internet")}</Text>
              <Text style={T.small}>{$t("app.screens.CityMap.keep_note", "Saves the map of the city and its places on this phone. Uses storage and data while saving; Wi-Fi is better.")}</Text>
              {sizeOn && !prog ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{([[2, $t('app.screens.CityMap.size_small', 'Small')], [1, $t('app.screens.CityMap.size_medium', 'Medium')], [0, $t('app.screens.CityMap.size_full', 'Full detail')]] as const).map(([d, n]) => <Chip key={d} label={n} active={drop === d} onPress={() => setDrop(d)} />)}</View> : null}
              {!prog ? <Btn small icon="download" title={$t("app.screens.CityMap.keep", "Save for offline")} onPress={() => keepCity(city)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : null}</>}
          {prog ? <View style={{ marginTop: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{prog[1] ? `${$t("app.screens.CityMap.saving", "Saving")} ${prog[0]} / ${prog[1]} · ${sayWith($t('app.screens.CityMap.about', "about {x}"), `${packMb(prog[1])} MB`)}` : $t("app.screens.CityMap.starting", "Getting ready…")}</Text>
            <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 6, overflow: 'hidden' }}><View style={{ height: 6, borderRadius: 3, backgroundColor: C.violet, width: `${prog[1] ? Math.round(prog[0] / prog[1] * 100) : 0}%` }} /></View>
            <Btn small kind="ghost" title={$t("app.screens.CityMap.stop", "Stop")} onPress={() => { stop.current = true; }} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></View> : null}
        </Card> : null}</View>
        : info.city3d?.cities.length ? null : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.CityMap.no_cities", "No city has been added yet.")}</Text>}
    </> : null}
  </Screen>{toast}</View>;
  function go(c: At) { setMid({ lat: c.lat, lng: c.lng }); setZ(13); setSel(null); }
}

// Live engines of the ride (owner 26 Dec 2026, all OFF; backend app/live27/road.py). Those of a lift and of a shared place open in that page; the others are pages of their own.
// They read what Lift, the map and the town's reports give already. Nothing is ordered, paid or shared from here.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Text, View } from 'react-native';
import { useIsFocused, useNavigation } from '@react-navigation/native';
import { useWeather } from '../../../engines/Sky';
import { call } from '../../../lib/api';
import { t as $t, useSwitch } from '../../../lib/config';
import type { Found as LiftFound, Going, Order, Place } from '../../../lib/lift';
import { clockTime } from '../../../lib/locale';
import { brightWays, EACH, farOff, findCode, headingOf, hudOf, loadOf, metresTo, rideOf, togetherOf, type Bags, type Dark } from '../../../lib/live27/roadReal';
import type { Found } from '../../../lib/placeFind';
import { useTravelOn } from '../../../lib/travel';
import { metres, type By, type Way } from '../../../lib/tripRoute';
import { etaMin } from '../../../lift/compact';
import { here } from '../../../shop/driveNow';
import { S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { PlaceFind } from '../../PlaceFind';
import { Btn, Card, Chip, Row } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import { Bad } from './roadTrip';
const K = 'app.components.engines.live27.road.';
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' } as const;
/** A door in a page that already shows the facts: a button, and under it the picture. */
function Fold({ icon, title, children }: { icon: any; title: string; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return <View style={{ gap: S.sm, marginTop: S.sm }}><Btn small kind="ghost" icon={icon} style={{ alignSelf: 'flex-start' }} title={open ? $t(K + 'close', 'Close') : title} onPress={() => setOpen(!open)} />{open ? children : null}</View>;
}

/* ---- inside Lift ---- */
/** While the lift is on its way: the minutes the page knows, on a night road. */
export function NightRide({ o }: { o: Order }) {
  const on = useSwitch('nightRide'), nav = useNavigation<any>(); if (!on || o.state !== 'riding' || o.service === 'parcel') return null; const d = rideOf(o, etaMin(o)); if (!d) return null;
  return <Fold icon="film" title={$t(K + 'ride_door', 'The way home as a film')}><LivePhoto bare engine="nightRide" navigation={nav} real={{ data: d, look: true }} /></Fold>;
}
/** The own-way drops a search found, as lines. The list under it says the same and stays. */
export function WayTogether({ found, from, to, onSee }: { found: LiftFound; from: Place; to: Place; onSee: (g: Going) => void }) {
  const on = useSwitch('wayTogether'), nav = useNavigation<any>(), d = useMemo(() => togetherOf(found.people, from.name, to.name, clockTime), [found]); if (!on || !d) return null;
  return <Fold icon="compass" title={$t(K + 'same_door', 'See how the ways run together')}><LivePhoto bare engine="wayTogether" navigation={nav} real={{ data: d, look: true }} onAct={(n, v) => { const g = n === 'see' ? found.people.find(p => p.tripId === v) : null; if (g) onSee(g); }} /><Text style={T.small}>{$t(K + 'same_note', 'The lines are rough, about a kilometre. Where a drive starts and ends is left out.')}</Text></Fold>;
}
/** The busy hours that come, as a sea; without different hours there is nothing to see. */
export function FareWave({ next }: { next?: number[] }) {
  const on = useSwitch('fareWave'), nav = useNavigation<any>(); if (!on || !next || next.length < 3 || next.every(x => x === next[0])) return null; const now = new Date(Date.now() + 19_800_000);
  return <Fold icon="wave" title={$t(K + 'wave_door', 'See the busy hours')}><LivePhoto bare engine="fareWave" navigation={nav} real={{ data: { next, hour: now.getUTCHours(), min: now.getUTCMinutes() }, look: true }} />
    <Text style={T.small}>{next.map((p, i) => ({ p, h: (now.getUTCHours() + i) % 24 })).filter((x, i, a) => !i || x.p !== a[i - 1].p).slice(0, 6).map(x => (x.p ? $t(K + 'wave_at', 'from {h}:00 up to {n}% more') : $t(K + 'wave_usual', 'from {h}:00 the usual price')).replace('{h}', String(x.h)).replace('{n}', String(x.p))).join(', ')}. {$t(K + 'wave_note', 'These hours are set by the LoopVib team. A driver may also ask less.')}</Text></Fold>;
}
/** In the card of a shared live place, only while this person shares too: then both phones know both places. */
export function FindEachOther({ sid, mine, me, at, name }: { sid: string; mine?: string; me: { lat: number; lng: number } | null; at: { lat: number; lng: number }; name: string }) {
  const on = useSwitch('findEachOther'), nav = useNavigation<any>(); if (!on || !me || !mine) return null; const m = metresTo(me, at), dir = headingOf(me, at); if (m > 5000) return null;
  const ways = [$t(K + 'n', 'north'), $t(K + 'ne', 'north-east'), $t(K + 'e', 'east'), $t(K + 'se', 'south-east'), $t(K + 's', 'south'), $t(K + 'sw', 'south-west'), $t(K + 'w', 'west'), $t(K + 'nw', 'north-west')];
  return <Fold icon="users" title={$t(K + 'find_door', 'Find each other')}><LivePhoto bare wide={240} engine="findEachOther" navigation={nav} real={{ data: { code: findCode(sid, mine), name, m, dir, way: ways[Math.round(dir / 45) % 8] }, look: true }} /><Text style={T.small}>{$t(K + 'find_note', 'Ask them to open this too: both phones show the same colours. Places are a few metres off and some seconds old.')}</Text></Fold>;
}

/* ---- pages of their own ---- */
export function FitsRide({ navigation }: any) {
  const [n, setN] = useState<Bags>({ bag: 0, suitcase: 0, parcel: 0 }), [people, setPeople] = useState(1), lift = useSwitch('lift'); const f = loadOf(n, people);
  const add = (k: string, by: number) => setN(o => (k in o ? { ...o, [k]: Math.max(0, Math.min(8, o[k as keyof Bags] + by)) } : o));
  const names: Record<keyof Bags, string> = { bag: $t(K + 'd_bag', 'Bag'), suitcase: $t(K + 'd_suitcase', 'Suitcase'), parcel: $t(K + 'd_parcel', 'Parcel') }, ride = [$t(K + 'd_bike', 'Bike'), $t(K + 'd_auto', 'Auto'), $t(K + 'd_car', 'Car')][f.v];
  return <View style={{ gap: S.md }}><LivePhoto engine="fitsRide" navigation={navigation} real={{ data: f }} onAct={(w, v) => { if (w === 'add') add(String(v), 1); if (w === 'empty') setN({ bag: 0, suitcase: 0, parcel: 0 }); if (w === 'people') setPeople(Math.max(1, Math.min(4, Number(v) || 1))); }} />
    <Text style={T.body} accessibilityLiveRegion="polite">{ride ? $t(K + 'fits_yes', 'A ride that takes it: {v}').replace('{v}', ride) : $t(K + 'd_too_much', 'Too much for one ride')}</Text>
    <Card style={{ gap: S.sm }}>{(Object.keys(names) as (keyof Bags)[]).map(k => <View key={k} style={row}><Text style={[T.body, { flex: 1 }]}>{`${names[k]}: ${n[k]}`}</Text><Btn small kind="ghost" title={$t(K + 'less_one', 'Less: {x}').replace('{x}', names[k])} disabled={!n[k]} onPress={() => add(k, -1)} /><Btn small kind="ghost" title={$t(K + 'more_one', 'Add: {x}').replace('{x}', names[k])} disabled={n[k] > 7} onPress={() => add(k, 1)} /></View>)}
      <View style={row}>{[1, 2, 3, 4].map(x => <Chip key={x} label={(x > 1 ? $t(K + 'd_people', '{n} people') : $t(K + 'd_person', '{n} person')).replace('{n}', String(x))} active={people === x} onPress={() => setPeople(x)} />)}</View></Card>
    <Text style={T.small}>{$t(K + 'fits_note', 'Rough limits, as in Handy. A bag counts as {a} kg, a suitcase as {b} kg, a parcel as {c} kg. Ask the driver about anything big.').replace('{a}', String(EACH.bag)).replace('{b}', String(EACH.suitcase)).replace('{c}', String(EACH.parcel))}</Text>
    {lift && ride ? <Btn title={$t(K + 'fits_lift', 'Look for a lift')} onPress={() => navigation.navigate('LiftFind', { service: ['bike', 'auto', 'car'][f.v], seats: people })} /> : null}</View>;
}
export function BeatRain({ navigation }: any) {
  const sky = useWeather(useSwitch('liveSky')), wet = sky.weather === 'rain' || sky.weather === 'storm';
  return <View style={{ gap: S.md }}><LivePhoto engine="beatRain" navigation={navigation} />{wet && sky.name ? <Text style={T.body}>{$t(K + 'rain_state', 'Our team notes rain for {s} today. It may be dry where you are.').replace('{s}', sky.name)}</Text> : null}
    <Text style={T.small}>{$t(K + 'rain_note', 'You say what falls; nobody knows here when it stops. The longer way is a rough rule: light rain a fifth more, heavy rain half more, water on the road a little more than twice as long, and a quarter more in the busy hours of 8 to 11 and 17 to 21.')}</Text></View>;
}
type Goal = { name: string; lat: number; lng: number };
/** Where to and how: the start is the person's place, asked for on their tap. The ways come from our own road server as in the map. */
function useWays(route: any, first: By) {
  const q = route?.params ?? {}, side: 'glow' | 'hush' = q.side === 'hush' ? 'hush' : 'glow'; const [to, setTo] = useState<Goal | null>(typeof q.lat === 'number' && typeof q.lng === 'number' ? { name: String(q.name ?? ''), lat: q.lat, lng: q.lng } : null), [by, setBy] = useState<By>(q.by ?? first), [ways, setWays] = useState<Way[] | null>(null), [me, setMe] = useState<{ lat: number; lng: number } | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState(''); const n = useRef(0);
  const go = async (g = to) => { if (!g || busy) return; const k = ++n.current; setBusy(true); setErr(''); try { const at = await here(true); if (k !== n.current) return; if (!at) { setErr($t(K + 'no_place', 'The way starts where you are. Allow your place, then try again.')); return; } const start = { lat: at.lat, lng: at.lng }; setMe(start); const r = await call<{ ways: Way[] }>('POST', '/travel/route', { start, to: { lat: g.lat, lng: g.lng }, by, side }); if (k === n.current) setWays(r.ways.length ? r.ways : null); } catch (e: any) { if (k === n.current) { setWays(null); setErr(e?.message || $t(K + 'failed', 'This could not be loaded.')); } } finally { if (k === n.current) setBusy(false); } };
  useEffect(() => () => { n.current = -1; }, []);
  const clear = () => { n.current++; setBusy(false); setWays(null); setErr(''); };      // an answer that is still coming belongs to the place before
  const form = <Card style={{ gap: S.sm }}><Text style={T.h3}>{$t(K + 'to', 'To')}</Text>{to ? <Row icon="pin" title={to.name} right={<Btn small kind="ghost" title={$t(K + 'other', 'Another')} onPress={() => { setTo(null); clear(); }} />} /> : <PlaceFind side={side} at={null} ask={false} onPick={(f: Found) => { setTo({ name: f.name, lat: f.lat, lng: f.lng }); clear(); }} onErr={setErr} />}
    <View style={row}>{([['walk', $t(K + 'by_walk', 'Walk')], ['two', $t(K + 'by_two', 'Two-wheeler')], ['auto', $t(K + 'd_auto', 'Auto')], ['car', $t(K + 'd_car', 'Car')]] as [By, string][]).map(([k, l]) => <Chip key={k} label={l} active={by === k} onPress={() => { setBy(k); clear(); }} />)}</View>
    <Btn title={busy ? $t(K + 'finding', 'Finding the way…') : $t(K + 'show_way', 'Show the way from here')} disabled={!to || busy} onPress={() => go()} />{err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}</Card>;
  return { side, to, by, ways, me, setMe, go, form, busy };
}
/** Both need the map and the road server: said once, with the way to the map. */
const NoWay = ({ navigation }: any) => <View style={{ gap: S.sm }}><Text style={T.small}>{$t(K + 'no_ways', 'Directions are not open here yet. The map may still show the place.')}</Text><Btn kind="ghost" title={$t(K + 'open_map', 'Open the map')} onPress={() => navigation.navigate('CityMap')} /></View>;
export function BrightWay({ navigation, route }: any) {
  const w = useWays(route, 'walk'), may = useTravelOn('travelRoute', w.side); const [pick, setI] = useState<number | null>(null), [dark, setDark] = useState<Dark[] | null>(null), [err, setErr] = useState(''), [n, setN] = useState(0);
  useEffect(() => { let on = true; setErr(''); call<{ items: (Dark & { kind: string })[] }>('GET', '/street/issues?state=open').then(r => { if (on) setDark(r.items.filter(x => x.kind === 'light' && x.state === 'open')); }).catch(e => { if (on) setErr(e?.message || $t(K + 'failed', 'This could not be loaded.')); }); return () => { on = false; }; }, [n]);
  useEffect(() => { setI(null); }, [w.ways]); if (!may) return <NoWay navigation={navigation} />; if (err) return <Bad text={err} again={() => setN(x => x + 1)} />; if (!dark) return <ListLoading />;
  const d = w.ways && w.to ? brightWays(w.ways, dark, w.to.name) : null, i = Math.min(pick ?? d?.best ?? 0, (d?.ways.length ?? 1) - 1), unplaced = dark.filter(x => x.lat == null).length;
  return <View style={{ gap: S.md }}>{d ? <><LivePhoto key={w.to!.name + w.by} engine="brightWay" navigation={navigation} real={{ data: { ways: d.ways, to: d.to, i } }} onAct={(a, v) => { if (a === 'way') setI(Math.max(0, Math.min(d.ways.length - 1, Number(v) || 0))); }} /><View style={row}>{d.ways.map((x, k) => <Chip key={k} label={`${$t(K + 'd_way', 'Way {n}').replace('{n}', String(k + 1))} · ${$t(K + 'd_min', '{n} min').replace('{n}', String(x.min))} · ${$t(K + 'dark_n', 'broken lights: {n}').replace('{n}', String(x.dark.length))}`} active={k === i} onPress={() => setI(k)} />)}</View></> : null}{w.form}
    <Text style={T.small}>{$t(K + 'bright_note', 'Only lights that people of your town reported as broken are known. A way without a report can still be dark.')}</Text>{unplaced ? <Text style={T.small}>{$t(K + 'bright_unplaced', 'Reports without a point on the map: {n}').replace('{n}', String(unplaced))}</Text> : null}<Btn kind="ghost" title={$t(K + 'bright_report', 'Report a broken light')} onPress={() => navigation.navigate('StreetIssues')} /></View>;
}
const LOOK = 5000;      // one reading that fails changes nothing on the page but the word that the place isn't known
export function RiderHud({ navigation, route }: any) {
  const w = useWays(route, 'two'), may = useTravelOn('travelRoute', w.side), front = useIsFocused(); const [live, setLive] = useState(false), [k, setK] = useState<number | null>(null), way = w.ways?.[0] ?? null;
  useEffect(() => { setK(null); setLive(!!way); }, [way]);
  useEffect(() => { if (!way || !front) return; let on = true, busy = false; const t = setInterval(async () => { if (busy || AppState.currentState !== 'active') return; busy = true; const at = await here().catch(() => null); busy = false; if (!on) return; setLive(!!at); if (at) { setK(null); w.setMe({ lat: at.lat, lng: at.lng }); } }, LOOK); return () => { on = false; clearInterval(t); }; }, [way, front]);
  if (!may) return <NoWay navigation={navigation} />; const d = way && w.to ? hudOf(way, k === null ? w.me : null, k ?? 1, w.to.name, live) : null, off = !!way && live && !!w.me && farOff(way, w.me) > 150;
  return <View style={{ gap: S.md }}>{d ? <><LivePhoto key={w.to!.name + w.by} engine="riderHud" navigation={navigation} real={{ data: d }} />
      <Text style={T.body} accessibilityLiveRegion="polite">{`${metres(d.m)}: ${d.text}`}</Text>{off ? <Card style={{ gap: S.sm }}><Text style={T.body}>{$t(K + 'hud_off', 'You have left this way.')}</Text><Btn title={$t(K + 'hud_again', 'Find a new way from here')} disabled={w.busy} onPress={() => w.go()} /></Card> : null}
      {!live ? <View style={row}><Btn small kind="ghost" title={$t(K + 'hud_back', 'Turn before')} disabled={d.i < 2} onPress={() => setK(d.i - 1)} /><Btn small kind="ghost" title={$t(K + 'hud_next', 'Next turn')} disabled={d.i >= way!.steps.length - 1} onPress={() => setK(d.i + 1)} /></View> : null}</> : null}{w.form}
    <Text style={T.small}>{$t(K + 'hud_note', 'Fix the phone in a holder before you start, and never touch it while you ride. It knows no traffic and no road work: the signs on the road come first.')}</Text></View>;
}
/** In the directions of the map: the same way with its turns in big letters, or with the reports of broken lights. */
export function WayDoors({ to, by, side }: { to: Goal; by: By; side: string }) {
  const hud = useSwitch('riderHud'), bright = useSwitch('brightWay'), street = useSwitch('streetIssues'), nav = useNavigation<any>(); if (!hud && !(bright && street)) return null; const p = { name: to.name, lat: to.lat, lng: to.lng, by: by === 'bus' ? 'car' : by, side };
  return <View style={[row, { marginTop: S.sm }]}>{hud ? <Btn small kind="ghost" icon="motion" title={$t(K + 'hud_title', 'Next turn on the road')} onPress={() => nav.navigate('Engines', { kind: 'riderHud', ...p })} /> : null}{bright && street ? <Btn small kind="ghost" icon="bulb" title={$t(K + 'bright_title', 'The way with working lights')} onPress={() => nav.navigate('Engines', { kind: 'brightWay', ...p })} /> : null}</View>;
}

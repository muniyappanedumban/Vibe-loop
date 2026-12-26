// Live engines of the trip (owner 26 Dec 2026, all OFF; backend app/live27/road.py). They read the person's own trips and the list of places as the trip pages do, and store nothing.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { sun } from '../../../engines/astro';
import { call } from '../../../lib/api';
import { t as $t } from '../../../lib/config';
import { FEEL, filmOf, globeOf, seatOf, wayTime } from '../../../lib/live27/roadReal';
import { askUrl, searchUrl, type Found } from '../../../lib/placeFind';
import { useTravelOn } from '../../../lib/travel';
import { showIsoDate, toIsoDate } from '../../../lib/whenField';
import { S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { PlaceFind } from '../../PlaceFind';
import { Btn, Card, Field, Row } from '../../UI';
import { LivePhoto } from '../LivePhoto';
const K = 'app.components.engines.live27.road.';
type Line = { id: string; title: string; stops: number }; type TripFull = Parameters<typeof filmOf>[0] & { id: string };
export const Bad = ({ text, again }: { text: string; again: () => void }) => <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{text}</Text><Btn kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={again} /></View>;
/** The newest trips that have stops, whole; one more path only for those that are shown. */
function useTrips(only: string | null, most: number) {
  const [d, setD] = useState<{ list: Line[]; full: TripFull[] } | null>(null), [err, setErr] = useState(''), [n, setN] = useState(0);
  useEffect(() => { let on = true; setErr(''); (async () => { const r = await call<{ items: Line[] }>('GET', '/travel/trips'), list = r.items.filter(x => x.stops > 0), pick = (only ? list.filter(x => x.id === only) : []).concat(list.filter(x => x.id !== only)).slice(0, most);
    const got = await Promise.allSettled(pick.map(x => call<TripFull>('GET', `/travel/trips/${encodeURIComponent(x.id)}`))); if (!on) return; const full = got.flatMap(g => g.status === 'fulfilled' ? [g.value] : []); if (pick.length && !full.length) throw (got[0] as PromiseRejectedResult).reason; setD({ list, full }); })().catch(e => { if (on) setErr(e?.message || $t(K + 'failed', 'This could not be loaded.')); }); return () => { on = false; }; }, [only, most, n]);
  return { d, err, again: () => setN(x => x + 1) };
}
const NoTrip = ({ navigation, text }: any) => <View style={{ gap: S.sm }}><Text style={T.small}>{text}</Text><Btn title={$t(K + 'my_trips', 'My trips')} onPress={() => navigation.navigate('Trips')} /></View>;
export function TripGlobe({ navigation, route }: any) {
  const { d, err, again } = useTrips(route?.params?.trip ?? null, 8), [i, setI] = useState(0); if (err) return <Bad text={err} again={again} />; if (!d) return <ListLoading />;
  const trips = globeOf(d.full, showIsoDate); if (!trips.length) return <NoTrip navigation={navigation} text={$t(K + 'globe_none', 'No trip has a stop from the list of places yet. Choose the place when you add a stop, and it shines here.')} />; const t = trips[i % trips.length];
  return <View style={{ gap: S.md }}><LivePhoto engine="tripGlobe" navigation={navigation} real={{ data: { trips } }} onAct={(n, v) => { if (n === 'trip') setI(Number(v) || 0); }} /><Card><Text style={T.h3}>{t.title}</Text>{t.stops.map((s, k) => <Text key={k} style={T.small}>{s.name}</Text>)}</Card>{d.list.length > d.full.length ? <Text style={T.small}>{$t(K + 'globe_most', 'The newest eight trips are shown.')}</Text> : null}</View>;
}
export function RouteFilm({ navigation, route }: any) {
  const [id, setId] = useState<string | null>(route?.params?.trip ?? null), { d, err, again } = useTrips(id, 1); if (err) return <Bad text={err} again={again} />; if (!d) return <ListLoading />;
  const t = d.full[0], film = t ? filmOf(t, showIsoDate) : null; if (!film) return <NoTrip navigation={navigation} text={$t(K + 'film_none', 'Write the stops of a trip first. Then it can fly here, day by day.')} />;
  return <View style={{ gap: S.md }}><LivePhoto key={t.id} engine="routeFilm" navigation={navigation} real={{ data: film }} /><Text style={T.small}>{$t(K + 'film_note', 'The land is drawn. It only follows the kind of place you chose.')}</Text>
    {d.list.length > 1 ? <Card>{d.list.filter(x => x.id !== t.id).slice(0, 6).map(x => <Row key={x.id} icon="compass" title={x.title} onPress={() => setId(x.id)} />)}</Card> : null}</View>;
}
/** Which window gets the low sun. The two places come from the list of places; day, hour and how long it takes come from the person or their ticket. */
export function GoldenSeat({ navigation, route }: any) {
  const q = route?.params ?? {}, side = q.side === 'hush' ? 'hush' : 'glow', start0 = typeof q.start === 'number' ? new Date(q.start + 19_800_000).toISOString() : '';
  const [a, setA] = useState<Found | null>(null), [b, setB] = useState<Found | null>(null), [day, setDay] = useState(start0 ? start0.slice(0, 10).split('-').reverse().join('-') : ''), [at, setAt] = useState(start0 && start0.slice(11, 16) !== '00:00' ? start0.slice(11, 16) : ''), [long, setLong] = useState(''), [err, setErr] = useState('');
  useEffect(() => { let on = true; for (const [name, put] of [[q.from, setA], [q.to, setB]] as const) if (typeof name === 'string' && name.trim().length > 1) call<{ found: Found[] }>('GET', searchUrl(side, name)).then(r => { const f = r.found.find(x => x.kind === 'area') ?? r.found[0]; if (on && f) put(o => o ?? f); }).catch(() => {}); return () => { on = false; }; }, []);
  const w = wayTime(toIsoDate(day.trim()), at, long), seat = a && b && w ? seatOf(a, b, w.start, w.mins, sun) : null;
  const end = (label: string, f: Found | null, put: (f: Found | null) => void) => <View><Text style={T.h3}>{label}</Text>{f ? <Row icon="pin" title={f.name} sub={f.where} right={<Btn small kind="ghost" title={$t(K + 'other', 'Another')} onPress={() => put(null)} />} /> : <PlaceFind side={side} at={null} ask={false} onPick={put} onErr={setErr} />}</View>;
  return <View style={{ gap: S.md }}>{seat ? <><LivePhoto key={seat.from + seat.to + w!.start + w!.mins} engine="goldenSeat" navigation={navigation} real={{ data: seat }} />
      <Text style={T.body} accessibilityLiveRegion="polite">{seat.side === 'left' ? $t(K + 'seat_left', 'The left window gets the low sun, seen in the direction you travel.') : seat.side === 'right' ? $t(K + 'seat_right', 'The right window gets the low sun, seen in the direction you travel.') : $t(K + 'seat_none', 'The sun is never low beside a window on this way.')}</Text><Text style={T.small}>{$t(K + 'seat_note', 'Counted for a straight way at an even speed. A real way bends, and clouds are not known.')}</Text></> : <Text style={T.small}>{a && b && w ? $t(K + 'seat_near', 'These two places are too close to each other.') : $t(K + 'seat_need', 'Choose both places, the day, the hour and how long it takes.')}</Text>}
    <Card style={{ gap: S.sm }}>{end($t(K + 'from', 'From'), a, setA)}{end($t(K + 'to', 'To'), b, setB)}<Field label={$t(K + 'day', 'Day (DD-MM-YYYY)')} value={day} maxLength={10} onChangeText={setDay} /><Field label={$t(K + 'leaves', 'Leaves at (24 hours, like 16:30)')} value={at} maxLength={5} onChangeText={setAt} /><Field label={$t(K + 'long', 'Hours on the way (like 5 or 5:30)')} value={long} maxLength={5} onChangeText={setLong} />{err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}</Card></View>;
}
/** Four feelings move a drawn land. Real places are asked from the list of places, near a town the person names. */
export function DreamPlace({ navigation }: any) {
  const may = useTravelOn('travelAsk', 'glow'), [feel, setFeel] = useState('sea'), [town, setTown] = useState(''), [r, setR] = useState<{ say: string; places: Found[] } | null>(null), [busy, setBusy] = useState(false);
  const what = feel === 'sea' ? $t(K + 'f_sea', 'Beaches') : feel === 'night' ? $t(K + 'f_night', 'Places to eat and sit') : $t(K + 'f_hills', 'Sights and viewpoints'), ask = () => { setBusy(true); setR(null); call<{ say: string; places: Found[] }>('GET', askUrl('glow', `${FEEL[feel]} near ${town.trim()}`)).then(setR).catch(e => setR({ say: e?.message ?? '', places: [] })).finally(() => setBusy(false)); };
  return <View style={{ gap: S.md }}><LivePhoto engine="dreamPlace" navigation={navigation} onAct={(n, v) => { if (n === 'feel' && FEEL[String(v)]) { setFeel(String(v)); setR(null); } }} />
    {may ? <Card style={{ gap: S.sm }}><Text style={T.h3}>{$t(K + 'dream_real', 'Real places from the map: {what}').replace('{what}', what)}</Text><Field label={$t(K + 'dream_town', 'Near which town or area?')} value={town} maxLength={40} onChangeText={setTown} /><Btn small title={$t(K + 'dream_find', 'Find them')} disabled={busy || town.trim().length < 2} onPress={ask} />
      {r ? <Text style={T.small} accessibilityLiveRegion="polite">{r.say}</Text> : null}{r?.places.map(p => <Row key={p.id} icon="pin" title={p.name} sub={[p.what, p.where].filter(Boolean).join(' · ')} />)}</Card> : null}</View>;
}

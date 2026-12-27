import { turn } from '../lib/rtl';
import { WarmHeader } from '../components/WarmLook';
// Trips (R154 step 2, off): days and stops, alone or with friends who said yes. The chat's Trip Planner (extras/B7) draws its trips with the same TripDays.
// Places come from the list, costs and dates from people. Nothing reads the phone's location.
import { useUnsavedGuard } from '../lib/unsaved';
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { Linking, Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { useSwitch } from '../lib/config';
import { openDoor, type Way } from '../own/door';
import { useDoor } from '../own/useDoor';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { TravelMore } from '../components/TravelMore';
import { call } from '../lib/api';
import { downloadPdf } from '../lib/downloadPdf';
import { Side, mapLink, routeLink, tripCost, tripDay, useTravelOn } from '../lib/travel';
import { showIsoDate, toIsoDate } from '../lib/whenField';
import { num } from '../lib/locale';

export type Stop = { id: string; time: string; title: string; note: string; cost?: number | null; done?: boolean; /** a ride or food: opens our own app (ownTrip) */ way?: Way | null; place?: { id: string; name: string; kind: string; lat: number; lng: number } | null };
export type Trip = { id: string; mine: boolean; title: string; starts?: string | null; createdBy: { id: string; name: string; handle: string } | null; days: { id: string; label: string; items: Stop[] }[]; stops: number };
type Person = { id: string; name: string; state: string };
type Own = Trip & { plus: boolean; people: Person[] };
type Found = { id: string; name: string; area: string };
type Form = { dayId: string; id?: string; time: string; title: string; note: string; cost: string; way?: Way | null; place?: Found };
const rupees = (n: number) => `₹${num(n, 3)}`;

/** The days of a trip. patch changes it and answers whether that worked. plus: dates, places and costs are on. fixed: only to look at and take away. */
export function TripDays({ t, plus, people = 1, busy, patch, remove, fixed, side = 'hush', onPlan }: { side?: Side; onPlan?: (area: string) => void; t: Trip; plus: boolean; people?: number; busy: boolean; patch: (body: object, ok?: string) => Promise<boolean>; remove?: () => void; fixed?: boolean }) {
  const [sure, setSure] = useState(false); const [f, setF] = useState<Form | null>(null); const [found, setFound] = useState<Found[]>([]); const [from, setFrom] = useState<string | null>(null);
  const q = f && plus && !f.place ? f.title.trim() : '';
  useEffect(() => { setFound([]); if (q.length < 2) return; let live = true; const h = setTimeout(() => { call<Found[]>('GET', `/travel/trips/places?q=${encodeURIComponent(q.slice(0, 60))}`).then(r => { if (live) setFound(r); }).catch(() => {}); }, 300); return () => { live = false; clearTimeout(h); }; }, [q]);
  const total = plus ? tripCost(t.days) : 0; const iso = from == null ? null : toIsoDate(from.trim());
  const oa = useSwitch('ownApps'), ot = useSwitch('ownTrip'), ways = oa && ot; const food = useDoor('food', ways), ride = useDoor('ride', ways), doors = { food, ride };
  const save = async () => { const x = f!; const body: any = { ...(ways && x.way !== undefined ? { way: x.way ?? '' } : {}), time: x.time.trim(), title: x.title.trim(), note: x.note.trim(), ...(plus && x.place ? { place: x.place.id } : {}), ...(plus && (x.cost || x.id) ? { cost: Number(x.cost || 0) } : {}) };
    if (await patch(x.id ? { op: 'editItem', itemId: x.id, ...body } : { op: 'addItem', dayId: x.dayId, ...body }, x.id ? $t("app.screens.Trips.stop_saved", "Stop saved") : $t("app.screens.Trips.stop_added", "Stop added"))) setF(null); };
  const form = f ? <View style={{ marginTop: S.sm }}>
    <Field label={$t("app.screens.extras.B7.what", "What")} value={f.title} onChangeText={v => setF({ ...f, title: v, place: undefined })} maxLength={100} placeholder={$t("app.screens.extras.B7.breakfast_at_the_river_caf", "Breakfast at the river café")} />
    {found.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{found.map(p => <Chip key={p.id} icon="pin" label={`${p.name}, ${p.area}`} onPress={() => setF({ ...f, title: p.name, place: p })} />)}</View> : null}
    <Field label={$t("app.screens.extras.B7.time_hh_mm_optional", "Time (HH:MM, optional)")} value={f.time} onChangeText={v => setF({ ...f, time: v })} maxLength={5} placeholder="09:30" />
    {ways && (food || ride) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{([['ride', $t('app.own.trip.ride', 'A ride')], ['food', $t('app.own.trip.food', 'Food on the way')]] as const).map(([k, n]) => doors[k] ? <Chip key={k} label={n} active={f.way === k} onPress={() => setF({ ...f, way: f.way === k ? null : k })} /> : null)}</View> : null}
    {plus ? <Field label={$t("app.screens.Trips.cost_in_rupees", "Cost in rupees, for everybody together")} value={f.cost} keyboardType="number-pad" onChangeText={v => setF({ ...f, cost: v.replace(/\D/g, '').slice(0, 7) })} /> : null}
    <Field label={$t("app.screens.extras.B7.note", "Note")} value={f.note} onChangeText={v => setF({ ...f, note: v })} maxLength={300} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={f.id ? 'Save' : $t("app.screens.extras.B7.add_stop", "Add stop")} disabled={busy || !f.title.trim()} onPress={save} /><Btn small kind="ghost" title={$t("app.screens.Trips.cancel", "Cancel")} onPress={() => setF(null)} />
      {f.id ? <Btn small kind="danger" title={$t("app.screens.extras.B7.delete_stop", "Delete stop")} disabled={busy} onPress={() => patch({ op: 'deleteItem', itemId: f.id }, $t("app.screens.Trips.stop_removed", "Stop removed")).then(ok => { if (ok) setF(null); })} /> : null}</View></View> : null;
  const [areas, setAreas] = useState<string[] | null>(null); const can = useTravelOn('travelPlan', side) && plus && !fixed && t.days.some(d => !d.items.length);
  return <>
    {plus && !fixed ? (from == null ? <Row icon="calendar" title={t.starts ? `Starts ${showIsoDate(t.starts)}` : $t("app.screens.Trips.set_the_first_day", "Set the first day")} onPress={() => setFrom(t.starts ? showIsoDate(t.starts) : '')} />
      : <View style={{ marginTop: S.sm }}><Field label={$t("app.screens.Trips.first_day", "First day")} value={from} onChangeText={setFrom} maxLength={10} placeholder="30-01-2027" />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={$t("app.screens.Trips.save", "Save")} disabled={busy || (!!from.trim() && !iso)} onPress={() => patch({ op: 'dates', starts: iso }, $t("app.screens.Trips.saved", "Saved")).then(ok => { if (ok) setFrom(null); })} /><Btn small kind="ghost" title={$t("app.screens.Trips.cancel", "Cancel")} onPress={() => setFrom(null)} /></View></View>) : null}
    {total ? <Text style={[T.body, { marginTop: S.sm, fontWeight: '700' }]}>{people > 1 ? `${rupees(total)} planned, ${rupees(Math.ceil(total / people))} each` : `${rupees(total)} planned`}</Text> : null}
    {t.days.map((dy, n) => { const way = plus ? routeLink(dy.items) : null; return <View key={dy.id} style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><Text style={T.h3}>{[dy.label, tripDay(t.starts, n)].filter(Boolean).join(', ')}</Text>
        {fixed ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><Btn small kind="ghost" title="+ Stop" onPress={() => setF({ dayId: dy.id, time: '', title: '', note: '', cost: '' })} />
          {t.days.length > 1 ? <Btn small kind="ghost" title={$t("app.screens.Trips.remove_day", "Remove day")} disabled={busy} onPress={() => patch({ op: 'removeDay', dayId: dy.id }, $t("app.screens.Trips.day_removed", "Day removed"))} /> : null}</View>}</View>
      {!dy.items.length ? <Text style={T.small}>{$t("app.screens.extras.B7.no_stops_yet", "No stops yet.")}</Text> : dy.items.map((it, k) => <View key={it.id}>
        <Row icon={it.done ? 'check' : 'pin'} title={`${it.time ? it.time + ' ' : ''}${it.title}`} sub={[it.note, plus && it.cost ? rupees(it.cost) : ''].filter(Boolean).join(', ') || undefined}
          onPress={fixed ? undefined : () => setF(f?.id === it.id ? null : { dayId: dy.id, id: it.id, time: it.time, title: it.title, note: it.note, cost: it.cost ? String(it.cost) : '', way: it.way ?? null })}
          right={fixed ? undefined : <View style={{ flexDirection: 'row' }}>
            {k > 0 ? <Arrow up on={() => patch({ op: 'moveItem', itemId: it.id, dir: -1 })} /> : null}{k < dy.items.length - 1 ? <Arrow on={() => patch({ op: 'moveItem', itemId: it.id, dir: 1 })} /> : null}</View>} />
        {it.way && doors[it.way] && !it.done ? <Btn small icon="link" style={{ alignSelf: 'flex-start', marginBottom: S.sm }} title={(it.way === 'ride' ? $t('app.own.event.book', 'Book in {app}') : $t('app.own.event.order', 'Order in {app}')).replace('{app}', doors[it.way]!.name)} onPress={() => { openDoor(doors[it.way!]!).catch(() => {}); }} /> : null}
        {f?.id === it.id ? <>{form}{plus ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Chip icon="check" label={it.done ? $t("app.screens.Trips.not_there_yet", "Not there yet") : $t("app.screens.Trips.we_were_there", "We were there")} active={!!it.done} onPress={() => patch({ op: 'editItem', itemId: it.id, done: !it.done })} />{it.place ? <Chip icon="compass" label={$t("app.screens.Travel.open_map", "Open map")} onPress={() => Linking.openURL(mapLink(it.place!.lat, it.place!.lng))} /> : null}{it.place ? <Chip icon="close" label={$t("app.screens.Trips.take_the_place_off", "Take the place off")} onPress={() => patch({ op: 'editItem', itemId: it.id, place: null })} /> : null}</View> : null}</> : null}
      </View>)}
      {way ? <Btn small kind="ghost" icon="compass" title={$t("app.screens.Trips.route_in_maps", "Route in Maps")} onPress={() => Linking.openURL(way)} /> : null}
      {f && !f.id && f.dayId === dy.id ? form : null}
    </View>; })}
    {can && onPlan ? areas ? <View style={{ marginTop: S.md }}><Text style={T.small}>{$t("app.screens.Trips.fill_the_empty_days_with_places_in", "Fill the empty days with places in")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{areas.map(a => <Chip key={a} label={a} onPress={() => { setAreas(null); onPlan(a); }} />)}</View><Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Trips.sorted_by_distance_check_the_hours", "Sorted by distance. Check the opening hours yourself.")}</Text></View>
      : <Btn small kind="ghost" icon="spark" title={$t("app.screens.Trips.plan_the_empty_days", "Plan the empty days")} disabled={busy} style={{ marginTop: S.md }} onPress={() => call<string[]>('GET', '/travel/trips/areas').then(setAreas).catch(() => setAreas([]))} /> : null}
    <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md }}>
      {fixed ? null : <Btn small kind="ghost" title={$t("app.screens.extras.B7.add_day", "Add day")} icon="calendar" disabled={busy} onPress={() => patch({ op: 'addDay' }, $t("app.screens.Trips.day_added", "Day added"))} style={{ flex: 1 }} />}
      {remove ? <Btn small kind="danger" title={$t("app.screens.extras.B7.delete_trip", "Delete trip")} disabled={busy} onPress={() => setSure(true)} style={{ flex: 1 }} /> : null}
    </View>
    {sure && remove ? <View style={{ marginTop: S.md }}><Text style={T.body}>{$t("app.screens.Trips.delete_for_everybody", "Delete this trip? It is gone for everybody on it.")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small kind="danger" title={$t("app.screens.Trips.yes_delete_it", "Yes, delete it")} disabled={busy} onPress={remove} /><Btn small kind="ghost" title={$t("app.screens.Trips.keep_it", "Keep it")} onPress={() => setSure(false)} /></View></View> : null}</>;
}
const Arrow = ({ up, on }: { up?: boolean; on: () => void }) => <Pressable onPress={on} accessibilityRole="button" accessibilityLabel={up ? $t("app.screens.extras.B7.move_up", "Move up") : $t("app.screens.extras.B7.move_down", "Move down")} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><View style={{ transform: [{ rotate: turn(up ? '-90deg' : '90deg') }] }}><Icon name="chevron" size={18} color={C.inkSoft} /></View></Pressable>;

type Line = { id: string; title: string; starts: string | null; days: number; stops: number; mine: boolean; by: string | null };
type List = { items: Line[]; asked: Line[]; open: boolean; maxDays: number };
function useGet<X>(path: string): [X | null, string | null, () => void, (x: X) => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e?.message ?? $t('app.screens.Trips.fb1', 'Could not load this'))); }, [path]);
  useFocusEffect(load); return [d, err, load, setD];
}

/** My trips. With params.add (a place) a tap on a trip takes the place along. */
/** Trips and a trip's plan in the approved travel look (round D). */
function TripTop({ title, sub }: { title: string; sub?: string }) { return <WarmHeader kind="travel" label={$t('app.screens.Trips.trips', 'Trips')} title={title} sub={sub} />; }
export function Trips({ navigation, route }: any) {
  const add: { id: string; name: string } | undefined = route?.params?.add; const [d, err, load] = useGet<List>('/travel/trips'); const { toast, show } = useToast();
  const [title, setTitle] = useState(''); const [n, setN] = useState('2'); const [from, setFrom] = useState(''); const [busy, setBusy] = useState(false); const iso = toIsoDate(from.trim());
  useUnsavedGuard(navigation, !!title.trim() || !!from.trim());   // a half-typed new trip asks before the page closes
  const go = (id: string) => navigation.navigate('Trip', { id, add }); const tix = useTravelOn('travelTickets', 'glow') && !add;
  const run = (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); f().catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const make = () => run(async () => { const t = await call<Own>('POST', '/travel/trips', { title: title.trim(), days: Math.min(d!.maxDays, Math.max(1, parseInt(n, 10) || 1)), starts: iso }); setTitle(''); setFrom(''); go(t.id); });
  const say = (id: string, yes: boolean) => run(async () => { await call('POST', `/travel/trips/${id}/answer`, { yes }); load(); });
  const sub = (x: Line) => [x.starts ? showIsoDate(x.starts) : '', x.days === 1 ? '1 day' : `${x.days} days`, x.stops === 1 ? '1 stop' : `${x.stops} stops`, x.by ? `with ${x.by}` : ''].filter(Boolean).join(', ');
  return <View style={{ flex: 1 }}><Screen>
    <TripTop title={$t("app.screens.Trips.trips", "Trips")} sub={add ? `Choose a trip for ${add.name}` : $t("app.screens.Trips.only_you_and_the_friends_you_ask", "Only you and the friends you ask can see them.")} />
    <LoadState loading={!d && !err} err={err} onRetry={load} empty={d && !d.items.length && !d.asked.length ? $t("app.screens.Trips.no_trips_yet_make_the_first_one", "No trips yet. Make the first one.") : null} />
    {d?.asked.map(x => <Card key={x.id} style={{ marginBottom: 10 }}><Text style={T.h3}>{x.by} {$t("app.screens.Trips.asks_you_to_join", "asks you to join")} {x.title}</Text><Text style={T.small}>{sub({ ...x, by: null })}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{d.open ? <Btn small title={$t("app.screens.Trips.join", "Join")} disabled={busy} onPress={() => say(x.id, true)} /> : null}<Btn small kind="ghost" title={$t("app.screens.Trips.no_thanks", "No thanks")} disabled={busy} onPress={() => say(x.id, false)} /></View></Card>)}
    {tix ? <Card style={{ marginBottom: 10 }}><Row icon="bookmark" title={$t("app.screens.Trips.my_tickets", "My tickets")} sub={$t("app.screens.Trips.my_tickets_sub", "Tickets, stays and refunds in one place")} onPress={() => navigation.navigate('TripTickets')} /></Card> : null}
    {!add ? <TravelMore /> : null}
    {d?.items.length ? <Card>{d.items.map(x => <Row key={x.id} icon="compass" title={x.title} sub={sub(x)} onPress={() => go(x.id)} />)}</Card> : null}
    {d?.open ? <Section title={$t("app.screens.Trips.new_trip", "New trip")}><Card><Field label={$t("app.screens.extras.B7.trip_name", "Trip name")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B7.hampi_weekend", "Hampi weekend")} />
      <Field label={$t("app.screens.Trips.first_day_optional", "First day (optional)")} value={from} onChangeText={setFrom} maxLength={10} placeholder="30-01-2027" />
      <Field label={$t("app.screens.extras.B7.days", "Days")} value={n} onChangeText={setN} keyboardType="number-pad" maxLength={2} />
      <Btn title={$t("app.screens.extras.B7.create_trip", "Create trip")} icon="compass" disabled={busy || !title.trim() || (!!from.trim() && !iso)} onPress={make} /></Card></Section>
      : d ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Trips.trips_are_off", "Trips are off. You can still look at yours, leave or delete them.")}</Text> : null}
  </Screen>{toast}</View>;
}

export function Trip({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const [t, err, load, setT] = useGet<Own>(`/travel/trips/${encodeURIComponent(id)}`); const [add, setAdd] = useState<{ id: string; name: string } | undefined>(route?.params?.add);
  const [friends, setFriends] = useState<{ id: string; name: string }[] | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const run = async (f: () => Promise<unknown>, ok?: string) => { if (busy) return false; setBusy(true); try { await f(); if (ok) show(ok); return true; } catch (e: any) { show(e.message, 'err'); return false; } finally { setBusy(false); } };
  const patch = (body: object, ok?: string) => run(async () => setT(await call<Own>('PATCH', `/addons/b7/trips/${id}`, body)), ok);
  const go = (uid: string, gone: boolean) => run(async () => { await call('DELETE', `/travel/trips/${id}/people/${uid}`); if (gone) navigation.goBack(); else load(); });
  const gHome = useSwitch('shopHome'), gGuide = useSwitch('shopHomeGuide'), guides = gHome && gGuide;      // a local guide for this trip (home_services.py, OFF)
  const film = useSwitch('routeFilm'), globe = useSwitch('tripGlobe');      // other looks on this trip (live engines, OFF)
  const sheet = useTravelOn('travelSheet', 'glow'); const here = t?.people.filter(p => p.state === 'in').length ?? 0; const me = t && !t.mine;
  return <View style={{ flex: 1 }}><Screen>
    <TripTop title={t?.title ?? 'Trip'} sub={me && t.createdBy ? `by ${t.createdBy.name}` : undefined} />
    <LoadState loading={!t && !err} err={err} onRetry={load} />
    {t ? <>
      {add && t.plus ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t("app.screens.Trips.add_to", "Add {name} to").replace('{name}', () => add.name)}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{t.days.map(x => <Chip key={x.id} label={x.label} onPress={() => patch({ op: 'addItem', dayId: x.id, place: add.id }, $t("app.screens.Trips.stop_added", "Stop added")).then(ok => { if (ok) setAdd(undefined); })} />)}</View></Card> : null}
      <Card><TripDays t={t} plus={t.plus} fixed={!t.plus} people={here + 1} busy={busy} patch={patch} side="glow" onPlan={a => run(async () => setT(await call<Own>('POST', `/travel/trips/${id}/plan`, { area: a })), $t("app.screens.Trips.days_planned", "Days planned"))} remove={t.mine ? () => run(async () => { await call('DELETE', `/addons/b7/trips/${id}`); navigation.goBack(); }) : undefined} /></Card>
      {sheet && t.plus ? <Btn small kind="ghost" icon="download" style={{ alignSelf: 'flex-start', marginTop: S.md }} disabled={busy} title={$t("app.screens.Trips.sheet", "Trip sheet (PDF)")} onPress={() => run(async () => show(await downloadPdf(`/travel/trips/${encodeURIComponent(id)}/sheet.pdf`, 'trip-sheet')))} /> : null}
      {(film || globe) && t.days.some(x => x.items.length) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>{film ? <Btn small kind="ghost" icon="film" title={$t('app.screens.Trips.film', 'Watch as a film')} onPress={() => navigation.navigate('Engines', { kind: 'routeFilm', trip: id })} /> : null}{globe ? <Btn small kind="ghost" icon="globe" title={$t('app.screens.Trips.globe', 'See it on a globe')} onPress={() => navigation.navigate('Engines', { kind: 'tripGlobe', trip: id })} /> : null}</View> : null}
      {guides ? <Card style={{ marginTop: S.md }}><Row icon="user" title={$t("app.screens.Trips.guide", "Find a local guide")} onPress={() => navigation.navigate('HomeServices', { kind: 'city', place: t.title })} /></Card> : null}
      <Section title={$t("app.screens.Trips.friends", "Friends")}><Card>
        {t.people.map(p => <Row key={p.id} icon="user" title={p.name} sub={p.state === 'in' ? undefined : $t("app.screens.Trips.asked", "Asked")} right={t.mine ? <Btn small kind="ghost" title={$t("app.screens.Trips.take_out", "Take out")} disabled={busy} onPress={() => go(p.id, false)} /> : undefined} />)}
        {!t.people.length ? <Text style={T.small}>{$t("app.screens.Trips.nobody_else_is_on_this_trip", "Nobody else is on this trip.")}</Text> : null}
        {t.mine && t.plus ? (friends ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{friends.filter(f => !t.people.some(p => p.id === f.id)).map(f => <Chip key={f.id} label={f.name} onPress={() => run(async () => setT(await call<Own>('POST', `/travel/trips/${id}/people`, { userId: f.id })), `${f.name} is asked`)} />)}
          {!friends.some(f => !t.people.some(p => p.id === f.id)) ? <Text style={T.small}>{$t("app.screens.Trips.no_more_friends_to_ask", "No more friends to ask.")}</Text> : null}</View>
          : <Btn small kind="ghost" icon="plus" title={$t("app.screens.Trips.ask_a_friend", "Ask a friend")} onPress={() => run(async () => setFriends((await call<{ friends: { id: string; name: string }[] }>('GET', '/friends')).friends))} style={{ marginTop: S.sm }} />) : null}
        {me ? <Btn small kind="danger" title={$t("app.screens.Trips.leave_this_trip", "Leave this trip")} disabled={busy} onPress={() => run(async () => { await call('DELETE', `/travel/trips/${id}/people/${(await call<{ id: string }>('GET', '/me')).id}`); navigation.goBack(); })} style={{ marginTop: S.sm }} /> : null}
      </Card></Section></> : null}
  </Screen>{toast}</View>;
}

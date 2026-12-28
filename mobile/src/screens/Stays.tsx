// Stays, tours and parking near a place, and one page to ask for them or for a vehicle (server: backend/app/mobility.py; travelListings, travelRequests, shopVehicles: all OFF).
// Nothing is paid here: the business says yes, and the person pays there.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { SmallPic } from '../components/SmallPic';
import { ScrollView, View } from 'react-native';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, R, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { rupeesOf } from '../lib/bizShopRules';
import { dayOf, dayShort, daysFrom, timeOf, whenOf } from '../lib/shopBookRules';
import { onceKey } from '../lib/shopPrintRules';
import { kindLine, rentLine, type Vehicle } from '../lib/shopVehicles';
import { atOf, daysAfter, hoursOf, KINDS, kindWord, nightsOf, priceLine, spanOf, type Kind, type Listing, type Near } from '../lib/mobility';
import { here } from './ShopVehicles';

const K = 'app.screens.Stays.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', "That didn't work. Try again.");
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;
const Head = ({ children }: { children: string }) => <Text style={[T.h3, { marginTop: S.md, marginBottom: S.sm }]} accessibilityRole="header">{children}</Text>;
export const Pics = ({ urls }: { urls: string[] }) => urls.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginBottom: S.sm }}>{urls.map(u => <SmallPic key={u} uri={mediaUri(u) ?? u} side={170} style={{ width: urls.length > 1 ? 250 : 310, height: 170, borderRadius: R.md }} accessible={false} />)}</ScrollView> : null;

/** Near a place: what checked businesses offer. */
export function StayFind({ navigation, route }: any) {
  const on = useSwitch('travelListings'); const { toast, show } = useToast(); const p = route?.params ?? {}; const title = $t(K + 'title', 'Stays, tours and parking');
  const [at, setAt] = useState<{ lat: number; lng: number } | null>(Number.isFinite(p.lat) && Number.isFinite(p.lng) ? { lat: p.lat, lng: p.lng } : null);
  const [kind, setKind] = useState<Kind | ''>(p.kind ?? ''); const [offers, setOffers] = useState(false); const [d, setD] = useState<{ items: Near[]; note: string } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [q, setQ] = useState(''); const [towns, setTowns] = useState<{ name: string; address: string; lat: number; lng: number }[] | null>(null); const [again, setAgain] = useState(0);
  useEffect(() => { if (!on || !at) return; let live = true; setErr(null); setD(null);
    call<{ items: Near[]; note: string }>('GET', `/travel/listings?lat=${at.lat.toFixed(3)}&lng=${at.lng.toFixed(3)}&km=50${kind ? `&kind=${kind}` : ''}${offers ? '&offers=true' : ''}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(failed(e)); }); return () => { live = false; }; }, [on, at, kind, offers, again]);
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={['travelListings']} /></Screen>;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const near = () => run(async () => { const x = await here(show); if (x) setAt(x); });
  const find = () => run(async () => setTowns((await call<{ items: { name: string; address: string; lat: number; lng: number }[] }>('GET', `/places/search?q=${encodeURIComponent(q.trim())}`)).items.filter(x => Number.isFinite(x.lat))));
  return <View style={{ flex: 1 }}><Screen onRefresh={at ? async () => setAgain(n => n + 1) : undefined}>
    <Header title={title} sub={$t(K + 'sub', 'From businesses our team checked. You pay there.')} />
    {!at ? <Card><Field label={$t(K + 'where', 'Town, area or PIN code')} value={q} maxLength={60} onChangeText={v => { setQ(v); setTowns(null); }} onSubmitEditing={find} returnKeyType="search" />
      <View style={wrap}><Btn small title={$t(K + 'find', 'Find')} disabled={busy || q.trim().length < 2} onPress={find} /><Btn small kind="ghost" icon="pin" title={$t(K + 'near', 'Near me')} disabled={busy} onPress={near} /></View>
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{$t(K + 'place_note', 'Your place is used for this search only and is not saved.')}</Text>
      {towns?.map((x, i) => <Row key={`${x.name}${i}`} icon="pin" title={x.name} sub={x.address} onPress={() => setAt({ lat: x.lat, lng: x.lng })} />)}
      {towns && !towns.length ? <Text style={T.small}>{$t(K + 'no_town', 'Nothing found with this name. Try the PIN code.')}</Text> : null}</Card> : <>
      <View style={[wrap, { marginBottom: S.md }]}><Chip label={$t(K + 'all', 'All')} active={!kind} onPress={() => setKind('')} />{KINDS.map(k => <Chip key={k} label={kindWord(k, $t)} active={kind === k} onPress={() => setKind(k)} />)}
        <Chip icon="gift" label={$t(K + 'offers', 'With an offer')} active={offers} onPress={() => setOffers(!offers)} /><Chip icon="pin" label={$t(K + 'other_place', 'Another place')} onPress={() => { setAt(null); setD(null); }} /></View>
      {!d ? <LoadState loading={!err} err={err} onRetry={() => setAgain(n => n + 1)} /> : !d.items.length ? <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'none', 'No business offers this within 50 km yet.')}</Text> : null}
      {d?.items.map(v => <Card key={v.id} onPress={() => navigation.navigate('TravelItem', { kind: v.kind, id: v.id })}><Pics urls={v.pictures.slice(0, 1)} />
        <Text style={T.h3}>{v.name}</Text><Text style={[T.small, { fontWeight: '700' }]}>{priceLine(v, $t)}{v.offerPct ? `, ${$t(K + 'less', '{n}% less').replace('{n}', String(v.offerPct))}` : ''}</Text>
        <Text style={[T.small, { color: C.inkSoft }]}>{[kindWord(v.kind, $t), v.shop.name, v.area, `${v.km} km`].join(', ')}</Text></Card>)}
      {d ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{d.note}</Text> : null}</>}
    <Btn small kind="ghost" title={$t(K + 'mine', 'My travel requests')} style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={() => navigation.navigate('TravelRequests')} />
  </Screen>{toast}</View>;
}

const Days = ({ list, value, onPick }: { list: string[]; value: string | null; onPick: (d: string) => void }) => <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.sm }}>{list.map(d => <Chip key={d} label={d === dayOf(Date.now()) ? $t(K + 'today', 'Today') : dayShort(d)} active={d === value} onPress={() => onPick(d)} />)}</ScrollView>;
const Hours = ({ day, after, value, onPick }: { day: string; after: number; value: number | null; onPick: (h: number) => void }) => <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.sm }}>{hoursOf(day, after).map(h => <Chip key={h} label={timeOf(atOf(day, h))} active={h === value} onPress={() => onPick(h)} />)}</ScrollView>;
const Count = ({ label, n, most, onN }: { label: string; n: number; most: number; onN: (n: number) => void }) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}><Text style={[T.body, { flex: 1 }]}>{label}</Text>
  <Btn small kind="ghost" title={$t(K + 'minus', 'Less')} disabled={n <= 1} onPress={() => onN(n - 1)} /><Text style={T.h3} accessibilityLiveRegion="polite">{n}</Text><Btn small kind="ghost" title={$t(K + 'plus', 'More')} disabled={n >= most} onPress={() => onN(n + 1)} /></View>;

type Page = { item: (Listing & { kind: Kind }) | (Vehicle & { kind: 'vehicle'; terms: string }); shop: { id: string; name: string }; mine: boolean; canAsk: boolean; time: { from: number; until: number; left: number; bad: string | null; totalPaise: number | null; depositPaise: number } | null };
/** One stay, tour, parking place or vehicle: what it is, the time, the price, and the request. */
export function TravelItem({ navigation, route }: any) {
  const kind: Kind = route?.params?.kind; const id: string = route?.params?.id; const { toast, show } = useToast(); const path = `/travel/listings/${encodeURIComponent(kind)}/${encodeURIComponent(id)}`;
  const [d, setD] = useState<Page | null>(null); const [err, setErr] = useState<string | null>(null); const [time, setTime] = useState<Page['time']>(null); const [looking, setLooking] = useState(false); const [timeErr, setTimeErr] = useState<string | null>(null);
  const [c, setC] = useState<{ day: string | null; hour: number | null; until: string | null; untilHour: number | null }>({ day: null, hour: null, until: null, untilHour: null }); const [many, setMany] = useState(1); const [people, setPeople] = useState(1); const [note, setNote] = useState(''); const [agree, setAgree] = useState(false); const [busy, setBusy] = useState(false); const [round, setRound] = useState(0); const key = useRef(onceKey());
  const load = useCallback(() => { setErr(null); call<Page>('GET', path).then(setD).catch(e => setErr(failed(e))); }, [path]); useEffect(load, [load]);
  const span = spanOf(kind, c); const from = span?.from, until = span?.until;
  useEffect(() => { setTime(null); setTimeErr(null); if (!from || !until) return; let live = true; setLooking(true);
    call<Page>('GET', `${path}?from=${from}&until=${until}&many=${many}&people=${people}`).then(r => { if (live) setTime(r.time); }).catch(e => { if (live) setTimeErr(failed(e)); }).finally(() => { if (live) setLooking(false); }); return () => { live = false; }; }, [path, from, until, many, people, round]);
  if (!d) return <Screen><Header title={$t(K + 'one', 'Travel')} /><LoadState loading={!err} err={err ?? undefined} onRetry={load} /></Screen>;
  const v = d.item; const L = v.kind === 'vehicle' ? null : v as Listing; const V = v.kind === 'vehicle' ? v as Vehicle & { terms: string } : null; const now = Date.now();
  const start = L?.kind === 'tour' ? L.starts : daysFrom(now, 120, L?.closed ?? []); const hourly = kind === 'parking' || kind === 'vehicle';
  const ask = async () => { if (busy || !span || !time || time.totalPaise === null) return; setBusy(true);
    try { const r = await call<{ id: string }>('POST', '/travel/requests', { key: key.current, kind, item: id, from: span.from, until: span.until, many, people, note: note.trim(), agree, total: time.totalPaise }); key.current = onceKey(); navigation.replace('TravelRequests', { id: r.id }); }
    catch (e) { show(failed(e), 'err'); setRound(n => n + 1); } finally { setBusy(false); } };      // taken or a new price meanwhile: read again
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={v.name} sub={d.shop.name} />
    <Pics urls={L ? L.pictures : V?.picture ? [V.picture] : []} />
    <Card><Text style={T.h3}>{L ? priceLine(L, $t) : rentLine(V!, $t)}</Text>{L?.offerPct ? <Text style={[T.small, { color: C.mint }]}>{$t(K + 'offer_until', '{n}% less until {d}').replace('{n}', String(L.offerPct)).replace('{d}', dayShort(L.offerUntil!))}</Text> : null}
      {V ? <Text style={T.small}>{kindLine(V, $t)}</Text> : null}<Text style={[T.small, { color: C.inkSoft }]}>{v.area}</Text>{L?.about ? <Text style={[T.body, { marginTop: S.sm }]}>{L.about}</Text> : null}
      {L?.kind === 'tour' && L.days > 1 ? <Text style={T.small}>{$t(K + 'n_days', '{n} days').replace('{n}', String(L.days))}</Text> : null}
      {L?.includes.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'includes', 'With: {list}').replace('{list}', L.includes.join(', '))}</Text> : null}</Card>
    {d.mine ? <Text style={T.small}>{$t(K + 'yours', 'This is how people see it. You can’t ask your own business.')}</Text> : !d.canAsk ? <><Text style={T.small}>{$t(K + 'no_ask', 'Requests aren’t open now. Open the business’s page to write to them.')}</Text><Btn small kind="ghost" title={$t(K + 'page', 'Open the business')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => navigation.navigate('CompanyPage', { id: d.shop.id })} /></> : <>
      <Head>{kind === 'stay' ? $t(K + 'arrive', 'You arrive') : $t(K + 'from', 'From')}</Head>
      {start.length ? <Days list={start} value={c.day} onPick={day => setC({ day, hour: null, until: null, untilHour: null })} /> : <Text style={T.small}>{$t(K + 'no_days', 'No days are open now.')}</Text>}
      {hourly && c.day ? <Hours day={c.day} after={now} value={c.hour} onPick={hour => setC({ ...c, hour, until: c.day, untilHour: null })} /> : null}
      {kind !== 'tour' && c.day && (!hourly || c.hour !== null) ? <><Head>{kind === 'stay' ? $t(K + 'leave', 'You leave') : $t(K + 'until', 'Until')}</Head><Days list={daysAfter(c.day, kind === 'stay' ? 30 : 60, kind === 'stay' ? 1 : 0)} value={c.until} onPick={u => setC({ ...c, until: u, untilHour: null })} />
        {hourly && c.until ? <Hours day={c.until} after={atOf(c.day, c.hour!)} value={c.untilHour} onPick={untilHour => setC({ ...c, untilHour })} /> : null}</> : null}
      {L && kind !== 'tour' ? <Count label={kind === 'stay' ? $t(K + 'rooms', 'Rooms') : $t(K + 'spaces', 'Spaces')} n={many} most={Math.min(L.many, 20)} onN={setMany} /> : null}
      {L?.kind === 'tour' ? <Count label={$t(K + 'people', 'People')} n={many} most={Math.min(L.many, 50)} onN={n => { setMany(n); setPeople(n); }} /> : kind === 'stay' || V ? <Count label={$t(K + 'people', 'People')} n={people} most={V ? V.seats : L!.guests * many} onN={setPeople} /> : null}
      {looking ? <Text style={T.small} accessibilityLiveRegion="polite">{$t(K + 'looking', 'Looking what is free…')}</Text> : timeErr ? <LoadState err={timeErr} onRetry={() => setRound(n => n + 1)} /> : null}
      {time ? <Card>{time.bad ? <Text style={[T.body, { color: C.danger }]} accessibilityLiveRegion="polite">{time.bad}</Text> : <><Text style={T.h2} accessibilityLiveRegion="polite">{rupeesOf(time.totalPaise ?? 0)}</Text>
        <Text style={T.small}>{kind === 'stay' ? `${$t(K + 'nights', '{n} nights').replace('{n}', String(nightsOf(time.from, time.until)))}, ` : kind === 'tour' ? `${dayShort(dayOf(time.from))}, ` : `${whenOf(time.from)} ${$t(K + 'to', 'to')} ${whenOf(time.until)}, `}{$t(K + 'left', '{n} free now').replace('{n}', String(time.left))}</Text>
        {time.depositPaise ? <Text style={T.small}>{$t(K + 'deposit', 'And a deposit of {p}, which you get back from the shop.').replace('{p}', rupeesOf(time.depositPaise) ?? '')}</Text> : null}</>}</Card> : null}
      {v.terms ? <Card><Text style={T.h3}>{$t(K + 'terms', 'Conditions of the business')}</Text><Text style={[T.small, { marginVertical: S.sm }]}>{v.terms}</Text><ToggleRow label={$t(K + 'agree', 'I have read them and agree')} value={agree} onChange={setAgree} /></Card> : null}
      <Field label={$t(K + 'note', 'A note for the business (optional)')} value={note} onChangeText={setNote} maxLength={300} multiline />
      <Btn title={busy ? '…' : $t(K + 'ask', 'Send the request')} disabled={busy || !time || !!time.bad || (!!v.terms && !agree)} onPress={ask} />
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{[L ? $t(K + 'cancel_rule', 'The business asks you to call off at least {n} hours before.').replace('{n}', String(L.cancelHours)) : $t(K + 'licence', 'Carry your driving licence: the shop looks at it first.'), $t(K + 'pay_there', 'The business says yes first. You pay there: LoopVib takes no booking money.')].join(' ')}</Text></>}
  </Screen>{toast}</View>;
}

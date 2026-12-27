// Book a visit at a store, with a QR for the counter (server: backend/app/shop_book.py; switches shop + shopBookings, OFF). Nothing is paid here.
// ShopBook: the store, what, the day, the time. ShopBookings: the person's bookings, or a store's (storeId). ShopBookingSetup: what the store offers.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, ToggleRow, useToast } from '../components/UI';
import { AskCode, ShowCode } from '../components/ShopCode';
import { call } from '../lib/api';
import { downloadFile } from '../lib/downloadPdf';
import { ShopBanners } from '../shop/Banners';
import { t as $t, useSwitch } from '../lib/config';
import { paiseOf } from '../lib/chatToolRules';
import { rupeesOf } from '../lib/bizShopRules';
import { onceKey } from '../lib/shopPrintRules';
import { dateIn, dayOf, dayShort, daysFrom, timeOf, whenOf } from '../lib/shopBookRules';

const K = 'app.screens.ShopBook.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const mins = (n: number) => $t(K + 'minutes', '{n} minutes').replace('{n}', String(n));
/** The time before the visit is the admin's number. */
const remindWord = (n: number) => n === 60 ? $t(K + 'remind', 'Remind me 1 hour before') : n % 60 ? $t(K + 'remind_min', 'Remind me {n} minutes before').replace('{n}', String(n)) : $t(K + 'remind_hours', 'Remind me {n} hours before').replace('{n}', String(n / 60));
const Wrap = ({ children }: { children: React.ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{children}</View>;
const Head = ({ children }: { children: string }) => <Text style={[T.h3, { marginTop: S.md, marginBottom: S.sm }]} accessibilityRole="header">{children}</Text>;
const stateWord = (s: string) => ({ asked: $t(K + 's_asked', 'Waiting for the store'), yes: $t(K + 's_yes', 'Booked'), no: $t(K + 's_no', 'Not possible'), came: $t(K + 's_came', 'Visited'), missed: $t(K + 's_missed', 'Missed'), cancelled: $t(K + 's_cancelled', 'Called off') } as Record<string, string>)[s] ?? s;
type Service = { id: string; name: string; minutes: number; price: number | null };
type Offer = { store: { id: string; name: string }; mine: boolean; hours: boolean; on: boolean; services: Service[]; together: number; ahead: number; changeHours: number; auto: boolean; closed: string[]; remindMin?: number };

/** Days in a row, then the free times of the chosen day. */
function Times({ storeId, service, ahead, closed, at, onAt }: { storeId: string; service: string; ahead: number; closed: string[]; at: number | null; onAt: (at: number | null) => void }) {
  const days = daysFrom(Date.now(), ahead, closed); const [day, setDay] = useState(days[0]); const [free, setFree] = useState<{ at: number; left: number }[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!day) return; let live = true; setFree(null); setErr(null); call<{ items: { at: number; left: number }[] }>('GET', `/shop/stores/${encodeURIComponent(storeId)}/booking/times?service=${encodeURIComponent(service)}&day=${day}`).then(r => { if (live) setFree(r.items); }).catch(e => { if (live) setErr(failed(e)); }); return () => { live = false; }; }, [storeId, service, day]);
  useEffect(load, [load]);
  return <><Head>{$t(K + 'day', 'Day')}</Head><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.sm }}>{days.slice(0, 60).map(d => <Chip key={d} label={d === dayOf(Date.now()) ? $t(K + 'today', 'Today') : dayShort(d)} active={d === day} onPress={() => { setDay(d); onAt(null); }} />)}</ScrollView>
    <Head>{$t(K + 'time', 'Time')}</Head>{!free ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : free.length ? <Wrap>{free.map(x => <Chip key={x.at} label={timeOf(x.at)} active={x.at === at} onPress={() => onAt(x.at)} />)}</Wrap> : <Text style={T.small}>{$t(K + 'full', 'No free time on this day. Choose another day.')}</Text>}</>;
}

type Found = { id: string; name: string; town: string; services: string[] };
/** A customer: the store, what, when, and Book. */
export function ShopBook({ navigation, route }: any) {
  const shop = useSwitch('shop'); const part = useSwitch('shopBookings'); const on = shop && part; const { toast, show } = useToast(); const title = $t(K + 'title', 'Book a visit');
  const [sid, setSid] = useState<string | null>(route?.params?.storeId ?? null); const [q, setQ] = useState(''); const [found, setFound] = useState<Found[] | null>(null); const [o, setO] = useState<Offer | null>(null); const [err, setErr] = useState<string | null>(null);
  const [sv, setSv] = useState<string | null>(null); const [at, setAt] = useState<number | null>(null); const [people, setPeople] = useState(1); const [note, setNote] = useState(''); const [remind, setRemind] = useState(true); const [busy, setBusy] = useState(false); const [round, setRound] = useState(0); const key = useRef(onceKey());
  const load = useCallback(() => { if (!sid || !on) return; setErr(null); call<Offer>('GET', `/shop/stores/${encodeURIComponent(sid)}/booking`).then(x => { setO(x); setSv(x.services[0]?.id ?? null); }).catch(e => setErr(failed(e))); }, [sid, on]); useEffect(load, [load]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  const look = () => run(async () => setFound((await call<{ items: Found[] }>('GET', `/shop/booking/stores?q=${encodeURIComponent(q.trim())}`)).items));
  const book = () => run(async () => { try { const r = await call<{ id: string }>('POST', `/shop/stores/${encodeURIComponent(sid!)}/bookings`, { key: key.current, service: sv, at, people, note: note.trim(), remind }); key.current = onceKey(); navigation.replace('ShopBookings', { id: r.id }); } catch (e) { setAt(null); setRound(round + 1); throw e; } });      // taken meanwhile: the free times are read again
  const Mine = <Btn small kind="ghost" title={$t(K + 'mine', 'My bookings')} style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={() => navigation.navigate('ShopBookings')} />;
  if (!on) return <Screen><Header title={title} /><Text style={T.small}>{$t(K + 'off', 'Bookings aren’t open here now.')}</Text>{Mine}</Screen>;
  if (!sid) return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'sub', 'Salons, repairs, tables and more')} /><ShopBanners page="book" />
    <Card style={{ marginBottom: S.md }}><Field label={$t(K + 'where', 'Your town or PIN code')} value={q} onChangeText={setQ} maxLength={60} onSubmitEditing={look} returnKeyType="search" /><Btn small title={$t(K + 'find', 'Find a store')} disabled={busy || q.trim().length < 2} onPress={look} style={{ alignSelf: 'flex-start' }} /></Card>
    {found && !found.length ? <Text style={T.small}>{$t(K + 'no_store', 'No store takes bookings there yet. Try another town or PIN code.')}</Text> : null}
    {found?.map(f => <Card key={f.id} style={{ marginBottom: S.sm }} onPress={() => setSid(f.id)}><Row icon="shop" title={f.name} sub={[f.town, ...f.services].filter(Boolean).join(', ')} /></Card>)}{Mine}</Screen>{toast}</View>;
  if (!o) return <Screen><Header title={title} /><LoadState loading={!err} err={err ?? undefined} onRetry={load} /></Screen>;
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={o.store.name} />
    <Card style={{ marginBottom: S.sm }}>{o.services.map(x => <Row key={x.id} title={x.name} sub={[mins(x.minutes), x.price === null ? '' : rupeesOf(x.price)].filter(Boolean).join(', ')} right={<Chip label={x.id === sv ? $t(K + 'chosen', 'Chosen') : $t(K + 'choose', 'Choose')} active={x.id === sv} onPress={() => { setSv(x.id); setAt(null); }} />} />)}</Card>
    {sv ? <Times key={`${sv}${round}`} storeId={o.store.id} service={sv} ahead={o.ahead} closed={o.closed} at={at} onAt={setAt} /> : null}
    <Head>{$t(K + 'people', 'How many people?')}</Head><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}><Btn small kind="ghost" title={$t(K + 'less', 'One less')} disabled={people <= 1} onPress={() => setPeople(people - 1)} /><Text style={T.h3} accessibilityLiveRegion="polite">{people}</Text><Btn small kind="ghost" title={$t(K + 'more', 'One more')} disabled={people >= 50} onPress={() => setPeople(people + 1)} /></View>
    <ToggleRow label={remindWord(o.remindMin ?? 60)} value={remind} onChange={setRemind} />
    <Field label={$t(K + 'note', 'A note for the store (optional)')} value={note} onChangeText={setNote} maxLength={300} multiline />
    <Btn title={at ? $t(K + 'book_at', 'Book {t}').replace('{t}', whenOf(at)) : $t(K + 'pick', 'Choose a time')} disabled={busy || !at} onPress={book} />
    <Text style={[T.small, { marginTop: S.sm }]}>{o.auto ? $t(K + 'at_once', 'It is booked at once. You pay at the store.') : $t(K + 'they_say', 'The store says yes first. You pay at the store.')}</Text>
  </Screen>{toast}</View>;
}

type Booking = { id: string; home?: boolean; side: 'mine' | 'store'; store: { id: string; name: string; address: string }; with: string | null; what: string; service: string | null; price: number | null; at: number; people: number; state: string; why: string | null; note: string; code: string | null; moves: string[]; changeUntil: number; canChange: boolean; missedBefore?: number };
/** The person's bookings; with storeId, the ones of that store. */
export function ShopBookings({ navigation, route }: any) {
  const rate = useSwitch('storeReviews'); const storeId: string | undefined = route?.params?.storeId; const first: string | undefined = route?.params?.id; const { toast, show } = useToast(); const [past, setPast] = useState(false); const [d, setD] = useState<{ items: Booking[]; more: boolean } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [saying, setSaying] = useState<{ id: string; step: string } | null>(null); const [why, setWhy] = useState(''); const [moving, setMoving] = useState<{ id: string; o: Offer; at: number | null } | null>(null); const [scan, setScan] = useState<string | null>(null);
  const path = `/shop/bookings?past=${past}${storeId ? `&side=store&storeId=${encodeURIComponent(storeId)}` : ''}`;
  const load = useCallback(async () => { setErr(null); try { const r = await call<{ items: Booking[]; more: boolean }>('GET', path); if (first && !past) { const i = r.items.findIndex(x => x.id === first); const one = i >= 0 ? r.items.splice(i, 1)[0] : await call<Booking>('GET', `/shop/bookings/${encodeURIComponent(first)}`); r.items.unshift(one); } setD(r); } catch (e) { setErr(failed(e)); } }, [path, first, past]);
  useEffect(() => { setD(null); load(); return navigation?.addListener?.('focus', load); }, [load, navigation]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  const go = (id: string, step: string, body: object = {}) => run(async () => { const j = await call<Booking>('POST', `/shop/bookings/${id}/${step}`, body); setD(x => x && { ...x, items: x.items.map(y => (y.id === id ? j : y)) }); setSaying(null); setWhy(''); setMoving(null); setScan(null); });
  const change = (j: Booking) => run(async () => { const o = await call<Offer>('GET', `/shop/stores/${encodeURIComponent(j.store.id)}/booking`); if (!o.services.some(x => x.id === j.service)) throw new Error($t(K + 'gone', 'The store doesn’t offer this now. Call it off and book again.')); setMoving({ id: j.id, o, at: null }); });
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={storeId ? $t(K + 'store_title', 'Bookings') : $t(K + 'mine', 'My bookings')} sub={storeId ? d?.items[0]?.store.name : undefined} />
    {storeId ? <Btn small kind="ghost" title={$t(K + 'setup', 'What people can book')} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={() => navigation.navigate('ShopBookingSetup', { storeId })} /> : null}
    <Segmented value={past ? 'past' : 'next'} onChange={v => setPast(v === 'past')} style={{ marginBottom: S.md }} options={[{ key: 'next', label: $t(K + 'coming', 'Coming') }, { key: 'past', label: $t(K + 'past', 'Past') }]} />
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : !d.items.length ? <Text style={T.small}>{$t(K + 'none', 'No bookings here.')}</Text> : null}
    {d?.items.map(j => <Card key={j.id} style={{ marginBottom: S.md }}>
      <Row title={whenOf(j.at)} sub={[j.side === 'store' ? j.with ?? $t(K + 'left', 'Someone who left') : j.store.name, j.what, j.people > 1 ? $t(K + 'n_people', '{n} people').replace('{n}', String(j.people)) : '', j.price === null ? '' : rupeesOf(j.price)].filter(Boolean).join(', ')} />
      <Text style={[T.small, { fontWeight: '700' }]}>{stateWord(j.state)}</Text>{j.why ? <Text style={T.body}>{j.why}</Text> : null}{j.note ? <Text style={T.body}>{j.note}</Text> : null}
      {j.missedBefore ? <Text style={T.small}>{(j.missedBefore === 1 ? $t(K + 'missed_one', 'Didn’t come once before.') : $t(K + 'missed_n', 'Didn’t come {n} times before.')).replace('{n}', String(j.missedBefore))}</Text> : null}
      {j.code ? <><ShowCode code={j.code} /><Text style={[T.small, { textAlign: 'center', marginBottom: S.sm }]}>{[$t(K + 'show_it', 'Show this at the counter.'), j.store.address].filter(Boolean).join(' ')}</Text></> : null}
      {scan === j.id ? <AskCode title={$t(K + 'came', 'The customer is here')} busy={busy} onCode={code => go(j.id, 'came', { code })} /> : null}
      {moving?.id === j.id ? <><Times storeId={j.store.id} service={j.service!} ahead={moving.o.ahead} closed={moving.o.closed} at={moving.at} onAt={at => setMoving({ ...moving, at })} /><Wrap><Btn small title={$t(K + 'change_ok', 'Change the time')} disabled={busy || !moving.at} onPress={() => go(j.id, 'change', { at: moving.at })} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setMoving(null)} /></Wrap></>
        : saying?.id === j.id ? <><Field label={$t(K + 'why', 'Why? The customer sees it.')} value={why} onChangeText={setWhy} maxLength={300} multiline /><Wrap><Btn small kind="danger" title={$t(K + 'send', 'Send')} disabled={busy || why.trim().length < 3} onPress={() => go(j.id, saying.step, { why: why.trim() })} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setSaying(null)} /></Wrap></>
        : j.home ? <Wrap><Btn small title={$t(K + 'open', 'Open')} onPress={() => navigation.navigate('HomeBooking', { id: j.id })} /></Wrap>      /* home services: its own steps and price */
        : <Wrap>{rate && j.side === 'mine' && j.state === 'came' ? <Btn small kind="ghost" title={$t('app.shop.rate.do_visit', 'Rate your visit')} onPress={() => navigation.navigate('ShopRatings', { about: 'visit', ref: j.id })} /> : null}{j.moves.includes('yes') ? <Btn small title={$t(K + 'yes', 'Say yes')} disabled={busy} onPress={() => go(j.id, 'yes')} /> : null}
          {j.moves.includes('came') && scan !== j.id ? <Btn small title={$t(K + 'check_in', 'Check the code')} onPress={() => setScan(j.id)} /> : null}
          {j.canChange ? <Btn small kind="ghost" title={$t(K + 'change_ok', 'Change the time')} disabled={busy} onPress={() => change(j)} /> : null}
          {j.state === 'yes' && j.at > Date.now() ? <Btn small kind="ghost" title={$t(K + 'calendar', 'Add to calendar')} disabled={busy} onPress={() => run(() => downloadFile(`/shop/bookings/${j.id}/calendar.ics`, 'booking.ics'))} /> : null}
          {j.moves.includes('missed') ? <Btn small kind="ghost" title={$t(K + 'missed', 'Didn’t come')} disabled={busy} onPress={() => go(j.id, 'missed')} /> : null}
          {j.moves.includes('no') ? <Btn small kind="ghost" title={$t(K + 'no', 'Can’t do it')} disabled={busy} onPress={() => setSaying({ id: j.id, step: 'no' })} /> : null}
          {j.moves.includes('cancelled') ? <Btn small kind="ghost" title={$t(K + 'cancel', 'Call it off')} disabled={busy} onPress={() => j.side === 'store' ? setSaying({ id: j.id, step: 'cancel' }) : go(j.id, 'cancel')} /> : null}</Wrap>}
      {j.canChange && !moving ? <Text style={T.small}>{$t(K + 'until', 'You can change the time until {t}.').replace('{t}', whenOf(j.changeUntil))}</Text> : null}
    </Card>)}
    {d?.more ? <Btn small kind="ghost" title={$t(K + 'older', 'More')} disabled={busy} onPress={() => run(async () => { const r = await call<{ items: Booking[]; more: boolean }>('GET', `${path}&skip=${d.items.length}`); setD({ items: [...d.items, ...r.items.filter(x => !d.items.some(y => y.id === x.id))], more: r.more }); })} /> : null}
  </Screen>{toast}</View>;
}

type Edit = { id?: string; name: string; minutes: string; price: string };
/** The store: what can be booked, how many at once, how late it may change, and its closed days. */
export function ShopBookingSetup({ route }: any) {
  const sid = encodeURIComponent(String(route?.params?.storeId ?? '')); const { toast, show } = useToast(); const [o, setO] = useState<Offer | null>(null); const [list, setList] = useState<Edit[]>([]); const [n, setN] = useState({ together: '1', ahead: '30', changeHours: '2' }); const [day, setDay] = useState(''); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const take = useCallback((x: Offer) => { setO(x); setList(x.services.map(s => ({ id: s.id, name: s.name, minutes: String(s.minutes), price: s.price === null ? '' : String(s.price / 100) }))); setN({ together: String(x.together), ahead: String(x.ahead), changeHours: String(x.changeHours) }); }, []);
  const load = useCallback(() => { setErr(null); call<Offer>('GET', `/shop/stores/${sid}/booking`).then(take).catch(e => setErr(failed(e))); }, [sid, take]); useEffect(load, [load]);
  const whole = (s: string, lo: number, hi: number) => /^\d+$/.test(s) && +s >= lo && +s <= hi; const price = (s: string) => (!s.trim() ? null : /^0+(\.0+)?$/.test(s.trim()) ? 0 : paiseOf(s));
  const bad = list.some(x => x.name.trim().length < 2 || !whole(x.minutes, 5, 720) || (!!x.price.trim() && price(x.price) === null)) || !whole(n.together, 1, 100) || !whole(n.ahead, 1, 180) || !whole(n.changeHours, 0, 72);
  const edit = (i: number, v: Partial<Edit>) => setList(list.map((x, k) => (k === i ? { ...x, ...v } : x)));
  const save = async () => { if (busy || !o) return; setBusy(true); try { take(await call<Offer>('PUT', `/shop/stores/${sid}/booking`, { on: o.on, auto: o.auto, closed: o.closed, together: +n.together, ahead: +n.ahead, changeHours: +n.changeHours, services: list.map(x => ({ id: x.id, name: x.name.trim(), minutes: +x.minutes, price: price(x.price) })) })); show($t(K + 'saved', 'Saved')); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'setup', 'What people can book')} sub={o?.store.name} />
    {!o ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}><ToggleRow label={$t(K + 'take', 'Take bookings')} value={o.on} onChange={on => setO({ ...o, on })} /><ToggleRow label={$t(K + 'auto', 'Say yes by itself when the time is free')} value={o.auto} onChange={auto => setO({ ...o, auto })} />{!o.hours ? <Text style={T.small}>{$t(K + 'hours_first', 'Fill in your opening hours first. The free times come from them.')}</Text> : null}</Card>
      {list.map((x, i) => <Card key={x.id ?? `new${i}`} style={{ marginBottom: S.sm }}><Field label={$t(K + 'name', 'Name, like Hair cut')} value={x.name} maxLength={60} onChangeText={v => edit(i, { name: v })} /><Field label={$t(K + 'how_long', 'How many minutes?')} value={x.minutes} keyboardType="number-pad" maxLength={3} onChangeText={v => edit(i, { minutes: v.replace(/\D/g, '') })} /><Field label={$t(K + 'price', 'Price in rupees (empty: not shown)')} value={x.price} keyboardType="decimal-pad" maxLength={9} onChangeText={v => edit(i, { price: v })} /><Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} style={{ alignSelf: 'flex-start' }} onPress={() => setList(list.filter((_, k) => k !== i))} /></Card>)}
      {list.length < 40 ? <Btn small kind="ghost" icon="plus" title={$t(K + 'add', 'Add one')} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={() => setList([...list, { name: '', minutes: '30', price: '' }])} /> : null}
      <Field label={$t(K + 'together', 'Customers at the same time')} value={n.together} keyboardType="number-pad" maxLength={3} onChangeText={v => setN({ ...n, together: v })} />
      <Field label={$t(K + 'ahead', 'Days ahead people can book')} value={n.ahead} keyboardType="number-pad" maxLength={3} onChangeText={v => setN({ ...n, ahead: v })} />
      <Field label={$t(K + 'change_hours', 'They can change the time until this many hours before')} value={n.changeHours} keyboardType="number-pad" maxLength={2} onChangeText={v => setN({ ...n, changeHours: v })} />
      <Head>{$t(K + 'closed', 'Closed days')}</Head>{o.closed.length ? <Wrap>{o.closed.map(x => <Chip key={x} label={$t(K + 'drop_day', '{d}, remove').replace('{d}', dayShort(x))} onPress={() => setO({ ...o, closed: o.closed.filter(y => y !== x) })} />)}</Wrap> : null}
      <Field label={$t(K + 'date', 'Date, like 25-12-2026')} value={day} maxLength={10} onChangeText={setDay} /><Btn small kind="ghost" title={$t(K + 'add_day', 'Add this day')} disabled={!dateIn(day) || o.closed.length >= 60} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={() => { const x = dateIn(day)!; setO({ ...o, closed: [...new Set([...o.closed, x])].sort() }); setDay(''); }} />
      <Btn title={$t(K + 'save', 'Save')} disabled={busy || bad} onPress={save} /></>}
  </Screen>{toast}</View>;
}

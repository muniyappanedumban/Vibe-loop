// Requests for stays, tours, parking and vehicles, for the person who asked and for the business; with a vehicle also the record of handing over and return
// (server: backend/app/mobility.py; travelRequests and rentalRecord, OFF). No money moves here: prices and the deposit are only written down.
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { Btn, Field, Header, LoadState, Row, Screen, Segmented, ToggleRow, useToast } from '../components/UI';
import { AskCode, ShowCode } from '../components/ShopCode';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { t as $t } from '../lib/config';
import { openMapApp } from '../lib/openMapApp';
import { rupeesOf } from '../lib/bizShopRules';
import { paiseOf } from '../lib/chatToolRules';
import { dayOf, dayShort, whenOf } from '../lib/shopBookRules';
import { parcelPhoto } from '../lift/LiftProof';
import { mediaUri } from '../lib/mediaUri';
import { kindWord, lateToCancel, stateWord, type Deposit, type Hand, type Req } from '../lib/mobility';
import { Pics } from './Stays';
import { RoomKeyDoor } from '../components/engines/live27/city';

const K = 'app.screens.TravelRequests.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', "That didn't work. Try again.");
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm } as const;
const money = (p: number) => rupeesOf(p) ?? '₹0';
const timeLine = (r: Req) => r.kind === 'stay' ? `${dayShort(dayOf(r.from))} ${$t(K + 'to', 'to')} ${dayShort(dayOf(r.until))}` : r.kind === 'tour' ? dayShort(dayOf(r.from)) : `${whenOf(r.from)} ${$t(K + 'to', 'to')} ${whenOf(r.until)}`;
const pathOf = (id: string) => `/travel/requests/${encodeURIComponent(id)}`;

export function TravelRequests({ navigation, route }: any) {
  const p = route?.params ?? {}; return p.id ? <One key={p.id} id={p.id} navigation={navigation} /> : <List start={p.side === 'shop' ? 'shop' : 'mine'} navigation={navigation} />;
}

function List({ start, navigation }: { start: 'mine' | 'shop'; navigation: any }) {
  const [when, setWhen] = useState<'now' | 'past'>('now'); const [d, setD] = useState<{ items: Req[]; more: boolean } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const ask = useNewest(); const load = useCallback((skip = 0) => { setErr(null); setBusy(true); return ask(call<{ items: Req[]; more: boolean }>('GET', `/travel/requests?side=${start}&past=${when === 'past'}&skip=${skip}`), r => setD(o => ({ ...r, items: skip && o ? [...o.items, ...r.items.filter(x => !o.items.some(y => y.id === x.id))] : r.items })), e => setErr(failed(e))).finally(() => setBusy(false)); }, [start, when]);
  useEffect(() => { setD(null); load(); const off = navigation.addListener?.('focus', () => load()); return off; }, [load, navigation]);
  return <Screen onRefresh={() => load()}><Header title={start === 'shop' ? $t(K + 'title_shop', 'Requests of customers') : $t(K + 'title', 'My travel requests')} />
    <Segmented options={[{ key: 'now', label: $t(K + 'now', 'Open') }, { key: 'past', label: $t(K + 'past', 'Past') }]} value={when} onChange={(v: any) => setWhen(v)} />
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={() => load()} /> : !d.items.length ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.md }]}>{when === 'past' ? $t(K + 'none_past', 'Nothing here yet.') : start === 'shop' ? $t(K + 'none_shop', 'No request is open now.') : $t(K + 'none', 'You have no open request.')}</Text> : null}
    {d?.items.map(r => <Row key={r.id} title={r.what} sub={[stateWord(r, $t), timeLine(r), start === 'shop' ? r.with : r.shop.name].filter(Boolean).join(', ')} onPress={() => navigation.push('TravelRequests', { id: r.id })} />)}
    {d?.more ? <Btn small kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy} style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={() => load(d.items.length)} /> : null}
    {d && err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
  </Screen>;
}

const STEP = (s: string) => (({ asked: $t(K + 'st_asked', 'Asked'), yes: $t(K + 'st_yes', 'Agreed'), no: $t(K + 'st_no', 'Not possible'), cancelled: $t(K + 'st_cancelled', 'Called off'), out: $t(K + 'st_out', 'Started'), done: $t(K + 'st_done', 'Finished'), missed: $t(K + 'st_missed', 'Did not come') }) as Record<string, string>)[s] ?? s;
const WHO = (b: string) => (b === 'you' ? $t(K + 'you', 'you') : b === 'other' ? $t(K + 'other', 'the other side') : 'LoopVib');

function One({ id, navigation }: { id: string; navigation: any }) {
  const { toast, show } = useToast(); const [r, setR] = useState<Req | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [why, setWhy] = useState(''); const [asking, setAsking] = useState<'no' | 'cancel' | 'missed' | null>(null);
  const load = useCallback(() => { setErr(null); return call<Req>('GET', pathOf(id)).then(setR).catch(e => setErr(failed(e))); }, [id]); useEffect(() => { load(); }, [load]);
  if (!r) return <Screen><Header title={$t(K + 'one', 'Travel request')} /><LoadState loading={!err} err={err ?? undefined} onRetry={load} /></Screen>;
  const run = async (f: () => Promise<Req>) => { if (busy) return false; setBusy(true); try { setR(await f()); return true; } catch (e) { show(failed(e), 'err'); load(); return false; } finally { setBusy(false); } };
  const go = (step: string, body: { why?: string; code?: string } = {}) => run(() => call<Req>('POST', `${pathOf(id)}/${step}`, body));
  const rec = (path: string, body: object) => run(() => call<Req>('POST', `${pathOf(id)}/record/${path}`, body));
  const can = (m: string) => r.moves.includes(m); const shop = r.side === 'shop'; const car = r.record; const first = car?.on && !car.out && can('out');      // the record comes before the code
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={r.what} sub={`${$t(K + 'number', 'Number')} ${r.number}`} />
    <Card><Text style={T.h3} accessibilityLiveRegion="polite">{stateWord(r, $t)}</Text>{r.why ? <Text style={T.body}>{r.why}</Text> : null}
      <Text style={[T.small, { marginTop: S.sm }]}>{[kindWord(r.kind, $t), timeLine(r)].join(', ')}</Text>
      <Text style={T.small}>{[r.kind === 'stay' ? $t(K + 'rooms', 'Rooms: {n}').replace('{n}', String(r.many)) : r.kind === 'parking' ? $t(K + 'spaces', 'Spaces: {n}').replace('{n}', String(r.many)) : '', r.kind !== 'parking' ? $t(K + 'people', 'People: {n}').replace('{n}', String(r.people)) : ''].filter(Boolean).join(', ')}</Text>
      <Text style={[T.body, { fontWeight: '700', marginTop: S.sm }]}>{$t(K + 'pay', '{p}, paid at the business').replace('{p}', money(r.totalPaise))}</Text>
      {r.depositPaise ? <Text style={T.small}>{$t(K + 'deposit', 'Deposit {p}, given back by the business').replace('{p}', money(r.depositPaise))}</Text> : null}
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{shop ? r.with ?? $t(K + 'gone', 'This person left LoopVib') : r.shop.name}</Text>{r.note ? <Text style={T.small}>{r.note}</Text> : null}
      {r.place ? <Btn small kind="ghost" icon="pin" title={r.place.area} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => openMapApp({ lat: r.place!.lat, lng: r.place!.lng, name: r.what })} /> : null}
      {!shop ? <Btn small kind="ghost" title={$t(K + 'open_shop', 'Open the business')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => navigation.navigate('CompanyPage', { id: r.shop.id })} /> : null}</Card>
    <RoomKeyDoor r={r} />
    {r.code ? <Card><ShowCode code={r.code} /><Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'code', 'Show this code only when you are there.')}</Text></Card> : null}
    {can('yes') ? <Btn title={$t(K + 'say_yes', 'Say yes')} disabled={busy} onPress={() => go('yes')} style={{ marginBottom: S.sm }} /> : null}
    {first ? <Text style={[T.body, { marginBottom: S.sm }]}>{$t(K + 'first', 'First write down how the vehicle is handed over. Then ask for the code.')}</Text> : null}
    {car && (car.on || car.out) ? <Record r={r} busy={busy} send={rec} show={show} /> : null}
    {can('out') && !first ? <Card><Text style={T.h3}>{$t(K + 'arrived', 'The customer is here')}</Text><AskCode title={$t(K + 'start', 'Start')} busy={busy} onCode={code => go('out', { code })} /></Card> : null}
    {can('done') && !(car?.out && !car.back) ? <Btn title={$t(K + 'done', 'Finished')} disabled={busy} onPress={() => go('done')} style={{ marginBottom: S.sm }} /> : null}
    {asking ? <Card><Field label={asking === 'cancel' ? $t(K + 'why_cancel', 'Why? The other side sees it (optional)') : $t(K + 'why', 'A few words for the customer (optional)')} value={why} onChangeText={setWhy} maxLength={200} multiline />
      {asking === 'cancel' && !shop && lateToCancel(r, Date.now()) ? <Text style={[T.small, { color: C.danger }]}>{$t(K + 'late', 'The business asked to be told before {t}. It may ask you about this.').replace('{t}', whenOf(r.cancelUntil))}</Text> : null}
      <View style={wrap}><Btn small kind="danger" disabled={busy} title={asking === 'no' ? $t(K + 'say_no', 'Say no') : asking === 'cancel' ? $t(K + 'call_off', 'Call it off') : $t(K + 'missed', 'Did not come')} onPress={async () => { if (await go(asking, { why: why.trim() })) { setAsking(null); setWhy(''); } }} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setAsking(null)} /></View></Card>
      : <View style={[wrap, { marginBottom: S.md }]}>{can('no') ? <Btn small kind="ghost" title={$t(K + 'say_no', 'Say no')} disabled={busy} onPress={() => setAsking('no')} /> : null}{can('cancelled') ? <Btn small kind="ghost" title={$t(K + 'call_off', 'Call it off')} disabled={busy} onPress={() => setAsking('cancel')} /> : null}{can('missed') ? <Btn small kind="ghost" title={$t(K + 'missed', 'Did not come')} disabled={busy} onPress={() => setAsking('missed')} /> : null}</View>}
    {r.terms ? <Card><Text style={T.h3}>{$t(K + 'terms', 'Conditions agreed')}</Text>{r.agreedAt ? <Text style={[T.small, { color: C.inkSoft }]}>{whenOf(r.agreedAt)}</Text> : null}<Text style={[T.small, { marginTop: S.sm }]}>{r.terms}</Text></Card> : null}
    <Card><Text style={T.h3}>{$t(K + 'steps', 'What happened')}</Text>{r.steps.map((s, i) => <Text key={i} style={[T.small, { marginTop: S.xs }]}>{`${whenOf(s.at)}: ${STEP(s.s)} (${WHO(s.by)})${s.why ? `. ${s.why}` : ''}`}</Text>)}</Card>
  </Screen>{toast}</View>;
}

type Send = (path: string, body: object) => Promise<boolean>;
const agreed = (x: { ok: boolean | null; words: string }) => x.ok === null ? $t(K + 'a_wait', 'The customer has not answered yet') : x.ok ? $t(K + 'a_yes', 'The customer agrees') : `${$t(K + 'a_no', "The customer doesn't agree")}: ${x.words}`;

/** How the vehicle went out and came back, side by side with what the customer says. */
function Record({ r, busy, send, show }: { r: Req; busy: boolean; send: Send; show: (m: string, k?: 'err') => void }) {
  const c = r.record!; const has = (k: string) => c.todo.includes(k); const [edit, setEdit] = useState<'out' | 'back' | 'deposit' | null>(null);
  const part = (side: 'out' | 'back', h: Hand | null) => { const title = side === 'out' ? $t(K + 'r_out', 'Handed over') : $t(K + 'r_back', 'Came back'); if (!h && !has(side)) return null;
    return <Card key={side}><Text style={T.h3}>{title}</Text>
      {h ? <><Text style={T.small}>{`${whenOf(h.at)}, ${h.km} km, ${$t(K + 'fuel', 'fuel or charge')} ${h.fuel}%`}</Text>{side === 'back' && c.out ? <Text style={T.small}>{$t(K + 'driven', '{n} km driven').replace('{n}', String(h.km - c.out.km))}</Text> : null}<Pics urls={h.photos.map(x => x.see)} />
        {h.damage.length ? h.damage.map((x, i) => <Text key={i} style={T.small}>{`${x.what}${x.paise ? `: ${money(x.paise)}` : ''}`}</Text>) : <Text style={T.small}>{$t(K + 'no_damage', 'No damage written down')}</Text>}{h.note ? <Text style={T.small}>{h.note}</Text> : null}
        <Text style={[T.small, { marginTop: S.xs, color: h.ok === false ? C.danger : C.inkSoft }]}>{agreed(h)}</Text></> : null}
      {has(side) ? edit === side ? <HandForm side={side} had={h} busy={busy} show={show} onBack={() => setEdit(null)} onSend={async b => { if (await send('hand', { side, ...b })) setEdit(null); }} /> : <Btn small title={h ? $t(K + 'change', 'Change') : $t(K + 'write', 'Write it down')} disabled={busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => setEdit(side)} /> : null}
      {has(`answer_${side}`) ? <Answer busy={busy} onSend={b => send('answer', { side, ...b })} /> : null}</Card>; };
  const d = c.deposit;
  return <>{part('out', c.out)}{part('back', c.back)}
    {d || has('deposit') ? <Card><Text style={T.h3}>{$t(K + 'dep_title', 'Deposit of {p}').replace('{p}', money(r.depositPaise))}</Text>
      {d ? <><Text style={T.small}>{$t(K + 'dep_back', 'Given back: {a}. Kept: {b}.').replace('{a}', money(d.back)).replace('{b}', money(d.kept))}</Text>{d.why ? <Text style={T.small}>{d.why}</Text> : null}<Text style={[T.small, { marginTop: S.xs, color: d.ok === false ? C.danger : C.inkSoft }]}>{agreed(d)}</Text></> : null}
      {has('deposit') ? edit === 'deposit' ? <DepositForm all={r.depositPaise} had={d} busy={busy} onBack={() => setEdit(null)} onSend={async b => { if (await send('deposit', b)) setEdit(null); }} /> : <Btn small title={d ? $t(K + 'change', 'Change') : $t(K + 'write', 'Write it down')} disabled={busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => setEdit('deposit')} /> : null}
      {has('answer_deposit') ? <Answer busy={busy} onSend={b => send('deposit/answer', b)} /> : null}</Card> : null}</>;
}

function Answer({ busy, onSend }: { busy: boolean; onSend: (b: { ok: boolean; words: string }) => void }) {
  const [no, setNo] = useState(false); const [words, setWords] = useState('');
  return no ? <View style={{ marginTop: S.sm }}><Field label={$t(K + 'wrong', "What isn't right? The business sees it")} value={words} onChangeText={setWords} maxLength={300} multiline /><View style={wrap}><Btn small title={$t(K + 'send', 'Send')} disabled={busy || words.trim().length < 3} onPress={() => onSend({ ok: false, words: words.trim() })} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setNo(false)} /></View></View>
    : <View style={wrap}><Btn small title={$t(K + 'right', 'This is right')} disabled={busy} onPress={() => onSend({ ok: true, words: '' })} /><Btn small kind="ghost" title={$t(K + 'not_right', "This isn't right")} disabled={busy} onPress={() => setNo(true)} /></View>;
}

type Dmg = { what: string; rupees: string };
function HandForm({ side, had, busy, show, onSend, onBack }: { side: 'out' | 'back'; had: Hand | null; busy: boolean; show: (m: string, k?: 'err') => void; onSend: (b: object) => void; onBack: () => void }) {
  const [km, setKm] = useState(had ? String(had.km) : ''); const [fuel, setFuel] = useState(had ? String(had.fuel) : ''); const [licence, setLicence] = useState(!!had?.licenceSeen); const [note, setNote] = useState(had?.note ?? ''); const [pics, setPics] = useState<{ url: string; see: string }[]>(had?.photos ?? []); const [dmg, setDmg] = useState<Dmg[]>((had?.damage ?? []).map(d => ({ what: d.what, rupees: d.paise ? String(d.paise / 100) : '' }))); const [wait, setWait] = useState(false);
  const num = (s: string) => s.replace(/\D/g, ''); const badDmg = dmg.some(d => d.what.trim().length < 3 || (!!d.rupees.trim() && paiseOf(d.rupees) === null));
  const ok = !!km && !!fuel && +fuel <= 100 && !badDmg && (side === 'back' || licence);
  const add = async () => { if (wait) return; setWait(true); try { const p = await parcelPhoto(); if (p) setPics(x => [...x, { url: p.url, see: p.uri }].slice(0, 8)); } catch (e) { show(failed(e), 'err'); } finally { setWait(false); } };
  return <View style={{ marginTop: S.sm }}><Field label={$t(K + 'f_km', 'Kilometres on the meter')} value={km} onChangeText={v => setKm(num(v))} keyboardType="number-pad" maxLength={7} /><Field label={$t(K + 'f_fuel', 'Fuel or charge, 0 to 100 percent')} value={fuel} onChangeText={v => setFuel(num(v))} keyboardType="number-pad" maxLength={3} />
    <Pics urls={pics.map(p => mediaUri(p.see) ?? p.see)} /><View style={wrap}><Btn small kind="ghost" icon="camera" title={wait ? '…' : $t(K + 'f_photo', 'Take a photo')} disabled={wait || pics.length >= 8} onPress={add} />{pics.length ? <Btn small kind="ghost" icon="trash" title={$t(K + 'f_drop', 'Remove the last photo')} onPress={() => setPics(p => p.slice(0, -1))} /> : null}</View>
    <Text style={[T.small, { marginTop: S.md }]}>{side === 'out' ? $t(K + 'f_damage_out', 'Scratches and damage it already has') : $t(K + 'f_damage_back', 'New damage')}</Text>
    {dmg.map((d, i) => <View key={i}><Field label={$t(K + 'f_what', 'What is damaged')} value={d.what} onChangeText={what => setDmg(x => x.map((y, j) => j === i ? { ...y, what } : y))} maxLength={200} />{side === 'back' ? <Field label={$t(K + 'f_cost', 'What it costs in rupees (optional)')} value={d.rupees} onChangeText={rupees => setDmg(x => x.map((y, j) => j === i ? { ...y, rupees } : y))} keyboardType="decimal-pad" maxLength={9} /> : null}
      <Btn small kind="ghost" title={$t(K + 'f_remove', 'Remove')} style={{ alignSelf: 'flex-start' }} onPress={() => setDmg(x => x.filter((_, j) => j !== i))} /></View>)}
    <Btn small kind="ghost" icon="plus" title={$t(K + 'f_add', 'Add damage')} disabled={dmg.length >= 20} style={{ alignSelf: 'flex-start', marginVertical: S.sm }} onPress={() => setDmg(x => [...x, { what: '', rupees: '' }])} />
    <Field label={$t(K + 'f_note', 'Anything else (optional)')} value={note} onChangeText={setNote} maxLength={300} multiline />
    {side === 'out' ? <ToggleRow label={$t(K + 'f_licence', "I looked at the customer's driving licence")} value={licence} onChange={setLicence} /> : null}
    <View style={wrap}><Btn small title={busy ? '…' : $t(K + 'save', 'Save')} disabled={busy || wait || !ok} onPress={() => onSend({ km: +km, fuel: +fuel, photos: pics.map(p => p.url), licenceSeen: licence, note: note.trim(), damage: dmg.map(d => ({ what: d.what.trim(), paise: d.rupees.trim() ? paiseOf(d.rupees) : 0 })) })} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={onBack} /></View></View>;
}

function DepositForm({ all, had, busy, onSend, onBack }: { all: number; had: Deposit | null; busy: boolean; onSend: (b: object) => void; onBack: () => void }) {
  const [kept, setKept] = useState(had?.kept ? String(had.kept / 100) : ''); const [why, setWhy] = useState(had?.why ?? ''); const p = kept.trim() && !/^0+$/.test(kept.trim()) ? paiseOf(kept) : 0; const bad = p === null || p > all || (p > 0 && why.trim().length < 3);
  return <View style={{ marginTop: S.sm }}><Field label={$t(K + 'd_kept', 'Rupees you keep (leave empty for none)')} value={kept} onChangeText={setKept} keyboardType="decimal-pad" maxLength={9} />{p ? <Field label={$t(K + 'd_why', 'Why? The customer sees it')} value={why} onChangeText={setWhy} maxLength={300} multiline /> : null}
    {p !== null && p <= all ? <Text style={T.small}>{$t(K + 'd_back', 'You give back {p}.').replace('{p}', money(all - p))}</Text> : <Text style={[T.small, { color: C.danger }]}>{$t(K + 'd_bad', 'This is not possible with a deposit of {p}.').replace('{p}', money(all))}</Text>}
    <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'd_note', 'This is only a note. You give the money back yourself.')}</Text>
    <View style={wrap}><Btn small title={busy ? '…' : $t(K + 'save', 'Save')} disabled={busy || bad} onPress={() => onSend({ back: all - (p ?? 0), kept: p ?? 0, why: p ? why.trim() : '' })} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={onBack} /></View></View>;
}

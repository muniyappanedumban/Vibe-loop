// Paid 1:1 sessions: find a creator's free times, book, cancel; and as the coach put times up, change and remove them (server: routes_creator_money.py).
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadState, Row, Screen, Section, Segmented, Tag, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { confirm } from '../lib/dialog';
import { parseWhen } from '../lib/whenField';
import { parsePaise, sessionState, type SessionState } from '../lib/sessions';
import { checkout, useMoney } from './Money2';

type Who = { id: string; name: string; handle: string } | null;
type Slot = { id: string; startAt: number; minutes: number; price: number; title: string; state: SessionState; bookedBy?: Who; coach?: Who; moved?: boolean };
type Mine = { mine: Slot[]; booked: Slot[]; hosts: { coach: Who; free: number }[]; paymentsOpen: boolean };
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const typed = (ms: number) => { const d = new Date(ms), p = (n: number) => String(n).padStart(2, '0'); return `${p(d.getDate())}-${p(d.getMonth() + 1)}-${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`; };
const rupees = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const EMPTY = { title: '1:1 session', at: '', minutes: '30', price: '' };

export function Coaching({ navigation, route }: any) {
  const of: string | undefined = route?.params?.creatorId; const { toast, show } = useToast(); const alive = useRef(true);
  const [tab, setTab] = useState<'booked' | 'mine'>(route?.params?.tab === 'mine' ? 'mine' : 'booked');
  const [d, setD] = useState<Mine | null>(null); const [theirs, setTheirs] = useState<Slot[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [f, setF] = useState(EMPTY); const [edit, setEdit] = useState<Slot | null>(null);
  const load = async () => { setErr(null); try { const [a, b] = await Promise.all([call<Mine>('GET', '/me/coaching'), of ? call<Slot[]>('GET', `/creators/${of}/coaching`) : null]); if (alive.current) { setD(a); setTheirs(b); } } catch (e: any) { if (alive.current) setErr(e.message); } };
  useEffect(() => { alive.current = true; load(); const off = navigation.addListener?.('focus', load); return () => { alive.current = false; off?.(); }; }, [of]);
  const run = async (go: () => Promise<any>, said?: string | ((r: any) => string)) => { if (busy) return; setBusy(true); try { const r = await go(); if (said) show(typeof said === 'string' ? said : said(r)); await load(); return r; } catch (e: any) { show(e.message, 'err'); await load(); } finally { if (alive.current) setBusy(false); } };
  const book = (s: Slot) => run(() => checkout(`/creators/${of}/coaching/${s.id}/book`, {}, show));
  const giveUp = async (s: Slot) => {
    const words = s.state === 'held' ? 'Nothing was paid yet. The time is free for others again.' : s.moved ? 'Your coach moved this session, so your money is asked back for you.' : 'The time is free for others again. You can ask for your money back next; the coach’s refund rules apply.';
    if (!await confirm({ title: 'Cancel this session?', message: words, ok: 'Cancel session', cancel: 'Keep it', destructive: true })) return;
    const r = await run(() => call('POST', `/creators/${s.coach?.id}/coaching/${s.id}/cancel`), x => (x.refundAsked ? 'Cancelled. Your money was asked back.' : 'Cancelled'));
    if (r?.paid && !r.refundAsked) navigation.navigate('RefundRequests', { orderId: r.orderId, title: s.title });
  };
  const save = () => {
    const at = parseWhen(f.at, 18), minutes = Number(f.minutes), price = parsePaise(f.price);
    if (isNaN(at)) return show('Write the date like 24-12-2026 18:30', 'err');
    if (!Number.isInteger(minutes) || minutes < 15 || minutes > 180) return show('A session lasts 15 to 180 minutes', 'err');
    if (price === null) return show('The price is at least ₹1', 'err');
    const body = edit?.state === 'booked' ? { startAt: at, minutes } : { startAt: at, minutes, price, title: f.title.trim() || EMPTY.title };
    return run(async () => { await call(edit ? 'PATCH' : 'POST', `/me/coaching/slots${edit ? `/${edit.id}` : ''}`, body); if (alive.current) { setEdit(null); setF(EMPTY); } }, edit ? (edit.state === 'booked' ? 'Changed. Who booked it was told.' : 'Changed') : 'Your time is up for booking');
  };
  const remove = async (s: Slot) => { const paid = s.state === 'booked';
    if (await confirm({ title: paid ? 'Cancel this session?' : 'Remove this time?', message: paid ? `${s.bookedBy?.name ?? 'Who booked it'} is told, and their money is asked back for them.` : undefined, ok: paid ? 'Cancel session' : 'Remove', cancel: 'Keep it', destructive: true })) run(() => call('DELETE', `/me/coaching/slots/${s.id}`), paid ? 'Cancelled. They were told.' : 'Removed'); };
  const line = (s: Slot) => `${when(s.startAt)} · ${s.minutes} min · ${rupees(s.price)}`;
  const closed = d && !d.paymentsOpen ? <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{$t("app.screens.Coaching.payments_aren_t_open_yet_so_sessions_can", "Payments aren’t open yet, so sessions can’t be booked. Nothing is charged.")}</Text></Card> : null;
  if (!d) return <Screen><Header title={$t("app.screens.Coaching.coaching", "Coaching")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  if (of) return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.Coaching.book_a_session", "Book a session")} sub="1:1 time with this creator" />{closed}
    {theirs?.map(s => <Card key={s.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{s.title}</Text><Text style={T.small}>{line(s)}</Text>
      {s.state === 'open' ? <Btn small title={`Book for ${rupees(s.price)}`} disabled={busy || !d.paymentsOpen} onPress={() => book(s)} style={{ marginTop: S.sm }} /> : <Tag label={sessionState(s.state, 'booker')} />}</Card>)}
    {!theirs?.length ? <Text style={T.small}>{$t("app.screens.Coaching.no_free_times_right_now", "No free times right now.")}</Text> : null}
    <Btn kind="ghost" title={$t("app.screens.Coaching.my_sessions", "My sessions")} onPress={() => navigation.navigate('Coaching', { creatorId: undefined })} style={{ marginTop: S.sm }} /></Screen>{toast}</View>;
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.Coaching.coaching", "Coaching")} sub={$t("app.screens.Coaching.paid_1_1_sessions", "Paid 1:1 sessions")} />
    <Segmented value={tab} onChange={setTab} options={[{ key: 'booked', label: 'I booked' }, { key: 'mine', label: 'I coach' }]} style={{ marginBottom: S.md }} />{closed}
    {tab === 'booked' ? <>
      {d.booked.map(s => <Card key={s.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{s.title}</Text><Text style={T.small}>{line(s)} · {s.coach?.name}</Text><Tag label={s.moved ? 'New time' : sessionState(s.state, 'booker')} />
        {s.startAt > Date.now() ? <Btn small kind="ghost" title={$t("app.screens.Coaching.cancel", "Cancel")} disabled={busy} onPress={() => giveUp(s)} style={{ marginTop: S.sm }} /> : null}</Card>)}
      {!d.booked.length ? <Text style={T.small}>{$t("app.screens.Coaching.you_haven_t_booked_a_session", "You haven’t booked a session.")}</Text> : null}
      <Section title={$t("app.screens.Coaching.free_times_from_people_you_follow", "Free times from people you follow")}>{d.hosts.map(h => <Row key={h.coach?.id} icon="user" title={h.coach?.name ?? ''} sub={h.free === 1 ? '1 free time' : `${h.free} free times`} onPress={() => navigation.push('Coaching', { creatorId: h.coach?.id })} />)}
        {!d.hosts.length ? <Text style={T.small}>{$t("app.screens.Coaching.nobody_you_follow_has_free_times_now", "Nobody you follow has free times now.")}</Text> : null}</Section>
    </> : <>
      {d.mine.map(s => <Card key={s.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{s.title}</Text><Text style={T.small}>{line(s)}</Text><Tag label={s.bookedBy ? `Booked by ${s.bookedBy.name}` : sessionState(s.state, 'coach')} />
        {s.startAt > Date.now() && s.state !== 'held' ? <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>
          <Btn small kind="ghost" title={$t("app.screens.Coaching.change", "Change")} disabled={busy} onPress={() => { setEdit(s); setF({ title: s.title, at: typed(s.startAt), minutes: String(s.minutes), price: String(s.price / 100) }); }} />
          <Btn small kind="ghost" title={s.state === 'booked' ? 'Cancel' : 'Remove'} disabled={busy} onPress={() => remove(s)} /></View> : null}</Card>)}
      {!d.mine.length ? <Text style={T.small}>{$t("app.screens.Coaching.you_have_no_times_up_for_booking", "You have no times up for booking.")}</Text> : null}
      <Section title={edit ? 'Change this time' : 'Add a time'}>
        {edit?.state !== 'booked' ? <Field label={$t("app.screens.Coaching.what_it_is", "What it is")} value={f.title} onChangeText={title => setF({ ...f, title })} maxLength={60} /> : null}
        <Field label={$t("app.screens.Coaching.date_and_time", "Date and time")} value={f.at} onChangeText={at => setF({ ...f, at })} placeholder="24-12-2026 18:30" maxLength={20} />
        <Field label={$t("app.screens.Coaching.minutes", "Minutes")} value={f.minutes} onChangeText={minutes => setF({ ...f, minutes })} keyboardType="number-pad" maxLength={3} />
        {edit?.state !== 'booked' ? <Field label={$t("app.screens.Coaching.price_in_rupees", "Price in rupees")} value={f.price} onChangeText={price => setF({ ...f, price })} keyboardType="decimal-pad" maxLength={9} /> : null}
        <Btn title={busy ? 'Saving…' : edit ? 'Save' : 'Put it up'} disabled={busy || !f.at.trim() || !f.price.trim()} onPress={save} />
        {edit ? <Btn kind="ghost" title={$t("app.screens.Coaching.don_t_change", "Don’t change")} onPress={() => { setEdit(null); setF(EMPTY); }} style={{ marginTop: S.sm }} /> : null}</Section>
    </>}
  </Screen>{toast}</View>;
}

/** On a creator's profile: only when they have a free time. */
export function SessionsCard({ creatorId, navigation }: { creatorId: string; navigation: any }) {
  const on = useMoney('tips'); const me = useSession(s => s.activeId); const [n, setN] = useState(0);
  useEffect(() => { let live = true; setN(0); if (on && creatorId !== me) call<Slot[]>('GET', `/creators/${creatorId}/coaching`).then(r => live && setN(r.filter(s => s.state === 'open').length)).catch(() => {}); return () => { live = false; }; }, [on, creatorId]);
  return n ? <Row icon="calendar" title={$t("app.screens.Coaching.book_a_session", "Book a session")} sub={n === 1 ? '1 free time' : `${n} free times`} onPress={() => navigation.navigate('Coaching', { creatorId })} /> : null;
}

// R155: sessions people plan together (SkillSwap first). Server: loop_sessions.py. Each module has its own switch with a Hush and a Glow side, all OFF.
import { rupees, dateTime } from '../lib/locale';
import { useEditGuard } from '../lib/unsaved';
import { useScreenKey } from '../lib/usePulled';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { OnMap } from '../components/OnMap';
import { RateRing } from '../components/RateRing';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { useBoardOn } from '../chat/Board';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Row, Screen, Segmented, useToast, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { onEvent } from '../lib/realtime';
import { parseWhen } from '../lib/whenField';
import { CheckedByUs, TeacherDoor } from '../components/TeacherCheck';

type Side = 'hush' | 'glow'; type How = 'video' | 'audio' | 'in_person';
type U = { id: string; name: string; handle: string; teacherChecked?: boolean };
const TEACH = ['learnLive', 'skillSwap'];      // teacher_check.py
type Status = 'review' | 'open' | 'live' | 'done' | 'cancelled';
type Session = { id: string; module: string; side: Side; title: string; about: string; kind: string | null; how: How; area: string; place?: string; startsAt: number; minutes: number; seats: number; taken: number; status: Status;
  blockedComing?: boolean; products?: { id: string; title: string; price: number; stock: number | null }[]; isHost: boolean; mySwap?: boolean; swapOpen?: boolean; swaps?: boolean; quizzes?: boolean; my: string | null; myRating: number | null; host: U; convId?: string | null; people?: { user: U; status: string; note?: string; attended?: boolean | null }[]; items?: { id: string; text: string; done: boolean; who: string | null; mine: boolean }[]; feedback?: { average: number; count: number; texts: string[] } };
type Options = { name: string; sides: Side[]; how: How[]; maxMinutes: number; maxPeople: number; adult: boolean; reviewed: boolean; mayPublish: boolean; orgOnly: boolean; alerts?: boolean; alert?: string | null; tasks: boolean; kinds: Record<string, string>; hasKinds: boolean };

const K = 'app.screens.LoopSessions.';
const howName = (h: How) => h === 'video' ? $t(K + 'video', 'Video') : h === 'audio' ? $t(K + 'audio', 'Audio') : $t(K + 'in_person', 'In person');
const statusName = (s: Status) => ({ review: $t(K + 'review', 'Waiting for approval'), open: $t(K + 'open', 'Open'), live: $t(K + 'live', 'Live now'), done: $t(K + 'done', 'Finished'), cancelled: $t(K + 'cancelled', 'Cancelled') })[s];
const when = (t: number) => dateTime(t, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const line = (s: Session) => [s.kind, when(s.startsAt), `${s.minutes} min`, howName(s.how), s.area, `${s.taken}/${s.seats}`].filter(Boolean).join(' · ');

/** The way in, on the module's own page: nothing at all while the admin has it off. */
export const SESSION_MODULES: Record<string, string> = { skillSwap: 'SkillSwap', companionMatch: 'Activity Companion', eventPulse: 'EventPulse', focusRooms: 'FocusRooms', learnLive: 'LearnLive', volunteerNow: 'VolunteerNow', shiftConnect: 'ShiftConnect', liveCart: 'LiveCart', tripCircles: 'Live Trip Circles', lifeSync: 'LifeSync' };
export function SessionsLink({ module, navigation }: { module: string; navigation: any }) {
  const on = useConfig(s => s.cfg.features[module] === true && (s.cfg.features[`glow.${module}`] === true || s.cfg.features[`hush.${module}`] === true));
  return on ? <Card style={{ marginBottom: S.md }}><Row icon="calendar" title={SESSION_MODULES[module]} sub={$t(K + 'link_sub', 'Plan a session or join one')} onPress={() => navigation.navigate('LoopSessions', { module })} /></Card> : null;
}

function useRun(after: () => void) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<unknown>, said?: string) => { if (busy) return; setBusy(true); try { await f(); if (said) show(said); after(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return { toast, show, busy, run };
}

/** "Tell me about new ones", on a module's public side. Server: loop_alerts.py. */
export function AlertCard({ module, o, reload }: { module: string; o: { alerts?: boolean; alert?: string | null }; reload: () => void }) {
  const [area, setArea] = useState(''); const { toast, busy, run } = useRun(reload); const url = `/loop-alerts/${module}`; const on = o.alert != null;
  if (!o.alerts && !on) return null;
  return <Card style={{ marginTop: S.md }}>
    {on ? <><Text style={[T.body, { marginBottom: 8 }]}>{o.alert ? `${$t(K + 'alert_area', 'You hear about new ones in')} ${o.alert}` : $t(K + 'alert_all', 'You hear about new ones')}</Text>
      <Btn small kind="ghost" title={$t(K + 'alert_off', 'Stop alerts')} disabled={busy} onPress={() => run(() => call('DELETE', url))} /></>
      : <><Field label={$t(K + 'alert_where', 'Area (optional)')} value={area} onChangeText={setArea} maxLength={60} />
        <Btn small title={$t(K + 'alert_on', 'Tell me about new ones')} disabled={busy} onPress={() => run(() => call('PUT', url, { area: area.trim() }))} /></>}{toast}</Card>;
}

export function LoopSessions({ navigation, route }: any) {
  useEditGuard(navigation, useScreenKey());   // 26 Dec: ask before leaving typed, unsaved text
  const module: string = route?.params?.module ?? 'skillSwap';
  const [o, setO] = useState<Options | null>(null); const [err, setErr] = useState(''); const [side, setSide] = useState<Side | null>(route?.params?.side === 'hush' || route?.params?.side === 'glow' ? route.params.side : null); const [view, setView] = useState<'open' | 'mine'>('open');      // a link or a notice can open one side (an invitation opens Hush)
  const [items, setItems] = useState<Session[] | null>(null); const [next, setNext] = useState<string | null>(null); const [form, setForm] = useState(false);
  const at: Side | null = side ?? o?.sides[o.sides.length - 1] ?? null; const shown = at === 'hush' ? 'mine' : view;
  const turn = useRef(0);      // only the newest answer counts: a late one belongs to another tab
  const load = useCallback(() => {
    const n = ++turn.current; const now = <X,>(g: (x: X) => void) => (x: X) => { if (n === turn.current) g(x); }; const bad = now((e: any) => setErr(e.message));
    setErr(''); call<Options>('GET', `/loop-sessions/options?module=${module}${side ? `&side=${side}` : ''}`).then(now(setO)).catch(bad);
    if (at) call<{ items: Session[]; next: string | null }>('GET', `/loop-sessions?module=${module}&side=${at}&view=${shown}`).then(now(r => { setItems(r.items); setNext(r.next); })).catch(bad);
  }, [module, side, at, shown]);
  useFocusEffect(load);
  useEffect(() => { const off = onEvent('loop.session', load); return () => { off(); }; }, [load]);
  const { toast, busy, run, show } = useRun(load); const teacher = useSwitch('teacherCheck');
  const more = async () => { const n = turn.current; if (!next || busy) return; try { const r = await call<{ items: Session[]; next: string | null }>('GET', `/loop-sessions?module=${module}&side=${at}&view=open&after=${encodeURIComponent(next)}`); if (n === turn.current) { const have = new Set((items ?? []).map(x => x.id)); setItems([...(items ?? []), ...r.items.filter(x => !have.has(x.id))]); setNext(r.next); } } catch (e: any) { show(e.message, 'err'); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={o?.name ?? $t(K + 'sessions', 'Sessions')} sub={$t(K + 'sub', 'Plan a session or join one')} />
    {err ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={load} style={{ marginTop: 10 }} /></Card> : !o || !at ? <ListLoading style={{ marginTop: 30 }} /> : <>
      {o.sides.length > 1 ? <Segmented options={o.sides.map(k => ({ key: k, label: k === 'hush' ? 'Hush' : 'Glow' }))} value={at} onChange={k => { setItems(null); setSide(k); }} style={{ marginBottom: S.md }} /> : null}
      <Text style={[T.small, { marginBottom: S.md }]}>{at === 'hush' ? $t(K + 'hush_note', 'Private. Only people you invite can see it.') : $t(K + 'glow_note', 'Public. People ask to join and you choose.')}</Text>
      {!o.adult ? <Card><Text style={T.body}>{$t(K + 'adults', 'Sessions are for people aged 18 and over. Add your date of birth in your profile first.')}</Text></Card>
        : at === 'glow' && !o.mayPublish ? <Text style={[T.small, { marginBottom: S.md }]}>{o.orgOnly ? $t(K + 'orgs', 'Only verified organisations can publish here.') : $t(K + 'verified', 'Only verified people can publish sessions here.')}</Text>
        : form ? <NewSession module={module} side={at} o={o} busy={busy} run={run} say={show} done={(s: Session) => { setForm(false); navigation.navigate('LoopSession', { id: s.id }); }} close={() => setForm(false)} />
        : <Btn title={$t(K + 'plan', 'Plan a session')} icon="calendar" onPress={() => setForm(true)} />}
      {at === 'glow' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.md }}><Chip label={$t(K + 'find', 'Find')} active={view === 'open'} onPress={() => { setItems(null); setView('open'); }} /><Chip label={$t(K + 'mine', 'Mine')} active={view === 'mine'} onPress={() => { setItems(null); setView('mine'); }} /></View> : <View style={{ height: S.md }} />}
      {!items ? <ListLoading /> : !items.length ? <LoadState empty={shown === 'mine' ? $t(K + 'none_mine', 'You have no sessions yet.') : $t(K + 'none', 'No sessions right now.')} />
        : <Card>{items.map(s => <Row key={s.id} icon="calendar" title={s.title} sub={`${line(s)} · ${s.status === 'open' ? `${s.host.handle}${teacher && s.host.teacherChecked ? ` · ${$t('app.teacher.checked', 'Checked by us')}` : ''}` : statusName(s.status)}`} onPress={() => navigation.navigate('LoopSession', { id: s.id })} />)}</Card>}
      {shown === 'open' && next ? <Btn small kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy} onPress={more} style={{ marginTop: S.md }} /> : null}
      {TEACH.includes(module) && o.adult ? <TeacherDoor navigation={navigation} /> : null}
      {at === 'glow' && o.adult ? <AlertCard module={module} o={o} reload={load} /> : null}
    </>}
  </Screen>{toast}</View>;
}

function NewSession({ module, side, o, busy, run, say, done, close }: { module: string; side: Side; o: Options; busy: boolean; run: (f: () => Promise<unknown>, said?: string) => void; say: (m: string, k?: any) => void; done: (s: Session) => void; close: () => void }) {
  const [f, setF] = useState({ title: '', about: '', when: '', minutes: String(Math.min(60, o.maxMinutes)), seats: '1', invite: '', area: '', place: '', how: o.how[0] as How | undefined, kind: Object.keys(o.kinds)[0] ?? '' });
  const set = (k: keyof typeof f) => (v: string) => setF(x => ({ ...x, [k]: v }));
  const save = () => {
    const startsAt = parseWhen(f.when, 18); if (isNaN(startsAt)) return say($t(K + 'when_bad', 'Write the date like 24-12-2026 18:30'), 'err');
    run(async () => done(await call<Session>('POST', '/loop-sessions', { module, side, kind: f.kind, how: f.how, title: f.title.trim(), about: f.about.trim(), startsAt, minutes: Number(f.minutes) || 0, seats: Number(f.seats) || 0,
      area: f.area.trim(), place: f.place.trim(), invite: f.invite.split(/[\s,]+/).filter(Boolean) })), side === 'glow' && o.reviewed ? $t(K + 'sent', 'Sent for approval') : $t(K + 'planned', 'Session planned'));
  };
  if (!f.how || (o.hasKinds && !f.kind)) return <Text style={T.small}>{$t(K + 'no_kind', 'No kind of session is available right now.')}</Text>;
  return <Card>
    <Field label={$t(K + 'title', 'Title')} value={f.title} onChangeText={set('title')} maxLength={80} />
    <Field label={$t(K + 'about', 'About (optional)')} value={f.about} onChangeText={set('about')} maxLength={600} multiline />
    {o.hasKinds ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{Object.entries(o.kinds).map(([k, n]) => <Chip key={k} label={n} active={f.kind === k} onPress={() => setF({ ...f, kind: k })} />)}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{o.how.map(h => <Chip key={h} label={howName(h)} active={f.how === h} onPress={() => setF({ ...f, how: h })} />)}</View>
    {f.how === 'in_person' ? <>
      <Field label={$t(K + 'area', 'Area (everyone sees this)')} value={f.area} onChangeText={set('area')} maxLength={60} />
      <Field label={$t(K + 'place', 'Meeting place (only people you accept see this)')} value={f.place} onChangeText={set('place')} maxLength={200} /></> : null}
    <Field label={$t(K + 'date', 'Date and time')} value={f.when} onChangeText={set('when')} placeholder="24-12-2026 18:30" maxLength={16} />
    <Field label={`${$t(K + 'minutes', 'Minutes')} (15–${o.maxMinutes})`} value={f.minutes} onChangeText={v => set('minutes')(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={3} />
    <Field label={`${$t(K + 'seats', 'People who can join')} (1–${o.maxPeople})`} value={f.seats} onChangeText={v => set('seats')(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={3} />
    <Field label={side === 'hush' ? $t(K + 'invite', 'Invite') : $t(K + 'invite_opt', 'Invite (optional)')} value={f.invite} onChangeText={set('invite')} placeholder="@name, @name" autoCapitalize="none" maxLength={1000} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      <Btn small title={$t(K + 'save', 'Plan session')} disabled={busy || f.title.trim().length < 3 || !f.when.trim() || (side === 'hush' && !f.invite.trim())} onPress={save} />
      <Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={close} />
    </View>
  </Card>;
}

type Buyer = { userId: string; handle: string | null; orderId: string | null; revoked: boolean; revokeReason: string | null; canRestore: boolean };
const BUYERS = 50;
/** A seller's real orders for one product (paid_files.py). No money moves here: refunds stay with payments. */
function SellerOrders({ product }: { product: { id: string; title: string } }) {
  const url = `/store/products/${encodeURIComponent(product.id)}`; const [d, setD] = useState<Buyer[] | null>(null); const [err, setErr] = useState(''); const [why, setWhy] = useState(''); const [open, setOpen] = useState<string | null>(null); const [more, setMore] = useState(false);
  const load = useCallback(() => { setErr(''); call<Buyer[]>('GET', `${url}/buyers?limit=${BUYERS}`).then(x => { setD(x); setMore(x.length === BUYERS); }).catch(e => setErr(e.message)); }, [url]);
  useEffect(load, [load]); const { toast, busy, run } = useRun(load); const { toast: toast2, busy: busy2, run: run2 } = useRun(() => {});
  const next = () => run2(async () => { const x = await call<Buyer[]>('GET', `${url}/buyers?limit=${BUYERS}&after=${encodeURIComponent(d![d!.length - 1].userId)}`); setD([...d!, ...x]); setMore(x.length === BUYERS); });
  return <View style={{ marginBottom: S.md }}>
    {err ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={load} style={{ marginTop: 10 }} /></Card> : !d ? <ListLoading /> : !d.length ? <EmptyNote text={$t(K + 'no_orders', 'No orders yet.')} /> : d.map(b => <View key={b.userId} style={{ marginBottom: 10 }}>
      <Text style={T.body}>{b.handle ?? $t(K + 'buyer_gone', 'Somebody who left')}</Text>
      <Text style={T.small}>{[b.orderId ? `${$t(K + 'order', 'Order')} ${b.orderId}` : $t(K + 'free_order', 'Free'), b.revoked ? `${$t(K + 'access_off', 'Access removed')}: ${b.revokeReason ?? ''}` : ''].filter(Boolean).join(' · ')}</Text>
      {b.revoked ? !b.canRestore ? null : <Btn small kind="ghost" title={$t(K + 'access_back', 'Give access back')} disabled={busy} onPress={() => run(() => call('POST', `${url}/restore`, { userId: b.userId }))} />
        : open === b.userId ? <><Field label={$t(K + 'access_why', 'Reason (the buyer sees it)')} value={why} onChangeText={setWhy} maxLength={300} />
          <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'no_refund', 'This does not refund the buyer.')}</Text>
          <Btn small kind="danger" title={$t(K + 'access_remove', 'Remove access')} disabled={busy || why.trim().length < 5} onPress={() => run(async () => { await call('POST', `${url}/revoke`, { userId: b.userId, reason: why.trim() }); setOpen(null); setWhy(''); })} /></>
        : <Btn small kind="ghost" title={$t(K + 'access_remove', 'Remove access')} onPress={() => { setOpen(b.userId); setWhy(''); }} />}</View>)}
    {more ? <Btn small kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy2} onPress={next} /> : null}{toast}{toast2}</View>;
}

type Question = { id: string; q: string; options: string[]; status: 'draft' | 'open' | 'closed'; my: number | null; answered: number; correct: number | null; counts: number[] | null };
type Quiz = { items: Question[]; score?: { right: number; of: number }; scores?: { userId: string; right: number; of: number }[] };
/** LearnLive: the host asks, everyone inside answers once. Server: loop_quiz.py. Loads again whenever the session does. */
function QuizCard({ s }: { s: Session }) {
  const url = `/loop-sessions/${encodeURIComponent(s.id)}/quiz`; const [d, setD] = useState<Quiz | null>(null); const [err, setErr] = useState(''); const [q, setQ] = useState(''); const [opts, setOpts] = useState(['', '', '', '']); const [right, setRight] = useState(0); const [adding, setAdding] = useState(false);
  const load = useCallback(() => { setErr(''); call<Quiz>('GET', url).then(setD).catch(e => setErr(e.message)); }, [url]);
  useEffect(load, [load, s]); const { toast, busy, run } = useRun(load);
  const filled = opts.filter(o => o.trim()); const live = s.status === 'live'; const name = (id: string) => s.people?.find(p => p.user.id === id)?.user.handle;
  const add = () => run(async () => { await call('POST', url, { q: q.trim(), options: filled.map(o => o.trim()), correct: filled.indexOf(opts[right]) }); setQ(''); setOpts(['', '', '', '']); setRight(0); setAdding(false); });
  if (d && !d.items.length && !s.isHost) return null;
  return <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'quiz', 'Quiz')}</Text>
    {err ? <><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={load} style={{ marginTop: 10 }} /></> : !d ? <ListLoading /> : <>
      {!s.isHost ? <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'quiz_seen', 'The host sees your result.')}</Text> : null}
      {d.items.map(i => <View key={i.id} style={{ marginBottom: S.md }}>
        <Text style={[T.body, { marginBottom: 6 }]}>{i.q}</Text>
        {i.options.map((o, n) => i.status === 'open' && !s.isHost && i.my === null
          ? <Btn key={n} small kind="ghost" title={o} disabled={busy} onPress={() => run(() => call('POST', `${url}/${i.id}/answer`, { choice: n }))} style={{ marginBottom: 6 }} />
          : <Text key={n} style={[T.body, { marginBottom: 4 }]}>{[o, i.counts && i.status !== 'draft' ? String(i.counts[n]) : '', i.correct === n ? $t(K + 'quiz_right', 'Right answer') : '', i.my === n ? $t(K + 'quiz_mine', 'Your answer') : ''].filter(Boolean).join(' · ')}</Text>)}
        <Text style={T.small}>{i.status === 'draft' ? $t(K + 'quiz_draft', 'Not asked yet') : `${$t(K + 'quiz_answered', 'Answered')}: ${i.answered}`}</Text>
        {s.isHost ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
          {live && i.status === 'draft' ? <Btn small title={$t(K + 'quiz_ask', 'Ask now')} disabled={busy} onPress={() => run(() => call('POST', `${url}/${i.id}`, { action: 'ask' }))} /> : null}
          {live && i.status === 'open' ? <Btn small title={$t(K + 'quiz_close', 'Show the answer')} disabled={busy} onPress={() => run(() => call('POST', `${url}/${i.id}`, { action: 'close' }))} /> : null}
          <Btn small kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={busy} onPress={() => run(() => call('DELETE', `${url}/${i.id}`))} /></View> : null}</View>)}
      {d.score ? <Text style={T.body}>{$t(K + 'quiz_score', 'Your score')}: {d.score.right}/{d.score.of}</Text> : null}
      {d.scores?.map(x => <Text key={x.userId} style={T.body}>{name(x.userId)}: {x.right}/{x.of}</Text>)}
      {s.isHost && (live || s.status === 'open') ? !adding ? <Btn small kind="ghost" icon="plus" title={$t(K + 'quiz_add', 'Add question')} onPress={() => setAdding(true)} style={{ marginTop: S.md }} /> : <View style={{ marginTop: S.md }}>
        <Field label={$t(K + 'quiz_new', 'New question')} value={q} onChangeText={setQ} maxLength={200} />
        {opts.map((o, n) => <Field key={n} label={`${$t(K + 'quiz_option', 'Answer')} ${n + 1}${n > 1 ? ` ${$t(K + 'quiz_opt', '(optional)')}` : ''}`} value={o} onChangeText={v => setOpts(opts.map((x, j) => j === n ? v : x))} maxLength={80} />)}
        <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'quiz_right', 'Right answer')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{opts.map((o, n) => o.trim() ? <Chip key={n} label={String(n + 1)} active={right === n} onPress={() => setRight(n)} /> : null)}</View>
        <Btn small title={$t(K + 'quiz_add', 'Add question')} disabled={busy || q.trim().length < 3 || filled.length < 2 || !opts[right].trim()} onPress={add} /><Btn small kind="ghost" title={$t(K + 'close', 'Close')} disabled={busy} onPress={() => setAdding(false)} style={{ marginTop: 8 }} /></View> : null}</>}{toast}</Card>;
}

export function LoopSession({ navigation, route }: any) {
  const boardOn = useBoardOn();
  const id: string = String(route?.params?.id ?? ''); const [s, setS] = useState<Session | null>(null); const [err, setErr] = useState(''); const [note, setNote] = useState(''); const [stars, setStars] = useState(0); const [text, setText] = useState(''); const [task, setTask] = useState(''); const [who, setWho] = useState<string | null>(null); const [news, setNews] = useState(''); const [orders, setOrders] = useState<string | null>(null);
  const load = useCallback(() => { setErr(''); call<Session>('GET', `/loop-sessions/${encodeURIComponent(id)}`).then(setS).catch(e => { setS(null); setErr(e.message); }); }, [id]);
  useFocusEffect(load);
  useEffect(() => { const off = onEvent('loop.session', (e: any) => { if (e?.id === id) load(); }); return () => { off(); }; }, [id, load]);
  const { toast, busy, run } = useRun(load);
  const post = (path: string, body: object = {}) => call('POST', `/loop-sessions/${encodeURIComponent(id)}/${path}`, body);
  const sure = async (title: string, ok: string, path: string, said: string) => { if (await confirm({ title, ok, cancel: $t(K + 'back', 'Go back'), destructive: true })) run(() => post(path), said); };
  if (!s) return <Screen><Header title={$t(K + 'session', 'Session')} />{err ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={load} style={{ marginTop: 10 }} /></Card> : <ListLoading style={{ marginTop: 30 }} />}</Screen>;
  const ready = s.startsAt - 15 * 60_000 <= Date.now(); const joined = (s.people ?? []).filter(p => p.status === 'accepted'); const waiting = (s.people ?? []).filter(p => p.status !== 'accepted');
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={s.title} sub={statusName(s.status)} />
    <Card>
      <Text style={T.body}>{line(s)}</Text>
      <Text style={[T.small, { marginTop: 4 }]}>{s.isHost ? $t(K + 'you_host', 'You are the host') : `${$t(K + 'host', 'Host')}: ${s.host.name} (${s.host.handle})`}</Text>{s.isHost ? null : <CheckedByUs of={s.host} />}
      {s.about ? <Text style={[T.body, { marginTop: 10 }]}>{s.about}</Text> : null}
      {s.place ? <><Text style={[T.body, { marginTop: 10 }]}>{s.place}</Text><OnMap place={s.place} /></> : null}
      {s.blockedComing ? <Text style={[T.body, { marginTop: 10, color: C.danger }]}>{$t(K + 'blocked_coming', 'Somebody you blocked is also coming.')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {s.convId && s.status === 'live' ? <Btn small title={$t(K + 'join', 'Open session chat')} icon="comment" onPress={() => navigation.navigate('ChatRoom', { id: s.convId })} /> : null}
        {s.convId && s.status === 'live' && s.module === 'focusRooms' ? <Btn small kind="ghost" title={$t(K + 'timer', 'Shared timer')} icon="clock" onPress={() => navigation.navigate('StudySprint', { convId: s.convId })} /> : null}
        {s.convId && s.status === 'live' && (s.module === 'learnLive' || s.module === 'eventPulse') ? <Btn small kind="ghost" title={$t(K + 'polls', 'Polls')} onPress={() => navigation.navigate('HushDeadlinePolls', { convId: s.convId })} /> : null}
        {s.convId && s.status === 'live' && boardOn ? <Btn small kind="ghost" title={$t('app.chat.Board.title', 'Shared board')} onPress={() => navigation.navigate('SharedBoard', { convId: s.convId })} /> : null}
        {s.convId && s.status === 'live' && s.module === 'tripCircles' ? <Btn small kind="ghost" title={$t(K + 'plan_trip', 'Trip plan')} onPress={() => navigation.navigate('TripPlanner', { convId: s.convId })} /> : null}
        {s.isHost && s.status === 'open' ? <Btn small title={$t(K + 'start', 'Start')} disabled={busy || !ready || !joined.length} onPress={() => run(() => post('start'), $t(K + 'started', 'Session started'))} /> : null}
        {s.isHost && s.status === 'live' ? <Btn small kind="ghost" title={$t(K + 'finish', 'Finish')} disabled={busy} onPress={() => sure($t(K + 'finish_q', 'Finish this session?'), $t(K + 'finish', 'Finish'), 'finish', $t(K + 'finished', 'Session finished'))} /> : null}
        {s.isHost && (s.status === 'open' || s.status === 'review') ? <Btn small kind="danger" title={$t(K + 'cancel', 'Cancel session')} disabled={busy} onPress={() => sure($t(K + 'cancel_q', 'Cancel this session?'), $t(K + 'cancel', 'Cancel session'), 'cancel', $t(K + 'cancelled', 'Cancelled'))} /> : null}
        {s.my === 'invited' && (s.status === 'open' || s.status === 'live') ? <><Btn small title={$t(K + 'accept', 'Accept')} disabled={busy} onPress={() => run(() => post('answer', { accept: true }), $t(K + 'in', 'You’re in'))} />
          <Btn small kind="ghost" title={$t(K + 'decline', 'Decline')} disabled={busy} onPress={() => run(async () => { await post('answer', { accept: false }); navigation.goBack(); })} /></> : null}
        {(s.my === 'asked' || s.my === 'accepted') && (s.status === 'open' || s.status === 'live') ? <Btn small kind="ghost" title={s.my === 'asked' ? $t(K + 'take_back', 'Take back request') : $t(K + 'leave', 'Leave')} disabled={busy} onPress={() => run(() => post('leave'), $t(K + 'left', 'Done'))} /> : null}
        {s.my === 'accepted' && s.status === 'open' && s.startsAt > Date.now() && (s.swaps || s.mySwap) ? <Btn small kind="ghost" title={s.mySwap ? $t(K + 'swap_off', 'Keep my shift') : $t(K + 'swap_on', 'Ask for a swap')} disabled={busy} onPress={() => run(() => post('swap', { on: !s.mySwap }))} /> : null}
      </View>
      {s.mySwap ? <Text style={[T.small, { marginTop: 8 }]}>{$t(K + 'swap_yours', 'This is still your shift until the host accepts somebody else.')}</Text> : s.swapOpen && !s.my && !s.isHost ? <Text style={[T.small, { marginTop: 8 }]}>{$t(K + 'swap_open', 'Somebody is looking for a replacement.')}</Text> : null}
      {s.isHost && s.status === 'open' && !(ready && joined.length) ? <Text style={[T.small, { marginTop: 8 }]}>{!joined.length ? $t(K + 'need_people', 'You can start once somebody has joined.') : $t(K + 'early', 'You can start 15 minutes before the time.')}</Text> : null}
    </Card>
    {!s.isHost && s.side === 'glow' && s.status === 'open' && (!s.my || s.my === 'left') ? <Card style={{ marginTop: S.md }}>
      <Field label={$t(K + 'note', 'Message to the host (optional)')} value={note} onChangeText={setNote} maxLength={200} />
      <Btn title={s.taken >= s.seats && !s.swapOpen ? $t(K + 'full', 'Full') : $t(K + 'ask', 'Ask to join')} disabled={busy || (s.taken >= s.seats && !s.swapOpen)} onPress={() => run(() => post('ask', { note: note.trim() }), $t(K + 'asked', 'Request sent'))} />
    </Card> : s.my === 'asked' ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'wait', 'The host has not answered yet.')}</Text> : null}
    {s.how === 'in_person' && (s.isHost || s.my === 'accepted') && (s.status === 'open' || s.status === 'live') ? <Card style={{ marginTop: S.md }}>
      <Text style={[T.body, { marginBottom: 8 }]}>{$t(K + 'safe', 'Meet in a public place and tell someone you trust where you are going.')}</Text>
      <Row icon="clock" title={$t(K + 'safe_arrival', 'Safe Arrival')} onPress={() => navigation.navigate('SafeArrival')} /></Card> : null}
    {waiting.length && (s.status === 'open' || s.status === 'live') ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'requests', 'Requests and invitations')}</Text>{waiting.map(p => <View key={p.user.id} style={{ marginBottom: 10 }}>
      <Text style={T.body}>{p.user.name} ({p.user.handle})</Text>{p.note ? <Text style={T.small}>{p.note}</Text> : null}
      {p.status === 'asked' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        <Btn small title={$t(K + 'accept', 'Accept')} disabled={busy} onPress={() => run(() => post(`people/${p.user.id}`, { action: 'accept' }))} />
        <Btn small kind="ghost" title={$t(K + 'decline', 'Decline')} disabled={busy} onPress={() => run(() => post(`people/${p.user.id}`, { action: 'decline' }))} /></View> : <Text style={T.small}>{$t(K + 'invited', 'Invited')}</Text>}</View>)}</Card> : null}
    {joined.length ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'people', 'People')}</Text>{joined.map(p => <Row key={p.user.id} icon="users" title={p.user.name} sub={`${p.user.handle}`}
      right={s.isHost && (s.status === 'live' || s.status === 'done') ? <Chip label={p.attended ? $t(K + 'came', 'Came') : $t(K + 'mark', 'Mark as here')} active={!!p.attended} onPress={() => run(() => post(`people/${p.user.id}/attended`, { attended: !p.attended }))} />
        : s.isHost && s.status === 'open' ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => run(() => post(`people/${p.user.id}`, { action: 'remove' }))} /> : undefined} />)}</Card> : null}
    {s.products?.length ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'products', 'Products')}</Text>{s.products.map(p => <Row key={p.id} icon="shop" title={p.title}
      sub={[rupees(p.price), p.stock == null ? '' : p.stock > 0 ? `${$t(K + 'stock', 'In stock')}: ${p.stock}` : $t(K + 'sold_out', 'Sold out')].filter(Boolean).join(' · ')} onPress={() => navigation.navigate('ProductView', { id: p.id })} />)}
      {s.isHost ? <><Text style={[T.small, { marginVertical: 8 }]}>{$t(K + 'orders', 'Orders')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{s.products.map(p => <Chip key={p.id} label={p.title} active={orders === p.id} onPress={() => setOrders(orders === p.id ? null : p.id)} />)}</View>
        {s.products.filter(p => p.id === orders).map(p => <SellerOrders key={p.id} product={p} />)}</> : null}</Card> : null}
    {s.quizzes && (s.isHost || s.my === 'accepted') ? <QuizCard s={s} /> : null}
    {s.items && (s.items.length || s.isHost) ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'tasks', 'Tasks and materials')}</Text>
      {s.items.map(i => { const p = joined.find(x => x.user.id === i.who); return <Row key={i.id} icon={i.done ? 'check' : 'bulb'} title={i.text} sub={i.mine ? $t(K + 'yours', 'For you') : p ? `${p.user.handle}` : undefined}
        right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{i.mine || s.isHost ? <Chip label={i.done ? $t(K + 'task_done', 'Done') : $t(K + 'task_do', 'Mark done')} active={i.done} onPress={() => run(() => post(`items/${i.id}`, { done: !i.done }))} /> : null}
          {s.isHost ? <Chip label={$t(K + 'delete', 'Delete')} onPress={() => run(() => call('DELETE', `/loop-sessions/${encodeURIComponent(id)}/items/${i.id}`))} /> : null}</View>} />; })}
      {s.isHost && (s.status === 'open' || s.status === 'live') ? <>
        <Field value={task} onChangeText={setTask} maxLength={300} placeholder={$t(K + 'task_new', 'Add a task or note')} />
        {joined.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{joined.map(p => <Chip key={p.user.id} label={`${p.user.handle}`} active={who === p.user.id} onPress={() => setWho(who === p.user.id ? null : p.user.id)} />)}</View> : null}
        <Btn small title={$t(K + 'add', 'Add')} disabled={busy || task.trim().length < 2} onPress={() => run(async () => { await post('items', { text: task.trim(), who }); setTask(''); setWho(null); })} /></> : null}</Card> : null}
    {s.isHost && joined.length && (s.status === 'open' || s.status === 'live') ? <Card style={{ marginTop: S.md }}>
      <Field label={$t(K + 'news', 'Message to everyone who joined')} value={news} onChangeText={setNews} maxLength={300} multiline />
      <Btn small title={$t(K + 'send', 'Send')} disabled={busy || news.trim().length < 2} onPress={() => run(async () => { await post('update', { text: news.trim() }); setNews(''); }, $t(K + 'sent_news', 'Sent'))} /></Card> : null}
    {s.status === 'done' && s.my === 'accepted' ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{s.myRating ? $t(K + 'rated', 'Thanks for your feedback') : $t(K + 'rate', 'How was it?')}</Text>
      {s.myRating ? null : <><RateRing value={stars} onPick={setStars}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={String(n)} active={stars === n} onPress={() => setStars(n)} />)}</View></RateRing>
        <Field label={$t(K + 'feedback', 'Feedback for the host (optional)')} value={text} onChangeText={setText} maxLength={400} multiline />
        <Btn small title={$t(K + 'send', 'Send')} disabled={busy || !stars} onPress={() => run(() => post('feedback', { rating: stars, text: text.trim() }))} /></>}</Card> : null}
    {s.feedback ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'fb', 'Feedback')} · {s.feedback.average}/5 ({s.feedback.count})</Text>{s.feedback.texts.map((x, i) => <Text key={i} style={[T.body, { marginTop: 6 }]}>{x}</Text>)}</Card> : null}
    {!s.isHost ? <Btn small kind="ghost" title={$t(K + 'report', 'Report')} icon="flag" onPress={() => navigation.navigate('SpeakUp', { target: { type: 'session', id: s.id } })} style={{ marginTop: S.md }} /> : null}
  </Screen>{toast}</View>;
}

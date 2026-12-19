// My work (server: backend/app/employees.py, switch employees, OFF): for people who work for one of our brands. The full words stand before the yes; the yes can be taken back here at any time, also while the part is off.
// No salary is paid here: pay is what the brand typed. Nobody is compared with anybody.
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr } from '../lib/locale';
import { pickMedia } from '../lib/media';
import { paiseOf } from '../lib/chatToolRules';
import { dayOf, dayShort, daysFrom, timeOf } from '../lib/shopBookRules';
import { uploadTrustFile } from '../lib/trustUpload';
import { PhoneField, storedPhone, validPhone } from '../components/PhoneField';
import { canTakeBack, lastDay, monthWord, openDay, staysAfter, type Job, type Rec } from '../lib/workRules';
import { bold, failed, gap, head, useLoad, wrap } from './shop/bits';

const K = 'app.work.', e = encodeURIComponent, DAY = 86_400_000;
type Work = { on: boolean; words: string; version: string; noMoney: string; items: Job[] };
type Run = (f: () => Promise<unknown>, done?: string) => Promise<void>;
const title = () => $t(K + 'title', 'My work');
const stateWord = (s: Job['state']) => ({ invited: $t(K + 'invited', 'Asked'), working: $t(K + 'working', 'Working'), paused: $t(K + 'paused', 'Paused'), left: $t(K + 'left', 'Left'), taken_back: $t(K + 'taken', 'Yes taken back') })[s];
const answerWord = (r: Rec) => ({ open: $t(K + 'waits', 'Waiting for an answer'), yes: $t(K + 'yes', 'Yes'), no: $t(K + 'no', 'No'), done: $t(K + 'done', 'Done') })[r.state];

/** For the page of consents: shown only to somebody about whom something is kept, also while the part is off. */
export function WorkConsentRow({ navigation }: { navigation: any }) {
  const [n, setN] = useState(0); useEffect(() => { if (online()) call<Work>('GET', '/me/work').then(r => setN(r.items.length)).catch(() => {}); }, []);
  return n ? <Card style={{ marginBottom: 10 }}><Row icon="shield" title={title()} sub={$t(K + 'consent_sub', 'What your brand keeps about your work, and taking your yes back')} onPress={() => navigation.navigate('MyWork')} /></Card> : null;
}

export function MyWork() {
  const { d, state, load } = useLoad<Work>(() => call('GET', '/me/work'), []); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run: Run = async (f, done) => { if (busy) return; setBusy(true); try { await f(); if (done) show(done); await load(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title()} />
    {!d ? state : !d.items.length ? <LoadState empty={$t(K + 'none', 'Nobody has asked you to join a team.')} /> : <>{!d.on ? <Card style={{ marginBottom: S.md }}><Text style={T.body}>{$t(K + 'off', 'This part is closed now. You can still read what is kept, and take your yes back.')}</Text></Card> : null}
      {d.items.map(j => <One key={j.id} j={j} w={d} busy={busy} run={run} />)}</>}</Screen>{toast}</View>;
}

function One({ j, w, busy, run }: { j: Job; w: Work; busy: boolean; run: Run }) {
  const [read, setRead] = useState(false); const at = `/me/work/${e(j.id)}`; const now = Date.now(); const works = w.on && j.state === 'working', today = openDay(j.records, now);
  const of = (...k: Rec['kind'][]) => j.records.filter(r => k.includes(r.kind)); const stays = staysAfter(j.records);
  const back = async () => { if (await confirm({ title: $t(K + 'back_q', 'Take back your yes?'), message: `${w.words}\n\n${stays ? $t(K + 'back_stays', 'These stay for the accounts: {n}. Everything else is deleted now.').replace('{n}', String(stays)) : $t(K + 'back_all', 'Everything is deleted now.')}`, ok: $t(K + 'back', 'Take back my yes'), destructive: true })) run(() => call('POST', `${at}/take-back`), $t(K + 'back_done', 'Your yes is taken back.')); };
  return <View style={{ marginBottom: S.lg }}>
    <Card><Text style={T.h3} accessibilityRole="header">{j.brandName}</Text><Text style={T.body}>{[j.job, j.department, j.branch, j.place].filter(Boolean).join(' · ')}</Text><Text style={T.small}>{[stateWord(j.state), j.number, j.joined ? $t(K + 'since', 'Since {d}').replace('{d}', dayShort(j.joined)) : ''].filter(Boolean).join(' · ')}</Text>
      {j.state === 'invited' ? <><Text style={[T.body, gap]}>{w.words}</Text><Text style={[T.small, gap]}>{w.noMoney}</Text>{w.on ? <><ToggleRow label={$t(K + 'read', 'I have read this and I allow it')} value={read} onChange={setRead} />
        <View style={[wrap, gap]}><Btn title={$t(K + 'say_yes', 'Yes, I join')} disabled={busy || !read} onPress={() => run(() => call('POST', `${at}/yes`, { agree: true, version: w.version }))} /></View></> : null}<View style={gap}><Btn small kind="ghost" title={$t(K + 'say_no', 'No, thank you')} disabled={busy} onPress={() => run(() => call('POST', `${at}/no`))} /></View></> : null}
      {works ? <><Text style={[bold(), gap]}>{today?.in ? $t(K + 'came', 'You came at {t}').replace('{t}', timeOf(today.in)) : $t(K + 'not_here', 'You have not tapped in')}</Text><Btn title={today ? $t(K + 'go', 'I leave now') : $t(K + 'come', 'I am here')} disabled={busy} style={gap} onPress={() => run(() => call('POST', `${at}/tap`))} /><Text style={[T.small, gap]}>{$t(K + 'tap_note', 'Only the time is kept, never your place.')}</Text></> : null}
    </Card>
    {j.state === 'invited' ? null : <>
      <List t={$t(K + 'tasks', 'Tasks')} l={of('task')} row={r => <TaskRow key={r.id} r={r} open={works && r.state === 'open'} busy={busy} run={run} />} />
      <List t={$t(K + 'shifts', 'Shifts')} l={of('shift')} row={r => <Line key={r.id} a={`${dayShort(r.day)}${r.start ? `, ${r.start}${r.end ? ` – ${r.end}` : ''}` : ''}`} b={r.what} />} />
      {works ? <Ask at={at} busy={busy} run={run} /> : null}
      <List t={$t(K + 'asked', 'Leave and money spent')} l={of('leave', 'expense')} row={r => <Line key={r.id} a={r.kind === 'leave' ? `${dayShort(r.day)}${r.until && r.until !== r.day ? ` – ${dayShort(r.until)}` : r.halfDay ? `, ${$t(K + 'half', 'half a day')}` : ''}` : `${inr(r.amount ?? 0)}, ${dayShort(r.day)}`} b={[r.what, answerWord(r), r.answer].filter(Boolean).join(' · ')}
        right={works && r.state === 'open' ? <Btn small kind="ghost" title={$t(K + 'cancel', 'Take back')} disabled={busy} onPress={() => run(() => call('POST', `/me/work/records/${e(r.id)}/cancel`))} /> : null} />} />
      <List t={$t(K + 'notes', 'Notes to you')} l={of('note')} row={r => <Line key={r.id} a={r.what ?? ''} b={dayShort(r.day)} />} />
      <List t={$t(K + 'pay', 'Pay records')} note={w.noMoney} l={of('pay')} row={r => <Line key={r.id} a={`${monthWord(r.day)}: ${inr(r.total ?? 0)}`} b={[$t(K + 'pay_line', 'Basic {a}, extra {b}, less {c}').replace('{a}', inr(r.basic ?? 0)).replace('{b}', inr(r.extra ?? 0)).replace('{c}', inr(r.less ?? 0)), r.what].filter(Boolean).join(' · ')} />} />
      <List t={$t(K + 'days', 'Days')} l={of('day')} row={r => <Line key={r.id} a={dayShort(r.day)} b={`${r.in ? timeOf(r.in) : ''} – ${r.out ? timeOf(r.out) : '…'}`} />} />
      {w.on && (j.state === 'working' || j.state === 'paused') ? <Contact key={j.contact?.phone ?? ''} j={j} at={at} busy={busy} run={run} /> : null}
      {canTakeBack(j.state) ? <View style={{ marginTop: S.lg }}><Btn kind="danger" title={$t(K + 'back', 'Take back my yes')} disabled={busy} onPress={back} /></View> : null}</>}
  </View>;
}

/** Five first, the rest on a tap. */
function List({ t, l, row, note }: { t: string; l: Rec[]; row: (r: Rec) => React.ReactNode; note?: string }) {
  const [all, setAll] = useState(false); if (!l.length) return null;
  return <><Text style={head()} accessibilityRole="header">{t}</Text><Card>{note ? <Text style={[T.small, { marginBottom: S.sm }]}>{note}</Text> : null}{(all ? l : l.slice(0, 5)).map(row)}{l.length > 5 && !all ? <Btn small kind="ghost" title={$t(K + 'more', 'Show all {n}').replace('{n}', String(l.length))} onPress={() => setAll(true)} /> : null}</Card></>;
}
const Line = ({ a, b, right }: { a: string; b?: string; right?: React.ReactNode }) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingVertical: vsp(6) }}><View style={{ flex: 1 }}><Text style={T.body}>{a}</Text>{b ? <Text style={T.small}>{b}</Text> : null}</View>{right}</View>;

function TaskRow({ r, open, busy, run }: { r: Rec; open: boolean; busy: boolean; run: Run }) {
  const [now, setNow] = useState(false); const [text, setText] = useState('');
  return <View><Line a={r.what ?? ''} b={[dayShort(r.day), answerWord(r) === $t(K + 'waits', 'Waiting for an answer') ? $t(K + 'to_do', 'To do') : answerWord(r), r.report].filter(Boolean).join(' · ')} right={open && !now ? <Btn small title={$t(K + 'done', 'Done')} onPress={() => setNow(true)} /> : null} />
    {open && now ? <><Field label={$t(K + 'report', 'What did you do? (optional)')} value={text} maxLength={1000} multiline onChangeText={setText} /><Btn small title={$t(K + 'send', 'Send')} disabled={busy} onPress={() => run(() => call('POST', `/me/work/records/${e(r.id)}/done`, { report: text.trim() }))} /></> : null}</View>;
}

function Ask({ at, busy, run }: { at: string; busy: boolean; run: Run }) {
  const [kind, setKind] = useState<'leave' | 'expense' | null>(null); const today = dayOf(Date.now()); const [day, setDay] = useState(today); const [days, setDays] = useState('1'); const [half, setHalf] = useState(false); const [what, setWhat] = useState(''); const [rs, setRs] = useState(''); const [bill, setBill] = useState<string | null>(null); const vault = useSwitch('trustVault');
  const open = (k: typeof kind) => { setKind(kind === k ? null : k); setDay(today); setWhat(''); setRs(''); setBill(null); setDays('1'); setHalf(false); }; const n = Math.min(180, Math.max(1, Number(days) || 1)), amount = paiseOf(rs);
  const send = () => run(async () => { await call('POST', `${at}/ask`, kind === 'leave' ? { kind, day, until: lastDay(day, n), halfDay: half && n === 1, what: what.trim() } : { kind, day, what: what.trim(), amount, ...(bill ? { bill } : {}) }); setKind(null); }, $t(K + 'sent', 'Sent. You get an answer here.'));
  const photo = () => run(async () => { const a = await pickMedia('gallery', 'images'); if (a) setBill(await uploadTrustFile({ uri: a.uri, name: 'bill.jpg', mime: a.mime, size: a.size })); });
  const list = kind === 'leave' ? daysFrom(Date.now(), 30, []) : Array.from({ length: 14 }, (_, i) => dayOf(Date.now() - i * DAY));
  return <><View style={[wrap, { marginTop: S.lg }]}><Chip label={$t(K + 'ask_leave', 'Ask for leave')} active={kind === 'leave'} onPress={() => open('leave')} /><Chip label={$t(K + 'ask_money', 'I spent money')} active={kind === 'expense'} onPress={() => open('expense')} /></View>
    {kind ? <Card style={gap}><Text style={bold()}>{kind === 'leave' ? $t(K + 'first_day', 'First day') : $t(K + 'paid_day', 'The day you paid')}</Text><View style={[wrap, gap]}>{list.map(x => <Chip key={x} label={x === today ? $t(K + 'today', 'Today') : dayShort(x)} active={x === day} onPress={() => setDay(x)} />)}</View>
      {kind === 'leave' ? <><Field label={$t(K + 'how_many', 'How many days')} value={days} keyboardType="number-pad" maxLength={3} onChangeText={v => setDays(v.replace(/\D/g, ''))} style={gap} />{n === 1 ? <ToggleRow label={$t(K + 'only_half', 'Only half a day')} value={half} onChange={setHalf} /> : null}</> : <Field label={$t(K + 'amount', 'Amount in ₹')} value={rs} keyboardType="decimal-pad" maxLength={9} onChangeText={setRs} style={gap} />}
      <Field label={kind === 'leave' ? $t(K + 'why', 'Why') : $t(K + 'for_what', 'For what')} value={what} maxLength={300} multiline onChangeText={setWhat} />
      {kind === 'expense' && vault ? <Btn small kind="ghost" icon={bill ? 'check' : 'image'} title={bill ? $t(K + 'bill_ok', 'The bill is added') : $t(K + 'bill', 'Add a photo of the bill')} disabled={busy} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={photo} /> : null}
      <Btn title={$t(K + 'send', 'Send')} disabled={busy || what.trim().length < 3 || (kind === 'expense' && !amount)} onPress={send} /></Card> : null}</>;
}

function Contact({ j, at, busy, run }: { j: Job; at: string; busy: boolean; run: Run }) {
  const [v, setV] = useState({ name: j.contact?.name ?? '', phone: j.contact?.phone ?? '', how: j.contact?.how ?? '' });
  return <><Text style={head()} accessibilityRole="header">{$t(K + 'contact', 'Who to call in an emergency')}</Text><Card><Field label={$t(K + 'c_name', 'Name')} value={v.name} maxLength={80} onChangeText={name => setV({ ...v, name })} /><PhoneField label={$t(K + 'c_phone', 'Phone number')} value={v.phone} onChange={phone => setV({ ...v, phone })} /><Field label={$t(K + 'c_how', 'Who are they to you? (optional)')} value={v.how} maxLength={40} onChangeText={how => setV({ ...v, how })} />
    <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'c_note', 'Kept locked. Every time the team opens it, that is written down.')}</Text><Btn small title={$t(K + 'save', 'Save')} disabled={busy || v.name.trim().length < 2 || !validPhone(v.phone)} onPress={() => run(() => call('PUT', `${at}/contact`, { name: v.name.trim(), phone: storedPhone(v.phone), how: v.how.trim() }), $t(K + 'saved', 'Saved'))} /></Card></>;
}

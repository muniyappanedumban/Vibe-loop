// Message plans and the week of a business (features.bizMessagePlan, bizWeek; both OFF), and the customer's own list of businesses that may write (always reachable).
// Nothing goes out from a phone: a second person says yes, then the server sends to people who agreed, at their own quiet times not at all.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { When } from './Lift';
import { dayKeys, newId, nextHalf, waitsWord, type Item, type Plan, type Plans, type Week } from '../lib/businessPlans';
import { dateTime, date } from '../lib/locale';

const K = 'app.screens.BusinessPlans.';
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm }; const gap = { marginBottom: S.md };
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const when = (ms: number) => dateTime(new Date(ms), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const day = (ms: number) => date(new Date(ms), { weekday: 'long', day: 'numeric', month: 'short' });

function useThing<D>(on: boolean, path: string) {
  const { toast, show } = useToast(); const [d, setD] = useState<D | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const last = useRef(path); last.current = path;
  const load = useCallback(() => { setErr(null); if (on) call<D>('GET', path).then(x => { if (last.current === path) { setD(x); setErr(null); } }).catch(e => { if (last.current === path) setErr(failed(e)); }); }, [on, path]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const act = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); load(); } finally { setBusy(false); } };
  return { toast, show, d, setD, err, busy, load, act };
}
const Page = ({ title, sub, toast, children }: { title: string; sub?: string; toast?: React.ReactNode; children: React.ReactNode }) => <View style={{ flex: 1 }}><Screen><Header title={title} sub={sub} />{children}</Screen>{toast}</View>;
const off = () => <Text style={T.small}>{$t(K + 'off', 'This isn’t available right now.')}</Text>;
const stateWord = (s: string) => ({ draft: $t(K + 's_draft', 'Not sent for a yes'), asked: $t(K + 's_asked', 'Waits for a yes'), yes: $t(K + 's_yes', 'Has its yes'), sending: $t(K + 's_sending', 'Going out'), sent: $t(K + 's_sent', 'Sent'), stopped: $t(K + 's_stopped', 'Stopped'), refused: $t(K + 's_refused', 'Got a no'),
  pending: $t(K + 's_pending', 'Being checked'), approved: $t(K + 's_approved', 'Approved'), active: $t(K + 's_active', 'Running'), paused: $t(K + 's_paused', 'Paused'), changes: $t(K + 's_changes', 'Needs a change'), planned: $t(K + 's_planned', 'Planned'), waiting: $t(K + 's_pending', 'Being checked'), paying: $t(K + 's_paying', 'Not paid yet') } as Record<string, string>)[s] ?? s;

/** The business: one message to one of its lists. Write, see who gets it, try it, ask for a yes. */
export function MessagePlans({ navigation }: any) {
  const a = useSwitch('bizMessagePlan'); const b = useSwitch('bizBroadcast'); const on = a && b; const x = useThing<Plans>(on, '/me/message-plans'); const [open, setOpen] = useState<string | null>(null); const title = $t(K + 'plans', 'Message plan');
  if (!on) return <Page title={title}>{off()}</Page>;
  const { d } = x; if (open && d) return <One key={open} id={open} lists={d.lists} back={() => { setOpen(null); x.load(); }} />;
  return <Page title={title} sub={$t(K + 'plans_sub', 'Only people who agreed get it')} toast={x.toast}>
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : !d.lists.length ? <Card style={gap}><Text style={T.body}>{$t(K + 'no_list', 'First make a list of customers who agreed to your messages.')}</Text>
      <Btn small title={$t(K + 'make_list', 'Make a list')} onPress={() => navigation.navigate('BizBroadcasts')} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></Card> : <>
      <Btn title={$t(K + 'new', 'New message')} onPress={() => setOpen(newId())} style={gap} />
      {d.items.map(p => <Card key={p.id} style={gap}><Row title={p.name} sub={[stateWord(p.state), p.sentAt ? when(p.sentAt) : p.at ? when(p.at) : ''].filter(Boolean).join(' · ')} onPress={() => setOpen(p.id)} />
        {p.mayYes ? <Text style={T.small}>{$t(K + 'your_yes', 'Waits for your yes')}</Text> : null}</Card>)}
      <Text style={T.small}>{$t(K + 'rule', 'At most {a} message a week from you to one person, {b} from all businesses. Nothing goes out from {c} to {d} o’clock.').replace('{a}', String(d.rules.perWeek)).replace('{b}', String(d.rules.perWeekAll)).replace('{c}', String(d.rules.quietFrom)).replace('{d}', String(d.rules.quietTo))}</Text></>}
  </Page>;
}

function One({ id, lists, back }: { id: string; lists: Plans['lists']; back: () => void }) {
  const { toast, show } = useToast(); const [p, setP] = useState<Plan | null>(null); const [gone, setGone] = useState(false); const [edit, setEdit] = useState(false); const [busy, setBusy] = useState(false); const path = `/me/message-plans/${id}`;
  const [text, setText] = useState(''); const [list, setList] = useState(lists[0]?.id ?? ''); const [at, setAt] = useState<number | null>(null);
  const fill = (v: Plan) => { setP(v); setText(v.text); setList(v.list); setAt(v.at && v.at > Date.now() ? v.at : null); };
  useEffect(() => { let live = true; call<Plan>('GET', path).then(v => { if (live) fill(v); }).catch(() => { if (live) { setGone(true); setEdit(true); } }); return () => { live = false; }; }, [path]);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const step = (what: string, said?: string) => run(async () => { fill(await call<Plan>('POST', `${path}/${what}`, { seen: p?.seen ?? '' })); if (said) show(said); });
  const save = () => run(async () => { fill(await call<Plan>('PUT', path, { text: text.trim(), list, at })); setGone(false); setEdit(false); });
  const title = p?.name ?? $t(K + 'new', 'New message'); const w = p?.who;
  return <Page title={title} sub={p ? stateWord(p.state) : undefined} toast={toast}>
    <Btn small kind="ghost" title={$t(K + 'all', 'All messages')} onPress={back} style={{ alignSelf: 'flex-start', marginBottom: S.md }} />
    {!p && !gone ? <LoadState loading /> : edit ? <Card style={gap}>
      <Field label={$t(K + 'text', 'Your message')} value={text} onChangeText={setText} maxLength={1000} multiline />
      <Text style={T.small}>{$t(K + 'to', 'To')}</Text><View style={[wrap, gap]}>{lists.map(l => <Chip key={l.id} label={`${l.name} (${l.people})`} active={list === l.id} onPress={() => setList(l.id)} />)}</View>
      <ToggleRow label={$t(K + 'later', 'Choose a time (optional)')} value={at !== null} onChange={v => setAt(v ? nextHalf(Date.now()) : null)} />
      {at !== null ? <When at={at} set={setAt} /> : <Text style={[T.small, gap]}>{$t(K + 'at_once', 'It goes out right after the yes.')}</Text>}
      <View style={wrap}><Btn title={$t(K + 'save', 'Save')} disabled={busy || !text.trim() || !list} onPress={save} />{p ? <Btn kind="ghost" title={$t(K + 'cancel', 'Cancel')} disabled={busy} onPress={() => { fill(p); setEdit(false); }} /> : null}</View></Card> : p ? <>
      <Card style={gap}><Text style={T.body} selectable>{p.text}</Text><Text style={[T.small, { marginTop: S.sm }]}>{p.sentAt ? when(p.sentAt) : p.at ? when(p.at) : $t(K + 'at_once', 'It goes out right after the yes.')}</Text></Card>
      {w ? <Card style={gap}><Text style={T.h3} accessibilityRole="header">{$t(K + 'who', 'Who gets it')}</Text><Row title={$t(K + 'w_now', 'Get it')} right={<Text style={T.body}>{w.now}</Text>} /><Row title={$t(K + 'w_later', 'Their quiet time now: a little later')} right={<Text style={T.body}>{w.later}</Text>} />
        <Row title={$t(K + 'w_week', 'Had enough messages this week')} right={<Text style={T.body}>{w.week}</Text>} /><Row title={$t(K + 'w_no', 'Don’t want it, or can’t be reached')} right={<Text style={T.body}>{w.no}</Text>} /></Card> : null}
      {p.sent !== null ? <Card style={gap}><Row title={$t(K + 'sent_to', 'Sent to')} right={<Text style={T.body}>{p.sent}</Text>} /><Row title={$t(K + 'left', 'Left out')} right={<Text style={T.body}>{p.left}</Text>} /></Card> : null}
      {p.why ? <Card style={gap}><Text style={T.body}>{p.why}</Text></Card> : null}
      {p.state === 'asked' && !p.mayYes ? <Text style={[T.small, gap]}>{p.waitsFor === 'team' ? $t(K + 'wait_team', 'Somebody else of your team reads it and says yes.') : $t(K + 'wait_staff', 'LoopVib reads it and says yes.')}</Text> : null}
      <View style={wrap}>
        {p.mayYes ? <><Btn title={$t(K + 'yes', 'Yes, send it')} disabled={busy} onPress={() => step('yes')} /><Btn kind="ghost" title={$t(K + 'no', 'No')} disabled={busy} onPress={() => step('no')} /></> : null}
        {p.state === 'draft' ? <><Btn title={$t(K + 'ask', 'Ask for a yes')} disabled={busy || !w || (w.now === 0 && w.later === 0)} onPress={() => step('ask')} /><Btn kind="ghost" title={$t(K + 'try', 'Try it on me')} disabled={busy} onPress={() => step('try', $t(K + 'tried', 'Look in your notices. Only you got it.'))} />
          <Btn kind="ghost" title={$t(K + 'change', 'Change')} disabled={busy} onPress={() => setEdit(true)} /></> : null}
        {p.state === 'asked' || p.state === 'yes' || p.state === 'refused' ? <Btn kind="ghost" title={$t(K + 'back', 'Change it again')} disabled={busy} onPress={() => step('back')} /> : null}
        {p.state === 'yes' || p.state === 'sending' ? <Btn kind="danger" title={$t(K + 'stop', 'Stop it')} disabled={busy} onPress={() => step('stop')} /> : null}
        {p.state !== 'sending' ? <Btn kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={busy} onPress={() => run(async () => { await call('DELETE', path); back(); })} /> : null}</View></> : null}
  </Page>;
}

/** The customer: every business I said yes to. Quiet for a month, or no more. Open with every switch off: a no is always possible. */
export function BusinessMessages() {
  const x = useThing<{ items: { id: string; name: string; quietUntil: number | null }[]; perWeek: number; perWeekAll: number }>(true, '/me/business-messages'); const { d } = x;
  return <Page title={$t(K + 'mine', 'Messages from businesses')} sub={$t(K + 'mine_sub', 'Only those you said yes to')} toast={x.toast}>
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : !d.items.length ? <LoadState empty={$t(K + 'nobody', 'No business may send you messages.')} /> : d.items.map(b => <Card key={b.id} style={gap}><Text style={T.h3}>{b.name}</Text>
      <Text style={T.small}>{b.quietUntil ? $t(K + 'quiet_until', 'Quiet until {day}').replace('{day}', day(b.quietUntil)) : $t(K + 'may_write', 'May write to you')}</Text>
      <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={b.quietUntil ? $t(K + 'unmute', 'Hear from them again') : $t(K + 'mute', 'Quiet for a month')} disabled={x.busy} onPress={() => x.act(async () => { x.setD(await call('PUT', `/businesses/${b.id}/mute`, { on: !b.quietUntil })); })} />
        <Btn small kind="ghost" title={$t(K + 'no_more', 'No more messages')} disabled={x.busy} onPress={() => x.act(async () => { await call('PUT', `/businesses/${b.id}/broadcasts`, { on: false }); x.load(); })} /></View></Card>)}
  </Page>;
}

const KIND = (k: Item['kind']) => k === 'post' ? $t(K + 'k_post', 'Post') : k === 'ad' ? $t(K + 'k_ad', 'Ad') : k === 'message' ? $t(K + 'k_message', 'Message') : $t(K + 'k_banner', 'Banner');
/** One week: what goes out on which day, and who must still say yes. */
export function BusinessWeek({ navigation }: any) {
  const on = useSwitch('bizWeek'); const [from, setFrom] = useState<number | null>(null); const x = useThing<Week>(on, `/business/week${from ? `?from=${from}` : ''}`); const title = $t(K + 'week', 'My week');
  if (!on) return <Page title={title}>{off()}</Page>;
  const { d } = x; const days = d ? dayKeys(d) : [];
  return <Page title={title} sub={$t(K + 'week_sub', 'Posts, ads, messages and banners')} toast={x.toast}>
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : <>
      <View style={[wrap, gap, { alignItems: 'center' }]}><Btn small kind="ghost" title={$t(K + 'before', 'Week before')} onPress={() => setFrom(d.from - 1)} /><Btn small kind="ghost" title={$t(K + 'after', 'Next week')} onPress={() => setFrom(d.until)} /></View>
      {days.map(g => <Card key={g.at} style={gap}><Text style={T.h3} accessibilityRole="header">{day(g.at)}</Text>{g.festivals.map(f => <Text key={f.name} style={[T.small, { color: linkInk() }]}>{f.name}</Text>)}
        {g.items.length ? g.items.map(i => <Row key={i.kind + i.id} title={i.title || KIND(i.kind)} sub={[KIND(i.kind), stateWord(i.state), waitsWord(i.waits, { you: $t(K + 'n_you', 'you decide'), second: $t(K + 'n_second', 'a second person says yes'), staff: $t(K + 'n_staff', 'LoopVib says yes') })].filter(Boolean).join(' · ')} onPress={() => navigation.navigate(i.route, i.params)} />)
          : <Text style={T.small}>{$t(K + 'free', 'Nothing planned')}</Text>}</Card>)}</>}
  </Page>;
}

// Plan in one chat (ideas26 #4, chatPlan + rji, OFF): one line to RAJI in a group makes one plan. Only that line is read, never the chat. Nothing is booked here.
import { withParams } from '../components/RouteGuard';
import { arrows } from '../lib/rtlRules';
import { DayField } from '../components/DayField';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { num, date } from '../lib/locale';
import { withVault } from '../components/VaultGate';
import { SpeakToSearch } from '../components/SpeakToSearch';
import { NightOut } from '../components/engines/live27/roadChat';
import { Btn, Card, Field, Row, Tag } from '../components/UI';
import { S, T } from '../theme/tokens';
import { Head, line, Note, Page, Sure, useDo, useRead, wrap, type Who } from './kit';

const K = 'app.ideas.GroupPlan.';
type Plan = { v: number; title: string; to: string; start: string | null; when: string | null; people: number | null; by: Who; costs: { what: string; amount: number }[]; total: number; each: number | null; tasks: { id: string; text: string; done: boolean; who: Who }[]; yes: Who[]; waiting: Who[]; changes: { by: Who; note: string }[]; mine: { yes: boolean } | null; ready: boolean; mayEnd: boolean; /** free hours on that day, minutes (nightOut) */ free?: { who: Who; start: number; end: number; me: boolean }[] };
const rs = (n: number) => `₹${num(n)}`; const names = (l: Who[]) => l.map(x => x?.name).filter(Boolean).join(', ');

function GroupPlanScreen({ route, navigation }: any) {
  const cid = String(route?.params?.convId ?? ''); const path = `/conv/${encodeURIComponent(cid)}/plan`; const read = useRead<{ plan: Plan | null }>(cid ? path : null); const { run, busy, toast } = useDo(); const lift = useSwitch('lift');
  const [text, setText] = useState(''); const [edit, setEdit] = useState<{ title: string; when: string; start: string; to: string; people: string; costs: string; tasks: string } | null>(null); const [note, setNote] = useState<string | null>(null); const [sure, setSure] = useState(false); const p = read.d?.plan;
  const put = (m: 'POST' | 'PUT' | 'DELETE', sub: string, b?: object, then?: () => void) => run(() => call<{ plan: Plan | null }>(m, path + sub, b), undefined, x => { read.setD(x); then?.(); });
  const costsOf = (t: string) => t.split('\n').map(l => l.match(/^\s*(.+?)[\s:]+₹?\s*([\d,]+)\s*$/)).filter(Boolean).map(m => ({ what: m![1].slice(0, 40), amount: Number(m![2].replace(/,/g, '')) }));
  const open = () => p && setEdit({ title: p.title, when: p.when ?? '', start: p.start ?? '', to: p.to, people: String(p.people ?? ''), costs: p.costs.map(c => `${c.what} ${c.amount}`).join('\n'), tasks: p.tasks.map(t => t.text).join('\n') });
  const save = () => p && edit && put('PUT', '', { v: p.v, title: edit.title.trim(), to: edit.to.trim(), start: edit.start.trim() || null, when: /^\d{4}-\d{2}-\d{2}$/.test(edit.when) ? edit.when : null, people: Number(edit.people) || null, costs: costsOf(edit.costs), tasks: edit.tasks.split('\n').map(t => t.trim()).filter(Boolean).slice(0, 30).map(t => ({ id: p.tasks.find(x => x.text === t)?.id, text: t.slice(0, 80) })) }, () => setEdit(null));
  return <Page title={p?.title ?? $t(K + 'title', 'Plan together')} sub={p?.when ? date(Date.parse(p.when)) : undefined} read={read} toast={toast}>{!read.d ? null : !p ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'where', 'Where to?')}</Head>
      <Field label={$t(K + 'one_line', 'Tell RAJI in one line')} value={text} onChangeText={setText} maxLength={280} placeholder={$t(K + 'hint', 'Ooty on Saturday, 4 people, 2000 each')} />
      <View style={[wrap, { alignItems: 'center' }]}><Btn icon="spark" title={$t(K + 'make', 'Make the plan')} disabled={busy || text.trim().length < 3} onPress={() => put('POST', '', { text: `@RAJI plan ${text.trim()}` }, () => setText(''))} /><SpeakToSearch say={{ label: $t(K + 'say', 'Hold and say the plan'), max: 280 }} onWords={setText} /></View>
      <Note>{$t(K + 'only_line', 'RAJI reads only this line, never your chat. The whole group sees the plan.')}</Note></Card>
    : edit ? <Card style={{ gap: S.sm }}><Field label={$t(K + 'name', 'Name')} value={edit.title} maxLength={60} onChangeText={title => setEdit({ ...edit, title })} /><DayField label={$t(K + 'day_in', 'Day (DD-MM-YYYY)')} value={edit.when} onDay={when => setEdit({ ...edit, when })} />
        <Field label={$t(K + 'from', 'From')} value={edit.start} maxLength={60} onChangeText={start => setEdit({ ...edit, start })} /><Field label={$t(K + 'to', 'To')} value={edit.to} maxLength={60} onChangeText={to => setEdit({ ...edit, to })} /><Field label={$t(K + 'people', 'How many people')} value={edit.people} keyboardType="number-pad" maxLength={4} onChangeText={people => setEdit({ ...edit, people })} />
        <Field label={$t(K + 'costs', 'Costs for everybody, one on each line')} value={edit.costs} multiline placeholder={$t(K + 'costs_hint', 'Food 2000')} onChangeText={costs => setEdit({ ...edit, costs })} /><Field label={$t(K + 'tasks', 'Tasks, one on each line')} value={edit.tasks} multiline onChangeText={tasks => setEdit({ ...edit, tasks })} />
        <Note>{$t(K + 'asks_again', 'After a change everybody is asked again.')}</Note><View style={wrap}><Btn title={$t(K + 'save', 'Save')} disabled={busy || !edit.title.trim() || edit.to.trim().length < 2} onPress={save} /><Btn kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setEdit(null)} /></View></Card>
    : <><Card><Row icon="pin" title={arrows([p.start, p.to].filter(Boolean).join(' → '))} sub={p.when ? date(Date.parse(p.when)) : $t(K + 'no_day', 'No day yet')} />
          <Row icon="wallet" title={p.each ? $t(K + 'each', 'About {n} each').replace('{n}', rs(p.each)) : $t(K + 'no_costs', 'No costs yet')} sub={p.total ? $t(K + 'estimate', 'An estimate from what you wrote: {n} in all').replace('{n}', rs(p.total)) : undefined} />{p.costs.map((c, i) => <Note key={i}>{c.what}: {rs(c.amount)}</Note>)}</Card>
        {p.free ? <Card><NightOut cid={cid} plan={p as any} members={new Set([...p.yes, ...p.waiting, ...p.changes.map(x => x.by)].map(x => x?.id)).size} busy={busy} onPlan={read.setD} put={b => put('PUT', '', b)} /></Card> : null}
        <Card style={{ gap: S.xs }}><Head>{$t(K + 'who_does', 'Who does what')}</Head>{p.tasks.map(t => <Row key={t.id} icon={t.done ? 'check' : 'clock'} title={t.text} sub={t.who?.name ?? $t(K + 'nobody', 'Nobody yet')} right={<View style={line}>{!t.who ? <Btn small kind="ghost" title={$t(K + 'take', 'I do it')} disabled={busy} onPress={() => put('PUT', `/tasks/${t.id}`, { mine: true })} /> : <Btn small kind="ghost" title={t.done ? $t(K + 'undo', 'Not done') : $t(K + 'done', 'Done')} disabled={busy} onPress={() => put('PUT', `/tasks/${t.id}`, { done: !t.done })} />}</View>} />)}</Card>
        <Card style={{ gap: S.sm }}>{p.ready ? <Tag label={$t(K + 'ready', 'Everybody agreed')} /> : null}{p.yes.length ? <Note>{$t(K + 'said_yes', 'Agreed: {n}').replace('{n}', names(p.yes))}</Note> : null}{p.waiting.length ? <Note>{$t(K + 'wait', 'Not answered yet: {n}').replace('{n}', names(p.waiting))}</Note> : null}
          {p.changes.map((c, i) => <Text key={i} style={T.body}>{$t(K + 'wants', '{name} wants a change').replace('{name}', c.by?.name ?? '')}{c.note ? `: ${c.note}` : ''}</Text>)}
          {note !== null ? <><Field label={$t(K + 'what_change', 'What should change?')} value={note} maxLength={160} onChangeText={setNote} /><Btn small title={$t(K + 'send', 'Send')} disabled={busy} onPress={() => put('PUT', '/agree', { v: p.v, yes: false, note: note.trim() }, () => setNote(null))} /></> : <View style={wrap}>{p.mine?.yes ? null : <Btn title={$t(K + 'agree', 'I agree')} disabled={busy} onPress={() => put('PUT', '/agree', { v: p.v, yes: true })} />}<Btn kind="ghost" title={$t(K + 'change', 'I want a change')} onPress={() => setNote('')} /></View>}
          <Note>{$t(K + 'nothing', 'Nothing is booked or paid here.')}</Note></Card>
        {p.ready && lift ? <Btn icon="motion" title={$t(K + 'lift', 'Find seats in Lift')} onPress={() => navigation.navigate('LiftGo')} /> : null}
        <View style={wrap}><Btn small kind="ghost" title={$t(K + 'edit', 'Edit the plan')} onPress={open} />{p.mayEnd ? <Btn small kind="ghost" title={$t(K + 'end', 'End the plan')} onPress={() => setSure(true)} /> : null}</View>
        {sure ? <Sure words={$t(K + 'end_sure', 'End this plan for the whole group?')} yes={$t(K + 'end', 'End the plan')} busy={busy} onNo={() => setSure(false)} onYes={() => put('DELETE', '', undefined, () => setSure(false))} /> : null}</>}</Page>;
}
export const GroupPlan = withVault('GroupPlan', withParams(GroupPlanScreen, ['convId'], 'Plan together'));

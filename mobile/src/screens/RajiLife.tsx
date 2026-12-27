// RAJI life helpers (owner's yes 21 Dec; backend raji_life.py, every switch OFF): errands, packing list, gift ideas, day card, habit coach.
// RAJI only suggests; nothing is bought, sent or saved from here.
import { inkOn } from '../lib/contrast';
import { date } from '../lib/locale';
import { t as $t, useSwitch } from '../lib/config';
import React, { useState } from 'react';
import { Share, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Row, Screen } from '../components/UI';
import { call } from '../lib/api';
import { notify } from '../lib/dialog';
import { SpeakToSearch } from '../components/SpeakToSearch';
import { useSession } from '../lib/api';
import { saveMyDayList, useMyDayList } from '../lib/myDayStore';
import { fillFor, type Saved } from '../lib/formFill';
import { Step } from './rjiKit';

const K = 'app.screens.RajiLife.'; const gap = { marginBottom: S.md } as const; const wrap = { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginTop: S.sm } as const;
const KEYS = ['rajiErrands', 'rajiPacker', 'rajiGifts', 'rajiRecap', 'rajiCoach', 'rajiBillDue', 'rajiFamily', 'rajiFormFill'] as const;

export function RajiLifeEntry({ navigation }: any) {
  const on = KEYS.map(k => useSwitch(k)).some(Boolean); // eslint-disable-line react-hooks/rules-of-hooks
  return on ? <Row icon="spark" title={$t(K + 'entry', 'RAJI for your day')} sub={$t(K + 'entry_s', 'Errands, packing, gifts, day card, habits')} onPress={() => navigation.navigate('RajiLife')} /> : null;
}

export function RajiLife({ navigation }: any) {
  const [e, p, g, r, c, bd, fm, ff] = KEYS.map(k => useSwitch(k)); // eslint-disable-line react-hooks/rules-of-hooks
  return <Screen><Header title={$t(K + 'title', 'RAJI for your day')} />
    {e ? <Errands toTasks={() => navigation.navigate('RjiTasks')} /> : null}{p ? <Packer /> : null}{g ? <Gifts open={(id: string) => navigation.navigate('ShopProduct', { id })} /> : null}{r ? <Recap /> : null}{c ? <Coach /> : null}{bd ? <BillsDue /> : null}{fm ? <Family /> : null}{ff ? <FormFill /> : null}
  </Screen>;
}

function useAsk<R>() {
  const [res, setRes] = useState<R | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const ask = (path: string, body: any) => { setBusy(true); setErr(''); call<R>('POST', path, body).then(setRes).catch(x => setErr(x?.message ?? $t(K + 'fail', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  return { res, err, busy, ask };
}
const Err = ({ m }: { m: string }) => m ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{m}</Text> : null;

function Errands({ toTasks }: { toTasks: () => void }) {
  const [text, setText] = useState(''); const a = useAsk<{ steps: { n: number; text: string }[]; say: string }>();
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'errands', 'Errands in order')}</Text>
    <Field label={$t(K + 'errands_q', 'What do you need to do?')} value={text} onChangeText={setText} multiline />
    <SpeakToSearch say={{ label: $t(K + 'speak', 'Say it'), max: 1200 }} onWords={w => setText(x => (x ? x + ', ' : '') + w)} />
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'make_steps', 'Make steps')} disabled={a.busy || text.trim().length < 2} onPress={() => a.ask('/rji/life/errands', { text })} />
    {a.res ? <><Text style={[T.small, { marginTop: S.sm }]}>{a.res.say}</Text>{a.res.steps.map(s => <Step key={s.n} n={s.n} title={s.text} plain={<Text style={T.body}>{s.n}. {s.text}</Text>} />)}
      {a.res.steps.length ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'to_tasks', 'Open my task list')} onPress={toTasks} /> : null}</> : null}<Err m={a.err} /></Card>;
}

function Packer() {
  const [place, setPlace] = useState('city'); const [days, setDays] = useState('2'); const [weather, setW] = useState<string[]>([]); const [who, setWho] = useState<string[]>([]);
  const a = useAsk<{ bags: Record<string, string[]> }>(); const flip = (l: string[], v: string) => l.includes(v) ? l.filter(x => x !== v) : [...l, v];
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'pack', 'Trip packing list')}</Text>
    <View style={wrap}>{['beach', 'hills', 'temple', 'city', 'work'].map(x => <Chip key={x} label={$t(K + 'pl_' + x, x)} active={place === x} onPress={() => setPlace(x)} />)}</View>
    <View style={wrap}>{['rain', 'cold', 'hot'].map(x => <Chip key={x} label={$t(K + 'w_' + x, x)} active={weather.includes(x)} onPress={() => setW(flip(weather, x))} />)}{['kids', 'baby', 'elders', 'pet'].map(x => <Chip key={x} label={$t(K + 'who_' + x, x)} active={who.includes(x)} onPress={() => setWho(flip(who, x))} />)}</View>
    <Field label={$t(K + 'days', 'Days')} value={days} onChangeText={setDays} keyboardType="number-pad" />
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'make_list', 'Make the list')} disabled={a.busy} onPress={() => a.ask('/rji/life/pack', { place, days: Math.max(1, Math.min(60, +days || 1)), weather, who })} />
    {a.res ? Object.entries(a.res.bags).map(([g, l]) => <View key={g} style={{ marginTop: S.sm }}><Text style={T.body}>{g}</Text>{l.map(i => <Text key={i} style={T.small}>• {i}</Text>)}</View>) : null}
    {a.res ? <Btn small kind="ghost" icon="send" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'share', 'Share')} onPress={() => Share.share({ message: Object.entries(a.res!.bags).map(([g, l]) => `${g}\n${l.map(i => '- ' + i).join('\n')}`).join('\n\n') }).catch(() => {})} /> : null}<Err m={a.err} /></Card>;
}

function Gifts({ open }: { open: (id: string) => void }) {
  const [likes, setLikes] = useState(''); const [budget, setBudget] = useState('');
  const a = useAsk<{ gifts: { for: string; why: string; product: { id: string; name?: string; title?: string } }[]; say: string }>();
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'gifts', 'Gift ideas')}</Text>
    <Field label={$t(K + 'likes', 'What do they like? (comma between)')} value={likes} onChangeText={setLikes} />
    <Field label={$t(K + 'budget', 'Budget in ₹')} value={budget} onChangeText={setBudget} keyboardType="number-pad" />
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'find', 'Find gifts')} disabled={a.busy || !likes.trim() || !(+budget >= 1)} onPress={() => a.ask('/rji/life/gifts', { likes: likes.split(',').map(x => x.trim()).filter(Boolean).slice(0, 5), budget: Math.round(+budget * 100) })} />
    {a.res ? <><Text style={[T.small, { marginTop: S.sm }]}>{a.res.say}</Text>{a.res.gifts.map(x => <Row key={x.product.id} icon="gift" title={x.product.name ?? x.product.title ?? ''} sub={x.why} onPress={() => open(x.product.id)} />)}</> : null}<Err m={a.err} /></Card>;
}

function Recap() {
  const [steps, setSteps] = useState(''); const [tasks, setTasks] = useState(''); const [water, setWater] = useState(''); const a = useAsk<{ lines: string[] }>();
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'recap', 'My day card')}</Text>
    <Field label={$t(K + 'steps', 'Steps')} value={steps} onChangeText={setSteps} keyboardType="number-pad" />
    <Field label={$t(K + 'tasks', 'Tasks done')} value={tasks} onChangeText={setTasks} keyboardType="number-pad" />
    <Field label={$t(K + 'water', 'Glasses of water')} value={water} onChangeText={setWater} keyboardType="number-pad" />
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'make_card', 'Make my card')} disabled={a.busy} onPress={() => a.ask('/rji/life/recap', { steps: +steps || 0, tasks: +tasks || 0, water: Math.min(40, +water || 0) })} />
    {a.res ? <View style={{ marginTop: S.sm, padding: S.md, borderRadius: 16, backgroundColor: C.violet }}>{a.res.lines.map(l => <Text key={l} style={[T.body, { color: inkOn(C.violet) }]}>{l}</Text>)}</View> : null}
    {a.res ? <Btn small kind="ghost" icon="send" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'share', 'Share')} onPress={() => Share.share({ message: a.res!.lines.join('\n') }).catch(() => {})} /> : null}<Err m={a.err} /></Card>;
}

function Coach() {
  const [rows, setRows] = useState<{ name: string; days: string }[]>([{ name: '', days: '' }]); const a = useAsk<{ tip: string }>();
  const ok = rows.filter(r => r.name.trim());
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'coach', 'Habit coach')}</Text><Text style={T.small}>{$t(K + 'coach_s', 'Days done in the last 7, for each habit.')}</Text>
    {rows.map((r, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}><View style={{ flex: 2 }}><Field label={$t(K + 'habit', 'Habit')} value={r.name} onChangeText={v => setRows(rows.map((x, j) => j === i ? { ...x, name: v } : x))} /></View>
      <View style={{ flex: 1 }}><Field label={$t(K + 'days7', 'Days')} value={r.days} keyboardType="number-pad" onChangeText={v => setRows(rows.map((x, j) => j === i ? { ...x, days: v } : x))} /></View></View>)}
    <View style={wrap}><Btn small kind="ghost" title={$t(K + 'add', 'Add a habit')} disabled={rows.length >= 20} onPress={() => setRows([...rows, { name: '', days: '' }])} />
      <Btn small title={$t(K + 'ask', 'Ask RAJI')} disabled={a.busy || !ok.length} onPress={() => a.ask('/rji/life/coach', { habits: Object.fromEntries(ok.map(r => [r.name.trim(), Math.max(0, Math.min(7, +r.days || 0))])) })} /></View>
    {a.res ? <Text style={[T.body, { marginTop: S.sm }]}>{a.res.tip}</Text> : null}<Err m={a.err} /></Card>;
}

function BillsDue() {
  const [d, setD] = useState<{ due: { what: string; about: number; times: number }[]; note: string } | null>(null);
  React.useEffect(() => { call<any>('GET', '/raji/bills/due').then(setD).catch(() => setD(null)); }, []);
  if (!d) return null;
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'bills', 'Bills coming up')}</Text>
    {d.due.length ? d.due.map(x => <Row key={x.what} icon="calendar" title={x.what.replace(/\b\w/g, c => c.toUpperCase())} sub={$t(K + 'about', 'About {d}').replace('{d}', date(x.about, { day: 'numeric', month: 'short' }))} />)
      : <Text style={T.small}>{$t(K + 'bills_none', 'No monthly bill found in your payments yet.')}</Text>}
    <Text style={[T.tiny, { marginTop: S.sm }]}>{d.note}</Text></Card>;
}

function Family() {
  const me = useSession(s => s.activeId); const [owner, setOwner] = useState<string | null>(null); const [inv, setInv] = useState<{ owner: string; role: string; ok: boolean }[]>([]);
  const [d, setD] = useState<{ role: string; items: { id: string; text: string; done: boolean }[] } | null>(null); const [text, setText] = useState(''); const [uid, setUid] = useState('');
  const load = (o: string) => { setOwner(o); call<any>('GET', `/rji/family/${o}/items`).then(setD).catch(() => setD(null)); };
  React.useEffect(() => { if (me) load(me); call<any>('GET', '/rji/family/invites').then(r => setInv(r.families)).catch(() => {}); }, [me]);
  const failed = (e: any) => notify($t(K + 'family_fail', 'That did not go through'), String(e?.message || ''));
  const can = d?.role === 'owner' || d?.role === 'add';
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'family', 'Family list')}</Text>
    {inv.length ? <View style={wrap}>{me ? <Chip label={$t(K + 'mine', 'My list')} active={owner === me} onPress={() => load(me)} /> : null}{inv.map(f => f.ok ? <Chip key={f.owner} label={$t(K + 'family_of', 'Family list')} active={owner === f.owner} onPress={() => load(f.owner)} />
      : <Btn key={f.owner} small title={$t(K + 'join', 'Join a family list')} onPress={() => call('POST', `/rji/family/${f.owner}/answer`, { ok: true }).then(() => load(f.owner)).catch(failed)} />)}</View> : null}
    {d && !d.items.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'family_empty', 'Nothing on this list yet.')}</Text> : null}
    {d?.items.map(it => <Row key={it.id} icon={it.done ? 'check' : 'layers'} title={it.text} onPress={can ? () => call<any>('POST', `/rji/family/${owner}/items/${it.id}/done`).then(r => setD({ ...d, items: r.items })).catch(failed) : undefined} />)}
    {can ? <><Field label={$t(K + 'add_item', 'Add to the list')} value={text} onChangeText={setText} /><Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'add_one', 'Add')} disabled={!text.trim()} onPress={() => call<any>('POST', `/rji/family/${owner}/items`, { text }).then(r => { setD({ ...d!, items: r.items }); setText(''); }).catch(failed)} /></> : null}
    {owner && owner !== me ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'leave', 'Leave this list')} onPress={() => call('POST', `/rji/family/${owner}/answer`, { ok: false }).then(() => me && load(me)).catch(failed)} /> : null}
    {d?.role === 'owner' ? <><Field label={$t(K + 'member', 'Add a member (their LoopVib ID)')} value={uid} onChangeText={setUid} />
      <Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t(K + 'invite', 'Invite to add')} disabled={uid.trim().length < 3} onPress={() => call<any>('GET', `/rji/family/${me}/items`).then(r => call('PUT', '/rji/family', { members: [...Object.entries(r.members ?? {}).map(([k, m]: any) => ({ uid: k, role: m.role })), { uid: uid.trim(), role: 'add' }] })).then(() => setUid('')).catch(failed)} /></> : null}
  </Card>;
}

const FIELDS: [keyof Saved, string][] = [['name', 'Full name'], ['father', "Father's or husband's name"], ['dob', 'Date of birth'], ['phone', 'Mobile number'], ['email', 'Email'], ['address', 'Address'], ['pin', 'PIN code'], ['city', 'City'], ['state', 'State']];
function FormFill() {
  const saved = useMyDayList<Saved>('formfill', {}).value; const [edit, setEdit] = useState<Saved | null>(null); const [labels, setLabels] = useState(''); const [copied, setCopied] = useState('');
  const out = fillFor(labels, saved);
  const copy = (v: string) => { require('expo-clipboard').setStringAsync(v).then(() => setCopied(v)).catch(() => {}); };
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'form', 'Form filler')}</Text><Text style={T.small}>{$t(K + 'form_s', 'Your details stay on this phone. Paste the form\'s questions; tap an answer to copy it. Nothing is sent.')}</Text>
    {edit ? <>{FIELDS.map(([k, l]) => <Field key={k} label={$t(K + 'f_' + k, l)} value={edit[k] ?? ''} onChangeText={v => setEdit({ ...edit, [k]: v })} />)}
      <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save on this phone')} onPress={() => saveMyDayList('formfill', edit).then(() => setEdit(null))} /></>
      : <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'my_details', 'My details')} onPress={() => setEdit({ ...saved })} />}
    <Field label={$t(K + 'questions', 'The form\'s questions')} value={labels} onChangeText={setLabels} multiline />
    {out.map(o => <Row key={o.label} title={o.label} sub={o.value ?? $t(K + 'not_saved', 'Not in your details')} onPress={o.value ? () => copy(o.value!) : undefined} />)}
    {copied ? <Text accessibilityLiveRegion="polite" style={T.tiny}>{$t(K + 'copied', 'Copied')}</Text> : null}</Card>;
}

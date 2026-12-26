// RAJI's plans, "is it one of these", marks, several languages and find the fault (page 99, 26 Dec; backend raji_topics.py, raji_plans.py, rji_assist.py, raji_why.py). Every switch OFF.
// RAJI does one step for one tap. A post goes out only after "Yes" under exactly the words shown.
import React, { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { Btn, Chip, Field, LoadState, Row } from '../components/UI';
import { Card, Text, Step, Head } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { openRoute } from '../lib/guard';
import { t as $t, useConfig } from '../lib/config';
import { changes, joined, moved, pickSome, type Mark } from '../lib/textMarks';

const F = (x: any) => x.cfg.features as any;
type Look = { accent: string; ink: string; soft: string };
type Kit = { f: any; k: Look; busy: boolean; run: (p: Promise<unknown>) => void; show: (m: string) => void };
type Step = { id: string; state: string; name: string; line: string; do: 'page' | 'write' | 'check' | 'time' | 'post'; on: boolean; asks: boolean; open?: string };
type Plan = { id: string; wish: string; topic: string; state: string; text: string | null; steps: Step[]; now: string | null; name: string; helper: string; finished: boolean; note?: string | null; publishAt?: number | null; audience: 'public' | 'circle' | 'quiet'; whenWords: string; whoWords: string };
type Plans = { items: Plan[]; topics: Record<string, string>; steps: Record<string, { name: string; line: string }>; runs: boolean };
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8, marginVertical: 8 };
const H = ({ k, t }: { k: Look; t: string }) => <Head soft={k.soft}>{t}</Head>;

// ---------------------------------------------------------------- plans
export function RajiPlans({ kit, start }: { kit: Kit; start?: { wish?: string; topic?: string } }) {
  const { k, busy, run, show } = kit; const { d, setD, err, load } = useGet<Plans>('/raji/plans');
  const [wish, setWish] = useState(typeof start?.wish === 'string' ? start.wish : ''); const [need, setNeed] = useState<string[] | null>(null); const [open, setOpen] = useState<string | null>(null);
  const put = (p: Plan) => setD(x => x && { ...x, items: x.items.some(i => i.id === p.id) ? x.items.map(i => (i.id === p.id ? p : i)) : [p, ...x.items] });
  const make = (topic?: string) => run(call<Plan & { need?: string; near?: string[] }>('POST', '/raji/plans', { text: wish.trim(), ...(topic ? { topic } : {}) }).then(r => { if (r.need) { setNeed(r.near ?? []); return; } setNeed(null); setWish(''); put(r); setOpen(r.id); }));
  return <>
    <Card><H k={k} t={$t('app.screens.RajiMind.plan_h', 'SAY WHAT YOU WANT. RAJI MAKES THE STEPS')} />
      <Field label={$t('app.screens.RajiMind.wish', 'For example: a poster for our Pongal sale')} value={wish} onChangeText={v => { setWish(v); setNeed(null); }} maxLength={300} />
      {need ? <><Text style={[T.small, { color: k.ink, marginTop: S.sm }]}>{$t('app.screens.RajiMind.which', 'Which one is it?')}</Text>
        <View style={wrap}>{need.map(n => <Chip key={n} label={d?.topics[n] ?? n} color={k.accent} onPress={() => make(n)} />)}</View></>
        : <Btn title={$t('app.screens.RajiMind.make', 'Make the steps')} disabled={busy || wish.trim().length < 3} onPress={() => make(d && start?.topic && start.topic in d.topics && wish === start.wish ? start.topic : undefined)} />}
      <Text style={[T.tiny, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RajiMind.plan_note', 'A list only. Nothing happens until you tap.')}</Text></Card>
    {err || !d ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
    {d && !d.items.length ? <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RajiMind.none', 'No plans yet.')}</Text> : null}
    {d?.items.map(p => open === p.id ? <OnePlan key={p.id} p={p} kit={kit} all={d.steps} runs={d.runs} put={put} close={() => setOpen(null)}
      drop={() => run(call('DELETE', `/raji/plans/${p.id}`).then(() => { setD(x => x && { ...x, items: x.items.filter(i => i.id !== p.id) }); show($t('app.screens.RajiMind.removed', 'Plan removed')); }))} />
      : <Card key={p.id}><Row title={p.wish} sub={`${p.name} · ${p.finished ? $t('app.screens.RajiMind.finished', 'Finished') : `${p.steps.filter(s => s.state === 'done').length}/${p.steps.length}`}`} onPress={() => setOpen(p.id)} /></Card>)}
  </>;
}

const stateWord = (s: string) => s === 'done' ? $t('app.screens.RajiMind.s_done', 'Done') : s === 'skipped' ? $t('app.screens.RajiMind.s_skipped', 'Skipped') : s === 'waiting' ? $t('app.screens.RajiMind.s_waiting', 'Waits for you') : s === 'posting' ? $t('app.screens.RajiMind.s_posting', 'Posting') : s === 'unclear' ? $t('app.screens.RajiMind.s_unclear', 'Please check') : '';

function OnePlan({ p, kit, all, runs, put, close, drop }: { p: Plan; kit: Kit; all: Plans['steps']; runs: boolean; put: (p: Plan) => void; close: () => void; drop: () => void }) {
  const { k, busy, run } = kit; const [edit, setEdit] = useState(false); const [ids, setIds] = useState<string[]>([]); const [text, setText] = useState(p.text ?? ''); const [when, setWhen] = useState(''); const [who, setWho] = useState(p.audience ?? 'public');
  useEffect(() => { setText(p.text ?? ''); }, [p.text]);
  const url = `/raji/plans/${p.id}`, now = p.steps.find(s => s.id === p.now) ?? null, done = (id: string) => p.steps.some(s => s.id === id && s.state === 'done');
  const next = (b: object = {}) => run(call<Plan>('POST', `${url}/next`, b, 60000).then(put));
  const whoName = (a: string) => a === 'public' ? $t('app.screens.RajiMind.w_public', 'Everybody') : a === 'circle' ? $t('app.screens.RajiMind.w_circle', 'My circle') : $t('app.screens.RajiMind.w_quiet', 'Only me');
  const words = !!now && (now.do === 'check' || now.do === 'post') || !!p.text;
  return <Card>
    <Row title={p.wish} sub={`${p.name} · ${p.helper}`} onPress={close} />
    {edit ? <>{ids.map((id, i) => <View key={id} style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6, marginTop: 8 }}><Text style={[T.small, { color: k.ink, flexGrow: 1 }]}>{i + 1}. {all[id]?.name ?? id}</Text>
      <Btn small kind="ghost" title={$t('app.screens.RajiMind.up', 'Up')} disabled={i === 0} onPress={() => setIds(x => moved(x, i, -1))} /><Btn small kind="ghost" title={$t('app.screens.RajiMind.down', 'Down')} disabled={i === ids.length - 1} onPress={() => setIds(x => moved(x, i, 1))} />
      {done(id) ? null : <Btn small kind="ghost" title={$t('app.screens.RajiMind.take', 'Take away')} disabled={ids.length < 2} onPress={() => setIds(x => x.filter(y => y !== id))} />}</View>)}
      <H k={k} t={$t('app.screens.RajiMind.add_h', 'ADD A STEP')} />
      <View style={wrap}>{Object.keys(all).filter(id => !ids.includes(id)).map(id => <Chip key={id} label={all[id].name} onPress={() => setIds(x => (x.length < 12 ? [...x, id] : x))} />)}</View>
      <View style={wrap}><Btn small title={$t('app.screens.RajiMind.save', 'Save the steps')} disabled={busy} onPress={() => run(call<Plan>('PUT', url, { steps: ids }).then(r => { put(r); setEdit(false); }))} /><Btn small kind="ghost" title={$t('app.screens.RajiMind.cancel', 'Cancel')} onPress={() => setEdit(false)} /></View></>
      : <>{p.steps.map((s, i) => <Step key={s.id} n={i + 1} title={`${s.name}${stateWord(s.state) ? ` · ${stateWord(s.state)}` : ''}`} now={s.id === p.now} dim={!s.on && s.state !== 'done'}
        sub={`${s.on ? s.line : $t('app.screens.RajiMind.closed', 'Not open yet')}${s.asks ? ` · ${$t('app.screens.RajiMind.asks', 'RAJI asks you first')}` : ''}`} plain={<View style={{ marginTop: 10, opacity: s.on || s.state === 'done' ? 1 : 0.6 }}>
        <Text style={[T.small, { color: s.id === p.now ? k.accent : k.ink, fontWeight: '700' }]}>{i + 1}. {s.name}{stateWord(s.state) ? ` · ${stateWord(s.state)}` : ''}</Text>
        <Text style={[T.tiny, { color: k.soft }]}>{s.on ? s.line : $t('app.screens.RajiMind.closed', 'Not open yet')}{s.asks ? ` · ${$t('app.screens.RajiMind.asks', 'RAJI asks you first')}` : ''}</Text></View>} />)}
        {words ? <Field label={$t('app.screens.RajiMind.words', 'The words')} value={text} onChangeText={setText} multiline maxLength={4000} /> : null}
        {runs && now?.on && now.do === 'time' && !p.finished ? <><Field label={$t('app.screens.RajiMind.when', 'When? For example: tomorrow 6 pm. Empty means now')} value={when} onChangeText={setWhen} maxLength={60} />
          <View style={wrap}>{(['public', 'circle', 'quiet'] as const).map(a => <Chip key={a} label={whoName(a)} active={who === a} color={k.accent} onPress={() => setWho(a)} />)}</View></> : null}
        {runs && now && (now.do === 'post' || now.state === 'unclear') ? <Text style={[T.small, { color: k.ink, marginTop: S.sm }]}>{p.whenWords} · {p.whoWords}</Text> : null}
        {p.note ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: k.ink, marginTop: S.sm }]}>{p.note}</Text> : null}
        {p.finished ? <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RajiMind.all_done', 'Every step is done.')}</Text>
          : runs && now ? <View style={wrap}>
            {now.open ? <Btn small title={$t('app.screens.RajiMind.open', 'Open the page')} onPress={() => openRoute(now.open!)} /> : null}
            {!now.on ? null : now.do === 'page' ? <Btn small kind="ghost" title={$t('app.screens.RajiMind.did', 'Done')} disabled={busy} onPress={() => next({ done: true })} />
              : now.do === 'time' ? <Btn small title={$t('app.screens.RajiMind.keep_time', 'Keep this time and these people')} disabled={busy} onPress={() => next({ when: when.trim() || 'now', audience: who })} />
              : now.do === 'post' || now.state === 'unclear' ? <Btn small title={$t('app.screens.RajiMind.yes_post', 'Yes, post these words')} disabled={busy || !text.trim()} onPress={() => next({ yes: true, text: text.trim(), publishAt: p.publishAt ?? null, audience: p.audience })} />
                : <Btn small title={now.do === 'write' ? $t('app.screens.RajiMind.draft', 'Write a draft') : $t('app.screens.RajiMind.check', 'Check the words')} disabled={busy} onPress={() => next(now.do === 'check' ? { text: text.trim() } : {})} />}
            <Btn small kind="ghost" title={$t('app.screens.RajiMind.skip', 'Skip')} disabled={busy} onPress={() => next({ skip: true })} />
            {p.state === 'running' ? <Btn small kind="ghost" title={$t('app.screens.RajiMind.stop', 'Stop here')} disabled={busy} onPress={() => run(call<Plan>('POST', `${url}/stop`).then(r => { put(r); close(); }))} /> : null}</View>
            : now?.open ? <View style={wrap}><Btn small title={$t('app.screens.RajiMind.open', 'Open the page')} onPress={() => openRoute(now.open!)} /></View> : null}
        <View style={wrap}>{p.finished ? null : <Btn small kind="ghost" title={$t('app.screens.RajiMind.change', 'Change the steps')} onPress={() => { setIds(p.steps.map(s => s.id)); setEdit(true); }} />}<Btn small kind="ghost" title={$t('app.screens.RajiMind.remove', 'Remove the plan')} disabled={busy} onPress={drop} /></View></>}
  </Card>;
}

// ---------------------------------------------------------------- sentences given with a yes
type Lines = { on: boolean; would?: string; items: { text: string; topic: string; at: number }[]; most: number; topics: Record<string, string> };
export function RajiLines({ kit }: { kit: Kit }) {
  const { k, busy, run, show } = kit; const { d, setD, err, load } = useGet<Lines>('/raji/topics/lines'); const [text, setText] = useState(''); const [topic, setTopic] = useState<string | null>(null); const [would, setWould] = useState<string | null>(null); const [back, setBack] = useState<string | null>(null);
  const give = (shown?: string) => run(call<Lines>('POST', '/raji/topics/lines', { text: text.trim(), topic, ...(shown ? { yes: true, shown } : {}) }).then(r => { setD(r); if (r.would) { setWould(r.would); return; } setWould(null); setText(''); setTopic(null); show($t('app.screens.RajiMind.thanks', 'Thank you. Kept.')); }));
  return <Card><H k={k} t={$t('app.screens.RajiMind.lines_h', 'HELP RAJI UNDERSTAND YOU BETTER')} />
    <Text style={[T.small, { color: k.ink, marginTop: 4 }]}>{$t('app.screens.RajiMind.lines_what', 'Write a sentence as you would say it and pick what it means. RAJI keeps only these sentences, without your name, to learn from. Leave out names, numbers, places and health. You can take them all back.')}</Text>
    {err || !d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      {!d.on ? <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RajiMind.lines_off', 'This is switched off now. What you gave is not used. You can still take it back.')}</Text> : <>
      <Field label={$t('app.screens.RajiMind.line', 'Your sentence')} value={text} onChangeText={v => { setText(v); setWould(null); }} maxLength={300} />
      <View style={wrap}>{Object.entries(d.topics).map(([id, n]) => <Chip key={id} label={n} active={topic === id} color={k.accent} onPress={() => { setTopic(id); setWould(null); }} />)}</View>
      {would ? <><Text accessibilityLiveRegion="polite" style={[T.small, { color: k.ink, marginTop: S.sm }]}>{$t('app.screens.RajiMind.exactly', 'RAJI would keep exactly this:')} “{would}”</Text><Btn title={$t('app.screens.RajiMind.give', 'Yes, RAJI may keep this sentence')} disabled={busy} onPress={() => give(would)} /></>
        : <Btn title={$t('app.screens.RajiMind.see', 'Show what RAJI would keep')} disabled={busy || !topic || text.trim().length < 3} onPress={() => give()} />}</>}
      {d.items.length ? <><H k={k} t={$t('app.screens.RajiMind.given', 'WHAT YOU GAVE')} />{d.items.map(x => <Row key={x.at} title={x.text} sub={d.topics[x.topic] ?? x.topic} />)}
        <Btn kind="ghost" title={$t('app.screens.RajiMind.back', 'Take them all back')} disabled={busy} onPress={() => run(call<{ note: string | null }>('DELETE', '/raji/topics/lines').then(r => { setD(x => x && { ...x, items: [] }); setBack(r.note); show($t('app.screens.RajiMind.taken', 'All taken back')); }))} /></> : null}
      {back ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: k.soft, marginTop: S.sm }]}>{back}</Text> : null}</>}
  </Card>;
}

/** While the part is off: whoever gave sentences still sees them here and can take them back. Nothing is drawn for everybody else. */
export function RajiLinesLeft({ k }: { k: Look }) {
  const off = useConfig(x => F(x).rajiTopicLines !== true); const [has, setHas] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  useEffect(() => { if (off) call<Lines>('GET', '/raji/topics/lines').then(r => setHas(r.items.length > 0)).catch(() => {}); }, [off]);
  const run = (p: Promise<unknown>) => { setBusy(true); p.catch(e => setMsg(e?.message ?? $t('app.screens.RajiMind.failed', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  return off && has ? <><RajiLines kit={{ f: {}, k, busy, run, show: setMsg }} />{msg ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: k.soft }]}>{msg}</Text> : null}</> : null;
}

/** Under an answer, after the person picked one of the three topics: the first tap shows the exact words, the second gives them. */
export function KeepLine({ text, topic, color }: { text: string; topic: string; color: string }) {
  const on = useConfig(x => F(x).rji === true && F(x).rajiTopicLines === true); const [said, setSaid] = useState<string | null>(null); const [would, setWould] = useState<string | null>(null); const busy = useRef(false);
  if (!on) return null;
  if (said) return <Text accessibilityLiveRegion="polite" style={[T.tiny, { color }]}>{said}</Text>;
  const go = () => { if (busy.current) return; busy.current = true;
    call<{ would?: string }>('POST', '/raji/topics/lines', { text: text.slice(0, 300), topic, ...(would ? { yes: true, shown: would } : {}) }).then(r => (r.would ? setWould(r.would) : setSaid($t('app.screens.RajiMind.thanks', 'Thank you. Kept.')))).catch(e => setSaid(e?.message ?? $t('app.screens.RajiMind.failed', 'That did not work. Try again.'))).finally(() => { busy.current = false; }); };
  return would ? <View><Text accessibilityLiveRegion="polite" style={[T.tiny, { color }]}>{$t('app.screens.RajiMind.exactly', 'RAJI would keep exactly this:')} “{would}”</Text><Chip label={$t('app.screens.RajiMind.give', 'Yes, RAJI may keep this sentence')} onPress={go} /></View>
    : <Chip label={$t('app.screens.RajiMind.keep', 'RAJI may keep my sentence to learn')} onPress={go} />;
}

// ---------------------------------------------------------------- marks
export function RajiMarks({ marks, facts, note, k, onCopied }: { marks: Mark[]; facts?: string[]; note?: string | null; k: Look; onCopied: () => void }) {
  const [left, setLeft] = useState<number[]>([]); useEffect(() => { setLeft([]); }, [marks]);
  const n = changes(marks), text = joined(marks, left);
  return <View><Text style={[T.body, { color: k.ink, marginTop: 4 }]}>{marks.map((m, i) => m.op === 'same' ? <Text key={i}>{m.was}</Text> : left.includes(i) ? <Text key={i} style={{ color: k.soft }}>{m.was}</Text>
    : <Text key={i}>{m.was ? <Text style={{ color: C.pink, textDecorationLine: 'line-through' }}>{m.was}</Text> : null}{m.now ? <Text style={{ color: k.accent, fontWeight: '700' }}>{m.now}</Text> : null}</Text>)}</Text>
    {facts?.length ? <Text style={[T.small, { color: C.pink, marginTop: S.sm }]}>{$t('app.screens.RajiMind.facts', 'Please check, a number or name changed: {x}').replace('{x}', facts.join(', '))}</Text> : null}
    <H k={k} t={$t('app.screens.RajiMind.tap', 'TAP A CHANGE TO LEAVE IT OUT')} />
    <View style={wrap}>{marks.map((m, i) => m.op === 'same' ? null : <Chip key={i} label={`${m.was.trim() || '+'} › ${m.now.trim() || '–'}`.slice(0, 60)} active={!left.includes(i)} color={k.accent} onPress={() => setLeft(x => (x.includes(i) ? x.filter(y => y !== i) : [...x, i]))} />)}</View>
    <Text style={[T.tiny, { color: k.soft }]}>{$t('app.screens.RajiMind.count', '{a} of {b} changes taken').replace('{a}', String(n - left.length)).replace('{b}', String(n))}</Text>
    {note ? <Text style={[T.tiny, { color: k.soft }]}>{note}</Text> : null}
    <Btn small title={$t('app.screens.RajiMind.copy', 'Copy the text')} style={{ marginTop: S.sm }} onPress={() => Clipboard.setStringAsync(text).then(onCopied)} /></View>;
}

// ---------------------------------------------------------------- several languages, one after the other
export function RajiManyLangs({ text, langs, k, onCopied }: { text: string; langs: [string, string][]; k: Look; onCopied: () => void }) {
  const [to, setTo] = useState<string[]>([]); const [out, setOut] = useState<Record<string, string>>({}); const [at, setAt] = useState<string | null>(null); const turn = useRef(0);
  useEffect(() => () => { turn.current++; }, []);
  const go = async () => { const me = ++turn.current; setOut({});
    for (const l of to) { setAt(l); let said: string;
      try { const r = await call<{ available: boolean; text: string | null; note: string | null }>('POST', '/rji/translate', { text: text.trim(), to: l, many: true }, 60000); said = (r.available && r.text) || r.note || $t('app.screens.RajiMind.no_words', 'Not translated.'); }
      catch (e: any) { said = e?.message ?? $t('app.screens.RajiMind.failed', 'That did not work. Try again.'); }
      if (me !== turn.current) return; setOut(o => ({ ...o, [l]: said })); }
    setAt(null); };
  return <View><Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RajiMind.many', 'Several languages at once: pick up to 8')}</Text>
    <View style={wrap}>{langs.map(([c, n]) => <Chip key={c} label={n} active={to.includes(c)} color={k.accent} onPress={() => setTo(x => pickSome(x, c))} />)}</View>
    {at ? <Btn small kind="ghost" title={$t('app.screens.RajiMind.stop', 'Stop here')} onPress={() => { turn.current++; setAt(null); }} /> : <Btn small title={$t('app.screens.RajiMind.go_many', 'Translate into these')} disabled={!to.length || text.trim().length < 2} onPress={() => { void go(); }} />}
    {to.filter(c => out[c] || at === c).map(c => <View key={c} style={{ marginTop: 10 }}><Text style={[T.tiny, { color: k.soft }]}>{langs.find(x => x[0] === c)?.[1] ?? c}</Text>
      <Text style={[T.body, { color: k.ink }]}>{out[c] ?? '…'}</Text>{out[c] ? <Btn small kind="ghost" title={$t('app.screens.RajiMind.copy', 'Copy the text')} onPress={() => Clipboard.setStringAsync(out[c]).then(onCopied)} /> : null}</View>)}</View>;
}

// ---------------------------------------------------------------- find the fault
type Fault = { ask?: 'part' | 'how' | 'tried'; n?: number; of?: number; say: string; choices?: { id: string; name: string }[]; done?: boolean; open?: string | null };
export function RajiFault() {
  const on = useConfig(x => F(x).rji === true && F(x).rajiFindFault === true); const [got, setGot] = useState<Record<string, string>>({}); const [q, setQ] = useState<Fault | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const ask = (b: Record<string, string>) => { if (busy) return; setBusy(true); setErr(''); call<Fault>('POST', '/raji/fault', b).then(r => { setGot(b); setQ(r); }).catch(e => setErr(e?.message ?? $t('app.screens.RajiMind.failed', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  return <Card><Text style={T.h3} accessibilityRole="header">{$t('app.screens.RajiMind.fault', "Something doesn't work?")}</Text>
    {!q ? <><Text style={T.small}>{$t('app.screens.RajiMind.fault_sub', 'Three short questions, then one thing to try.')}</Text><Btn small title={$t('app.screens.RajiMind.fault_go', 'Find the fault')} disabled={busy} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} onPress={() => ask({})} /></>
      : <><Text accessibilityLiveRegion="polite" style={[T.body, { marginTop: S.sm }]}>{q.n ? `${q.n}/${q.of} · ` : ''}{q.say}</Text>
        {q.ask ? <View style={wrap}>{q.choices?.map(c => <Chip key={c.id} label={c.name} onPress={() => ask({ ...got, [q.ask!]: c.id })} />)}</View> : null}
        <View style={wrap}>{q.done && q.open ? <Btn small title={q.open === 'ServiceStatus' ? $t('app.screens.RajiMind.status', 'Status page') : $t('app.screens.RajiMind.team', 'Tell our team')} onPress={() => openRoute(q.open!)} /> : null}
          <Btn small kind="ghost" title={$t('app.screens.RajiMind.again', 'Start again')} onPress={() => { setQ(null); setGot({}); setErr(''); }} /></View></>}
    {err ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}</Card>;
}

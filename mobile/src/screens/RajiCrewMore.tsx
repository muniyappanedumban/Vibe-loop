// RAJI crew, part 2 (owner 21 Dec, ideas 8-12; backend raji_crew2.py): skill chains, shared skills, schedule, reply drafts, price watch.
// Five switches, all OFF. Each step waits for the person: a chain runs one skill per tap, a reply goes out only from Send.
import { rupees as rs, dateTime } from '../lib/locale';
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Btn, Chip, Field, LoadState, Row } from '../components/UI';
import { Card, Text, Head } from './rjiKit';
import { T } from '../theme/tokens';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { t as $t } from '../lib/config';
import { RajiLines, RajiPlans } from './RajiMind';

type Skill = { id: string; name: string; steps: { do: string; arg: string }[] };
type Kit = { f: any; k: { accent: string; ink: string; soft: string }; busy: boolean; run: (p: Promise<unknown>) => void; show: (m: string) => void; mine: Skill[]; reload: () => void };
const tr = (k: string, d: string) => $t(`app.screens.RajiCrew.${k}`, d);
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const H = ({ k, t }: { k: Kit['k']; t: string }) => <Head soft={k.soft}>{t}</Head>;
const said = (steps: any[]) => steps.map(r => r.do === 'research' ? (r.result?.items ?? []).map((x: any) => x.name).join(', ') : r.do === 'shop' ? (r.result ?? []).map((x: any) => x.brand || x.store).join(', ') : r.do === 'remind' ? r.result?.text : (r.result ?? r.note)).filter(Boolean).join(' · ');

/** Which extra tabs are on: [id, label]. */
export const moreTabs = (f: any): [string, string][] => f.rji !== true ? [] : ([['chains', tr('t_chains', 'Chains'), f.rajiSkills && f.rajiSkillChains], ['shared', tr('t_shared', 'Shared'), f.rajiSkills && f.rajiSharedSkills],
  ['schedule', tr('t_schedule', 'Schedule'), f.rajiSkills && f.rajiCrewSchedule], ['replies', tr('t_replies', 'Replies'), f.rajiReplyDrafts], ['prices', tr('t_prices', 'Prices'), f.rajiPriceWatch && f.priceHistory], ['plans', tr('t_plans', 'Plans'), f.rajiPlan], ['lines', tr('t_lines', 'Teach RAJI'), f.rajiTopicLines]] as const)
  .filter(x => x[2] === true).map(x => [x[0], x[1]]);

export function RajiCrewMore({ tab, kit, start }: { tab: string; kit: Kit; start?: any }) {
  if (tab === 'chains') return <Chains kit={kit} />;
  if (tab === 'shared') return <Shared kit={kit} />;
  if (tab === 'schedule') return <Schedule kit={kit} />;
  if (tab === 'replies') return <Replies kit={kit} />;
  if (tab === 'prices') return <Prices kit={kit} />;
  if (tab === 'plans') return <RajiPlans kit={kit} start={start} />;
  if (tab === 'lines') return <RajiLines kit={kit} />;
  return null;
}

function Chains({ kit }: { kit: Kit }) {
  const { k, busy, run, mine } = kit; const [pick, setPick] = useState<string[]>([]); const [out, setOut] = useState<{ skill: string; text: string }[]>([]); const [next, setNext] = useState<number | null>(0);
  const step = (at: number) => run(call<{ skill: string; steps: any[]; next: number | null }>('POST', '/raji/chains/run', { ids: pick, at }).then(r => { setOut(o => [...o, { skill: r.skill, text: said(r.steps) }]); setNext(r.next); }));
  return <Card>
    <H k={k} t={tr('chain_h', 'PICK 2 OR 3 OF YOUR SKILLS, IN ORDER')} />
    {mine.length < 2 ? <Text style={[T.small, { color: k.soft, marginTop: 6 }]}>{tr('chain_need', 'Save two skills first, on the Skills tab.')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{mine.map(s => { const i = pick.indexOf(s.id);
      return <Chip key={s.id} label={i >= 0 ? `${i + 1} · ${s.name}` : s.name} active={i >= 0} onPress={() => { setOut([]); setNext(0); setPick(p => i >= 0 ? p.filter(x => x !== s.id) : p.length < 3 ? [...p, s.id] : p); }} />; })}</View>
    {out.map((o, i) => <View key={i} style={{ marginTop: 8 }}><Text style={[T.tiny, { color: k.accent, fontWeight: '700' }]}>{i + 1} · {o.skill}</Text><Text style={[T.small, { color: k.ink }]}>{o.text || tr('nothing', 'nothing found')}</Text></View>)}
    {next !== null ? <Btn title={out.length ? tr('chain_next', 'Checked. Next') : tr('chain_start', 'Run the first')} disabled={busy || pick.length < 2} onPress={() => step(next)} />
      : <Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{tr('chain_done', 'Chain finished. Nothing was sent.')}</Text>}
  </Card>;
}

function Shared({ kit }: { kit: Kit }) {
  const { k, busy, run, show, mine, reload } = kit; const { d, err, load } = useGet<{ items: any[] }>('/raji/skills/shared'); const items = d?.items ?? null;
  const shared = new Set((items ?? []).filter(x => x.mine).map(x => x.sid));
  return <>
    {mine.length ? <Card><H k={k} t={tr('share_h', 'SHARE ONE OF MY SKILLS')} />{mine.map(s => <Row key={s.id} title={s.name}
      right={<Btn small kind="ghost" title={shared.has(s.id) ? tr('unshare', 'Stop sharing') : tr('share', 'Share')} disabled={busy || !items}
        onPress={() => run(call(shared.has(s.id) ? 'DELETE' : 'POST', `/raji/skills/${s.id}/share`).then(load))} />} />)}</Card> : null}
    <Card><H k={k} t={tr('shared_h', 'SKILLS PEOPLE SHARED')} />
      {err || !items ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
      {(items ?? []).filter(x => !x.mine).map(x => <Row key={x.id} title={x.name} sub={`${x.handle ?? ''} · ${x.users} ${tr('using', 'using')}`}
        right={<Btn small title={tr('add', 'Add')} disabled={busy} onPress={() => run(call('POST', `/raji/skills/shared/${x.id}/add`).then(() => { show(tr('added', 'Added to your skills')); reload(); load(); }))} />} />)}
      {items && !items.some(x => !x.mine) ? <Text style={[T.small, { color: k.soft }]}>{tr('shared_none', 'No shared skills yet.')}</Text> : null}</Card>
  </>;
}

function Schedule({ kit }: { kit: Kit }) {
  const { k, busy, run, show, mine } = kit; const { d, err, load } = useGet<{ items: any[]; runs: any[] }>('/raji/schedule');
  const [skill, setSkill] = useState<string | null>(null); const [hour, setHour] = useState('8'); const [days, setDays] = useState<number[]>([0, 1, 2, 3, 4]);
  const h = Number(hour); const ok = !!skill && Number.isInteger(h) && h >= 0 && h <= 23 && days.length > 0;
  return <>
    <Card><H k={k} t={tr('sch_h', 'RUN A SKILL AT A SET TIME')} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{mine.map(s => <Chip key={s.id} label={s.name} active={skill === s.id} onPress={() => setSkill(s.id)} />)}</View>
      <Field label={tr('sch_hour', 'Hour, 0 to 23 (India time)')} value={hour} onChangeText={setHour} keyboardType="number-pad" />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{DAYS.map((n, i) => <Chip key={n} label={tr(`d${i}`, n)} active={days.includes(i)} onPress={() => setDays(x => x.includes(i) ? x.filter(y => y !== i) : [...x, i])} />)}</View>
      <Btn title={tr('sch_save', 'Save time')} disabled={busy || !ok} onPress={() => run(call('PUT', '/raji/schedule', { skill, hour: h, days }).then(() => { show(tr('saved_all', 'Saved')); load(); }))} />
      <Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{tr('sch_note', 'The result waits here and in your notices. Nothing is sent.')}</Text></Card>
    {err || !d ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
    {d?.items.length ? <Card><H k={k} t={tr('sch_list', 'TIMES')} />{d.items.map(p => <Row key={p.id} title={p.name} sub={`${String(p.hour).padStart(2, '0')}:00 · ${p.days.map((i: number) => tr(`d${i}`, DAYS[i])).join(' ')}`}
      right={<Btn small kind="ghost" title={tr('remove', 'Remove')} disabled={busy} onPress={() => run(call('DELETE', `/raji/schedule/${p.id}`).then(load))} />} />)}</Card> : null}
    {d?.runs.length ? <Card><H k={k} t={tr('sch_runs', 'PAST RUNS')} />{d.runs.map((r, i) => <Row key={i} title={r.name} sub={`${dateTime(r.at, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })} · ${said(r.steps) || tr('nothing', 'nothing found')}`} />)}</Card> : null}
  </>;
}

function Replies({ kit }: { kit: Kit }) {
  const { k, busy, run, show } = kit; const { d, setD, err, load } = useGet<{ items: any[] }>('/raji/replies'); const items = d?.items ?? null; const [text, setText] = useState<Record<string, string>>({});
  useEffect(() => { if (d) setText(t => ({ ...Object.fromEntries(d.items.map(x => [x.comment, x.draft ?? ''])), ...t })); }, [d]);      // what was typed already stays
  const skip = (id: string) => setD(x => x && { ...x, items: x.items.filter(i => i.comment !== id) });
  return <Card><H k={k} t={tr('rep_h', 'COMMENTS ON YOUR POSTS WITHOUT A REPLY')} />
    {err || !items ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
    {items && !items.length ? <Text style={[T.small, { color: k.soft }]}>{tr('rep_none', 'You have answered everyone.')}</Text> : null}
    {(items ?? []).map(x => <View key={x.comment} style={{ marginTop: 10 }}>
      <Text style={[T.small, { color: k.ink }]}>{x.text}</Text>
      <Field label={tr('rep_draft', 'Your reply')} value={text[x.comment] ?? ''} onChangeText={v => setText(t => ({ ...t, [x.comment]: v }))} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        <Btn small title={tr('send', 'Send')} disabled={busy || !(text[x.comment] ?? '').trim()} onPress={() => run(call('POST', `/posts/${x.post}/comments`, { text: text[x.comment].trim(), replyTo: x.comment }).then(() => { show(tr('sent', 'Sent')); skip(x.comment); }))} />
        <Btn small kind="ghost" title={tr('skip', 'Skip')} onPress={() => skip(x.comment)} /></View></View>)}
    {items?.length ? <Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{tr('rep_note', 'RAJI writes a draft. Only you send it.')}</Text> : null}
  </Card>;
}

function Prices({ kit }: { kit: Kit }) {
  const { k } = kit; const { d, err, load } = useGet<{ items: any[] }>('/raji/pricewatch'); const items = d?.items ?? null;
  return <Card><H k={k} t={tr('pw_h', 'YOUR SHOP PRICE ALERTS')} />
    {err || !items ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
    {items && !items.length ? <Text style={[T.small, { color: k.soft }]}>{tr('pw_none', 'Set a price alert on any Shop item, and it shows here.')}</Text> : null}
    {(items ?? []).map(x => { const ps = x.line.map((l: any) => l.price); const lo = Math.min(...ps, x.below), hi = Math.max(...ps, x.below, lo + 1);
      return <View key={x.item} style={{ marginTop: 10 }}>
        <Text style={[T.small, { color: k.ink, fontWeight: '600' }]}>{x.name ?? x.item}</Text>
        <Text style={[T.tiny, { color: k.soft }]}>{x.now != null ? `${tr('pw_now', 'Now')} ${rs(x.now)} · ` : ''}{tr('pw_below', 'Tell me below')} {rs(x.below)}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', height: 40, gap: 2, marginTop: 4 }}>{ps.map((p: number, i: number) =>
          <View key={i} style={{ flex: 1, height: 4 + 36 * (p - lo) / (hi - lo), backgroundColor: p < x.below ? k.accent : k.soft, borderRadius: 2, opacity: p < x.below ? 1 : 0.4 }} />)}</View>
      </View>; })}
  </Card>;
}

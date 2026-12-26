// RAJI skills, skill maker, crew and LoopVib research (owner 21 Dec; backend raji_crew.py). Four switches, all OFF; each needs features.rji.
// Nothing here sends, pays or books: drafts go to the approval inbox and wait for the person's tap.
import { arrows } from '../lib/rtlRules';
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { Screen, Header, Btn, Chip, Field, Row, useToast, LoadState } from '../components/UI';
import { Card, Text } from './rjiKit';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';
import { RajiCrewMore, moreTabs } from './RajiCrewMore';
import { RajiLinesLeft } from './RajiMind';

type Step = { do: 'research' | 'shop' | 'draft' | 'remind' | 'plan'; arg: string };
type Skill = { id: string; name: string; steps: Step[]; by?: string };
type Lib = { mine: Skill[]; ready: Skill[]; readyTotal: number; actions: Record<string, string>; note: string };
type Found = { query: string; found: number; items: { storeId: string; name: string; town: string; stars: number | null; sold: number }[]; rankedBy: string };
type Post = { who: string; text: string; draft?: boolean };
type Ran = { do: string; result: any; note?: string | null };

const F = (x: any) => x.cfg.features as any;
function useSky() { const s = useSkyline('glow'); return { accent: s?.c.accent ?? C.violet, ink: s?.c.ink ?? C.ink, soft: s?.c.inkSoft ?? C.inkSoft }; }
const tr = (k: string, d: string) => $t(`app.screens.RajiCrew.${k}`, d);

export function RajiCrewEntry({ navigation }: { navigation: any }) {
  const on = useConfig(x => F(x).rji === true && (F(x).rajiSkills === true || F(x).rajiCrew === true || F(x).rajiLoopResearch === true || F(x).rajiReplyDrafts === true || (F(x).rajiPriceWatch === true && F(x).priceHistory === true) || F(x).rajiPlan === true || F(x).rajiTopicLines === true));
  return on ? <Row title={tr('title', 'Skills and crew')} sub={tr('entry', 'Ready skills, helpers that work together, research on LoopVib')} onPress={() => navigation.navigate('RajiCrew')} /> : null;
}

export function RajiCrew({ route }: any = {}) {
  const f = useConfig(F); const k = useSky(); const { toast, show } = useToast();
  const tabs = ([['skills', tr('t_skills', 'Skills'), f.rajiSkills], ['crew', tr('t_crew', 'Crew'), f.rajiCrew], ['research', tr('t_research', 'Research'), f.rajiLoopResearch]] as const).filter(t => f.rji === true && t[2] === true).map(t => [t[0], t[1]] as [string, string]).concat(moreTabs(f));
  const [tab, setTab] = useState<string>(tabs.find(t => t[0] === route?.params?.tab)?.[0] ?? tabs[0]?.[0] ?? 'skills'); const [busy, setBusy] = useState(false);
  const [lib, setLib] = useState<Lib | null>(null); const [err, setErr] = useState<string | null>(null);
  const [line, setLine] = useState(''); const [made, setMade] = useState<{ name: string; steps: Step[] } | null>(null); const [ran, setRan] = useState<Ran[] | null>(null);
  const [goal, setGoal] = useState(''); const [thread, setThread] = useState<Post[] | null>(null);
  const [q, setQ] = useState(''); const [found, setFound] = useState<Found | null>(null);
  const load = useCallback(() => { setErr(null); if (f.rajiSkills === true) call<Lib>('GET', '/raji/skills').then(setLib).catch(e => setErr(e?.message ?? tr('no_load', 'Could not load'))); }, [f.rajiSkills]);
  useEffect(load, [load]);
  const asked = route?.params?.tab; useEffect(() => { if (tabs.some(t => t[0] === asked)) setTab(asked); }, [asked, route?.params?.wish]);      // opened again from the chat with another plan
  if (!tabs.length) return <Screen><Header title={tr('title', 'Skills and crew')} /><Text style={T.small}>{tr('off', 'This is not available right now.')}</Text><RajiLinesLeft k={k} /></Screen>;
  const run = (p: Promise<unknown>) => { setBusy(true); p.catch(e => show(e?.message ?? tr('fail', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  const act = (d: string) => lib?.actions?.[d] ?? d;
  const runSkill = (steps: Step[]) => run(call<{ steps: Ran[] }>('POST', '/raji/skills/run', { steps }).then(r => setRan(r.steps)));
  const SkillRow = ({ s, mine }: { s: Skill; mine?: boolean }) => <Row title={s.name} sub={arrows(s.steps.map(x => act(x.do)).join(' → '))} onPress={() => runSkill(s.steps)}
    right={mine ? <Btn small kind="ghost" title={tr('remove', 'Remove')} onPress={() => run(call('DELETE', `/raji/skills/${s.id}`).then(load))} /> : undefined} />;
  return <Screen>
    <Header title={tr('title', 'Skills and crew')} sub={tr('sub', 'RAJI finds, writes and plans. You tap to send.')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>{tabs.map(([id, name]) => <Chip key={id} label={name} active={tab === id} onPress={() => setTab(id)} />)}</View>

    {tab === 'skills' ? <>
      <LoadState loading={!lib && !err} err={err} onRetry={load} />
      {f.rajiSkillMaker === true ? <Card>
        <Text style={[T.tiny, { color: k.soft }]}>{tr('make_h', 'MAKE A SKILL IN ONE LINE')}</Text>
        <Field label={tr('make_l', 'For example: find bakery in Salem, then write an enquiry')} value={line} onChangeText={setLine} />
        <Btn title={tr('make', 'Make steps')} disabled={busy || line.trim().length < 6} onPress={() => run(call<{ name: string; steps: Step[] }>('POST', '/raji/skills/make', { text: line }).then(setMade))} />
        {made ? <>{made.steps.map((s, i) => <Text key={i} style={[T.small, { color: k.ink, marginTop: 6 }]}>{i + 1} · {act(s.do)}: {s.arg}</Text>)}
          <Btn title={tr('save', 'Check and save')} disabled={busy} onPress={() => run(call('PUT', '/raji/skills', made).then(() => { setMade(null); setLine(''); show(tr('saved', 'Skill saved')); load(); }))} /></> : null}
      </Card> : null}
      {lib?.mine.length ? <Card><Text style={[T.tiny, { color: k.soft }]}>{tr('mine', 'MY SKILLS')}</Text>{lib.mine.map(s => <SkillRow key={s.id} s={s} mine />)}</Card> : null}
      {lib ? <Card><Text style={[T.tiny, { color: k.soft }]}>{tr('ready', 'READY SKILLS')} · {lib.readyTotal}</Text>
        {lib.ready.length ? lib.ready.map(s => <SkillRow key={s.id} s={s} />) : <Text style={[T.small, { color: k.soft }]}>{tr('none', 'Ready skills appear as shops open on LoopVib.')}</Text>}
        <Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{lib.note}</Text></Card> : null}
      {ran ? <Card><Text style={[T.tiny, { color: k.soft }]}>{tr('result', 'RESULT')}</Text>{ran.map((r, i) => <Text key={i} style={[T.small, { color: k.ink, marginTop: 6 }]}>
        {act(r.do)}: {r.do === 'research' ? (r.result?.items ?? []).map((x: any) => x.name).join(', ') || tr('nothing', 'nothing found')
          : r.do === 'shop' ? (r.result ?? []).map((x: any) => x.brand || x.store).join(', ') || tr('nothing', 'nothing found')
          : r.do === 'remind' ? r.result?.text : (r.result ?? r.note)}</Text>)}</Card> : null}
    </> : null}

    {tab === 'crew' ? <Card>
      <Text style={[T.tiny, { color: k.soft }]}>{tr('crew_h', 'RESEARCH, SALES, WRITING AND PLANNER HELPERS')}</Text>
      <Field label={tr('goal', 'Goal, for example: caterers in Salem')} value={goal} onChangeText={setGoal} />
      <Btn title={tr('start', 'Start')} disabled={busy || goal.trim().length < 6} onPress={() => run(call<{ thread: Post[] }>('POST', '/raji/crew/run', { goal }).then(r => setThread(r.thread)))} />
      {thread?.map((p, i) => <View key={i} style={{ marginTop: 10 }}><Text style={[T.tiny, { color: k.accent, fontWeight: '700' }]}>{p.who}</Text><Text style={[T.small, { color: k.ink }]}>{p.text}</Text></View>)}
      {thread ? <Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{tr('nothing_sent', 'Nothing was sent. Drafts wait for your tap in the approval inbox.')}</Text> : null}
    </Card> : null}

    {tab === 'research' ? <Card>
      <Text style={[T.tiny, { color: k.soft }]}>{tr('res_h', 'ONLY LOOPVIB SHOPS, NO WEB')}</Text>
      <Field label={tr('res_l', 'For example: bakery in Salem')} value={q} onChangeText={setQ} />
      <Btn title={tr('find', 'Find top 5')} disabled={busy || q.trim().length < 2} onPress={() => run(call<Found>('GET', `/raji/research?q=${encodeURIComponent(q.trim())}&limit=5`).then(setFound))} />
      {found ? <><Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{found.found} {tr('open', 'open shops found')} · {found.rankedBy}</Text>
        {found.items.map((x, i) => <Row key={x.storeId} title={`${i + 1} · ${x.name}`} sub={`${x.town}${x.stars ? ` · ${x.stars} ${tr('stars', 'stars')}` : ''} · ${x.sold} ${tr('sold', 'sold')}`} />)}</> : null}
    </Card> : null}
    <RajiCrewMore key={`${tab}|${route?.params?.wish ?? ''}`} tab={tab} start={route?.params} kit={{ f, k, busy, run, show, mine: lib?.mine ?? [], reload: load }} />
    <RajiLinesLeft k={k} />
    {toast}
  </Screen>;
}

// RAJI Create (features.rjiSocial / rjiVideo / rjiEditor, all OFF): drafts for posts, a video plan and the editing tools list.
// Nothing is posted without the person's tap; every result says whether a model wrote it or it is built from their own words.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { Screen, Header, Btn, Chip, Field, LoadState, Row, Section, Segmented, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text, Care } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { call } from '../lib/api';
import { useConfig, useSwitch } from '../lib/config';
import { useNavigation, useRoute } from '@react-navigation/native';

type Draft = { kind: string; text: string; source: string; note: string };
type Plan = { script: string; title: string; storyboard: { n?: number; at?: number; sec?: number; show?: string; say?: string }[]; thumbnailTexts: string[]; subtitlesSrt: string; next: string[]; note: string };
type Tool = { id: string; name: string; how: string; where: string; allowed: boolean; ready: boolean; why: string; tier: string };
type Vis = { key: string; name: string; needs: string; status: string };
type Tab = 'write' | 'video' | 'tools';
const KINDS = ['caption', 'hashtags', 'title', 'script', 'description', 'promo', 'announcement', 'story'] as const;

export function RjiCreate() {
  const sky = useSkyline('glow'); const ink = sky?.c.ink ?? C.ink, soft = sky?.c.inkSoft ?? C.inkSoft;      // Skyline light / dark / glass text colours
  const f = useConfig(x => x.cfg.features as any); const social = f.rjiSocial === true, video = f.rjiVideo === true, editor = f.rjiEditor === true || f.rjiVision === true; const { toast, show } = useToast();
  const tabs = ([social && { key: 'write', label: $t('app.screens.RjiCreate.tab_write', 'Write') }, video && { key: 'video', label: $t('app.screens.RjiCreate.tab_video', 'Video plan') }, editor && { key: 'tools', label: $t('app.screens.RjiCreate.tab_tools', 'Editing tools') }].filter(Boolean)) as { key: Tab; label: string }[];
  const [tab, setTab] = useState<Tab>('write'); const cur = tabs.some(x => x.key === tab) ? tab : tabs[0]?.key;
  const [parts, setParts] = useState(3); const [idea, setIdea] = useState(''); const [kind, setKind] = useState<typeof KINDS[number]>('caption'); const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<Draft | null>(null); const [text, setText] = useState(''); const [plan, setPlan] = useState<Plan | null>(null); const [sec, setSec] = useState('30'); const [tools, setTools] = useState<Tool[] | null>(null); const [vis, setVis] = useState<Vis[]>([]);
  const nav = useNavigation<any>(), from = (useRoute<any>().params ?? {}) as { tab?: Tab; kind?: typeof KINDS[number]; idea?: string }, on1 = useSwitch('avatarUse'), on2 = useSwitch('studioProjects'), on3 = useSwitch('studioTemplates'), films = on1 && on2 && on3; useEffect(() => { if (typeof from.idea === 'string') setIdea(from.idea.slice(0, 1200)); if (from.kind && KINDS.includes(from.kind)) setKind(from.kind); if (from.tab) setTab(from.tab); }, [from.idea, from.kind, from.tab]);      // from a festival: filled in, nothing is written before the tap
  const [toolsErr, setToolsErr] = useState<string | null>(null);
  // The two lists have their own switches: one that is off is empty (404 or 403), anything else is an error and is said.
  const part = <X,>(path: string) => call<{ items: X[] }>('GET', path).then(r => r.items).catch((e: any) => { if (e?.status === 404 || e?.status === 403) return [] as X[]; throw e; });
  const loadTools = () => { setToolsErr(null); Promise.all([part<Tool>('/rji/studio/edits'), part<Vis>('/rji/vision/capabilities')]).then(([a, b]) => { setVis(b); setTools(a); }).catch((e: any) => setToolsErr(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again."))); };
  useEffect(() => { if (cur === 'tools' && !tools) loadTools(); }, [cur, tools]);
  const title = $t('app.screens.RjiCreate.title', 'Create with RAJI');
  if (!cur) return <Screen><Header title={title} /><OffNote text={$t('app.screens.RjiCreate.off', 'Create is not available right now.')} of={['rjiSocial', 'rjiVideo', 'rjiEditor']} /></Screen>;
  const fail = (e: any) => show(e?.message ?? $t('app.screens.RjiCreate.not_done', 'Not done'));
  const run = (p: Promise<any>) => { setBusy(true); return p.catch(fail).finally(() => setBusy(false)); };
  const copy = (s: string) => Clipboard.setStringAsync(s).then(() => show($t('app.screens.RjiCreate.copied', 'Copied')));
  const write = () => run(call<Draft>('POST', '/rji/compose', { kind, idea, ...(kind === 'story' ? { parts } : {}) }).then(r => { setDraft(r); setText(r.text); }));
  const post = () => run(call<{ status: string }>('POST', '/rji/posts', { text, confirm: true }).then(r => { show(r.status === 'scheduled' ? $t('app.screens.RjiCreate.scheduled', 'Scheduled') : $t('app.screens.RjiCreate.posted', 'Posted')); setDraft(null); setText(''); }));
  const makePlan = () => run(call<Plan>('POST', '/rji/video/plan', { idea, durationSec: Math.min(600, Math.max(5, parseInt(sec, 10) || 30)) }).then(setPlan));
  return <Screen>
    <Header title={title} sub={$t('app.screens.RjiCreate.sub', 'Drafts only. Nothing is posted until you post it.')} />
    {tabs.length > 1 ? <View style={{ marginBottom: S.md }}><Segmented options={tabs} value={cur} onChange={setTab} /></View> : null}
    {cur !== 'tools' ? <Card>
      <Field placeholder={$t('app.screens.RjiCreate.idea', 'Your idea, in a line or two')} value={idea} onChangeText={setIdea} multiline maxLength={1200} />
      {cur === 'write' ? <>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8, marginBottom: 8 }}>{KINDS.filter(k => k !== 'story' || f.rajiStory === true).map(k => <Chip key={k} label={$t(`app.screens.RjiCreate.kind_${k}`, k[0].toUpperCase() + k.slice(1))} active={kind === k} onPress={() => setKind(k as any)} />)}</View>
        {kind === 'story' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{[2, 3, 4, 5, 6].map(n => <Chip key={n} label={$t('app.screens.RjiCreate.parts', '{n} parts').replace('{n}', String(n))} active={parts === n} onPress={() => setParts(n)} />)}</View> : null}
        <Btn small title={$t('app.screens.RjiCreate.write', 'Write a draft')} disabled={busy || idea.trim().length < 8} onPress={write} /></> : <>
        <Field placeholder={$t('app.screens.RjiCreate.seconds', 'Length in seconds (5 to 600)')} value={sec} onChangeText={setSec} keyboardType="number-pad" maxLength={3} />
        <Btn small title={$t('app.screens.RjiCreate.plan', 'Make a video plan')} disabled={busy || idea.trim().length < 8} onPress={makePlan} /></>}
    </Card> : null}
    {cur === 'write' && draft ? <Section title={$t('app.screens.RjiCreate.draft', 'Your draft')}><Card>
      <Field value={text} onChangeText={setText} multiline maxLength={10000} />
      <Text style={[T.small, { color: soft }]}>{draft.source === 'rules' ? $t('app.screens.RjiCreate.by_words', 'Built from your own words only.') : $t('app.screens.RjiCreate.by_model', 'Written by RAJI. Edit it before you post.')}</Text>
      <Btn small kind="ghost" title={$t('app.screens.RjiCreate.copy', 'Copy')} onPress={() => copy(text)} />
      {draft.kind === 'caption' || draft.kind === 'promo' || draft.kind === 'announcement' ? <Btn small title={$t('app.screens.RjiCreate.post', 'Post this now')} disabled={busy || !text.trim()} onPress={post} /> : null}
    </Card></Section> : null}
    {cur === 'video' && plan ? <Section title={plan.title || $t('app.screens.RjiCreate.plan_title', 'Video plan')}>
      <Card><Text style={[T.body, { color: ink }]}>{plan.script}</Text><Btn small kind="ghost" title={$t('app.screens.RjiCreate.copy_script', 'Copy script')} onPress={() => copy(plan.script)} />{films ? <Btn small kind="ghost" icon="film" title={$t('app.screens.RjiCreate.person_film', 'Make a film with a person')} onPress={() => nav.navigate('StudioTemplates', { template: 'personTalk', say: plan.script })} /> : null}</Card>
      <Card>{plan.storyboard.map((s, i) => <Row key={i} icon="link" title={`${i + 1}. ${s.show ?? ''}`} sub={`${s.sec ?? ''}s · ${s.say ?? ''}`} />)}</Card>
      {plan.thumbnailTexts.length ? <Card><Text style={[T.small, { color: soft }]}>{$t('app.screens.RjiCreate.thumbs', 'Thumbnail text ideas')}</Text>{plan.thumbnailTexts.map((x, i) => <Text key={i} style={[T.body, { color: ink }]}>{x}</Text>)}</Card> : null}
      <Card><Btn small kind="ghost" title={$t('app.screens.RjiCreate.copy_srt', 'Copy subtitles (SRT)')} onPress={() => copy(plan.subtitlesSrt)} /><Text style={[T.small, { color: soft }]}>{plan.note}</Text></Card>
    </Section> : null}
    {cur === 'tools' ? <Section title={$t('app.screens.RjiCreate.tools', 'Editing tools')}>
      {tools === null ? <LoadState loading={!toolsErr} err={toolsErr} onRetry={loadTools} /> : tools.length === 0 && vis.length === 0 ? <Text style={[T.small, { color: soft }]}>{$t('app.screens.RjiCreate.no_tools', 'No tools to show.')}</Text> :
        <Card>{tools.map(x => <Row key={x.id} icon="link" title={`${x.name} · ${x.how}`} sub={x.ready && x.allowed ? x.where : !x.allowed ? `${$t('app.screens.RjiCreate.needs_plan', 'Needs plan')}: ${x.tier}` : `${$t('app.screens.RjiCreate.waiting', 'Not ready')}: ${x.why}`} />)}{vis.map(v => <Row key={v.key} icon="link" title={v.name} sub={v.status === 'ready' ? $t('app.screens.RjiCreate.ready', 'Ready') : v.status === 'off' ? $t('app.screens.RjiCreate.off_admin', 'Switched off') : `${$t('app.screens.RjiCreate.waiting', 'Not ready')}: ${v.needs}`} />)}</Card>}
    </Section> : null}
    <Care />
    {toast}
  </Screen>;
}

export function RjiCreateEntry({ navigation }: { navigation: any }) {
  const on = useConfig(x => { const f = x.cfg.features as any; return f.rjiSocial === true || f.rjiVideo === true || f.rjiEditor === true; });
  return on ? <Row title={$t('app.screens.RjiCreate.title', 'Create with RAJI')} sub={$t('app.screens.RjiCreate.entry', 'Captions, hashtags, scripts and a video plan')} onPress={() => navigation.navigate('RjiCreate')} /> : null;
}

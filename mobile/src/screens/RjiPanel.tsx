// RJI AI panel (#12 user panel, #15 voice and edit plan): activity, export, memory, history, reminders, read aloud, plan an edit.
// Each tab hides behind the switch its server route checks (features.rji master; memory and history need only rji so people can always see and delete their rows; rjiVoice, rjiEditor). All OFF until the owner turns them on.
// Deleting asks first with the app's own dialog (lib/dialog confirm), never the phone's pop-up.
import React, { useEffect, useState } from 'react';
import { View, Text, Share, ScrollView } from 'react-native';
import * as Speech from 'expo-speech';
import { t as $t, useConfig } from '../lib/config';
import { Screen, Header, Card, Btn, Chip, Field, Row, Segmented, useToast, LoadState } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { useSkyline } from '../theme/skylineHooks';
import { SkylinePills } from '../components/SkylinePills';
import { AudioPlayer } from '../components/AudioPlayer';
import { dateTime } from '../lib/locale';

type Item = { id: string; text: string; at?: number; when?: string | null };
type Act = { at: number; action: string; detail: string };
type Conv = { id: string; title: string; at?: number; messages: number };
type Speak = { engine: 'server' | 'device' | 'none'; url?: string; text?: string; lang: string; rate?: number };
type Plan = { lang: string; durationSec: number; tracks: { id: string; items: unknown[] }[]; shots: { n: number; at: number; sec: number; show: string }[]; voiceOver: { how: string; text: string }; label: string };
type Tab = 'activity' | 'memory' | 'history' | 'reminders' | 'voice' | 'plan';
const STYLES = ['reel', 'talk', 'explainer', 'promo', 'story'] as const;

const useFlag = (k: string) => useConfig(x => (x.cfg.features as any).rji === true && (k === 'rji' || (x.cfg.features as any)[k] === true));
function useSky() { const sky = useSkyline('glow'); return { accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft }; }
const when = (ms?: number) => ms ? dateTime(ms) : '';
const Off = () => <Card><Text style={T.small}>{$t('app.screens.RjiPanel.off', 'This is not switched on yet.')}</Text></Card>;

export function RjiPanel() {
  const sky = useSkyline('glow'); const on = useFlag('rji'); const [tab, setTab] = useState<Tab>('activity'); const { toast, show } = useToast();
  if (!on) return <Screen><Header title={$t('app.screens.RjiPanel.title', 'RJI AI: my data')} /><Text style={T.small}>{$t('app.screens.RjiAi.off', 'RJI AI is not available right now.')}</Text></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.RjiPanel.title', 'RJI AI: my data')} sub={$t('app.screens.RjiPanel.sub', 'What RJI AI did, remembers and keeps for you')} />
    {(() => { const opts = [
      { key: 'activity', label: $t('app.screens.RjiPanel.tab_activity', 'Activity') }, { key: 'memory', label: $t('app.screens.RjiPanel.tab_memory', 'Memory') },
      { key: 'history', label: $t('app.screens.RjiPanel.tab_history', 'History') }, { key: 'reminders', label: $t('app.screens.RjiPanel.tab_reminders', 'Reminders') },
      { key: 'voice', label: $t('app.screens.RjiPanel.tab_voice', 'Read aloud') }, { key: 'plan', label: $t('app.screens.RjiPanel.tab_plan', 'Plan an edit') }] as { key: Tab; label: string }[];
      // six tabs do not fit a segmented control at phone width: Skyline shows scrolling pills, the old look scrolls sideways
      return sky ? <View style={{ marginBottom: S.md }}><SkylinePills sky={sky} options={opts} value={tab} onChange={k => setTab(k as Tab)} /></View>
        : <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: S.md }}><Segmented<Tab> value={tab} onChange={setTab} options={opts} /></ScrollView>; })()}
    {tab === 'activity' ? <ActivityTab show={show} /> : tab === 'memory' ? <MemoryTab show={show} /> : tab === 'history' ? <HistoryTab show={show} />
      : tab === 'reminders' ? <RemindersTab show={show} /> : tab === 'voice' ? <VoiceTab /> : <PlanTab />}
  </Screen>{toast}</View>;
}

type P = { show: (m: string, kind?: any) => void };

function ActivityTab({ show }: P) {
  const k = useSky(); const [items, setItems] = useState<Act[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<{ items: Act[] }>('GET', '/rji/activity').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(load, []);
  const exp = async () => { setBusy(true); try {
    const d = await call<any>('GET', '/rji/export', undefined, 60000); const json = JSON.stringify(d, null, 2);
    await Share.share({ title: $t('app.screens.RjiPanel.export_title', 'My RJI AI data'), message: json.length > 90000 ? json.slice(0, 90000) + '\n…' : json });
  } catch (e: any) { show(e?.message ?? 'Could not export', 'err'); } finally { setBusy(false); } };
  return <View>
    <Card><Row title={$t('app.screens.RjiPanel.export', 'Export my RJI AI data')} sub={$t('app.screens.RjiPanel.export_sub', 'Settings, memory, reminders and chats as a file you can save or share')}
      right={<Btn small title={busy ? '…' : $t('app.screens.RjiPanel.export_btn', 'Export')} disabled={busy} onPress={exp} />} /></Card>
    {!items || err ? <LoadState loading={!items && !err} err={err} onRetry={load} /> : items.length === 0 ? <LoadState empty={$t('app.screens.RjiPanel.activity_empty', 'Nothing yet.')} /> :
      <Card>{items.map((a, i) => <Row key={i} title={a.action.replace(/^rji\./, '')} sub={`${when(a.at)}${a.detail ? ` · ${a.detail}` : ''}`} />)}</Card>}
    <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RjiPanel.activity_note', 'The last 100 things RJI AI did for you.')}</Text>
  </View>;
}

function MemoryTab({ show }: P) {
  const on = useFlag('rji'); /* vl10: own rows stay visible and deletable with only rji on */ const [items, setItems] = useState<Item[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<{ items: Item[] }>('GET', '/rji/memory').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const forget = async (m: Item) => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.forget_ask', 'Forget this?'), message: m.text, ok: $t('app.screens.RjiPanel.forget', 'Forget'), destructive: true }))) return;
    call<{ items: Item[] }>('DELETE', `/rji/memory/${m.id}`).then(r => { setItems(r.items); show($t('app.screens.RjiPanel.forgotten', 'Forgotten')); }).catch(e => show(e?.message ?? 'Not deleted', 'err'));
  };
  const forgetAll = async () => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.forget_all_ask', 'Forget everything RJI AI remembers?'), ok: $t('app.screens.RjiPanel.forget_all', 'Forget all'), destructive: true }))) return;
    call<{ items: Item[] }>('DELETE', '/rji/memory').then(r => { setItems(r.items); show($t('app.screens.RjiPanel.forgotten', 'Forgotten')); }).catch(e => show(e?.message ?? 'Not deleted', 'err'));
  };
  if (!on) return <Off />;
  if (!items || err) return <LoadState loading={!items && !err} err={err} onRetry={load} />;
  if (items.length === 0) return <LoadState empty={$t('app.screens.RjiPanel.memory_empty', 'RJI AI remembers nothing yet.')} />;
  return <View><Card>{items.map(m => <Row key={m.id} title={m.text} sub={when(m.at)} right={<Btn small kind="ghost" title={$t('app.screens.RjiPanel.forget', 'Forget')} onPress={() => forget(m)} />} />)}</Card>
    <Btn kind="danger" small title={$t('app.screens.RjiPanel.forget_all', 'Forget all')} onPress={forgetAll} style={{ marginTop: S.md }} /></View>;
}

function HistoryTab({ show }: P) {
  const on = useFlag('rji'); /* vl10: same as memory */ const [items, setItems] = useState<Conv[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<{ items: Conv[] }>('GET', '/rji/conversations').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const del = async (c: Conv) => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.conv_delete_ask', 'Delete this conversation?'), message: c.title, ok: $t('app.screens.RjiPanel.delete', 'Delete'), destructive: true }))) return;
    call('DELETE', `/rji/conversations/${c.id}`).then(() => { show($t('app.screens.RjiPanel.deleted', 'Deleted')); load(); }).catch(e => show(e?.message ?? 'Not deleted', 'err'));
  };
  if (!on) return <Off />;
  if (!items || err) return <LoadState loading={!items && !err} err={err} onRetry={load} />;
  if (items.length === 0) return <LoadState empty={$t('app.screens.RjiPanel.history_empty', 'No conversations yet.')} />;
  return <Card>{items.map(c => <Row key={c.id} title={c.title || $t('app.screens.RjiPanel.untitled', 'Conversation')} sub={`${when(c.at)} · ${c.messages}`}
    right={<Btn small kind="ghost" title={$t('app.screens.RjiPanel.delete', 'Delete')} onPress={() => del(c)} />} />)}</Card>;
}

function RemindersTab({ show }: P) {
  const [items, setItems] = useState<Item[] | null>(null); const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [at, setAt] = useState('');
  const load = () => { setErr(null); call<{ items: Item[] }>('GET', '/rji/reminders').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(load, []);
  const add = () => call('POST', '/rji/reminders', { text: text.trim(), when: at.trim() || null }).then(() => { setText(''); setAt(''); show($t('app.screens.RjiPanel.reminder_added', 'Reminder added')); load(); }).catch(e => show(e?.message ?? 'Not added', 'err'));
  const del = async (r: Item) => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.reminder_delete_ask', 'Delete this reminder?'), message: r.text, ok: $t('app.screens.RjiPanel.delete', 'Delete'), destructive: true }))) return;
    call<{ items: Item[] }>('DELETE', `/rji/reminders/${r.id}`).then(x => setItems(x.items)).catch(e => show(e?.message ?? 'Not deleted', 'err'));
  };
  return <View>
    <Card><Field label={$t('app.screens.RjiPanel.reminder_text', 'Remind me to')} value={text} onChangeText={setText} maxLength={500} />
      <Field label={$t('app.screens.RjiPanel.reminder_when', 'When (optional)')} value={at} onChangeText={setAt} maxLength={60} />
      <Btn small title={$t('app.screens.RjiPanel.add', 'Add')} disabled={!text.trim()} onPress={add} style={{ marginTop: S.sm }} /></Card>
    {!items || err ? <LoadState loading={!items && !err} err={err} onRetry={load} /> : items.length === 0 ? <LoadState empty={$t('app.screens.RjiPanel.reminders_empty', 'No reminders.')} /> :
      <Card>{items.map(r => <Row key={r.id} title={r.text} sub={r.when ?? ''} right={<Btn small kind="ghost" title={$t('app.screens.RjiPanel.delete', 'Delete')} onPress={() => del(r)} />} />)}</Card>}
  </View>;
}

function VoiceTab() {
  const on = useFlag('rjiVoice'); const k = useSky(); const [text, setText] = useState(''); const [url, setUrl] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => () => { Speech.stop(); }, []);
  const say = () => { setBusy(true); setErr(null); setUrl(null);
    call<Speak>('POST', '/rji/voice/say', { text: text.trim() }).then(r => {
      if (r.engine === 'server' && r.url) setUrl(r.url);
      else if (r.engine === 'device' && r.text) Speech.speak(r.text, { language: r.lang, rate: r.rate ?? 1 });
      else setErr($t('app.screens.RjiPanel.no_voice', 'No voice is available for this language yet.'));
    }).catch(e => setErr(e?.message ?? 'Could not read aloud')).finally(() => setBusy(false)); };
  if (!on) return <Off />;
  return <Card><Field label={$t('app.screens.RjiPanel.say_label', 'Text to read aloud')} value={text} onChangeText={setText} multiline maxLength={1500} />
    <Btn small title={busy ? '…' : $t('app.screens.RjiPanel.say', 'Read aloud')} disabled={busy || !text.trim()} onPress={say} style={{ marginTop: S.sm }} />
    {url ? <View style={{ marginTop: S.md }}><AudioPlayer url={url} title={$t('app.screens.RjiAi.rji_ai', 'RJI AI')} start /></View> : null}
    {err ? <Text style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RjiPanel.say_note', 'Automated voice by RJI AI.')}</Text>}</Card>;
}

function PlanTab() {
  const on = useFlag('rjiEditor'); const k = useSky(); const [script, setScript] = useState(''); const [sec, setSec] = useState('30'); const [style, setStyle] = useState<typeof STYLES[number]>('reel');
  const [plan, setPlan] = useState<Plan | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const go = () => { setBusy(true); setErr(null);
    call<Plan>('POST', '/rji/studio/plan-edit', { script: script.trim(), durationSec: Math.min(600, Math.max(3, parseFloat(sec) || 30)), style }).then(setPlan).catch(e => setErr(e?.message ?? 'No plan')).finally(() => setBusy(false)); };
  if (!on) return <Off />;
  return <View><Card>
    <Field label={$t('app.screens.RjiPanel.script', 'Your script')} value={script} onChangeText={setScript} multiline maxLength={4000} />
    <Field label={$t('app.screens.RjiPanel.seconds', 'Length in seconds')} value={sec} onChangeText={setSec} keyboardType="numeric" maxLength={3} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{STYLES.map(s => <Chip key={s} label={s} active={style === s} color={k.accent} onPress={() => setStyle(s)} />)}</View>
    <Btn small title={busy ? '…' : $t('app.screens.RjiPanel.plan', 'Plan the edit')} disabled={busy || script.trim().length < 10} onPress={go} style={{ marginTop: S.md }} />
    {err ? <Text style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}</Card>
    {plan ? <Card><Text style={[T.small, { color: k.soft }]}>{plan.label}</Text>
      {plan.shots.map(s => <Row key={s.n} title={`${s.n}. ${s.show}`} sub={`${s.at}s · ${s.sec}s`} />)}
      <Row title={$t('app.screens.RjiPanel.tracks', 'Tracks')} sub={plan.tracks.map(t => `${t.id} (${t.items.length})`).join(' · ')} />
      <Row title={$t('app.screens.RjiPanel.voiceover', 'Voice-over')} sub={`${plan.voiceOver.text}\n${plan.voiceOver.how}`} /></Card> : null}
  </View>;
}

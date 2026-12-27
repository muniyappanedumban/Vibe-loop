// RAJI panel (#12 user panel, #15 voice and edit plan): activity, export, memory, history, reminders, read aloud, plan an edit.
// Each tab hides behind the switch its server route checks (features.rji master; memory and history need only rji so people can always see and delete their rows; rjiVoice, rjiEditor). All OFF until the owner turns them on.
// Deleting asks first with the app's own dialog (lib/dialog confirm), never the phone's pop-up.
import { saveText } from '../lib/savePng';
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import * as Speech from 'expo-speech';
import { t as $t, useConfig } from '../lib/config';
import { Screen, Header, Card, Btn, Chip, Field, Row, Segmented, useToast, LoadState, ToggleRow } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { confirm } from '../lib/dialog';
import { useSkyline } from '../theme/skylineHooks';
import { SkylinePills } from '../components/SkylinePills';
import { AudioPlayer } from '../components/AudioPlayer';
import { date, dateTime } from '../lib/locale';
import { cameFrom } from '../lib/rajiTrust';
import { dueWords, type Due } from '../lib/rajiWords';
import { FadingMemory } from '../handy/live/Raji';

type Item = Due & { id: string; text: string; kind?: string; at?: number; by?: string; editedAt?: number; used?: number; usedAt?: number };
type Guess = { key: string; text: string; from: number };
type Act = { at: number; action: string; detail: string };
type Conv = { id: string; title: string; at?: number; messages: number; pinned?: boolean; archived?: boolean ; noMemory?: boolean };
type Speak = { engine: 'server' | 'device' | 'none'; url?: string; text?: string; lang: string; rate?: number };
type Plan = { lang: string; durationSec: number; tracks: { id: string; items: unknown[] }[]; shots: { n: number; at: number; sec: number; show: string }[]; voiceOver: { how: string; text: string }; label: string };
type Tab = 'activity' | 'memory' | 'history' | 'reminders' | 'voice' | 'plan';
const STYLES = ['reel', 'talk', 'explainer', 'promo', 'story'] as const;
const STYLE_NAME = (): Record<typeof STYLES[number], string> => ({ reel: $t('app.screens.RjiPanel.style_video', 'Short video'), talk: $t('app.screens.RjiPanel.style_talk', 'Me talking'), explainer: $t('app.screens.RjiPanel.style_explain', 'Explain something'),
  promo: $t('app.screens.RjiPanel.style_promo', 'Show a product'), story: $t('app.screens.RjiPanel.style_story', 'Story') });

const useFlag = (k: string) => useConfig(x => (x.cfg.features as any).rji === true && (k === 'rji' || (x.cfg.features as any)[k] === true));
function useSky() { const sky = useSkyline('glow'); return { accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft }; }
const when = (ms?: number) => ms ? dateTime(ms) : '';
const Off = () => <Card><Text style={T.small}>{$t('app.screens.RjiPanel.off', 'This is not switched on yet.')}</Text></Card>;

export function RjiPanel({ route }: { route?: { params?: { tab?: Tab } } }) {
  const sky = useSkyline('glow'); const on = useFlag('rji'); const [tab, setTab] = useState<Tab>(route?.params?.tab ?? 'activity'); const { toast, show } = useToast();
  if (!on) return <Screen><Header title={$t('app.screens.RjiPanel.title', 'RAJI: my data')} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji']} /></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.RjiPanel.title', 'RAJI: my data')} sub={$t('app.screens.RjiPanel.sub', 'What RAJI did, remembers and keeps for you')} />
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
  const load = () => { setErr(null); call<{ items: Act[] }>('GET', '/rji/activity').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? $t('app.screens.RjiPanel.fb1', 'Could not load'))); };
  useEffect(load, []);
  const exp = async () => { setBusy(true); try {
    const d = await call<any>('GET', '/rji/export', undefined, 60000); const json = JSON.stringify(d, null, 2);
    await saveText(json, 'loopvib-raji-data', 'json');
  } catch (e: any) { show(e?.message ?? $t('app.screens.RjiPanel.fb2', 'Could not export'), 'err'); } finally { setBusy(false); } };
  return <View>
    <Card><Row title={$t('app.screens.RjiPanel.export', 'Export my RAJI data')} sub={$t('app.screens.RjiPanel.export_sub', 'Settings, memory, reminders and chats as a file you can save or share')}
      right={<Btn small title={busy ? '…' : $t('app.screens.RjiPanel.export_btn', 'Export')} disabled={busy} onPress={exp} />} /></Card>
    {!items || err ? <LoadState loading={!items && !err} err={err} onRetry={load} /> : items.length === 0 ? <LoadState empty={$t('app.screens.RjiPanel.activity_empty', 'Nothing yet.')} /> :
      <Card>{items.map((a, i) => <Row key={i} title={a.action.replace(/^rji\./, '')} sub={`${when(a.at)}${a.detail ? ` · ${a.detail}` : ''}`} />)}</Card>}
    <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RjiPanel.activity_note', 'The last 100 things RAJI did for you.')}</Text>
  </View>;
}

const MEMORY_KINDS = ['fact', 'preference', 'language', 'writing', 'work', 'business', 'app'];
const kindName = (k: string): string => ({ fact: $t('app.screens.RjiPanel.kind_fact', 'About me'), preference: $t('app.screens.RjiPanel.kind_preference', 'What I like'), language: $t('app.screens.RjiPanel.kind_language', 'Language'), writing: $t('app.screens.RjiPanel.kind_writing', 'How I write'), work: $t('app.screens.RjiPanel.kind_work', 'Work'), business: $t('app.screens.RjiPanel.kind_business', 'My business'), app: $t('app.screens.RjiPanel.kind_app', 'How I use LoopVib') } as Record<string, string>)[k] ?? k;
function MemoryTab({ show }: P) {
  const on = useFlag('rji'); /* vl10: own rows stay visible and deletable with only rji on */ const [items, setItems] = useState<Item[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [days, setDays] = useState(0); const [d, setD] = useState<{ id?: string; text: string; kind: string }>({ text: '', kind: 'fact' });
  const [from, setFrom] = useState(false), [gs, setGs] = useState<Guess[]>([]), [mem, setMem] = useState<boolean | null>(null);      // where a memory came from (rajiMemoryFrom, OFF)
  const told = (k: Guess, right: boolean) => call<{ items: Item[]; guesses: Guess[] }>('POST', '/rji/memory/guess', { key: k.key, right }).then(r => { setItems(r.items); setGs(r.guesses); show(right ? $t('app.screens.RjiPanel.saved', 'Saved') : $t('app.screens.RjiPanel.forgotten', 'Forgotten')); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb3', 'Not saved'), 'err'));
  const keepNew = (v: boolean) => { setMem(v); call('PUT', '/rji/settings', { switches: { memory: v } }).then(load).catch(e => { setMem(!v); show(e?.message ?? $t('app.screens.RjiPanel.fb4', 'Not saved'), 'err'); }); };
  useEffect(() => { if (on && from) call<{ switches: Record<string, boolean> }>('GET', '/rji/settings').then(s => setMem(s.switches.memory !== false)).catch(() => {}); }, [on, from]);
  const load = () => { setErr(null); call<{ items: Item[]; days?: number; from?: boolean; guesses?: Guess[] }>('GET', '/rji/memory').then(r => { setItems(r.items); setDays(r.days ?? 0); setFrom(r.from === true); setGs(r.guesses ?? []); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiPanel.fb5', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on]);
  const save = () => { const b = { text: d.text.trim(), kind: d.kind }; (d.id ? call('PATCH', `/rji/memory/${d.id}`, b) : call('POST', '/rji/memory', b)).then(() => { setD({ text: '', kind: 'fact' }); show($t('app.screens.RjiPanel.saved', 'Saved')); load(); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb6', 'Not saved'), 'err')); };
  const keep = async (n: number) => {
    if (n && (!days || n < days) && items?.length && !(await confirm({ title: $t('app.screens.RjiPanel.keep_ask', 'Forget older things?'), message: $t('app.screens.RjiPanel.keep_ask_sub', 'Anything RAJI has remembered for longer than this is deleted.'), ok: $t('app.screens.RjiPanel.save', 'Save'), destructive: true }))) return;
    call('PUT', '/rji/settings', { memoryDays: n }).then(load).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb7', 'Not saved'), 'err')); };
  const forget = async (m: Item) => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.forget_ask', 'Forget this?'), message: m.text, ok: $t('app.screens.RjiPanel.forget', 'Forget'), destructive: true }))) return;
    call<{ items: Item[] }>('DELETE', `/rji/memory/${m.id}`).then(r => { setItems(r.items); show($t('app.screens.RjiPanel.forgotten', 'Forgotten')); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb8', 'Not deleted'), 'err'));
  };
  const forgetAll = async () => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.forget_all_ask', 'Forget everything RAJI remembers?'), ok: $t('app.screens.RjiPanel.forget_all', 'Forget all'), destructive: true }))) return;
    call<{ items: Item[] }>('DELETE', '/rji/memory').then(r => { setItems(r.items); show($t('app.screens.RjiPanel.forgotten', 'Forgotten')); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb9', 'Not deleted'), 'err'));
  };
  if (!on) return <Off />;
  if (!items || err) return <LoadState loading={!items && !err} err={err} onRetry={load} />;
  const kind = kindName;
  const top = <View><Card><Field label={d.id ? $t('app.screens.RjiPanel.memory_change', 'Change what RAJI remembers') : $t('app.screens.RjiPanel.memory_add', 'Remember this about me')} value={d.text} onChangeText={t => setD({ ...d, text: t })} maxLength={500} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>{MEMORY_KINDS.map(k => <Chip key={k} label={kind(k)} active={d.kind === k} onPress={() => setD({ ...d, kind: k })} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><Btn small title={$t('app.screens.RjiPanel.save', 'Save')} disabled={!d.text.trim()} onPress={save} />{d.id ? <Btn small kind="ghost" title={$t('app.screens.RjiPanel.cancel', 'Cancel')} onPress={() => setD({ text: '', kind: 'fact' })} /> : null}</View>
      <Text style={T.small}>{$t('app.screens.RjiPanel.memory_never', 'RAJI never remembers passwords, PINs, OTPs or card numbers.')}</Text></Card>
    <Card><Text style={T.small}>{$t('app.screens.RjiPanel.keep', 'How long RAJI remembers')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{[0, 30, 90, 365].map(n => <Chip key={n} label={n ? $t('app.screens.RjiPanel.keep_days', '{n} days').replace('{n}', String(n)) : $t('app.screens.RjiPanel.keep_always', 'Until I delete it')} active={days === n} onPress={() => keep(n)} />)}</View></Card></View>;
  const guessed = from && (gs.length || mem !== null) ? <Card>{mem !== null ? <ToggleRow label={$t('app.screens.RjiPanel.keep_new', 'Remember new things')} value={mem} onChange={keepNew} /> : null}
    {gs.map(g => <View key={g.key} style={{ marginTop: S.sm }}><Text style={T.body}>{g.text}</Text><Text style={T.small}>{$t('app.screens.RjiPanel.guessed', 'Guessed from your last {n} posts · not sure · not used yet').replace('{n}', String(g.from))}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 }}><Btn small title={$t('app.screens.RjiPanel.guess_yes', 'Yes, right')} onPress={() => told(g, true)} /><Btn small kind="ghost" title={$t('app.screens.RjiPanel.forget', 'Forget')} onPress={() => told(g, false)} /></View></View>)}</Card> : null;
  if (items.length === 0) return <View>{top}{guessed}<LoadState empty={$t('app.screens.RjiPanel.memory_empty', 'RAJI remembers nothing yet.')} /></View>;
  const needed = (m: Item) => call<{ items: Item[] }>('PATCH', `/rji/memory/${m.id}`, { text: m.text, kind: m.kind ?? 'fact' }).then(r => { setItems(r.items); show($t('app.screens.RjiPanel.saved', 'Saved')); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb6', 'Not saved'), 'err'));      // the same words again: still needed
  return <View>{top}{guessed}<FadingMemory items={items} onKeep={needed} onForget={forget} /><Card>{items.map(m => <Row key={m.id} title={m.text} sub={`${kind(m.kind ?? 'fact')} · ${from ? cameFrom(m, date, $t) : when(m.at)}`} right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', maxWidth: '50%', gap: 4 }}><Btn small kind="ghost" title={from ? $t('app.screens.RjiPanel.correct', 'Correct') : $t('app.screens.RjiPanel.edit', 'Edit')} onPress={() => setD({ id: m.id, text: m.text, kind: m.kind ?? 'fact' })} /><Btn small kind="ghost" title={$t('app.screens.RjiPanel.forget', 'Forget')} onPress={() => forget(m)} /></View>} />)}</Card>
    <Btn kind="danger" small title={$t('app.screens.RjiPanel.forget_all', 'Forget all')} onPress={forgetAll} style={{ marginTop: S.md }} /></View>;
}

function HistoryTab({ show }: P) {
  const on = useFlag('rji'); /* vl10: same as memory */ const [items, setItems] = useState<Conv[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [q, setQ] = useState(''); const [arch, setArch] = useState(false); const [ren, setRen] = useState<{ id: string; title: string } | null>(null);
  const ask = useNewest(); const load = () => { setErr(null); ask(call<{ items: Conv[] }>('GET', `/rji/conversations?q=${encodeURIComponent(q.trim())}&archived=${arch}`), r => setItems(r.items), e => setErr(e?.message ?? $t('app.screens.RjiPanel.fb10', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on, arch]);      // eslint-disable-line react-hooks/exhaustive-deps
  const edit = (c: Conv, b: Partial<Conv>) => call('PATCH', `/rji/conversations/${c.id}`, b).then(() => { setRen(null); load(); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb11', 'Not saved'), 'err'));
  const del = async (c: Conv) => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.conv_delete_ask', 'Delete this conversation?'), message: c.title, ok: $t('app.screens.RjiPanel.delete', 'Delete'), destructive: true }))) return;
    call('DELETE', `/rji/conversations/${c.id}`).then(() => { show($t('app.screens.RjiPanel.deleted', 'Deleted')); load(); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb12', 'Not deleted'), 'err'));
  };
  if (!on) return <Off />;
  const top = <View><Field label={$t('app.screens.RjiPanel.conv_search', 'Search conversations')} value={q} onChangeText={setQ} onSubmitEditing={load} returnKeyType="search" />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.sm }}><Chip label={$t('app.screens.RjiPanel.conv_all', 'Conversations')} active={!arch} onPress={() => setArch(false)} /><Chip label={$t('app.screens.RjiPanel.conv_archived', 'Archived')} active={arch} onPress={() => setArch(true)} /></View>
    {ren ? <Card><Field label={$t('app.screens.RjiPanel.conv_rename', 'Rename')} value={ren.title} onChangeText={t => setRen({ ...ren, title: t })} maxLength={60} />
      <Btn small title={$t('app.screens.RjiPanel.save', 'Save')} disabled={!ren.title.trim()} onPress={() => edit({ id: ren.id } as Conv, { title: ren.title.trim() })} /></Card> : null}</View>;
  if (!items || err) return <View>{top}<LoadState loading={!items && !err} err={err} onRetry={load} /></View>;
  if (items.length === 0) return <View>{top}<LoadState empty={q.trim() ? $t('app.screens.RjiPanel.conv_none', 'Nothing matches that.') : $t('app.screens.RjiPanel.history_empty', 'No conversations yet.')} /></View>;
  return <View>{top}<Card>{items.map(c => <Row key={c.id} title={(c.pinned ? $t('app.screens.RjiPanel.pinned', 'Pinned') + ' · ' : '') + (c.title || $t('app.screens.RjiPanel.untitled', 'Conversation'))} sub={`${when(c.at)} · ${c.messages}`}
    right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', maxWidth: '50%', gap: 4 }}>
      <Btn small kind="ghost" title={c.pinned ? $t('app.screens.RjiPanel.unpin', 'Unpin') : $t('app.screens.RjiPanel.pin', 'Pin')} onPress={() => edit(c, { pinned: !c.pinned })} />
      <Btn small kind="ghost" title={$t('app.screens.RjiPanel.conv_rename', 'Rename')} onPress={() => setRen({ id: c.id, title: c.title })} />
      <Btn small kind="ghost" title={c.noMemory ? $t('app.screens.RjiPanel.memory_use', 'Use memory') : $t('app.screens.RjiPanel.memory_not', 'No memory')} onPress={() => edit(c, { noMemory: !c.noMemory })} />
      <Btn small kind="ghost" title={c.archived ? $t('app.screens.RjiPanel.unarchive', 'Unarchive') : $t('app.screens.RjiPanel.archive', 'Archive')} onPress={() => edit(c, { archived: !c.archived })} />
      <Btn small kind="ghost" title={$t('app.screens.RjiPanel.delete', 'Delete')} onPress={() => del(c)} /></View>} />)}</Card></View>;
}

function RemindersTab({ show }: P) {
  const [items, setItems] = useState<Item[] | null>(null); const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [at, setAt] = useState('');
  const load = () => { setErr(null); call<{ items: Item[] }>('GET', '/rji/reminders').then(r => setItems(r.items)).catch(e => setErr(e?.message ?? $t('app.screens.RjiPanel.fb13', 'Could not load'))); };
  useEffect(load, []);
  const add = () => call<Item>('POST', '/rji/reminders', { text: text.trim(), when: at.trim() || null }).then(r => { setText(''); setAt(''); show($t('app.screens.RjiPanel.reminder_set', 'Reminder set: {t}').replace('{t}', () => dueWords($t, r, dateTime))); load(); }).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb14', 'Not added'), 'err'));
  const del = async (r: Item) => {
    if (!(await confirm({ title: $t('app.screens.RjiPanel.reminder_delete_ask', 'Delete this reminder?'), message: r.text, ok: $t('app.screens.RjiPanel.delete', 'Delete'), destructive: true }))) return;
    call<{ items: Item[] }>('DELETE', `/rji/reminders/${r.id}`).then(x => setItems(x.items)).catch(e => show(e?.message ?? $t('app.screens.RjiPanel.fb15', 'Not deleted'), 'err'));
  };
  return <View>
    <Card><Field label={$t('app.screens.RjiPanel.reminder_text', 'Remind me to')} value={text} onChangeText={setText} maxLength={500} />
      <Field label={$t('app.screens.RjiPanel.reminder_when_eg', 'When, for example: every day at 9 pm')} value={at} onChangeText={setAt} maxLength={60} />
      <Btn small title={$t('app.screens.RjiPanel.add', 'Add')} disabled={!text.trim()} onPress={add} style={{ marginTop: S.sm }} /></Card>
    {!items || err ? <LoadState loading={!items && !err} err={err} onRetry={load} /> : items.length === 0 ? <LoadState empty={$t('app.screens.RjiPanel.reminders_empty', 'No reminders.')} /> :
      <Card>{items.map(r => <Row key={r.id} title={r.text} sub={dueWords($t, r, dateTime)} right={<Btn small kind="ghost" title={$t('app.screens.RjiPanel.delete', 'Delete')} onPress={() => del(r)} />} />)}</Card>}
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
    }).catch(e => setErr(e?.message ?? $t('app.screens.RjiPanel.fb16', 'Could not read aloud'))).finally(() => setBusy(false)); };
  if (!on) return <Off />;
  return <Card><Field label={$t('app.screens.RjiPanel.say_label', 'Text to read aloud')} value={text} onChangeText={setText} multiline maxLength={1500} />
    <Btn small title={busy ? '…' : $t('app.screens.RjiPanel.say', 'Read aloud')} disabled={busy || !text.trim()} onPress={say} style={{ marginTop: S.sm }} />
    {url ? <View style={{ marginTop: S.md }}><AudioPlayer url={url} title={$t('app.screens.RjiAi.rji_ai', 'RAJI')} start /></View> : null}
    {err ? <Text style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.screens.RjiPanel.say_note', 'Automated voice by RAJI.')}</Text>}</Card>;
}

function PlanTab() {
  const on = useFlag('rjiEditor'); const k = useSky(); const [script, setScript] = useState(''); const [sec, setSec] = useState('30'); const [style, setStyle] = useState<typeof STYLES[number]>('reel');
  const [plan, setPlan] = useState<Plan | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const go = () => { setBusy(true); setErr(null);
    call<Plan>('POST', '/rji/studio/plan-edit', { script: script.trim(), durationSec: Math.min(600, Math.max(3, parseFloat(sec) || 30)), style }).then(setPlan).catch(e => setErr(e?.message ?? $t('app.screens.RjiPanel.fb17', 'No plan'))).finally(() => setBusy(false)); };
  if (!on) return <Off />;
  return <View><Card>
    <Field label={$t('app.screens.RjiPanel.script', 'Your script')} value={script} onChangeText={setScript} multiline maxLength={4000} />
    <Field label={$t('app.screens.RjiPanel.seconds', 'Length in seconds')} value={sec} onChangeText={setSec} keyboardType="numeric" maxLength={3} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{STYLES.map(s => <Chip key={s} label={STYLE_NAME()[s]} active={style === s} color={k.accent} onPress={() => setStyle(s)} />)}</View>
    <Btn small title={busy ? '…' : $t('app.screens.RjiPanel.plan', 'Plan the edit')} disabled={busy || script.trim().length < 10} onPress={go} style={{ marginTop: S.md }} />
    {err ? <Text style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}</Card>
    {plan ? <Card><Text style={[T.small, { color: k.soft }]}>{plan.label}</Text>
      {plan.shots.map(s => <Row key={s.n} title={`${s.n}. ${s.show}`} sub={`${s.at}s · ${s.sec}s`} />)}
      <Row title={$t('app.screens.RjiPanel.tracks', 'Tracks')} sub={plan.tracks.map(t => `${t.id} (${t.items.length})`).join(' · ')} />
      <Row title={$t('app.screens.RjiPanel.voiceover', 'Voice-over')} sub={`${plan.voiceOver.text}\n${plan.voiceOver.how}`} /></Card> : null}
  </View>;
}

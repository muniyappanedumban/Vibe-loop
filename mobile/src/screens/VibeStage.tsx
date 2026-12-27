// R167-16 VibeStage (features.vibeStage, OFF, and my own off; server: backend/app/vibe_stage.py). Two parts: the running orders a host prepares,
// and the card in a live that shows the scene that is on. Votes and questions are the live's own (LiveExtras): they aren't repeated here.
import React, { useCallback, useEffect, useState } from 'react';
import { AppState, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { confirm } from '../lib/dialog';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';
import { fault, move, newId, tidy, toSave, vibeStageOn, type Kind, type Scene, type Show } from '../lib/vibeStage';

type Mine = { shows: Show[]; maxShows: number; maxScenes: number };
const KINDS: Kind[] = ['talk', 'vote', 'ask', 'choose'];
const kindName = (k: Kind) => ({ talk: $t('app.screens.VibeStage.talk', 'Words'), vote: $t('app.screens.VibeStage.vote', 'Vote'), ask: $t('app.screens.VibeStage.ask', 'Questions'), choose: $t('app.screens.VibeStage.choose', 'Viewers choose') })[k];
const faultText = (w: string) => ({ title: $t('app.screens.VibeStage.f_title', 'Give the show a title of at least 3 letters'), empty: $t('app.screens.VibeStage.f_empty', 'Add at least one scene'), sceneTitle: $t('app.screens.VibeStage.f_scene', 'Give every scene a title of at least 3 letters'),
  options: $t('app.screens.VibeStage.f_options', 'A vote needs 2 to 4 different answers'), choices: $t('app.screens.VibeStage.f_choices', 'Pick 2 to 4 later scenes to choose from') } as Record<string, string>)[w] ?? '';

export function VibeStage() {
  const on = useConfig(s => vibeStageOn(s.cfg.features)); const { toast, show } = useToast();
  const [d, setD] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const [ed, setEd] = useState<Show | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!online()) return; setErr(null); call<Mine>('GET', '/me/vibe-stage').then(setD).catch(e => setErr(e?.message ?? $t('app.screens.VibeStage.no_load', 'Could not load'))); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const save = async (shows: Show[]) => { if (busy) return false; setBusy(true); try { setD(await call<Mine>('PUT', '/me/vibe-stage', { shows })); return true; } catch (e: any) { show(e?.message ?? $t('app.screens.VibeStage.no_save', 'Could not save'), 'err'); return false; } finally { setBusy(false); } };
  const keep = async () => { if (!ed || !d) return; const f = fault(ed); if (f.what) return show(`${f.at >= 0 ? `${f.at + 1}. ` : ''}${faultText(f.what)}`, 'err');
    const x = toSave(ed); if (await save(d.shows.some(s => s.id === x.id) ? d.shows.map(s => (s.id === x.id ? x : s)) : [...d.shows, x])) { setEd(null); show($t('app.screens.VibeStage.saved', 'Saved')); } };
  const drop = async (s: Show) => { if (d && await confirm({ title: $t('app.screens.VibeStage.delete_q', 'Delete this running order?'), message: s.title, ok: $t('app.screens.VibeStage.delete', 'Delete'), destructive: true })) save(d.shows.filter(x => x.id !== s.id)); };
  const set = (i: number, p: Partial<Scene>) => setEd(e => e && { ...e, scenes: e.scenes.map((s, j) => (j === i ? { ...s, ...p } : s)) });
  return <Screen onRefresh={on && online() && !ed ? async () => load() : undefined}>
    <Header title={$t('app.screens.VibeStage.title', 'VibeStage')} sub={$t('app.screens.VibeStage.sub', 'Plan a live your viewers take part in')} />
    {!on ? <Text style={T.small}>{$t('app.screens.VibeStage.off', "VibeStage isn't available right now.")}</Text>
      : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} empty={d && !d.shows.length && !ed ? $t('app.screens.VibeStage.empty', 'No running orders yet. Make one, then open it when you are live.') : null} />}
    {on && d && !ed ? <>
      {d.shows.map(s => <Card key={s.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{s.title}</Text>
        <Text style={T.small}>{s.scenes.map((c, i) => `${i + 1}. ${c.title}`).join(' · ')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small kind="ghost" title={$t('app.screens.VibeStage.edit', 'Edit')} onPress={() => setEd(s)} /><Btn small kind="ghost" title={$t('app.screens.VibeStage.delete', 'Delete')} disabled={busy} onPress={() => drop(s)} /></View></Card>)}
      {d.shows.length < d.maxShows ? <Btn title={$t('app.screens.VibeStage.new', 'New running order')} onPress={() => setEd({ id: newId(d.shows.map(s => s.id)), title: '', scenes: [{ id: 's1', kind: 'talk', title: '', note: '', options: [] }] })} /> : null}
    </> : null}
    {on && d && ed ? <>
      <Field label={$t('app.screens.VibeStage.show_title', 'Title of the show')} value={ed.title} onChangeText={title => setEd({ ...ed, title })} maxLength={80} />
      {ed.scenes.map((s, i) => <Card key={s.id} style={{ marginBottom: S.sm }}>
        <Text style={T.h3}>{i + 1}. {kindName(s.kind)}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>{KINDS.map(k => <Chip key={k} label={kindName(k)} active={s.kind === k} onPress={() => set(i, { kind: k, options: k === 'vote' ? ['', ''] : [] })} />)}</View>
        <Field label={s.kind === 'vote' || s.kind === 'choose' ? $t('app.screens.VibeStage.question', 'Question') : $t('app.screens.VibeStage.words', 'What viewers see')} value={s.title} onChangeText={title => set(i, { title })} maxLength={120} />
        {s.kind === 'vote' ? <>{s.options.map((o, j) => <Field key={j} label={`${$t('app.screens.VibeStage.answer', 'Answer')} ${j + 1}`} value={o} onChangeText={t => set(i, { options: s.options.map((y, k) => (k === j ? t : y)) })} maxLength={60} />)}
          {s.options.length < 4 ? <Btn small kind="ghost" title={$t('app.screens.VibeStage.add_answer', 'Add an answer')} onPress={() => set(i, { options: [...s.options, ''] })} /> : null}</> : null}
        {s.kind === 'choose' ? <><Text style={T.small}>{$t('app.screens.VibeStage.choose_hint', 'Pick the later scenes viewers may choose from. The most votes win.')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>{ed.scenes.slice(i + 1).map((x, k) => <Chip key={x.id} label={`${i + k + 2}. ${x.title || kindName(x.kind)}`} active={s.options.includes(x.id)}
            onPress={() => set(i, { options: s.options.includes(x.id) ? s.options.filter(o => o !== x.id) : s.options.length < 4 ? [...s.options, x.id] : s.options })} />)}</View></> : null}
        <Field label={$t('app.screens.VibeStage.note', 'Note for yourself (viewers never see it)')} value={s.note} onChangeText={note => set(i, { note })} maxLength={500} multiline />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
          {i > 0 ? <Btn small kind="ghost" title={$t('app.screens.VibeStage.up', 'Move up')} onPress={() => setEd({ ...ed, scenes: move(ed.scenes, i, -1) })} /> : null}
          {i < ed.scenes.length - 1 ? <Btn small kind="ghost" title={$t('app.screens.VibeStage.down', 'Move down')} onPress={() => setEd({ ...ed, scenes: move(ed.scenes, i, 1) })} /> : null}
          {ed.scenes.length > 1 ? <Btn small kind="ghost" title={$t('app.screens.VibeStage.remove', 'Remove')} onPress={() => setEd({ ...ed, scenes: tidy(ed.scenes.filter(x => x.id !== s.id)) })} /> : null}</View></Card>)}
      {ed.scenes.length < d.maxScenes ? <Btn kind="ghost" title={$t('app.screens.VibeStage.add_scene', 'Add a scene')} onPress={() => setEd({ ...ed, scenes: [...ed.scenes, { id: newId(ed.scenes.map(x => x.id)), kind: 'talk', title: '', note: '', options: [] }] })} /> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn title={$t('app.screens.VibeStage.save', 'Save')} disabled={busy} onPress={keep} /><Btn kind="ghost" title={$t('app.screens.VibeStage.cancel', 'Cancel')} onPress={() => setEd(null)} /></View>
    </> : null}
    {toast}
  </Screen>;
}

type Now = { on: boolean; title?: string; scene?: { id: string; kind: Kind; title: string }; n?: number; note?: string; last?: boolean; order?: { id: string; kind: Kind; title: string; seen: boolean }[] };
const hint = (k: Kind) => ({ talk: '', vote: $t('app.screens.VibeStage.hint_vote', 'Vote below'), ask: $t('app.screens.VibeStage.hint_ask', 'Send your question below'), choose: $t('app.screens.VibeStage.hint_choose', 'Vote below for what comes next') })[k];
/** In a live: the scene that is on, for everybody; for the host also the note, the order and the way on. */
export function StageCard({ id, host, show }: { id: string; host: boolean; show: (m: string, k?: any) => void }) {
  const on = useConfig(s => vibeStageOn(s.cfg.features)); const [n, setN] = useState<Now | null>(null); const [shows, setShows] = useState<Show[] | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { call<Now>('GET', `/live/${id}/stage`).then(setN).catch(e => { if (e?.status === 403 || e?.status === 404) setN(null); }); }, [id]);
  useEffect(() => { if (!on) return; load(); const t = setInterval(() => { if (AppState.currentState !== 'background') load(); }, 4000); return () => clearInterval(t); }, [on, load]);
  useEffect(() => { if (on && host) call<Mine>('GET', '/me/vibe-stage').then(r => setShows(r.shows)).catch(() => setShows(null)); }, [on, host]);
  if (!on || !n || (!n.on && !(host && shows?.length))) return null;
  const run = async (path: string, body?: unknown) => { if (busy) return; setBusy(true); try { setN(await call<Now>('POST', `/live/${id}/stage${path}`, body)); } catch (e: any) { show(e?.message ?? $t('app.screens.VibeStage.no_save', 'Could not save'), 'err'); } finally { setBusy(false); } };
  if (!n.on || !n.scene) return <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t('app.screens.VibeStage.open', 'Open a stage')}</Text>
    {(shows ?? []).map(s => <Row key={s.id} icon="play" title={s.title} sub={`${s.scenes.length} ${$t('app.screens.VibeStage.scenes', 'scenes')}`} onPress={() => run('', { showId: s.id })} />)}</Card>;
  const sc = n.scene;
  return <Card style={{ marginBottom: S.sm }}><Mo motionKey="glow.interest_chips" trigger={sc.id}>
    <Text style={T.small}>{n.title} · {kindName(sc.kind)}</Text><Text style={T.h2} accessibilityLiveRegion="polite">{sc.title}</Text>
    {!host && hint(sc.kind) ? <Text style={T.small}>{hint(sc.kind)}</Text> : null}</Mo>
    {host ? <>
      {n.note ? <Text style={[T.body, { marginTop: S.sm }]}>{n.note}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{(n.order ?? []).map((o, i) => <Chip key={o.id} label={`${i + 1}. ${o.title}`} active={o.id === sc.id} onPress={o.id === sc.id ? undefined : () => run('/next', { sceneId: o.id, was: sc.id })} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {!n.last ? <Btn small title={sc.kind === 'choose' ? $t('app.screens.VibeStage.go_choice', 'Go to the viewers’ choice') : $t('app.screens.VibeStage.next', 'Next scene')} disabled={busy} onPress={() => run('/next', { was: sc.id })} /> : null}
        <Btn small kind="ghost" title={$t('app.screens.VibeStage.close', 'Close the stage')} disabled={busy} onPress={() => run('/end')} /></View></> : null}
  </Card>;
}

// Chapters on a video post (owner 21 Dec, idea 1; features.studioChapters, OFF; server studio_chapters.py). Everybody who may see the post sees the list;
// its owner names them, adds one at a time, or asks for marks found at scene changes (video_ops "story", when autoHighlights is on). onJump: the player moves there.
import React, { useCallback, useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, LoadState } from './UI';
import { FieldRow } from './FieldRow';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';

type Mark = { at: number; name: string };
const w = (k: string, d: string) => $t('app.components.PostChapters.' + k, d);
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const secs = (v: string) => { const m = v.trim().match(/^(\d{1,3}):([0-5]\d)$/); return m ? Number(m[1]) * 60 + Number(m[2]) : /^\d+$/.test(v.trim()) ? Number(v) : NaN; };

export function PostChapters({ id, mine, video, onJump, show }: { id: string; mine: boolean; video: boolean; onJump?: (at: number) => void; show?: (m: string, k?: any) => void }) {
  const on = useSwitch('studioChapters'); const auto = useSwitch('autoHighlights'); const [xs, setXs] = useState<Mark[] | null>(null); const [bad, setBad] = useState<string | null>(null);
  const [edit, setEdit] = useState(false); const [draft, setDraft] = useState<{ at: string; name: string }[]>([]); const [busy, setBusy] = useState(false);
  // Not read = not shown: Save sends every chapter at once, so an empty list after an error would replace the real one.
  const load = useCallback(() => { setBad(null); if (on && video) call<{ items: Mark[] }>('GET', `/posts/${id}/chapters`).then(r => setXs(r.items)).catch((e: any) => { if (e?.status !== 403 && e?.status !== 404) setBad(e?.message ?? w('fail', 'That did not work')); }); }, [on, video, id]);
  useEffect(() => { setXs(null); setEdit(false); load(); }, [load]);
  if (on && video && mine && !xs && bad) return <LoadState err={bad} onRetry={load} />;
  if (!on || !video || !xs || (!xs.length && !mine)) return null;
  const open = () => { setDraft(xs.map(x => ({ at: clock(x.at), name: x.name }))); setEdit(true); };
  const save = () => { const items = draft.map(d => ({ at: secs(d.at), name: d.name.trim() })).filter(d => isFinite(d.at) && d.name);
    setBusy(true); call<{ items: Mark[] }>('PUT', `/posts/${id}/chapters`, { items }).then(r => { setXs(r.items); setEdit(false); show?.(w('saved', 'Chapters saved')); }).catch(e => show?.(e?.message ?? w('fail', 'That did not work'), 'err')).finally(() => setBusy(false)); };
  const find = () => { setBusy(true); call('POST', `/posts/${id}/suggest`, { kind: 'story' }).then(async () => {
      for (let i = 0; i < 20; i++) { const r = await call<any>('GET', `/posts/${id}/suggest`); if (r.status === 'done') { const cs: { n: number; at: number }[] = r.chapters ?? [];
          setDraft(cs.map(c => ({ at: clock(c.at), name: `${w('part', 'Part')} ${c.n}` }))); if (!cs.length) show?.(w('none_found', 'No clear scene changes. Add them yourself.')); return; }
        if (r.status === 'failed') throw new Error(r.error ?? w('fail', 'That did not work')); await new Promise(z => setTimeout(z, 3000)); } })
    .catch(e => show?.(e?.message ?? w('fail', 'That did not work'), 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginTop: S.sm }}>
    <Text style={[T.h3, { marginBottom: 6 }]}>{w('title', 'Chapters')}</Text>
    {!edit ? <>
      {xs.map(x => <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} key={x.at} accessibilityRole="button" accessibilityLabel={`${clock(x.at)} ${x.name}`} disabled={!onJump} onPress={() => onJump?.(x.at)} style={{ flexDirection: 'row', gap: 10, paddingVertical: 6 }}>
        <Text style={[T.small, { color: linkInk(), fontWeight: '700', minWidth: 44 }]}>{clock(x.at)}</Text><Text style={[T.body, { flex: 1 }]} numberOfLines={2} adjustsFontSizeToFit minimumFontScale={0.85}>{x.name}</Text></Pressable>)}
      {mine ? <Btn small kind="ghost" title={xs.length ? w('edit', 'Change chapters') : w('add', 'Add chapters')} onPress={open} /> : null}
    </> : <>
      {draft.map((d, i) => <FieldRow key={i}>
        <View style={{ width: 80 }}><Field label={w('at', 'At (m:ss)')} value={d.at} onChangeText={v => setDraft(x => x.map((y, j) => j === i ? { ...y, at: v } : y))} /></View>
        <View style={{ flex: 1 }}><Field label={w('name', 'Name')} value={d.name} maxLength={60} onChangeText={v => setDraft(x => x.map((y, j) => j === i ? { ...y, name: v } : y))} /></View>
        <Btn small kind="ghost" icon="trash" title={w('remove', 'Remove')} onPress={() => setDraft(x => x.filter((_, j) => j !== i))} /></FieldRow>)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        <Btn small kind="ghost" icon="plus" title={w('one_more', 'One more')} disabled={draft.length >= 30} onPress={() => setDraft(x => [...x, { at: '', name: '' }])} />
        {auto ? <Btn small kind="ghost" title={w('find', 'RAJI: find them at scene changes')} disabled={busy} onPress={find} /> : null}
        <Btn small title={w('save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={w('cancel', 'Cancel')} onPress={() => setEdit(false)} /></View>
      <Text style={[T.small, { marginTop: 6 }]}>{w('note', 'Chapters are at least 5 seconds apart. The first starts at 0:00.')}</Text>
    </>}
  </Card>;
}

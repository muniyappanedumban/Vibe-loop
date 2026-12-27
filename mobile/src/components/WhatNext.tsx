// Audit A/L2 "What happens next?" (features.whatNext, OFF): the viewer of a video picks the next part; its author sets up to 3 choices, each one of their own videos.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { withChoice } from '../lib/whatNext';
import type { Post } from '../store/useSocial';
import { Btn, Chip, Field } from './UI';
import { C, S, T } from '../theme/tokens';

type Choice = { label: string; post: string }; type Next = { mine: boolean; video: boolean; items: Choice[] };
export const useWhatNext = () => useConfig(s => (s.cfg.features as any).whatNext === true);

/** Under an opened video. In Flicks (`flick`) nothing is asked of the server until the person taps. */
export function WhatNext({ id, navigation, flick }: { id: string; navigation: any; flick?: boolean }) {
  const on = useWhatNext(); const [n, setN] = useState<Next | null>(null); const [edit, setEdit] = useState(false); const [err, setErr] = useState('');
  const load = () => { const who = scope(); setErr(''); return call<Next>('GET', `/posts/${encodeURIComponent(id)}/next`).then(r => (same(who) ? r : null)); };
  useEffect(() => { setN(null); setEdit(false); setErr(''); if (!on || flick || !online()) return; let live = true;
    load().then(r => { if (live) setN(r); }).catch(() => {});   // an extra: nothing is shown when it fails
    return () => { live = false; }; }, [id, on, flick]);
  if (!on) return null;
  const title = $t("app.components.WhatNext.title", "What happens next?"); const ink = flick ? '#fff' : C.ink;
  if (flick && !n) return <View style={{ alignItems: 'flex-start', marginTop: S.sm }}><Btn small kind="lime" title={title} onPress={() => { load().then(setN).catch(e => setErr(e.message)); }} />{err ? <Text accessibilityRole="alert" style={{ color: ink, marginTop: 4 }}>{err}</Text> : null}</View>;
  if (flick && n && !n.items.length) return <Text accessibilityRole="alert" style={{ color: ink, marginTop: S.sm }}>{$t("app.components.WhatNext.gone", "These videos aren’t available any more.")}</Text>;
  if (!n || (!n.items.length && (!n.mine || !n.video))) return null;
  return <View style={{ marginTop: flick ? S.sm : S.lg }}>
    <Text accessibilityRole="header" style={[T.h3, { color: ink, marginBottom: S.sm }]}>{title}</Text>
    {!edit ? <View style={{ gap: S.sm, alignItems: 'flex-start' }}>{n.items.map(c => <Btn key={c.post} small kind="lime" title={c.label} onPress={() => (flick ? navigation.navigate : navigation.push)('PostDetail', { id: c.post })} />)}
      {n.mine && n.video && !flick ? <Btn small kind="ghost" title={n.items.length ? $t("app.components.WhatNext.change", "Change choices") : $t("app.components.WhatNext.add", "Let viewers choose")} onPress={() => setEdit(true)} /> : null}</View>
      : <Editor key={id} id={id} start={n.items} done={x => { if (x) setN(x); setEdit(false); }} />}
  </View>;
}

function Editor({ id, start, done }: { id: string; start: Choice[]; done: (n?: Next) => void }) {
  const [items, setItems] = useState(start); const [mine, setMine] = useState<Post[]>([]); const [next, setNext] = useState<number | null>(0); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const more = async () => { if (busy || next === null) return; setBusy(true); setErr('');
    try { const who = scope(); const r = await call<{ items: Post[]; nextCursor: number | null }>('GET', `/users/me/posts?cursor=${next}`);
      if (same(who)) { setMine(m => [...m, ...r.items.filter(p => (p as any).mediaKind === 'video' && p.id !== id && !m.some(x => x.id === p.id))]); setNext(r.nextCursor); } }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  useEffect(() => { more(); }, []);
  const save = async () => { setBusy(true); setErr(''); try { done(await call<Next>('PUT', `/posts/${encodeURIComponent(id)}/next`, { items })); } catch (e: any) { setErr(e.message); setBusy(false); } };
  return <View style={{ gap: S.sm }}>
    <Text style={T.small}>{$t("app.components.WhatNext.hint", "Pick up to 3 of your own videos and say what each choice is.")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{mine.map(p => <Chip key={p.id} label={p.text?.trim().slice(0, 30) || $t("app.components.WhatNext.video", "Video")} active={items.some(c => c.post === p.id)} onPress={() => setItems(withChoice(items, p.id, p.text ?? ''))} />)}</View>
    {!mine.length && !busy && next === null ? <Text style={T.small}>{$t("app.components.WhatNext.none", "Post another video first.")}</Text> : null}
    {next !== null ? <Btn small kind="ghost" disabled={busy} title={$t("app.components.WhatNext.more", "More videos")} onPress={more} /> : null}
    {items.map((c, i) => <Field key={c.post} label={`${$t("app.components.WhatNext.choice", "Choice")} ${i + 1}`} value={c.label} maxLength={40} onChangeText={v => setItems(items.map(x => (x.post === c.post ? { ...x, label: v } : x)))} />)}
    {err ? <Text accessibilityRole="alert" style={{ color: C.danger }}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t("app.components.WhatNext.save", "Save")} disabled={busy || items.some(c => !c.label.trim())} onPress={save} /><Btn small kind="ghost" title={$t("app.components.WhatNext.cancel", "Cancel")} onPress={() => done()} /></View>
  </View>;
}

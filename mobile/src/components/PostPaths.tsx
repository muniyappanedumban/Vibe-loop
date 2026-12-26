// Choose what happens next (features.loopPaths, OFF): the creator's choices under a post, each opens another post of theirs. Server: loop_paths.py.
import React, { useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { call, online, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, R, S, T } from '../theme/tokens';
import { FilmDoor } from './engines/live27/craft';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, useToast } from './UI';

type Path = { words: string; postId: string }; type Drop = { id: string; text?: string | null; mediaKind?: string | null; kind?: string };
export function PathChoices({ post, dark }: { post: any; dark?: boolean }) {
  const on = useSwitch('loopPaths'), counts = useSwitch('pathStats'); const nav = useNavigation<any>(); const l: Path[] = on && Array.isArray(post?.paths) ? post.paths : []; if (!l.length) return null;
  /** The creator sees how many went each way, never who. The next post opens at once, whatever the answer is. */
  const go = (c: Path) => { if (counts && online() && post?.id) call('POST', `/posts/${encodeURIComponent(post.id)}/choices/pick`, { postId: c.postId }).catch(() => {}); nav.push('PostDetail', { id: c.postId }); };
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }} accessibilityLabel={$t('app.paths.next', 'What happens next?')}>
    {l.map(c => <Pressable key={c.postId} accessibilityRole="button" onPress={() => go(c)} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.md, borderRadius: R.lg, borderWidth: 1, borderColor: dark ? 'rgba(255,255,255,0.7)' : C.line, backgroundColor: dark ? 'rgba(0,0,0,0.5)' : C.violetSoft }}>
      <Text style={{ fontWeight: '700', color: dark ? '#fff' : C.ink }}>{c.words}</Text></Pressable>)}<FilmDoor id={post?.id} /></View>;
}
/** The creator's page: words and a post for each choice. Route: PostChoices { id }. */
export function PostChoices({ route, navigation }: any) {
  const on = useSwitch('loopPaths'); const id = String(route?.params?.id ?? ''), me = useSession(s => s.activeId) ?? ''; const { toast, show } = useToast();
  const [d, setD] = useState<{ items: Path[]; max: number } | null>(null); const [drops, setDrops] = useState<Drop[]>([]); const [err, setErr] = useState<string | null>(null); const [at, setAt] = useState<number | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { if (!on || !online()) return; setErr(null); const p = `/posts/${encodeURIComponent(id)}/choices`;
    Promise.all([call<{ items: Path[]; max: number }>('GET', p), call<{ items: Drop[] }>('GET', `/users/${encodeURIComponent(me)}/posts`)]).then(([a, b]) => { setD(a); setDrops((b.items ?? []).filter(x => x.id !== id)); }).catch(e => setErr(e.message)); };
  useEffect(load, [on, id, me]);
  const title = $t('app.paths.title', 'What happens next');
  if (!on) return <Screen><Header title={title} /><Text style={T.body}>{$t('app.paths.off', 'This isn’t open right now.')}</Text></Screen>;
  if (!d) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const put = (i: number, p: Partial<Path>) => setD({ ...d, items: d.items.map((x, n) => (n === i ? { ...x, ...p } : x)) }); const name = (x?: Drop) => (x?.text ?? '').trim().slice(0, 40) || (x?.mediaKind === 'video' ? $t('app.paths.video', 'Video') : $t('app.paths.post', 'Post'));
  const save = async () => { setBusy(true); try { setD(await call('PUT', `/posts/${encodeURIComponent(id)}/choices`, { items: d.items.map(x => ({ words: x.words.trim(), postId: x.postId })) })); show($t('app.paths.saved', 'Saved')); navigation.goBack(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t('app.paths.sub', 'People choose, and another post of yours opens')} />
    {d.items.map((x, i) => <Card key={i} style={{ marginBottom: S.sm }}><Field label={$t('app.paths.words', 'Words on the button')} value={x.words} onChangeText={v => put(i, { words: v })} maxLength={40} />
      <Btn small kind="ghost" title={x.postId ? name(drops.find(p => p.id === x.postId)) : $t('app.paths.pick', 'Choose a post')} onPress={() => setAt(at === i ? null : i)} />
      {at === i ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{drops.length ? drops.map(p => <Chip key={p.id} label={name(p)} active={p.id === x.postId} onPress={() => { put(i, { postId: p.id }); setAt(null); }} />) : <Text style={T.small}>{$t('app.paths.none', 'Post something else first. Then you can choose it here.')}</Text>}</View> : null}
      <Btn small kind="ghost" title={$t('app.paths.remove', 'Remove')} onPress={() => { setAt(null); setD({ ...d, items: d.items.filter((_, n) => n !== i) }); }} /></Card>)}
    {d.items.length < d.max ? <Btn small kind="ghost" icon="plus" title={$t('app.paths.add', 'Add a choice')} onPress={() => setD({ ...d, items: [...d.items, { words: '', postId: '' }] })} /> : null}
    <Btn style={{ marginTop: S.md }} title={$t('app.paths.save', 'Save')} disabled={busy || d.items.some(x => !x.words.trim() || !x.postId)} onPress={save} /><StoryMap id={id} onOpen={x => navigation.push('PostDetail', { id: x })} /></Screen>{toast}</View>;
}
type Spot = { id: string; words: string; from: string | null; depth: number; back?: boolean; title: string; gone?: boolean; people: number | null };
/** The whole story from this post on, and how many people went each way (features.pathStats, OFF). Only the creator sees it. */
export function StoryMap({ id, onOpen }: { id: string; onOpen: (id: string) => void }) {
  const on = useSwitch('pathStats'); const [rows, setRows] = useState<Spot[]>([]); useEffect(() => { if (!on || !online()) return; let live = true; call<{ items: Spot[] }>('GET', `/posts/${encodeURIComponent(id)}/choices/map`).then(r => { if (live) setRows(r.items); }).catch(() => {}); return () => { live = false; }; }, [on, id]);
  if (!on || rows.length < 2) return null; const all = (r: Spot) => rows.filter(x => x.from === r.from && x.depth === r.depth).reduce((a, x) => a + (x.people ?? 0), 0);
  return <Card style={{ marginTop: S.lg, gap: S.sm }}><Text accessibilityRole="header" style={T.h3}>{$t('app.paths.map', 'Which way people went')}</Text>
    {rows.map((r, i) => { const n = r.people ?? 0, sum = all(r), share = sum ? n / sum : 0, deep = Math.min(r.depth, 6); return <Pressable key={i} accessibilityRole="button" disabled={r.gone} onPress={() => onOpen(r.id)} style={{ marginLeft: deep * 16, minHeight: 44, justifyContent: 'center', gap: 4, borderLeftWidth: r.depth ? 3 : 0, borderLeftColor: C.violetSoft, paddingLeft: r.depth ? S.sm : 0 }}>
      <View style={{ flexDirection: 'row', gap: S.sm }}><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{r.words || $t('app.paths.start', 'The start')}</Text>{r.people === null ? null : <Text style={[T.body, { fontWeight: '800', color: linkInk() }]}>{n === 1 ? $t('app.paths.one', '1 person') : $t('app.paths.n', '{n} people').replace('{n}', String(n))}</Text>}</View>
      {r.people === null ? null : <View accessible={false} style={{ height: 6, borderRadius: 3, backgroundColor: C.track, overflow: 'hidden' }}><View style={{ width: `${Math.round(share * 100)}%`, height: 6, backgroundColor: C.violet }} /></View>}
      <Text style={T.small}>{r.gone ? $t('app.paths.gone', 'This post is not there any more') : r.back ? $t('app.paths.back', 'Goes back to: {t}').replace('{t}', r.title) : r.title}</Text></Pressable>; })}
    <Text style={T.small}>{$t('app.paths.who', 'Each person counts once. Nobody sees who chose what.')}</Text></Card>;
}

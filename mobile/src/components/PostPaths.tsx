// Choose what happens next (features.loopPaths, OFF): the creator's choices under a post, each opens another post of theirs. Server: loop_paths.py.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { call, online, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, useToast } from './UI';

type Path = { words: string; postId: string }; type Drop = { id: string; text?: string | null; mediaKind?: string | null; kind?: string };
export function PathChoices({ post, dark }: { post: any; dark?: boolean }) {
  const on = useSwitch('loopPaths'); const nav = useNavigation<any>(); const l: Path[] = on && Array.isArray(post?.paths) ? post.paths : []; if (!l.length) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }} accessibilityLabel={$t('app.paths.next', 'What happens next?')}>
    {l.map(c => <Pressable key={c.postId} accessibilityRole="button" onPress={() => nav.push('PostDetail', { id: c.postId })} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.md, borderRadius: R.lg, borderWidth: 1, borderColor: dark ? 'rgba(255,255,255,0.7)' : C.line, backgroundColor: dark ? 'rgba(0,0,0,0.5)' : C.violetSoft }}>
      <Text style={{ fontWeight: '700', color: dark ? '#fff' : C.ink }}>{c.words}</Text></Pressable>)}</View>;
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
    <Btn style={{ marginTop: S.md }} title={$t('app.paths.save', 'Save')} disabled={busy || d.items.some(x => !x.words.trim() || !x.postId)} onPress={save} /></Screen>{toast}</View>;
}

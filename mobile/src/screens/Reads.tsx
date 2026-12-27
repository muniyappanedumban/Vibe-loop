import { withParams } from '../components/RouteGuard';
import { SmallPic } from '../components/SmallPic';
// Read and save (owner's 37 parts, 16 Dec; numbers 20 to 23; server reads.py; every switch OFF): long stories, the quiet reading page, parts of a saved board, and what is known about me.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import * as Speech from 'expo-speech';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useShownLang, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { dateTime } from '../lib/locale';
import { showUrl } from '../lib/showUrl';
import { useGet } from '../lib/useGet';
import { onPage, paras, sayParts } from '../lib/reading';
import { Avatar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, R, S, T } from '../theme/tokens';

const K = 'app.screens.Reads.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const; const failed = () => $t(K + 'failed', 'That did not work. Please try again.');
type By = { id: string; name: string; handle: string; avatar?: string | null; hue?: number };
type Story = { id: string; title: string; start: string; minutes: number; at: number; topics: string[]; picture: string | null; by: By };
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t(K + 'off', 'This isn’t available right now.')} of={of} /></Screen>;
const time = (n: number) => (n === 1 ? $t(K + 'one_min', '1 minute') : $t(K + 'mins', '{n} minutes').replace('{n}', String(n)));
const day = (t: number) => dateTime(t, { day: 'numeric', month: 'short' });

export function Reads({ navigation }: any) {
  const on = useSwitch('reads'), page = useSwitch('readsPage'); const [pick, setPick] = useState<{ who: 'all' | 'following'; topic: string }>({ who: 'all', topic: '' }); const [items, setItems] = useState<Story[] | null>(null), [topics, setTopics] = useState<string[]>([]), [next, setNext] = useState<number | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false); const turn = useRef(0);
  const load = useCallback((before?: number) => { if (!on || !online()) return; const my = before ? turn.current : ++turn.current, me = scope(); setErr(null); setBusy(true); if (!before) setItems(null);
    call<{ items: Story[]; topics: string[]; next: number | null }>('GET', `/reads?who=${pick.who}${pick.topic ? `&topic=${encodeURIComponent(pick.topic)}` : ''}${before ? `&before=${before}` : ''}`)
      .then(r => { if (my !== turn.current || !same(me)) return; setItems(l => (before ? [...(l ?? []), ...r.items.filter(x => !(l ?? []).some(y => y.id === x.id))] : r.items)); if (!pick.topic && !before) setTopics(r.topics); setNext(r.next); }).catch(e => { if (my === turn.current && same(me)) setErr(e?.message ?? failed()); }).finally(() => { if (my === turn.current) setBusy(false); }); }, [on, pick]);
  useEffect(() => { load(); }, [load]); const title = $t(K + 'title', 'Reads'); if (!on) return <Off title={title} of={['reads']} />;
  const open = (x: Story) => navigation.navigate(page ? 'ReadStory' : 'PostDetail', { id: x.id });
  return <Screen><Header title={title} sub={$t(K + 'sub', 'Longer stories from people here')} />
    <View style={[wrap, { marginBottom: S.md }]}><Chip label={$t(K + 'all', 'Everybody')} active={pick.who === 'all' && !pick.topic} onPress={() => setPick({ who: 'all', topic: '' })} /><Chip label={$t(K + 'following', 'People I follow')} active={pick.who === 'following'} onPress={() => setPick({ who: 'following', topic: '' })} />
      {topics.map(x => <Chip key={x} label={x} active={pick.topic === x} onPress={() => setPick(p => ({ who: 'all', topic: p.topic === x ? '' : x }))} />)}</View>
    <LoadState loading={!items && !err} err={err} onRetry={() => load()} offline={!online()} empty={items && !items.length ? (pick.who === 'following' ? $t(K + 'none_f', 'Nobody you follow has written a long story yet.') : $t(K + 'none', 'No long stories here yet.')) : null} />
    {items?.map((x, i) => i === 0 && x.picture ? <Card key={x.id} style={{ marginBottom: S.md }} onPress={() => open(x)}><SmallPic uri={showUrl(x.picture) ?? ''} side={170} style={{ width: '100%', height: 170, borderRadius: R.md, backgroundColor: C.violetSoft }} accessibilityIgnoresInvertColors />
        <Text style={[T.h2, { marginTop: S.md }]}>{x.title}</Text><View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center', marginTop: S.sm }}><Avatar name={x.by.name} hue={x.by.hue} uri={x.by.avatar} size={30} /><Text style={[T.small, { flex: 1 }]}>{x.by.name} · {time(x.minutes)}</Text></View></Card>
      : <Card key={x.id} style={{ marginBottom: S.sm }} onPress={() => open(x)}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]} numberOfLines={3}>{x.title}</Text><Text style={[T.small, { marginTop: 4 }]}>{x.by.name} · {time(x.minutes)} · {day(x.at)}</Text></View>
        {x.picture ? <SmallPic uri={showUrl(x.picture) ?? ''} side={64} style={{ width: 64, height: 64, borderRadius: R.sm, backgroundColor: C.violetSoft }} accessibilityIgnoresInvertColors /> : <Avatar name={x.by.name} hue={x.by.hue} uri={x.by.avatar} size={44} />}</View></Card>)}
    {next && items?.length ? <Btn kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy} onPress={() => load(next)} /> : null}
  </Screen>;
}

const SIZES = [16, 18, 21, 25];
function ReadStoryBody({ navigation, route }: any) {
  const on = useSwitch('readsPage') , all = useSwitch('reads'), id = String(route?.params?.id ?? ''); const lang = useShownLang(); const { d, setD, err, load } = useGet<Story & { body: string; mine: boolean; following: boolean }>(on && all && id ? `/reads/${encodeURIComponent(id)}` : null); const { toast, show } = useToast();
  const [size, setSize] = useState(1), [at, setAt] = useState(-1), [busy, setBusy] = useState(false); const run = useRef(0); const body = useMemo(() => paras(d?.body ?? ''), [d?.body]), say = useMemo(() => sayParts(d ? [d.title, ...body] : []), [d, body]);
  const stop = useCallback(() => { run.current++; Speech.stop(); setAt(-1); }, []); useEffect(() => () => { run.current++; Speech.stop(); }, []); useEffect(() => navigation.addListener?.('blur', stop), [navigation, stop]);
  const listen = () => { if (at >= 0) { stop(); return; } const me = ++run.current; const go = (i: number) => { if (me !== run.current) return; if (i >= say.length) { setAt(-1); return; } setAt(i); Speech.speak(say[i], { language: onPage(say[i], lang), onDone: () => go(i + 1), onError: () => { if (me === run.current) { setAt(-1); show($t(K + 'no_voice', 'This phone has no voice for this language.'), 'err'); } } }); }; go(0); };
  const follow = async () => { if (!d || busy) return; setBusy(true); try { await call('POST', `/edges/follow/${d.by.id}`, { on: !d.following }); setD({ ...d, following: !d.following }); } catch (e: any) { show(e?.message ?? failed(), 'err'); } finally { setBusy(false); } };
  if (!on || !all) return <Off title={$t(K + 'title', 'Reads')} of={['readsPage']} />;
  return <View style={{ flex: 1 }}><Screen><Header title="" sub={d ? time(d.minutes) : undefined} /><LoadState loading={!d && !err} err={err} onRetry={load} offline={!online()} />
    {d ? <View style={{ width: '100%', maxWidth: 680, alignSelf: 'center' }}><Text style={T.h1} accessibilityRole="header">{d.title}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center', marginVertical: S.lg }}><Pressable accessibilityRole="link" accessibilityLabel={d.by.name} onPress={() => navigation.navigate('CreatorProfile', { id: d.by.id })} style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center', flex: 1, minHeight: 44 }}><Avatar name={d.by.name} hue={d.by.hue} uri={d.by.avatar} size={40} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{d.by.name}</Text><Text style={T.small}>{day(d.at)}</Text></View></Pressable>
        {d.mine ? null : <Btn small kind={d.following ? 'ghost' : undefined} title={d.following ? $t(K + 'following_on', 'Following') : $t(K + 'follow', 'Follow')} disabled={busy} onPress={follow} />}</View>
      <View style={[wrap, { marginBottom: S.lg }]}><Btn small kind="ghost" icon="play" title={at >= 0 ? $t(K + 'stop', 'Stop') : $t(K + 'listen', 'Listen')} onPress={listen} /><Btn small kind="ghost" icon="text" title={$t(K + 'size', 'Text size')} onPress={() => setSize(s => (s + 1) % SIZES.length)} /><Btn small kind="ghost" icon="bookmark" title={$t(K + 'save', 'Save')} onPress={() => navigation.navigate('Saved', { add: d.id })} /></View>
      {d.picture ? <Image source={{ uri: showUrl(d.picture) ?? undefined }} resizeMode="cover" style={{ width: '100%', aspectRatio: 1.6, borderRadius: R.md, marginBottom: S.lg, backgroundColor: C.violetSoft }} accessibilityIgnoresInvertColors /> : null}
      {body.map((x, i) => <Text key={i} selectable style={[T.body, { fontSize: SIZES[size], lineHeight: Math.round(SIZES[size] * 1.65), marginBottom: S.md }]}>{x}</Text>)}
      <Card style={{ marginTop: S.md }}><Row icon="comment" title={$t(K + 'answer', 'Comments and reactions')} onPress={() => navigation.navigate('PostDetail', { id: d.id })} /></Card></View> : null}</Screen>{toast}</View>;
}

type Post = { id: string; text: string; mediaUrl?: string | null; mediaKind?: string | null }; type Board = { id: string; name: string; mine?: boolean; members?: { id: string; name: string }[]; parts: { id: string; name: string }[]; of: Record<string, string>; posts: Post[] };
function BoardPartsBody({ navigation, route }: any) {
  const on = useSwitch('boardParts'), id = encodeURIComponent(String(route?.params?.id ?? '')); const { d, setD, err, load } = useGet<Board>(on && id ? `/collections/${id}/board` : null); const { toast, show } = useToast();
  const [part, setPart] = useState<string | null>(null), [move, setMove] = useState<string | null>(null), [name, setName] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<any>) => { if (busy || !d) return false; setBusy(true); try { const r = await f(); setD({ ...d, parts: r.parts, of: r.of }); return true; } catch (e: any) { show(e?.message ?? failed(), 'err'); return false; } finally { setBusy(false); } };
  const put = (parts: { id?: string; name: string }[]) => run(() => call('PUT', `/collections/${id}/parts`, { parts })); if (!on) return <Off title={$t(K + 'board', 'Board')} of={['boardParts']} />;
  const cur = d?.parts.find(p => p.id === part), posts = (d?.posts ?? []).filter(p => !cur || d!.of[p.id] === cur.id);
  const save = async () => { const n = (name ?? '').trim(); if (!n || !d) return; if (await put(cur ? d.parts.map(p => (p.id === cur.id ? { ...p, name: n } : p)) : [...d.parts, { name: n }])) setName(null); };
  const away = async () => { if (!cur || !d || !(await confirm({ title: $t(K + 'away_t', 'Take this part away?'), message: $t(K + 'away_m', 'The posts stay on the board.'), ok: $t(K + 'away', 'Take away'), destructive: true }))) return; if (await put(d.parts.filter(p => p.id !== cur.id))) { setPart(null); setName(null); } };
  const tile = (p: Post) => <View key={p.id} style={{ width: '48%', marginBottom: S.md }}><Pressable accessibilityRole="button" accessibilityLabel={p.text || $t(K + 'a_post', 'A post')} onPress={() => navigation.navigate('PostDetail', { id: p.id })}>
      {p.mediaUrl && p.mediaKind !== 'video' ? <Image source={{ uri: showUrl(p.mediaUrl) ?? undefined }} style={{ width: '100%', aspectRatio: 0.9, borderRadius: R.md, backgroundColor: C.violetSoft }} accessibilityIgnoresInvertColors /> : <View style={{ width: '100%', aspectRatio: 0.9, borderRadius: R.md, backgroundColor: C.violetSoft, padding: S.md, justifyContent: 'center' }}><Text style={T.body} numberOfLines={6}>{p.text || (p.mediaKind === 'video' ? $t(K + 'a_video', 'A video') : $t(K + 'a_post', 'A post'))}</Text></View>}</Pressable>
    {d!.parts.length ? <View style={{ height: 6 }} /> : null}{d!.parts.length ? <Chip label={d!.parts.find(x => x.id === d!.of[p.id])?.name ?? $t(K + 'put_in', 'Put in a part')} onPress={() => setMove(move === p.id ? null : p.id)} /> : null}
    {move === p.id ? <View style={[wrap, { marginTop: 6 }]}>{d!.parts.filter(x => x.id !== d!.of[p.id]).map(x => <Chip key={x.id} label={x.name} active onPress={() => run(() => call('PUT', `/collections/${id}/items/${encodeURIComponent(p.id)}/part`, { part: x.id })).then(() => setMove(null))} />)}{d!.of[p.id] ? <Chip label={$t(K + 'no_part', 'No part')} onPress={() => run(() => call('PUT', `/collections/${id}/items/${encodeURIComponent(p.id)}/part`, { part: null })).then(() => setMove(null))} /> : null}</View> : null}</View>;
  return <View style={{ flex: 1 }}><Screen><Header title={d?.name ?? $t(K + 'board', 'Board')} sub={d ? [$t(K + 'n_saved', '{n} saved').replace('{n}', String(d.posts.length)), d.members?.length ? $t(K + 'with', 'with {w}').replace('{w}', d.members.map(m => m.name.split(' ')[0]).join(', ')) : ''].filter(Boolean).join(' · ') : undefined} />
    <LoadState loading={!d && !err} err={err} onRetry={load} offline={!online()} />
    {d ? <><View style={[wrap, { marginBottom: S.md }]}><Chip label={$t(K + 'everything', 'Everything')} active={!cur} onPress={() => { setPart(null); setName(null); }} />{d.parts.map(p => <Chip key={p.id} label={p.name} active={part === p.id} onPress={() => { setPart(p.id); setName(null); }} />)}{d.parts.length < 12 ? <Chip label={$t(K + 'new_part', 'New part')} onPress={() => { setPart(null); setName(''); }} /> : null}</View>
      {cur && name === null ? <View style={[wrap, { marginBottom: S.md }]}><Btn small kind="ghost" title={$t(K + 'rename', 'Change the name')} onPress={() => setName(cur.name)} /><Btn small kind="ghost" title={$t(K + 'away', 'Take away')} disabled={busy} onPress={away} /></View> : null}
      {name !== null ? <Card style={{ marginBottom: S.md }}><Field label={$t(K + 'part_name', 'Name of the part')} value={name} onChangeText={setName} maxLength={30} placeholder={$t(K + 'part_eg', 'Beaches')} /><View style={wrap}><Btn small title={$t(K + 'save', 'Save')} disabled={busy || !name.trim()} onPress={save} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setName(null)} /></View></Card> : null}
      {posts.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' }}>{posts.map(tile)}</View> : <Text style={T.small}>{cur ? $t(K + 'part_empty', 'Nothing in this part yet.') : $t(K + 'board_empty', 'Nothing saved here yet.')}</Text>}
      <Card style={{ marginTop: S.md }}><Row icon="users" title={$t(K + 'together', 'Plan it together')} sub={$t(K + 'together_sub', 'Friends you share it with can add posts and parts')} onPress={() => navigation.navigate('Saved')} /></Card></> : null}</Screen>{toast}</View>;
}

type Known = { group: string; name: string; what: string; who: string; open: string | null };
export function KnownAboutMe({ navigation }: any) {
  const on = useSwitch('knownAboutMe'); const { d, err, load } = useGet<{ items: Known[]; download: string }>(on ? '/me/known' : null); const title = $t(K + 'known', 'What is known about me'); if (!on) return <Off title={title} of={['knownAboutMe']} />;
  const groups = [...new Set((d?.items ?? []).map(x => x.group))];
  return <Screen><Header title={title} sub={$t(K + 'known_sub', 'Only you can open this')} /><LoadState loading={!d && !err} err={err} onRetry={load} offline={!online()} />
    {d ? <>{groups.map(g => <Section key={g} title={g}><Card>{d.items.filter(x => x.group === g).map(x => <Row key={x.name} title={`${x.name}: ${x.what}`} sub={$t(K + 'seen_by', 'Who sees it: {w}').replace('{w}', x.who)} onPress={x.open ? () => navigation.navigate(x.open) : undefined} />)}</Card></Section>)}
      <View style={[wrap, { marginTop: S.md }]}><Btn icon="download" title={$t(K + 'copy', 'Get my copy')} onPress={() => navigation.navigate(d.download)} /></View><Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'known_note', 'You can’t look up another person here. Chats are sealed: LoopVib can’t read them.')}</Text></> : null}</Screen>;
}
/** Opened without the id it shows (old link, stale back stack): says so with a way back, never loads for ever. */
export const ReadStory = withParams(ReadStoryBody, ['id'], 'Story');
/** Opened without the id it shows (old link, stale back stack): says so with a way back, never loads for ever. */
export const BoardParts = withParams(BoardPartsBody, ['id'], 'Board');

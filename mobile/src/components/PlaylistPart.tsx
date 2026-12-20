// The videos of a saved collection as a playlist (owner 16 Dec, M7; features.videoPlaylists, OFF), inside its card on Save Stack: no second collection page.
// They play one after the other; whoever may change the collection may change the order. Server: glow_library.py.
import { vfs } from '../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { isGone } from '../lib/gone';
import { mediaUri } from '../lib/mediaUri';
import { moved } from '../lib/playlist';
import { creator, useSocial, type Post } from '../store/useSocial';
import { Btn, LoadState } from './UI';
import { WatchFeed } from './WatchFeed';

const K = 'app.components.PlaylistPart.';
type List = { id: string; name: string; items: Post[]; others: number };
export function PlaylistPart({ id, navigation }: { id: string; navigation: any }) {
  const blocked = useSocial(s => s.blocked); const [d, setD] = useState<List | null>(null); const [err, setErr] = useState<string | null>(null); const [bad, setBad] = useState(''); const [busy, setBusy] = useState(false); const [start, setStart] = useState<string | null>(null);
  const url = `/collections/${encodeURIComponent(id)}/playlist`;
  const load = useCallback(() => { setErr(null); call<List>('GET', url).then(setD).catch(e => setErr(e?.message ?? $t(K + 'failed', 'Could not load the videos'))); }, [url]);
  useEffect(() => { load(); }, [load]);
  const list = (d?.items ?? []).filter(p => !isGone(blocked, p));
  const move = async (pid: string, by: 1 | -1) => { if (!d) return; const was = d; const ids = moved(list.map(p => p.id), pid, by); const of = new Map(d.items.map(p => [p.id, p] as const)); setBusy(true); setBad(''); setD({ ...d, items: ids.map(i => of.get(i)!) });
    try { await call('PUT', url, { order: ids }); } catch (e: any) { setD(was); setBad(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.')); } finally { setBusy(false); } };
  const arrow = (p: Post, by: 1 | -1, off: boolean) => <Pressable disabled={off || busy} accessibilityRole="button" accessibilityState={{ disabled: off || busy }} accessibilityLabel={`${by < 0 ? $t(K + 'up', 'Move up') : $t(K + 'down', 'Move down')}: ${creator(p.by, p.authors).name}`} onPress={() => move(p.id, by)} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center', opacity: off ? 0.3 : 1 }}><Text style={{ color: C.ink, fontSize: vfs(18) }}>{by < 0 ? '↑' : '↓'}</Text></Pressable>;
  return <View style={{ marginTop: S.sm }}>
    <LoadState loading={!d && !err} err={err} onRetry={load} empty={d && !list.length ? $t(K + 'none', 'No videos in this collection yet. Save a video to it first.') : null} />
    {bad ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{bad}</Text> : null}
    {list.length ? <><Btn small title={$t(K + 'all', 'Play all')} onPress={() => setStart(list[0].id)} />
      {list.map((p, i) => { const who = creator(p.by, p.authors).name; return <View key={p.id} style={{ flexDirection: 'row', alignItems: 'center', minHeight: 52 }}>
        <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'play', 'Play')} ${i + 1}: ${who}${p.text ? `, ${p.text}` : ''}`} onPress={() => setStart(p.id)} style={{ flex: 1, minWidth: 0, minHeight: 44, justifyContent: 'center' }}><Text style={[T.body, { color: C.ink }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{i + 1}. {p.text || who}</Text>{p.text ? <Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{who}</Text> : null}</Pressable>
        {list.length > 1 ? <>{arrow(p, -1, i === 0)}{arrow(p, 1, i === list.length - 1)}</> : null}</View>; })}</> : null}
    {d && d.others && list.length ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'others', 'Saved posts without a video here: {n}').replace('{n}', String(d.others))}</Text> : null}
    {start ? <WatchFeed list="playlist" onward posts={list} start={{ id: start, index: 0 }} more={false} loading={false} failed={false} loadMore={() => {}} abs={x => mediaUri(x)!} who={p => ({ name: creator(p.by, p.authors).name, tag: d?.name })} onClose={() => setStart(null)} onOpen={pid => { setStart(null); navigation.navigate('PostDetail', { id: pid }); }} /> : null}
  </View>;
}

// The Glow profile in our own layout (owner, 16 Dec; features.profileTabs, OFF): Posts, Watch, Passed on and Together, with one large post and
// smaller ones beside it. Used by my own profile and by everybody else's. Passed on: GET /users/{id}/passed-on, always with the first author.
// Together: GET /users/{id}/tagged, posts this person said yes to; what still waits for my yes is one row to the page that already answers it.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { SmallPic } from './SmallPic';
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { call, online } from '../lib/api';
import { useOwn, useOwnWord } from '../lib/own';
import { hueGround, inkOn } from '../lib/contrast';
import { Mo } from '../lib/motionKit';
import { pictureLabel } from '../lib/pictureLabel';
import { isVideoUrl, posterOf } from '../lib/uploads';
import { mediaUri } from '../lib/mediaUri';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { Btn, Card, LoadState, Row, Choices, Segmented } from './UI';

const K = 'app.components.ProfileTabs.';
export const isClip = (p: any) => p.mediaKind === 'video' || p.kind === 'motion' || isVideoUrl(p.mediaUrl);
type Tab = 'posts' | 'watch' | 'passed' | 'together' | 'saved' | 'liked';
type Parts = { reposts?: boolean; together?: boolean } | undefined;

function Tile({ p, h, big, onPress, by }: { p: any; h: number; big?: boolean; onPress: () => void; by: string }) {
  const clip = isClip(p); const pic = clip ? posterOf(p) : mediaUri(p.mediaUrl); const bg = p.bg ?? hueGround(p.hue); const [bad, setBad] = useState(false);
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${pictureLabel(p, by)}${p.text ? `. ${p.text.slice(0, 60)}` : ''}`} style={{ height: h, borderRadius: big ? 20 : 14, overflow: 'hidden', backgroundColor: pic && !bad ? C.line : bg }}>
    {pic && !bad ? <SmallPic uri={pic} side={h} style={{ width: '100%', height: '100%' }} resizeMode="cover" onError={() => setBad(true)} />
      : <Text style={{ padding: big ? 16 : 10, color: p.bg ? inkOn(p.bg) : '#fff', fontWeight: '700', fontSize: big ? 18 : 12, lineHeight: big ? 24 : 16 }} numberOfLines={big ? 8 : 4}>{p.text || p.kind}</Text>}
    {clip ? <View style={{ position: 'absolute', right: 8, bottom: 8, backgroundColor: 'rgba(0,0,0,0.55)', borderRadius: 12, padding: vsp(5) }}><Icon name="play" size={big ? 16 : 11} color="#fff" /></View> : null}
    {p.pinned ? <View accessible accessibilityLabel={$t("app.screens.Hub.pinned", "Pinned")} style={{ position: 'absolute', left: 8, top: 8, backgroundColor: 'rgba(0,0,0,0.55)', borderRadius: 12, padding: vsp(5) }}><Icon name="pin" size={12} color="#fff" /></View> : null}
  </Pressable>;
}

/** One large post, two beside it, then rows of three. */
export function Mosaic({ items, open, by }: { items: any[]; open: (p: any) => void; by: string }) {
  if (!items.length) return null;
  const [a, b, c, ...rest] = items; const rows: any[][] = []; for (let i = 0; i < rest.length; i += 3) rows.push(rest.slice(i, i + 3));
  return <View style={{ gap: 8 }}>
    <View style={{ flexDirection: 'row', gap: 8 }}>
      <View style={{ flex: 2 }}><Tile p={a} big h={248} by={by} onPress={() => open(a)} /></View>
      {b ? <View style={{ flex: 1, gap: 8 }}><Tile p={b} h={c ? 120 : 248} by={by} onPress={() => open(b)} />{c ? <Tile p={c} h={120} by={by} onPress={() => open(c)} /> : null}</View> : null}
    </View>
    {rows.map(r => <View key={r[0].id} style={{ flexDirection: 'row', gap: 8 }}>{[0, 1, 2].map(i => <View key={i} style={{ flex: 1 }}>{r[i] ? <Tile p={r[i]} h={112} by={by} onPress={() => open(r[i])} /> : null}</View>)}</View>)}
  </View>;
}

export function ProfileTabs({ uid, own, name, posts, parts, open, navigation, state, empty, more }: { uid: string; own?: boolean; name: string; posts: any[]; parts: Parts; open: (p: any) => void; navigation: any;
  /** loading, an error or a private account, shown in place of the posts */ state?: React.ReactNode; empty: string; /** my Saved and Liked tabs (glowProfileTabs) */ more?: { options: { key: string; label: string }[]; tab: string; setTab: (t: any) => void; items: any[] | null; err?: string; older?: () => void; retry?: () => void; loading?: boolean } }) {
  const [tab, setTab] = useState<Tab>('posts'); const [got, setGot] = useState<{ tab: Tab; items: any[]; next: number | null } | null>(null); const [err, setErr] = useState<string | null>(null); const [waiting, setWaiting] = useState(0); const [busy, setBusy] = useState(false);
  const own1 = useOwn(), word = useOwnWord(); const name1 = (id: string, plain: string) => (own1 ? word(id, plain) : plain);      // our names (ownNames, OFF) or the plain ones
  const askOn = useSwitch('collabRequests'); const far = tab === 'passed' || tab === 'together'; const turn = React.useRef(0);
  const load = (from = 0) => { if (!far || !uid || !online()) return; const n = ++turn.current; setErr(null); setBusy(true); if (!from) setGot(null);
    call<any>('GET', `/users/${encodeURIComponent(uid)}/${tab === 'passed' ? 'passed-on' : 'tagged'}?cursor=${from}`).then(r => { if (n === turn.current) setGot(g => ({ tab, items: from && g ? [...g.items, ...r.items] : r.items ?? [], next: r.nextCursor ?? null })); })
      .catch((e: any) => { if (n === turn.current) setErr(e?.message ?? $t(K + 'failed', "This didn't load")); }).finally(() => { if (n === turn.current) setBusy(false); }); };
  useEffect(() => { load(); return () => { turn.current++; }; }, [tab, uid]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (own && tab === 'together' && askOn) call<any[]>('GET', '/me/collab-requests').then(r => setWaiting(r.length)).catch(() => {}); }, [own, tab, askOn]);
  const mine = posts.filter(p => !p.canvas?.repostOf || !parts?.reposts); const clips = mine.filter(isClip);      // passed-on posts have their own tab; without it they stay here
  const options = ([['posts', $t(K + 'posts', 'Posts')], ['watch', name1('watch', $t(K + 'videos', 'Videos'))], ...(parts?.reposts ? [['passed', own1 ? $t(K + 'passed', 'Passed on') : $t(K + 'reposts', 'Reposts')]] : []), ...(parts?.together ? [['together', name1('together', $t(K + 'tagged', 'Tagged'))]] : [])] as [Tab, string][])
    .map(([key, label]) => ({ key, label })).concat((more?.options ?? []) as any);
  const pick = (t: Tab) => { setTab(t); more?.setTab(t === 'saved' || t === 'liked' ? t : 'all'); };
  const say = (w: string) => <Text style={[T.small, { marginVertical: S.md }]}>{w}</Text>; const first = own ? nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') }) : {};      // my own empty page leads to the composer
  const list = got?.tab === tab ? got : null; const kept = tab === 'saved' || tab === 'liked';
  return <View style={{ marginTop: S.lg }}>
    <Mo motionKey="glow.r72_profile_creator_tab_indicator_stretch" trigger={tab}>{options.length > 4 ? <View style={{ marginBottom: S.md }}><Choices options={options} value={tab} onChange={pick} /></View> : <Segmented options={options} value={tab} onChange={pick} style={{ marginBottom: S.md }} />}</Mo>
    {kept ? more?.err ? <LoadState err={more.err} onRetry={more.retry} /> : more?.loading ? <LoadState loading /> : <>{<Mosaic items={more?.items ?? []} by={name} open={open} />}{!more?.items?.length ? say($t(K + 'nothing', 'Nothing here yet.')) : null}{more?.older ? <Btn small kind="ghost" title={$t('app.next.more', 'Show more')} onPress={more.older} style={{ marginTop: S.sm }} /> : null}</>
      : !far ? <>{mine.length ? null : state}<Mosaic items={tab === 'watch' ? clips : mine} by={name} open={open} />{!state && !(tab === 'watch' ? clips : mine).length ? <View style={{ marginVertical: S.md }}><LoadState empty={tab === 'watch' ? $t(K + 'no_videos', 'No videos yet.') : empty} {...first} /></View> : null}</>
      : err ? <LoadState err={err} onRetry={() => load()} /> : !list ? <LoadState loading /> : tab === 'passed' ? <>
        {list.items.map(x => <Card key={x.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('PostDetail', { id: x.post.id })}>
          <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}>
            <View style={{ width: 84 }}><Tile p={x.post} h={84} by={x.author.name} onPress={() => navigation.navigate('PostDetail', { id: x.post.id })} /></View>
            <View style={{ flex: 1 }}>{x.words ? <Text style={T.small} numberOfLines={2}>{x.words}</Text> : null}<Text style={[T.body, { fontWeight: '700' }]} numberOfLines={2}>{x.post.text || $t(K + 'a_post', 'A post')}</Text>
              <Text style={T.small}>{$t(K + 'first', 'First posted by {who}').replace('{who}', '@' + x.author.handle.replace(/^@/, ''))}</Text></View></View></Card>)}
        {!list.items.length ? say($t(K + 'nothing', 'Nothing here yet.')) : null}<Text style={T.small}>{$t(K + 'allowed', 'Only posts whose author allows it.')}</Text></> : <>
        {own && waiting ? <Card style={{ marginBottom: S.md }}><Row icon="users" title={$t(K + 'waiting', 'Waiting for your yes: {n}').replace('{n}', String(waiting))} onPress={() => navigation.navigate('CollabRequests')} /></Card> : null}
        <Mosaic items={list.items} by={name} open={p => navigation.navigate('PostDetail', { id: p.id })} />
        {!list.items.length ? say($t(K + 'none_together', 'No posts with others yet.')) : null}{own ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'yes_first', 'Nobody sees these until you say yes.')}</Text> : null}</>}
    {far && list?.next != null ? <Pressable disabled={busy} onPress={() => load(list.next!)} accessibilityRole="button" style={{ padding: vsp(14), alignItems: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t(K + 'more', 'Show more')}</Text></Pressable> : null}
  </View>;
}

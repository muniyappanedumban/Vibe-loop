// vl5, Videos 10 ideas (owner yes 21 Dec, vl3's preview): the parts the player adds, each behind its own server switch (OFF).
// The server says which parts are on for this person (GET /posts/{id}/video-more); nothing shows when none are.
import React, { useEffect, useState } from 'react';
import { Pressable, Share, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { play } from '../lib/playingNow';
import { flash } from '../lib/flash';
import { siteBase } from '../lib/links';
import { openRoute } from '../lib/guard';
import { mediaUri } from '../lib/mediaUri';
import { clock } from '../lib/playerState';
import { Btn } from './UI';
import { VideoClip } from './VideoClip';
import { RajiHelpRow } from './RajiHelpRow';
import { T } from '../theme/tokens';

const K = 'app.components.VideoMore.';
type Card = { id: string; text: string; mediaUrl: string; author: string };
export type VMore = { parts: string[]; channel: string; speed?: number | null; dataSaver?: boolean; long?: Card; sameChannel?: Card[] };
export const has = (m: VMore | null, k: string) => !!m?.parts.includes(k);

export function useVideoMore(post?: string): VMore | null {
  const [m, setM] = useState<VMore | null>(null);
  useEffect(() => { setM(null); if (!post || !online()) return; let live = true;
    call<VMore>('GET', `/posts/${encodeURIComponent(post)}/video-more`).then(r => { if (live && r?.parts?.length) setM(r); }).catch(() => {});
    return () => { live = false; }; }, [post]);
  return m;
}
/** Speed per channel: kept on the server after the person picks one. */
export const keepSpeed = (m: VMore | null, speed: number) => { if (has(m, 'vidSpeedMemo')) call('PUT', '/me/videos/prefs', { channel: m!.channel, speed }).catch(() => {}); };

type Pick = (x: { key: string; uri: string; title: string; kind: 'video'; post: string }) => void;
export function VideoExtras({ m, post, at, pick }: { m: VMore | null; post: string; at: number; pick: Pick }) {
  if (!m) return null;
  const go = (c: Card) => pick({ key: `post:${c.id}`, uri: mediaUri(c.mediaUrl)!, title: c.text || '', kind: 'video', post: c.id });
  const clip = async () => { const a = Math.max(0, Math.floor(at)); try { const r = await call<{ link: string }>('POST', `/posts/${encodeURIComponent(post)}/clip`, { from: a, to: a + 30 }); await Share.share({ message: `${$t(K + 'clip_msg', 'Watch this moment on LoopVib')} (${clock(a)}): ${siteBase()}${r.link}` }); } catch { flash($t(K + 'clip_bad', 'This moment can\'t be shared right now.'), 'err'); } };
  const shelf = () => call('POST', `/me/videos/shelf/${encodeURIComponent(post)}`).then(() => flash($t(K + 'shelved', 'Kept on your shelf for later.'), 'ok')).catch((e: any) => flash(e?.message || $t(K + 'shelf_bad', 'Could not keep it.'), 'err'));
  const row = (c: Card) => <Pressable key={c.id} accessibilityRole="button" onPress={() => go(c)} style={{ minHeight: 44, justifyContent: 'center' }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.85} style={T.body}>{c.text || $t(K + 'video', 'Video')}</Text></Pressable>;
  return <>
    {m.long ? <Btn small kind="ghost" title={$t(K + 'full', 'Watch the full video')} onPress={() => go(m.long!)} /> : null}
    {has(m, 'vidClip') ? <Btn small kind="ghost" title={$t(K + 'clip', 'Share this moment (30 s)')} onPress={clip} /> : null}
    {has(m, 'vidShelf') ? <Btn small kind="ghost" title={$t(K + 'shelf', 'Keep for later')} onPress={shelf} /> : null}
    {has(m, 'vidTogether') ? <Btn small kind="ghost" title={$t(K + 'together', 'Watch together in a Hush chat')} onPress={() => openRoute('Chats', { partyPost: post })} /> : null}
    <RajiHelpRow screen="Videos" />
    {m.sameChannel?.length ? <><Text style={T.h3}>{$t(K + 'same', 'More from this channel')}</Text>{m.sameChannel.map(row)}</> : null}
  </>;
}

/** On the author's own video (post tools): make it the channel trailer (vidTrailer), or point this short to its full video (vidShortsLink). */
export function VideoOwnerTools({ post, show }: { post: any; show: (m: string, k?: any) => void }) {
  const tr = useConfig(s => (s.cfg.features as any).vidTrailer === true), sl = useConfig(s => (s.cfg.features as any).vidShortsLink === true);
  const [mine, setMine] = useState<Card[] | null>(null);
  if ((!tr && !sl) || !post?.id || !post.mediaUrl) return null;
  const err = (e: any) => show(e?.message ?? 'Error', 'err');
  return <View style={{ gap: 6 }}>
    {tr ? <Btn small kind="ghost" title={$t(K + 'trailer', 'Show first on my profile (trailer)')} onPress={() => call('PUT', '/me/channel/trailer', { postId: post.id }).then(() => show($t(K + 'saved', 'Saved')), err)} /> : null}
    {sl ? <Btn small kind="ghost" title={$t(K + 'pick_full', 'Link to the full video')} onPress={() => call<{ items: Card[] }>('GET', '/me/videos/mine').then(r => setMine(r.items.filter(x => x.id !== post.id)), err)} /> : null}
    {mine ? (mine.length ? mine.map(c => <Pressable key={c.id} accessibilityRole="button" onPress={() => call('PUT', `/posts/${post.id}/long`, { longId: c.id }).then(() => { setMine(null); show($t(K + 'saved', 'Saved')); }, err)} style={{ minHeight: 44, justifyContent: 'center' }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={T.body}>{c.text || $t(K + 'video', 'Video')}</Text></Pressable>)
      : <Text style={T.small}>{$t(K + 'no_videos', 'You have no other videos yet.')}</Text>) : null}
  </View>;
}
/** A channel's trailer at the top of its profile (vidTrailer). */
export function ChannelTrailer({ handle }: { handle: string }) {
  const on = useConfig(s => (s.cfg.features as any).vidTrailer === true); const [c, setC] = useState<Card | null>(null); const [inline, setInline] = useState(false);      // the app's player is off: it plays here
  useEffect(() => { setC(null); setInline(false); if (!on || !handle) return; call<{ trailer: Card | null }>('GET', `/people/${encodeURIComponent(handle)}/trailer`).then(r => setC(r.trailer)).catch(() => {}); }, [on, handle]);
  if (!c) return null;
  return <><Btn small kind="ghost" icon="play" title={$t(K + 'watch_trailer', 'Watch the channel trailer')} onPress={() => { if (!play({ key: `post:${c.id}`, uri: mediaUri(c.mediaUrl)!, title: c.text || '', kind: 'video', post: c.id })) setInline(x => !x); }} />
    {inline ? <VideoClip uri={mediaUri(c.mediaUrl)!} h={320} fit="contain" sound seek /> : null}</>;
}

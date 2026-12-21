// vl5, Videos 10 ideas (owner yes 21 Dec, vl3's preview): the parts the player adds, each behind its own server switch (OFF).
// The server says which parts are on for this person (GET /posts/{id}/video-more); nothing shows when none are.
import React, { useEffect, useState } from 'react';
import { Pressable, Share, Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { flash } from '../lib/flash';
import { openRoute } from '../lib/guard';
import { mediaUri } from '../lib/mediaUri';
import { clock } from '../lib/playerState';
import { Btn } from './UI';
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
  const clip = async () => { const a = Math.max(0, Math.floor(at)); try { const r = await call<{ link: string }>('POST', `/posts/${encodeURIComponent(post)}/clip`, { from: a, to: a + 30 }); await Share.share({ message: `${$t(K + 'clip_msg', 'Watch this moment on LoopVib')} (${clock(a)}): https://loopvib.com${r.link}` }); } catch { flash($t(K + 'clip_bad', 'This moment can\'t be shared right now.'), 'err'); } };
  const shelf = () => call('POST', `/me/videos/shelf/${encodeURIComponent(post)}`).then(() => flash($t(K + 'shelved', 'Kept on your shelf for later.'), 'ok')).catch((e: any) => flash(e?.message || $t(K + 'shelf_bad', 'Could not keep it.'), 'err'));
  const row = (c: Card) => <Pressable key={c.id} accessibilityRole="button" onPress={() => go(c)} style={{ minHeight: 44, justifyContent: 'center' }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.85} style={T.body}>{c.text || $t(K + 'video', 'Video')}</Text></Pressable>;
  return <>
    {m.long ? <Btn small kind="ghost" title={$t(K + 'full', 'Watch the full video')} onPress={() => go(m.long!)} /> : null}
    {has(m, 'vidClip') ? <Btn small kind="ghost" title={$t(K + 'clip', 'Share this moment (30 s)')} onPress={clip} /> : null}
    {has(m, 'vidShelf') ? <Btn small kind="ghost" title={$t(K + 'shelf', 'Keep for later')} onPress={shelf} /> : null}
    {has(m, 'vidTogether') ? <Btn small kind="ghost" title={$t(K + 'together', 'Watch together in a Hush chat')} onPress={() => openRoute('Chats', { partyPost: post })} /> : null}
    {m.sameChannel?.length ? <><Text style={T.h3}>{$t(K + 'same', 'More from this channel')}</Text>{m.sameChannel.map(row)}</> : null}
  </>;
}

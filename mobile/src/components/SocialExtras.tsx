// Owner 15 Dec ("OK all"): small additions to Glow. Each reads its own switch (=== true, so an older server means off). Server: social_extras.py.
import { vfs, vsp } from '../theme/tokens';
import { SmallPic } from './SmallPic';
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { pickMedia } from '../lib/media';
import { posterOf, uploadMedia } from '../lib/uploads';
import { mediaUri } from './AudioPlayer';
import { movedTo } from '../lib/chatExtras';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Row, Toggle } from './UI';

/** commentVideoAnswer: on a video that answers a comment, the comment itself. Opens the comments it came from. */
export function AnsweringTag({ post, dark }: { post: any; dark?: boolean }) {
  const nav = useNavigation<any>(); const a = post?.answering; if (!a) return null;
  return <Pressable onPress={() => nav.navigate('Comments', { id: a.postId, comment: a.commentId })} accessibilityRole="button" style={{ alignSelf: 'flex-start', maxWidth: '88%', backgroundColor: dark ? 'rgba(255,255,255,0.94)' : C.violetSoft, borderRadius: 14, paddingHorizontal: vsp(12), paddingVertical: vsp(8), marginVertical: S.xs }}>
    <Text style={{ fontSize: vfs(11), fontWeight: '700', color: dark ? '#5A5A66' : C.inkSoft }}>{$t("app.components.SocialExtras.answering", "Answer to {name}").replace('{name}', a.handle)}</Text>
    <Text numberOfLines={3} style={{ fontSize: vfs(14), fontWeight: '700', color: dark ? '#15151C' : C.ink }}>{a.text || $t("app.components.SocialExtras.photo_comment", "A photo comment")}</Text></Pressable>;
}

/** commentVideoAnswer: pick a video, add a line, post it as the answer to one comment. */
export function AnswerVideo({ comment, onDone, show }: { comment: { id: string; text: string; handle?: string }; onDone: () => void; show: (m: string, k?: any) => void }) {
  const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [left, setLeft] = useState<string | null>(null);   // left: posted, but not joined to the comment yet
  const link = (id: string) => call('POST', `/posts/${id}/answering`, { commentId: comment.id }).then(() => { show($t("app.components.SocialExtras.answered", "Your video answer is posted")); onDone(); });
  const go = async (from: 'gallery' | 'camera') => {
    setBusy(true);
    try {
      if (left) { await link(left); return; }
      const a = await pickMedia(from, 'videos'); if (!a) return;
      const up = await uploadMedia(a.uri, a.mime, a.name);
      const p = await call<{ id: string }>('POST', '/posts', { kind: 'motion', text: text.trim(), mediaUrl: up.url }); setLeft(p.id); await link(p.id);
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return <Card style={{ marginTop: S.sm }}>
    <Text style={T.h3}>{$t("app.components.SocialExtras.answer_title", "Answer with a video")}</Text>
    <Text style={T.small} numberOfLines={2}>{`${comment.handle ?? ''} ${comment.text}`.trim()}</Text>
    <Field label={$t("app.components.SocialExtras.caption", "Words for your video (optional)")} value={text} onChangeText={setText} maxLength={300} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {left ? <Btn small title={$t("app.components.SocialExtras.try_again", "Join it to the comment")} disabled={busy} onPress={() => go('gallery')} /> : <>
        <Btn small icon="camera" title={busy ? $t("app.components.SocialExtras.posting", "Posting…") : $t("app.components.SocialExtras.record", "Record")} disabled={busy} onPress={() => go('camera')} />
        <Btn small kind="ghost" icon="image" title={$t("app.components.SocialExtras.choose", "Choose a video")} disabled={busy} onPress={() => go('gallery')} /></>}
      <Btn small kind="ghost" title={$t("app.components.SocialExtras.cancel", "Cancel")} disabled={busy} onPress={onDone} />
    </View></Card>;
}

/** profileOrder: my own posts; tap one, then tap where it should go. The order is saved at once and can be cleared. */
export function ArrangePosts({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('profileOrder'); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [from, setFrom] = useState<string | null>(null); const [max, setMax] = useState(60); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); Promise.all([call<any>('GET', '/users/me/posts'), call<any>('GET', '/me/profile-order')]).then(([r, o]) => { setItems(r.items ?? []); setMax(o.max); }).catch(e => setErr(e.message)); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return null;
  const save = async (next: any[], ids: string[]) => { const was = items; setItems(next); setBusy(true);
    try { await call('PUT', '/me/profile-order', { ids }); if (!ids.length) load(); } catch (e: any) { setItems(was); show(e.message, 'err'); } finally { setBusy(false); } };
  const tap = (id: string) => { if (busy || !items) return; if (!from) return setFrom(id); setFrom(null); if (from === id) return; const next = movedTo(items, from, id); save(next, next.slice(0, max).map(p => p.id)); };
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{$t("app.components.SocialExtras.arrange", "Arrange your posts")}</Text>
    <Text style={T.small} accessibilityLiveRegion="polite">{from ? $t("app.components.SocialExtras.arrange_to", "Now tap the place it should go.") : $t("app.components.SocialExtras.arrange_from", "Tap a post to pick it up.")}</Text>
    {err ? <Btn small kind="ghost" title={$t("app.components.SocialExtras.retry", "Try again")} onPress={load} /> : !items ? <Text style={T.small}>…</Text> : !items.length ? <Text style={T.small}>{$t("app.components.SocialExtras.no_posts", "You have no posts yet.")}</Text> :
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>{items.map((p, i) => { const pic = p.mediaKind === 'video' ? posterOf(p) : mediaUri(p.mediaUrl);
        return <Pressable key={p.id} onPress={() => tap(p.id)} accessibilityRole="button" accessibilityState={{ selected: from === p.id }} accessibilityLabel={`${i + 1}: ${p.text || p.kind}`}
          style={{ width: '31.5%', aspectRatio: 1, borderRadius: 12, overflow: 'hidden', backgroundColor: C.violetSoft, borderWidth: from === p.id ? 3 : 1, borderColor: from === p.id ? C.violet : C.line }}>
          {pic ? <SmallPic uri={pic} side={110} style={{ width: '100%', height: '100%' }} /> : <Text style={[T.small, { padding: vsp(6), color: C.ink }]} numberOfLines={5}>{p.text}</Text>}</Pressable>; })}</View>}
    <Btn small kind="ghost" title={$t("app.components.SocialExtras.newest_first", "Back to newest first")} disabled={busy || !items?.length} onPress={() => { setFrom(null); save(items ?? [], []); }} />
  </Card>;
}

/** The person's own choices (/me/extras). Glow shows one, Hush the other two; each only while its feature is on. */
export function useExtras(on: boolean) {
  const [v, setV] = useState<any>(null); useEffect(() => { if (on) call('GET', '/me/extras').then(setV).catch(() => {}); }, [on]);
  const put = (p: any) => { const was = v; setV({ ...v, ...p }); call('PUT', '/me/extras', p).then(setV).catch(() => setV(was)); }; return [v, put] as const;
}
export function FriendsLikesChoice() {
  const on = useSwitch('videosFriends'); const [v, put] = useExtras(on); if (!on || !v) return null; const l = $t("app.components.SocialExtras.show_likes", "Friends see videos I like");
  return <Card style={{ marginBottom: S.md }}><Row icon="heart" title={l} sub={$t("app.components.SocialExtras.show_likes_sub", "In the Friends list of Videos")} right={<Toggle value={v.showLikes} onChange={x => put({ showLikes: x })} label={l} />} /></Card>;
}

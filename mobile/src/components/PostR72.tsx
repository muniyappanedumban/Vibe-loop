// R72 slice 3 round 2 (vibeloop7), on a Drop's own page, each behind its own admin switch (OFF = nothing here):
// photoTags: people tagged on a photo. The tagged person must approve before anyone else sees it, and can take it off any time.
//   The author taps the picture where the person is, types their @ID and sends the request.
// reposts: a repost shows the original Drop peeking behind it, credited to its author, only while the author still allows it;
//   the author turns reposts on or off for this Drop; others repost when it is allowed.
import { t as $t, useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Image, StyleSheet } from 'react-native';
import { Mo } from '../lib/motionKit';
import { call, online, useSession } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field } from './UI';
import { FieldRow } from './FieldRow';
import { mediaUri } from '../lib/mediaUri';
import { pictureOf } from '../lib/uploads';
import { tagSpot } from '../lib/tagSpot';
import type { Post } from '../store/useSocial';

type Tag = { userId: string; handle: string | null; name: string | null; x: number; y: number; status: 'pending' | 'approved' };

export function PhotoTags({ p, navigation, show }: { p: Post; navigation: any; show: (m: string, k?: 'ok' | 'err') => void }) {
  const on = useSwitch('photoTags'); const me = useSession(x => x.activeId);
  const [tags, setTags] = useState<Tag[]>([]); const [n, setN] = useState(0); const [at, setAt] = useState<{ x: number; y: number } | null>(null); const [who, setWho] = useState(''); const [w, setW] = useState(0);
  const photo = p.mediaUrl && (p as any).mediaKind !== 'video' ? mediaUri(p.mediaUrl) : null;
  const load = () => { if (online()) call<{ items: Tag[] }>('GET', `/posts/${p.id}/tags`).then(r => setTags(r.items)).catch(() => setTags([])); };
  useEffect(() => { if (on && photo) load(); }, [on, p.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!on || !photo) return null;
  const mine = !!p.mine;
  const ask = async () => {
    if (!at || !who.trim()) return;
    try { const u = await call<any>('GET', `/users/lookup?handle=${encodeURIComponent(who.trim().replace(/^@/, ''))}`);
      await call('POST', `/posts/${p.id}/tags`, { userId: u.id, x: at.x, y: at.y }); setWho(''); setAt(null); setN(x => x + 1); show($t("app.components.PostR72.tag_sent", "Asked. The tag shows once they approve it")); load(); }
    catch (e: any) { show(e?.message ?? 'Not tagged', 'err'); }
  };
  const act = (uid: string, how: 'approve' | 'remove') => (how === 'approve' ? call('POST', `/posts/${p.id}/tags/${uid}/approve`) : call('DELETE', `/posts/${p.id}/tags/${uid}`)).then(() => { setN(x => x + 1); load(); }).catch((e: any) => show(e?.message ?? 'Failed', 'err'));
  const mineWaiting = tags.find(t => t.userId === me && t.status === 'pending');
  if (!tags.length && !mine) return null;
  return (
    <Card style={{ marginTop: S.sm }}>
      <Text style={T.tiny}>{$t("app.components.PostR72.in_this_photo", "IN THIS PHOTO")}</Text>
      {mine ? <Pressable onLayout={e => setW(e.nativeEvent.layout.width)} onPress={(e: any) => w && setAt(tagSpot(e?.nativeEvent, w))} accessibilityRole="button" accessibilityLabel={$t("app.components.PostR72.tap_where", "Tap where the person is")} style={{ marginTop: 6 }}>
        <Image source={{ uri: photo }} style={{ width: '100%', aspectRatio: 1, borderRadius: 12 }} />
        {tags.map(t => <View key={t.userId} pointerEvents="none" style={[s.dot, { left: t.x * w - 6, top: t.y * w - 6, opacity: t.status === 'approved' ? 1 : 0.5 }]} />)}
        {at ? <View pointerEvents="none" style={{ position: 'absolute', left: at.x * w - 9, top: at.y * w - 9 }}><Mo motionKey="glow.r72_glow_feed_tag_people_dot" now trigger={`${at.x},${at.y}`} key={`${at.x},${at.y}`}><View style={[s.dot, { position: 'relative', width: 18, height: 18, borderRadius: 9 }]} /></Mo></View> : null}
      </Pressable> : null}
      {mine && at ? <FieldRow><View style={{ flex: 1 }}><Field value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} placeholder={$t("app.components.PostR72.their_id", "Their @ID")} maxLength={40} /></View><Btn small title={$t("app.components.PostR72.ask", "Ask to tag")} onPress={ask} /></FieldRow> : mine ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.components.PostR72.tap_to_tag", "Tap the picture to tag someone. They approve it first.")}</Text> : null}
      <Mo motionKey="glow.r72_glow_feed_tag_people_dot" trigger={n} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        {tags.map(t => <View key={t.userId} style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
          <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => navigation.navigate('CreatorProfile', { id: t.userId })} accessibilityRole="button"><Text style={[T.small, { fontWeight: '700', color: C.ink }]}>{t.handle ?? t.name}{t.status === 'pending' ? ` ${$t("app.components.PostR72.waiting", "(waiting)")}` : ''}</Text></Pressable>
          {mine || t.userId === me ? <Pressable onPress={() => act(t.userId, 'remove')} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }}><Text style={T.tiny}>{$t("app.components.PostR72.remove", "Remove")}</Text></Pressable> : null}
        </View>)}
      </Mo>
      {mineWaiting ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small title={$t("app.components.PostR72.approve", "Show me tagged")} onPress={() => act(mineWaiting.userId, 'approve')} /><Btn small kind="ghost" title={$t("app.components.PostR72.decline", "No thanks")} onPress={() => act(mineWaiting.userId, 'remove')} /></View> : null}
    </Card>
  );
}

/** What a repost shows in its own place, in the feed and on its page: the original, credited. Never an empty box. */
export function RepostOf({ p, navigation }: { p: Post; navigation: any }) {
  const on = useSwitch('reposts'); const of = (p as any).canvas?.repostOf as string | undefined;
  const [orig, setOrig] = useState<{ post: any; author: { id: string; handle: string; name: string } } | null | 'gone'>(null);
  useEffect(() => { setOrig(null); if (!of) return; if (!on || !online()) { setOrig('gone'); return; } let live = true; call<any>('GET', `/posts/${p.id}/repost-of`).then(r => { if (live) setOrig(r); }, () => { if (live) setOrig('gone'); }); return () => { live = false; }; }, [on, p.id, of]);
  if (!of) return null;
  return <View style={{ padding: S.md }}>
    {p.text ? <Text style={[T.body, { marginBottom: S.sm }]}>{p.text}</Text> : null}
      {orig === 'gone' ? <Card><Text style={T.small}>{$t("app.components.PostR72.original_gone", "The original Drop isn't available any more.")}</Text></Card>
        : orig ? <Mo motionKey="glow.r72_glow_feed_reshare_stack_peek">
          <View style={s.peekBack} />
          <Card onPress={() => navigation.navigate('PostDetail', { id: orig.post.id })}>
            <Text style={T.tiny}>{$t("app.components.PostR72.reposted_from", "REPOSTED FROM {who}").replace('{who}', orig.author.handle)}</Text>
            {pictureOf(orig.post) ? <Image source={{ uri: pictureOf(orig.post)! }} style={{ width: '100%', height: 160, borderRadius: 12, marginTop: 6 }} /> : null}
            <Text style={[T.body, { marginTop: 6 }]} numberOfLines={3}>{orig.post.text}</Text>
          </Card></Mo> : <View style={{ height: 120 }} />}
  </View>;
}

/** Passing a Drop on: one rule for its page and for Watch. active: ask the server only for what is in view. show: where the answer is said; without it, `said` has it. */
export function usePassOn(p: Post, navigation: any, active: boolean, show?: (m: string, k?: 'ok' | 'err') => void) {
  const on = useSwitch('reposts'); const of = (p as any).canvas?.repostOf as string | undefined; const [busy, setBusy] = useState(false); const [said, setSaid] = useState('');
  const [canRepost, setCanRepost] = useState(false);   // the server says (own Drop, reposts off, a minor author, a block: no button)
  useEffect(() => { setCanRepost(false); setSaid(''); if (active && on && !of && !p.mine && online()) call<{ canRepost: boolean }>('GET', `/posts/${p.id}/repost-info`).then(r => setCanRepost(r.canRepost === true)).catch(() => setCanRepost(false)); }, [on, p.id, of, active]);   // eslint-disable-line react-hooks/exhaustive-deps
  const say = show ?? ((m: string) => setSaid(m));
  const go = () => { if (busy) return; setBusy(true); call<any>('POST', `/posts/${p.id}/repost`, { text: '' }).then(r => { say($t("app.components.PostR72.reposted", "Reposted")); navigation.navigate('PostDetail', { id: r.id }); }).catch((e: any) => say(e?.message ?? 'Not reposted', 'err')).finally(() => setBusy(false)); };
  return { can: on && canRepost, busy, go, said };
}
export function Reposts({ p, navigation, show }: { p: Post; navigation: any; show: (m: string, k?: 'ok' | 'err') => void }) {
  const on = useSwitch('reposts'); const of = (p as any).canvas?.repostOf as string | undefined;
  const [own, setOwn] = useState<boolean | undefined>((p as any).canvas?.allowReposts); const [all, setAll] = useState<boolean | null>(null); const [busy, setBusy] = useState(false); const pass = usePassOn(p, navigation, true, show);
  // what counts is this Drop's own choice; without one, the choice for all my Drops (it had no button, and this line said "not allowed" where it was)
  useEffect(() => { if (!on || of || !p.mine || !online()) return; let live = true; call<{ allow: boolean }>('GET', '/me/reposts-default').then(r => { if (live) setAll(r.allow); }).catch(() => {}); return () => { live = false; }; }, [on, of, p.mine]);
  if (!on) return null;
  const allow = own ?? all ?? false;
  const save = (path: string, v: boolean, set: (v: boolean) => void) => { setBusy(true); call('PUT', path, { allow: v }).then(() => set(v)).catch((e: any) => show(e?.message ?? 'Failed', 'err')).finally(() => setBusy(false)); };
  const flip = () => save(`/posts/${p.id}/reposts`, !allow, setOwn);
  return (
    <View style={{ marginTop: S.sm }}>
      {!of && p.mine ? <Btn small kind="ghost" disabled={busy} title={allow ? $t("app.components.PostR72.reposts_on", "Reposts allowed. Tap to stop") : $t("app.components.PostR72.reposts_off", "Allow reposts of this Drop")} onPress={flip} style={{ marginTop: 6 }} /> : null}
      {!of && p.mine && all !== null ? <Btn small kind="ghost" disabled={busy} title={all ? $t("app.components.PostR72.all_on", "All my Drops can be reposted. Tap to stop") : $t("app.components.PostR72.all_off", "Allow reposts of all my Drops")} onPress={() => save('/me/reposts-default', !all, setAll)} style={{ marginTop: 6 }} /> : null}
      {!of && !p.mine && pass.can ? <Btn small kind="ghost" disabled={pass.busy} title={$t("app.components.PostR72.repost", "Repost")} onPress={pass.go} style={{ marginTop: 6 }} /> : null}
    </View>
  );
}

const s = liveSheet(() => StyleSheet.create({
  dot: { position: 'absolute', width: 12, height: 12, borderRadius: 6, backgroundColor: '#fff', borderWidth: 2, borderColor: C.violet },
  peekBack: { position: 'absolute', left: 10, right: -6, top: -6, bottom: 6, borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, transform: [{ rotate: '2deg' }] },
}));

/** duckCurve (needs videoTimeline): how far the music goes down under your voice when the video is rendered on the server. */
export function DuckPicker({ postId }: { postId: string }) {
  const on = useSwitch('duckCurve'); const [lvl, setLvl] = useState<'light' | 'normal' | 'strong' | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on && online()) call<{ level: any }>('GET', `/posts/${postId}/timeline/duck`).then(r => setLvl(r.level)).catch(() => setLvl('normal')); }, [on, postId]);
  if (!on || !lvl) return null;
  const pick = (l: 'light' | 'normal' | 'strong') => { const was = lvl; setLvl(l); setErr(null); call('PUT', `/posts/${postId}/timeline/duck`, { level: l }).catch((e: any) => { setLvl(was); setErr(e?.message ?? 'Not saved'); }); };
  const names = { light: $t("app.components.PostR72.duck_light", "A little"), normal: $t("app.components.PostR72.duck_normal", "Normal"), strong: $t("app.components.PostR72.duck_strong", "A lot") };
  return <View style={{ marginVertical: S.sm }}>
    <Text style={T.tiny}>{$t("app.components.PostR72.duck_title", "MUSIC GOES DOWN WHEN YOU SPEAK")}</Text>
    <Mo motionKey="glow.r72_flicks_video_volume_duck_curve" trigger={lvl} style={{ flexDirection: 'row', gap: 8, marginTop: 4 }}>
      {(['light', 'normal', 'strong'] as const).map(l => <Btn key={l} small kind={lvl === l ? 'ink' : 'ghost'} title={names[l]} onPress={() => pick(l)} />)}
    </Mo>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
  </View>;
}

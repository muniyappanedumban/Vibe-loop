// Owner 16 Dec (yes to the features page): small additions to Stories and comments, each behind its own switch (OFF). Servers: chat_story_extras.py, photo_paper_extras.py.
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View, useWindowDimensions } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { t as $t, lensOf, useSwitch } from '../lib/config';
import { Lx } from '../lib/lexicon';
import { call, online } from '../lib/api';
import { ago } from '../lib/util';
import { usePulled } from '../lib/usePulled';
import { isVideoUrl, posterOf } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import type { PickedMedia } from '../lib/media';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Row, Screen, Segmented, Toggle, useToast } from './UI';
import { Icon } from './Icon';
import { Media } from './Lens';
import { useExtras } from './SocialExtras';
import { MoreRows } from './ShowMore';
import { PhotoWall } from './engines/StoryParts';
import { useEngineValues } from '../lib/socialEngines';

const white = { color: '#fff' } as const, pill = { borderRadius: 999, backgroundColor: 'rgba(10,12,24,0.62)', paddingHorizontal: vsp(12), paddingVertical: vsp(7) } as const;
type Cm = { id: string; text: string; at: number; user: { name: string; handle: string }; mine: boolean; canRemove: boolean; held?: boolean };
/** storyComments: the last two under the Story; all of them, and the box, in a panel. The Story waits while it is open. */
export function StoryComments({ id, tight, onBusy }: { id: string; /** only the button, not the two newest */ tight?: boolean; onBusy?: (b: boolean) => void }) {
  const on = useSwitch('storyComments'); const [d, setD] = useState<{ items: Cm[]; may: boolean } | null>(null); const [open, setOpen] = useState(false); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const load = () => call<{ items: Cm[]; may: boolean }>('GET', `/sparks/${id}/comments`).then(setD).catch(() => setD(null));
  useEffect(() => { setD(null); setOpen(false); setTxt(''); setErr(''); if (on && online()) load(); }, [on, id]);
  if (!on || !d || (!d.items.length && !d.may)) return null;
  const show = (b: boolean) => { setOpen(b); onBusy?.(b); };
  const act = (f: () => Promise<any>) => { if (busy) return; setBusy(true); setErr(''); f().then(load).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  const line = (c: Cm) => <Text style={[white, { fontSize: vfs(13) }]} numberOfLines={open ? undefined : 1}><Text style={[white, { fontWeight: '700' }]}>{c.mine ? $t("app.components.StoryMore.you", "You") : c.user.name}: </Text>{c.text}</Text>;
  if (!open) return <View style={{ alignItems: 'flex-start', gap: 8 }}>
    {(tight ? [] : d.items.slice(-2)).map(c => <View key={c.id} pointerEvents="none" style={[pill, { maxWidth: '88%' }]}>{line(c)}</View>)}
    <Pressable onPress={() => show(true)} accessibilityRole="button" hitSlop={8} style={[pill, { flexDirection: 'row', alignItems: 'center', gap: 6 }]}><Icon name="comment" size={15} color="#fff" />
      <Text style={[white, { flexShrink: 1, fontWeight: '700', fontSize: vfs(13) }]}>{d.items.length ? `${$t("app.components.StoryMore.comments", "Comments")} ${d.items.length}` : $t("app.components.StoryMore.add_comment", "Add a comment")}</Text></Pressable></View>;
  return <View style={{ backgroundColor: 'rgba(10,12,24,0.86)', borderRadius: 20, padding: vsp(14), marginBottom: 8, gap: 8 }}>
    <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[white, { fontWeight: '700', fontSize: vfs(16), flex: 1 }]} accessibilityRole="header">{$t("app.components.StoryMore.comments", "Comments")}</Text>
      <Pressable onPress={() => show(false)} accessibilityRole="button" accessibilityLabel={$t("app.components.StoryMore.close_comments", "Close comments")} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={18} color="#fff" /></Pressable></View>
    <Text style={{ color: 'rgba(255,255,255,.7)', fontSize: vfs(12) }}>{$t("app.components.StoryMore.who_sees", "Everyone who can see this story sees these. They go when the story ends.")}</Text>
    <ScrollView style={{ maxHeight: 230 }} keyboardShouldPersistTaps="handled">{d.items.map(c => <View key={c.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><View style={{ flex: 1, paddingVertical: vsp(6) }}>{line(c)}<Text style={{ color: 'rgba(255,255,255,.6)', fontSize: vfs(11) }}>{ago(c.at)}{c.held ? ` · ${$t("app.components.StoryMore.only_you_see", "Only you and the writer see this")}` : ''}</Text></View>
      {c.canRemove ? <Pressable disabled={busy} onPress={() => act(() => call('DELETE', `/sparks/${id}/comments/${c.id}`))} accessibilityRole="button" accessibilityLabel={$t("app.components.StoryMore.remove_comment", "Remove this comment")} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="trash" size={16} color="#fff" /></Pressable> : null}</View>)}
      {!d.items.length ? <Text style={white}>{$t("app.components.StoryMore.none", "No comments yet.")}</Text> : null}</ScrollView>
    {d.may ? <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}><TextInput value={txt} onChangeText={setTxt} maxLength={200} placeholder={$t("app.components.StoryMore.add_comment", "Add a comment")} placeholderTextColor="rgba(255,255,255,.6)" accessibilityLabel={$t("app.components.StoryMore.add_comment", "Add a comment")}
        style={{ flex: 1, minHeight: 44, paddingVertical: 0, borderRadius: 22, borderWidth: 1, borderColor: 'rgba(255,255,255,.5)', color: '#fff', paddingHorizontal: vsp(16) }} />
      <Pressable disabled={busy || !txt.trim()} onPress={() => act(() => call('POST', `/sparks/${id}/comments`, { text: txt.trim() }).then(() => setTxt('')))} accessibilityRole="button" accessibilityLabel={$t("app.components.StoryMore.send_comment", "Send comment")} style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: '#fff', opacity: busy || !txt.trim() ? 0.5 : 1, alignItems: 'center', justifyContent: 'center' }}><Icon name="send" size={18} color="#15151C" /></Pressable></View>
      : <Text style={{ color: 'rgba(255,255,255,.7)', fontSize: vfs(13) }}>{$t("app.components.StoryMore.may_not", "This person chose who can comment.")}</Text>}
    {err ? <Text style={[white, { fontWeight: '700' }]} accessibilityLiveRegion="polite">{err}</Text> : null}</View>;
}
/** storyComments: who may comment on my Stories. */
export function StoryCommentsChoice() {
  const on = useSwitch('storyComments'); const [v, put] = useExtras(on); if (!on || !v) return null;
  return <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: S.sm }]}>{$t("app.components.StoryMore.who_comments", "Who can comment on my stories")}</Text>
    <Segmented value={v.storyComments ?? 'friends'} onChange={(x: string) => put({ storyComments: x })} options={[{ key: 'friends', label: $t("app.components.StoryMore.friends", "Friends") }, { key: 'all', label: $t("app.components.StoryMore.everyone", "Everyone") }, { key: 'off', label: $t("app.components.StoryMore.nobody", "Nobody") }]} /></Card>;
}

/** storyAddYours: the prompt of a Story that asks for more, on the Story itself. */
export function AddYoursCard({ spark }: { spark: any }) {
  const a = useSwitch('storyAddYours'), b = useSwitch('blinkChains'); const on = a && b; const nav = useNavigation<any>(); const [d, setD] = useState<any>(null); const root = spark?.chainId ?? (spark?.chainOpen ? spark.id : null);
  useEffect(() => { let live = true; setD(null); if (on && root && online()) call<any>('GET', `/chains/${root}`).then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, [on, root]);
  if (!on || !root || !d) return null; const others = Math.max(0, (d.people ?? 1) - 1);
  return <View style={{ alignSelf: 'center', backgroundColor: 'rgba(255,255,255,0.95)', borderRadius: 22, padding: vsp(16), gap: 10, minWidth: 220, maxWidth: 300, marginTop: 14 }}>
    <Text style={{ color: '#15151C', fontWeight: '700', fontSize: vfs(17), textAlign: 'center' }} numberOfLines={3}>{d.frames[0]?.text || $t("app.components.StoryMore.show_yours", "Show yours")}</Text>
    {d.open ? <Btn small icon="camera" title={$t("app.components.StoryMore.add_yours", "Add yours")} onPress={() => nav.navigate('NewPost', { mode: 'story', chainOf: d.rootId })} /> : null}
    <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} onPress={() => nav.navigate('BlinkChain', { id: d.rootId })} accessibilityRole="button" style={{ minHeight: 36, justifyContent: 'center' }}><Text style={{ color: '#4A4A57', textAlign: 'center', fontWeight: '600' }}>{others ? `${others} ${others === 1 ? $t("app.components.StoryMore.person_joined", "person joined") : $t("app.components.StoryMore.people_joined", "people joined")} · ${$t("app.components.StoryMore.see_all", "See all")}` : $t("app.components.StoryMore.be_first", "Be the first to join")}</Text></Pressable></View>;
}
/** storyAddYours: every answer on one page; a tap plays from there. */
export function AllAnswers({ chain, onPlay, onAdd }: { chain: { rootId: string; open: boolean; people?: number; frames: any[] }; onPlay: (i: number) => void; onAdd: () => void }) {
  const first = chain.frames[0]; const wall = useSwitch('addYoursWall'); const { wallMost } = useEngineValues('addYoursWall'); const wide = useWindowDimensions().width - S.lg * 2; const near = Math.max(0, chain.frames.length - wallMost);      // the wall holds the newest; older ones stay in rows under it
  const nameOf = (f: any) => (f.by === 'me' ? $t("app.components.StoryMore.you", "You") : f.user?.name ?? '');
  return <Screen><Header title={first?.text || $t("app.components.StoryMore.add_yours", "Add yours")} sub={sayWith($t('app.components.StoryMore.started_by', "Started by {x}"), first?.by === 'me' ? $t("app.components.StoryMore.you_small", "you") : first?.user?.name ?? '')} />
    {wall ? <PhotoWall w={wide} list={chain.frames.map((f, i) => ({ key: String(f.id), name: nameOf(f), label: `${nameOf(f)}, ${i + 1}`, onPress: () => onPlay(i), photo: <Media uri={isVideoUrl(f.mediaUrl) ? null : showUrl(f.mediaUrl)} hue={f.hue ?? 230} lens={lensOf(f)} h={Math.round(wide * 0.27)} radius={3}>{isVideoUrl(f.mediaUrl) || !f.mediaUrl ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: vsp(4) }}>{f.mediaUrl ? <Icon name="play" size={22} color="#fff" /> : <Text style={[white, { fontWeight: '700', textAlign: 'center' }]} numberOfLines={4}>{f.text}</Text>}</View> : null}</Media> }))} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{(wall ? chain.frames.slice(0, near) : chain.frames).map((f, i) => <Pressable key={f.id} onPress={() => onPlay(i)} accessibilityRole="button" accessibilityLabel={`${f.by === 'me' ? $t("app.components.StoryMore.you", "You") : f.user?.name ?? ''}, ${i + 1}`} style={{ width: '31.5%' }}>
      <Media uri={isVideoUrl(f.mediaUrl) ? null : showUrl(f.mediaUrl)} hue={f.hue ?? 230} lens={lensOf(f)} h={150} radius={14}>{isVideoUrl(f.mediaUrl) || !f.mediaUrl ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: vsp(8) }}>{f.mediaUrl ? <Icon name="play" size={24} color="#fff" /> : <Text style={[white, { fontWeight: '700', textAlign: 'center' }]} numberOfLines={4}>{f.text}</Text>}</View> : null}</Media>
      <Text style={[T.small, { marginTop: 4 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{f.by === 'me' ? $t("app.components.StoryMore.you", "You") : f.user?.name}</Text></Pressable>)}</View>
    {chain.open ? <Btn icon="camera" title={$t("app.components.StoryMore.add_yours", "Add yours")} onPress={onAdd} /> : <Text style={T.small}>{$t("app.components.StoryMore.ended", "Nobody can add to this any more.")}</Text>}</Screen>;
}

/** photoComment: which photo of a set. 0: the whole post. */
export function PhotoPick({ media, value, onPick }: { media: any[]; value: number; onPick: (n: number) => void }) {
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingVertical: vsp(6) }} style={{ marginBottom: S.sm }}>
    <Chip label={$t("app.components.StoryMore.whole_post", "Whole post")} active={!value} onPress={() => onPick(0)} />
    {media.map((m, i) => { const url = typeof m === 'string' ? m : m?.url; return <Pressable key={i} onPress={() => onPick(i + 1)} accessibilityRole="radio" accessibilityState={{ selected: value === i + 1 }} accessibilityLabel={`${$t("app.components.StoryMore.photo", "Photo")} ${i + 1}`}
      style={{ width: 48, height: 48, borderRadius: 12, overflow: 'hidden', borderWidth: value === i + 1 ? 3 : 1, borderColor: value === i + 1 ? C.violet : C.line }}><Media uri={showUrl(isVideoUrl(url) ? m?.poster : url)} hue={230} h={48} />
      <View style={{ position: 'absolute', right: 2, bottom: 2, borderRadius: 7, paddingHorizontal: vsp(4), backgroundColor: 'rgba(10,12,24,.7)' }}><Text style={{ color: '#fff', fontSize: vfs(10), fontWeight: '700' }}>{i + 1}</Text></View></Pressable>; })}</ScrollView>;
}

/** movingPhotos: on the posting page, when the first photo has a film. */
export function MovingChoice({ file, onChange }: { file?: PickedMedia; onChange: (m: PickedMedia['moving']) => void }) {
  if (!file?.film) return null; const a = $t("app.components.StoryMore.moving", "Moving photo"), b = $t("app.components.StoryMore.with_sound", "With sound");
  return <Card style={{ marginTop: S.sm }}><Row icon="play" title={a} sub={$t("app.components.StoryMore.moving_sub", "Others can play the short film your phone saved with it")} right={<Toggle label={a} value={!!file.moving} onChange={v => onChange(v ? 'on' : undefined)} />} />
    {file.moving ? <Row icon="mic" title={b} right={<Toggle label={b} value={file.moving === 'sound'} onChange={v => onChange(v ? 'sound' : 'on')} />} /> : null}</Card>;
}

type Act = { likes: number; comments: number; posts: number; most: number; items: { id: string; postId: string; text: string; photo: boolean; at: number; on: string }[]; nextCursor: number | null };
/** yourActivity: my likes and my comments in one place; pick many and take them back. */
export function YourActivity({ navigation }: any) {
  const on = useSwitch('yourActivity'); const [d, setD] = useState<Act | null>(null); const [liked, setLiked] = useState<any>(null); const likes: any[] = Array.isArray(liked) ? liked : liked?.items ?? []; const [tab, setTab] = useState<'likes' | 'comments'>('comments'); const [picked, setPicked] = useState<string[]>([]); const [sure, setSure] = useState(false); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = () => { setErr(null); setPicked([]); setSure(false); return Promise.all([call<Act>('GET', '/me/activity'), call<any>('GET', '/me/likes')]).then(([a, l]) => { setD(a); setLiked(l); }).catch(e => setErr(e.message)); };
  usePulled(load); useEffect(() => { if (on) load(); }, [on]);
  const title = $t("app.components.StoryMore.your_activity", "Your activity"); const most = d?.most ?? 100;
  if (!on) return <Screen><Header title={title} /><Text style={T.small}>{$t("app.components.StoryMore.off", "This page is switched off.")}</Text></Screen>;
  const tap = (id: string) => { setSure(false); setPicked(x => (x.includes(id) ? x.filter(y => y !== id) : x.length >= most ? x : [...x, id])); };
  const more = () => call<Act>('GET', `/me/activity?cursor=${d!.nextCursor}`).then(r => setD(x => ({ ...r, items: [...(x?.items ?? []), ...r.items] }))).catch(e => show(e.message, 'err'));
  const remove = () => { if (!sure) return setSure(true); setBusy(true); call<{ likes: number; comments: number }>('POST', '/me/activity/remove', { [tab]: picked }).then(r => { show(`${r[tab]} ${$t("app.components.StoryMore.removed", "removed")}`); return load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const list = tab === 'likes' ? likes : d?.items ?? [];
  const cell = (p: any) => <Pressable key={p.id} onPress={() => tap(p.id)} accessibilityRole="checkbox" accessibilityState={{ checked: picked.includes(p.id) }} accessibilityLabel={p.text || $t("app.components.StoryMore.a_post", "A post")} style={{ width: '31.5%', borderRadius: 14, borderWidth: 3, borderColor: picked.includes(p.id) ? C.violet : 'transparent' }}>
          <Media uri={p.mediaKind === 'video' ? posterOf(p) : showUrl(p.mediaUrl)} hue={p.hue ?? 200} h={120} radius={11}>{p.mediaUrl ? null : <Text style={[white, { padding: vsp(8), fontWeight: '700' }]} numberOfLines={5}>{p.text}</Text>}</Media></Pressable>;
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t("app.components.StoryMore.only_you", "Only you can see this")} />
    {d ? <><View style={{ flexDirection: 'row', gap: 8, marginBottom: S.md }}>{([['likes', $t("app.components.StoryMore.likes", "Likes"), d.likes], ['comments', $t("app.components.StoryMore.comments", "Comments"), d.comments], ['posts', $t("app.components.StoryMore.posts", "Posts"), d.posts]] as [string, string, number][]).map(([k, l, n]) =>
        <Card key={k} style={{ flex: 1, alignItems: 'center' }}><Text style={T.h2}>{n}</Text><Text style={T.small}><Lx s={l} /></Text></Card>)}</View>
      <Segmented value={tab} onChange={(k: any) => { setTab(k); setPicked([]); setSure(false); }} options={[{ key: 'comments', label: $t("app.components.StoryMore.comments", "Comments") }, { key: 'likes', label: $t("app.components.StoryMore.likes", "Likes") }]} />
      <Text style={[T.small, { marginVertical: S.sm }]}>{$t("app.components.StoryMore.pick_why", "Tap to choose, then take back many at once.")}</Text></> : null}
    {tab === 'comments' ? (d?.items ?? []).map(c => <Card key={c.id} style={{ marginBottom: S.sm, ...(picked.includes(c.id) ? { borderWidth: 2, borderColor: C.violet } : {}) }}><Pressable hitSlop={{ top: 3, bottom: 3, left: 12, right: 12 }} onPress={() => tap(c.id)} accessibilityRole="checkbox" accessibilityState={{ checked: picked.includes(c.id) }} style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <View style={{ flex: 1 }}><Text style={T.body}>{c.text || (c.photo ? $t("app.components.StoryMore.a_photo", "A photo") : $t("app.components.StoryMore.an_icon", "A sticker"))}</Text><Text style={T.small} numberOfLines={1}>{c.on ? `${$t("app.components.StoryMore.on", "On")}: ${c.on} · ` : ''}{ago(c.at)}</Text></View>
        {picked.includes(c.id) ? <Icon name="check" size={20} color={C.violet} /> : null}</Pressable>
        <Btn small kind="ghost" title={$t("app.components.StoryMore.open", "Open")} onPress={() => navigation.navigate('Comments', { id: c.postId, comment: c.id })} /></Card>)
      : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{likes.map(cell)}<MoreRows path="/me/likes" first={liked} row={cell} /></View>}
    {tab === 'comments' && d?.nextCursor ? <Btn small kind="ghost" title={$t("app.components.StoryMore.more", "Show more")} onPress={more} /> : null}
    <LoadState loading={!d && !err} err={err} onRetry={load} empty={d && !list.length ? (tab === 'likes' ? $t("app.components.StoryMore.no_likes", "You haven't liked anything yet.") : $t("app.components.StoryMore.no_comments", "You haven't commented yet.")) : null} />
    {picked.length ? <View style={{ marginTop: S.md, gap: S.sm }}><Btn kind={sure ? 'danger' : undefined} disabled={busy} title={sure ? $t("app.components.StoryMore.sure", "Yes, remove {n} for good").replace('{n}', String(picked.length)) : `${tab === 'likes' ? $t("app.components.StoryMore.take_back_likes", "Take back likes") : $t("app.components.StoryMore.delete_comments", "Delete comments")} (${picked.length})`} onPress={remove} />
      <Btn kind="ghost" title={$t("app.components.StoryMore.choose_none", "Choose none")} onPress={() => { setPicked([]); setSure(false); }} /></View> : null}
  </Screen>{toast}</View>;
}

// Small Gen-Z features: Comments (paged, like, delete), Love Trail, Save Stack collections, Mood Drop, Share sheet.
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Share, FlatList, Image } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { uploadMedia } from '../lib/uploads';
import { ReactionSheet } from '../components/ReactionSheet';
import { useFeature } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Avatar, useToast, Tag } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { Media } from '../components/Lens';
import { mediaUri } from './Studio';
import { SuggestBar, stickerToken, parseSticker } from '../components/SuggestBar';
import { call, online } from '../lib/api';
import { creator, useSocial } from '../store/useSocial';
import { ago } from '../lib/util';
import { VIBEMOJI } from '../lib/vibemoji';
import { EchoPanel } from '../components/Signature';

type Cm = { id: string; by: any; user?: any; text: string; at: number; likes: number; liked?: boolean; mine?: boolean; replyTo?: string | null; editedAt?: number | null; pinned?: boolean; mediaUrl?: string | null; moji?: number | null };
type Sort = 'old' | 'new' | 'top';
// Comments v2 — threads (one level), reply, edit, author pin, sort Top / Newest / Oldest.
export function Comments({ route }: any) {
  const pid = route?.params?.id; const [items, setItems] = useState<Cm[]>([]); const [cursor, setCursor] = useState<number | null>(null); const [txt, setTxt] = useState(''); const { toast, show } = useToast();
  const [sort, setSort] = useState<Sort>('top'); const [replyTo, setReplyTo] = useState<Cm | null>(null); const [editing, setEditing] = useState<Cm | null>(null);
  const isAuthor = useSocial(s => s.posts.find(p => p.id === pid)?.by === 'me');
  const load = async (more = false, so: Sort = sort) => { const r = await call<any>('GET', `/posts/${pid}/comments?sort=${so}${more && cursor ? `&cursor=${cursor}` : ''}`); setItems(x => (more ? [...x, ...r.items] : r.items)); setCursor(r.nextCursor ?? null); };
  useEffect(() => { if (online()) load().catch(e => show(e.message, 'err')); }, [pid]);
  const reset = () => { setTxt(''); setReplyTo(null); setEditing(null); };
  // Rich Replies (features.richReplies): a photo or a VibeMoji as the reply, with or without text.
  const richOn = useFeature('richReplies'); const [mojiOpen, setMojiOpen] = useState(false); const [busyPhoto, setBusyPhoto] = useState(false);
  const sendRich = async (extra: { mediaUrl?: string; moji?: number }) => {
    try { await call('POST', `/posts/${pid}/comments`, { id: 'cm_' + Date.now().toString(36), text: txt.trim() || undefined, replyTo: replyTo?.id, ...extra }); reset(); load(); }
    catch (e: any) { show(e.message, 'err'); }
  };
  const pickPhoto = async () => {
    try {
      const perm = await ImagePicker.requestMediaLibraryPermissionsAsync(); if (!perm.granted) return show('Photo access is off — enable it in Settings', 'err');
      const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.8 }); const a = !r.canceled ? r.assets[0] : null; if (!a) return;
      setBusyPhoto(true); const up = await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', 'reply.jpg'); await sendRich({ mediaUrl: up.url });
    } catch (e: any) { show(e.message, 'err'); } finally { setBusyPhoto(false); }
  };
  const send = async (text: string) => {
    if (!text.trim()) return;
    try {
      if (editing) await call('PATCH', `/comments/${editing.id}`, { text });
      else await call('POST', `/posts/${pid}/comments`, { id: 'cm_' + Date.now().toString(36), text, replyTo: replyTo?.id });
      reset(); load();
    } catch (e: any) { show(e.message, 'err'); }
  };
  const act = (fn: () => Promise<any>) => fn().then(() => load()).catch(e => show(e.message, 'err'));
  const roots = items.filter(c => !c.replyTo || !items.some(x => x.id === c.replyTo));
  const repliesOf = (id: string) => items.filter(c => c.replyTo === id);
  const byId = (id?: string | null) => items.find(x => x.id === id);
  // Threads nest three levels deep; deeper replies line up under the third level with a "replying to" label.
  const tree = (c: Cm, depth: number): React.ReactNode => <View key={c.id} style={{ marginLeft: depth === 0 ? 0 : 22 }}>{one(c, depth > 0)}{repliesOf(c.id).map(r => tree(r, Math.min(depth + 1, 2)))}</View>;
  const one = (c: Cm, child = false) => { const u = c.user ?? (typeof c.by === 'string' ? creator(c.by) : c.by); const stk = parseSticker(c.text); return (
    <View key={c.id} style={{ flexDirection: 'row', gap: 10, marginBottom: 14, marginLeft: child ? 44 : 0 }}>
      <Avatar name={u?.name ?? '?'} hue={u?.hue ?? 200} size={child ? 28 : 34} uri={u?.avatar} />
      <View style={{ flex: 1 }}>
        {c.pinned ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4, marginBottom: 2 }}><Icon name="pin" size={12} color={C.violet} /><Text style={[T.tiny, { color: C.violet }]}>PINNED BY AUTHOR</Text></View> : null}
        <Text style={{ fontWeight: '700' }} numberOfLines={1}>{u?.handle ?? 'someone'} <Text style={T.small}>{ago(c.at)}{c.editedAt ? ' · edited' : ''}</Text></Text>
        {child && byId(c.replyTo) ? <Text style={[T.small, { color: C.violet }]} numberOfLines={1}>↳ {(byId(c.replyTo)!.user ?? creator(byId(c.replyTo)!.by))?.handle ?? ''}</Text> : null}
        {stk ? <VibeMoji id={stk.id} size={44} /> : c.text ? <Text style={{ marginTop: 2, lineHeight: 20 }}>{c.text}</Text> : null}
        {c.moji ? <View style={{ marginTop: 4 }}><VibeMoji id={c.moji} size={56} /></View> : null}
        {c.mediaUrl ? <Image source={{ uri: mediaUri(c.mediaUrl)! }} style={{ width: 180, height: 180, borderRadius: 14, marginTop: 6, backgroundColor: C.line }} accessibilityLabel="Photo reply" /> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 14, marginTop: 4 }}>
          <Pressable onPress={() => act(() => call('POST', `/comments/${c.id}/like`))} accessibilityLabel="Like comment"><Text style={[T.small, c.liked && { color: C.violet }]}>♥ {c.likes || ''}</Text></Pressable>
          <Pressable onPress={() => { setEditing(null); setReplyTo(c); }} accessibilityLabel="Reply"><Text style={T.small}>Reply</Text></Pressable>
          {c.mine && !stk ? <Pressable onPress={() => { setReplyTo(null); setEditing(c); setTxt(c.text); }}><Text style={T.small}>Edit</Text></Pressable> : null}
          {isAuthor && !child ? <Pressable onPress={() => act(() => call('POST', `/comments/${c.id}/pin`))}><Text style={T.small}>{c.pinned ? 'Unpin' : 'Pin'}</Text></Pressable> : null}
          {c.mine || isAuthor ? <Pressable onPress={() => act(() => call('DELETE', `/comments/${c.id}`))}><Text style={T.small}>Delete</Text></Pressable> : null}
        </View>
      </View>
    </View>); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Comments" sub="Be kind — Comment Guard is on" />
      <EchoPanel postId={pid} isAuthor={isAuthor} show={show} />
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: S.md }}>{([['top', 'Top'], ['new', 'Newest'], ['old', 'Oldest']] as const).map(([k, l]) => <Chip key={k} label={l} active={sort === k} onPress={() => { setSort(k); load(false, k).catch(e => show(e.message, 'err')); }} />)}</View>
      {roots.map(c => tree(c, 0))}
      {cursor ? <Btn small kind="ghost" title="Load more" onPress={() => load(true)} /> : null}
      {!items.length ? <Text style={T.small}>No comments yet — start it.</Text> : null}
      {replyTo || editing ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: C.violetSoft, borderRadius: 12, padding: 10, marginTop: S.sm }}>
        <Icon name={editing ? 'text' : 'comment'} size={16} color={C.violet} />
        <Text style={[T.small, { flex: 1, color: C.ink }]} numberOfLines={1}>{editing ? 'Editing your comment' : `Replying to ${(replyTo!.user ?? creator(replyTo!.by))?.handle ?? 'comment'}`}</Text>
        <Pressable onPress={reset} accessibilityLabel="Cancel"><Icon name="close" size={16} color={C.inkSoft} /></Pressable></View> : null}
      <SuggestBar text={txt} kind="vibe" onPick={m => send(stickerToken('vibe', m))} />
      {richOn && !editing ? <View style={{ flexDirection: 'row', gap: 8, marginBottom: 6 }}>
        <Chip icon="image" label={busyPhoto ? 'Uploading…' : 'Photo'} onPress={busyPhoto ? undefined : pickPhoto} />
        <Chip icon="smile" label="VibeMoji" onPress={() => setMojiOpen(true)} />
      </View> : null}
      <ReactionSheet kind="vibe" open={mojiOpen} onClose={() => setMojiOpen(false)} onPick={m => { setMojiOpen(false); sendRich({ moji: m }); }} />
      <View style={{ flexDirection: 'row', gap: 8 }}><View style={{ flex: 1 }}><Field placeholder={replyTo ? 'Write a reply…' : 'Add a comment…'} value={txt} onChangeText={setTxt} maxLength={1000} /></View><Btn small title={editing ? 'Save' : 'Post'} onPress={() => send(txt)} style={{ marginTop: 6 }} /></View>
    </Screen>{toast}</View>
  );
}

export function LoveTrail({ navigation }: any) {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => { if (online()) call<any>('GET', '/me/likes').then(r => setItems(Array.isArray(r) ? r : r.items ?? [])).catch(() => {}); }, []);
  return (
    <Screen>
      <Header title="Love Trail" sub="Everything you reacted to — private to you" />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {items.map(p => <Pressable key={p.id} style={{ width: '31.5%' }} onPress={() => navigation.navigate('Comments', { id: p.id })}><Media uri={mediaUri(p.mediaUrl)} hue={p.hue ?? 200} lens={p.lens} h={130} radius={12} /></Pressable>)}
      </View>
      {!items.length ? <Text style={T.small}>React to Drops and they'll show up here.</Text> : null}
    </Screen>
  );
}

export function SaveStack({ navigation, route }: any) {
  const add = route?.params?.add as string | undefined; const [cols, setCols] = useState<any[]>([]); const [name, setName] = useState(''); const { toast, show } = useToast();
  const load = () => call<any[]>('GET', '/collections').then(setCols).catch(e => show(e.message, 'err'));
  useEffect(() => { if (online()) load(); }, []);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Save Stack" sub={add ? 'Pick a stack for this Drop' : 'Your collections'} />
      <View style={{ flexDirection: 'row', gap: 8 }}><View style={{ flex: 1 }}><Field placeholder="New stack name (e.g. Food spots)" value={name} onChangeText={setName} maxLength={40} /></View><Btn small title="Create" style={{ marginTop: 6 }} onPress={() => name.trim() && call('POST', '/collections', { name: name.trim() }).then(() => { setName(''); load(); }).catch(e => show(e.message, 'err'))} /></View>
      {cols.map(c => (
        <Card key={c.id} style={{ marginBottom: 10 }} onPress={add ? () => call('POST', `/collections/${c.id}/items`, { postId: add }).then(() => { show(`Saved to ${c.name}`); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, 'err')) : undefined}>
          <Row icon="bookmark" title={c.name} sub={`${c.count ?? (c.items?.length ?? 0)} saved`} right={add ? <Tag label="ADD HERE" /> : undefined} />
        </Card>))}
      {!cols.length ? <Text style={T.small}>No stacks yet — create one above.</Text> : null}
    </Screen>{toast}</View>
  );
}

export function MoodDrop({ navigation }: any) {
  const [moji, setMoji] = useState(118); const [text, setText] = useState(''); const { toast, show } = useToast();
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Mood Drop" sub="Today's vibe in one emoji · lasts 24h" />
      <View style={{ alignItems: 'center', marginVertical: 12 }}><VibeMoji id={moji} size={110} /></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 4 }}>{VIBEMOJI.slice(0, 60).map(item => <Pressable key={item.id} onPress={() => setMoji(item.id)} style={{ padding: 3, borderRadius: 10, backgroundColor: moji === item.id ? C.violetSoft : 'transparent' }} accessibilityLabel={item.name}><VibeMoji id={item.id} size={30} /></Pressable>)}</View>
      <View style={{ marginTop: S.lg }}><Field label="Say it in a few words (optional)" value={text} onChangeText={setText} maxLength={40} placeholder="locked in" /></View>
      <Btn title="Drop my mood" icon="smile" onPress={() => call('PUT', '/me/mood', { moji, text }).then(() => { show('Mood dropped for 24h'); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, 'err'))} />
    </Screen>{toast}</View>
  );
}

/** Share sheet: send in Hush (Post2Chat) or share a link outside the app. */
export async function shareOutside(post: { id: string; text: string }) {
  const url = `https://vibeloop.app/d/${post.id}`;
  await Share.share({ message: `${post.text.slice(0, 80)} — ${url}` }).catch(() => {});
  if (online()) call('POST', `/posts/${post.id}/share`, { to: 'external' }).catch(() => {});
}

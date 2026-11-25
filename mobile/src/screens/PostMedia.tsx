// Multi-photo carousel (post card + detail), Post detail, and the Scheduled posts screen.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, ScrollView, StyleSheet, ActivityIndicator, NativeSyntheticEvent, NativeScrollEvent, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, useToast } from '../components/UI';
import { Media } from '../components/Lens';
import { VideoClip } from '../components/VideoClip';
import { call } from '../lib/api';
import { useSocial, Post } from '../store/useSocial';
import { mediaUri } from './Studio';
import { PostCard } from './Social';

export type MediaItem = { url: string; kind: 'image' | 'video' };

/** Swipeable carousel with page dots. Order = the order the author picked. */
export function Carousel({ items, h = 340, lens, place, hue = 200, edit }: { items: MediaItem[]; h?: number; lens?: string | null; place?: string | null; hue?: number; edit?: any }) {
  const [w, setW] = useState(0); const [idx, setIdx] = useState(0); const win = useWindowDimensions();
  const width = w || win.width - 40;
  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => { const i = Math.round(e.nativeEvent.contentOffset.x / width); if (i !== idx) setIdx(i); };
  return (
    <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: h }}>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} onScroll={onScroll} scrollEventThrottle={32} accessibilityLabel={`Photo ${idx + 1} of ${items.length}`}>
        {items.map((m, i) => (
          <View key={m.url + i} style={{ width, height: h }}>
            {m.kind === 'video' ? <VideoClip uri={mediaUri(m.url)!} edit={i === 0 ? edit : undefined} lens={lens} city={place} h={h} />
              : <Media uri={mediaUri(m.url)} hue={hue} lens={lens} city={place?.split(',').pop()?.trim()} h={h} />}
          </View>))}
      </ScrollView>
      {items.length > 1 ? (<>
        <View style={st.count}><Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>{idx + 1}/{items.length}</Text></View>
        <View style={st.dots} pointerEvents="none">{items.map((_, i) => <View key={i} style={[st.dot, i === idx && { backgroundColor: '#fff', width: 16 }]} />)}</View>
      </>) : null}
    </View>
  );
}

export function PostDetail({ navigation, route }: any) {
  const id: string = route?.params?.id ?? '';
  const [p, setP] = useState<Post | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(true);
  const load = useCallback(() => { setBusy(true); setErr(null); call<Post>('GET', `/posts/${encodeURIComponent(id)}`).then(setP).catch(e => setErr(e.message ?? 'Could not load this post')).finally(() => setBusy(false)); }, [id]);
  useEffect(load, [load]);
  return (
    <Screen>
      <Header title="Drop" />
      {busy ? <ActivityIndicator style={{ marginTop: 40 }} color={C.violet} /> :
        err ? <Card><Text style={T.body}>{err}</Text><Btn small title="Try again" onPress={load} style={{ marginTop: 12 }} /></Card> :
        p ? (<>
          {p.scheduled ? <Card style={{ marginBottom: 12 }}><Text style={{ fontWeight: '700' }}>Scheduled for {fmt(p.publishAt!)}</Text><Text style={T.small}>Only you can see this until then.</Text></Card> : null}
          <PostCard p={p} navigation={navigation} />
        </>) : null}
    </Screen>
  );
}

export const fmt = (ms: number) => new Date(ms).toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

/** Quick picks for a publish time (no native date picker needed). */
export function schedulePresets(maxDays: number): { label: string; at: number }[] {
  const now = Date.now(); const at = (d: number, h: number) => { const x = new Date(); x.setDate(x.getDate() + d); x.setHours(h, 0, 0, 0); return x.getTime(); };
  const list = [{ label: 'In 1 hour', at: now + 3600_000 }, { label: 'In 3 hours', at: now + 3 * 3600_000 }, { label: 'Tonight 8 PM', at: at(0, 20) }, { label: 'Tomorrow 9 AM', at: at(1, 9) },
    { label: 'Tomorrow 6 PM', at: at(1, 18) }, { label: 'In 3 days', at: at(3, 10) }, { label: 'In a week', at: at(7, 10) }, { label: 'In 30 days', at: at(30, 10) }];
  return list.filter(x => x.at > now + 120_000 && x.at <= now + maxDays * 86_400_000);
}

export function Scheduled({ navigation }: any) {
  const [items, setItems] = useState<Post[] | null>(null); const [err, setErr] = useState<string | null>(null); const [maxDays, setMaxDays] = useState(30);
  const [editing, setEditing] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null); const { toast, show } = useToast();
  const load = useCallback(() => { setErr(null); call<{ items: Post[]; maxDays: number }>('GET', '/posts/scheduled').then(r => { setItems(r.items); setMaxDays(r.maxDays); }).catch(e => setErr(e.message ?? 'Could not load')); }, []);
  useEffect(() => { load(); const unsub = navigation.addListener?.('focus', load); return unsub; }, [load, navigation]);
  const act = async (pid: string, fn: () => Promise<any>, msg: string) => {
    setBusy(pid);
    try { await fn(); show(msg); load(); } catch (e: any) { show(e.message ?? 'Something went wrong', 'err'); } finally { setBusy(null); setEditing(null); }
  };
  return (
    <Screen>
      <Header title="Scheduled" sub="Drops waiting for their publish time — only you can see them" />
      {err ? <Card><Text style={T.body}>{err}</Text><Btn small title="Try again" onPress={load} style={{ marginTop: 12 }} /></Card> :
       items == null ? <ActivityIndicator style={{ marginTop: 40 }} color={C.violet} /> :
       items.length === 0 ? <Card><Text style={{ fontWeight: '700' }}>Nothing scheduled</Text><Text style={[T.small, { marginTop: 4 }]}>When you publish a Drop, pick "Schedule" to choose a later time.</Text>
         <Btn small title="New Drop" icon="plus" onPress={() => navigation.navigate('NewPost')} style={{ marginTop: 12 }} /></Card> :
       items.map(p => (
        <Card key={p.id} style={{ marginBottom: S.md }}>
          {p.media && p.media.length ? <View style={{ borderRadius: 16, overflow: 'hidden', marginBottom: 10 }}><Carousel items={p.media} h={180} lens={p.lens} hue={p.hue} /></View> : null}
          <Text style={{ fontWeight: '700' }} numberOfLines={2}>{p.text}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>Goes live {fmt(p.publishAt!)}{p.media && p.media.length > 1 ? ` · ${p.media.length} photos` : ''}</Text>
          {editing === p.id ? (
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
              {schedulePresets(maxDays).map(x => <Chip key={x.label} label={x.label} onPress={() => act(p.id, () => call('PATCH', `/posts/${p.id}/schedule`, { publishAt: x.at }), `Moved to ${fmt(x.at)}`)} />)}
              <Chip label="Keep time" onPress={() => setEditing(null)} />
            </View>) : (
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
              <Btn small kind="ink" icon="clock" title="Change time" disabled={busy === p.id} onPress={() => setEditing(p.id)} style={{ flex: 1 }} />
              <Btn small icon="send" title="Post now" disabled={busy === p.id} onPress={() => act(p.id, async () => { const r = await call<Post>('POST', `/posts/${p.id}/publish-now`); useSocial.setState(s => ({ posts: [r, ...s.posts.filter(x => x.id !== r.id)] })); }, 'Posted')} style={{ flex: 1 }} />
              <Btn small kind="ghost" icon="close" title="Cancel" disabled={busy === p.id} onPress={() => act(p.id, () => call('DELETE', `/posts/${p.id}/schedule`), 'Scheduled Drop cancelled')} />
            </View>)}
        </Card>))}
      {toast}
    </Screen>
  );
}

const st = StyleSheet.create({
  dots: { position: 'absolute', bottom: 12, alignSelf: 'center', flexDirection: 'row', gap: 5 },
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: 'rgba(255,255,255,.5)' },
  count: { position: 'absolute', top: 12, right: 12, backgroundColor: 'rgba(18,15,36,.55)', paddingHorizontal: 9, paddingVertical: 3, borderRadius: 999 },
});

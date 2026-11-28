// Multi-photo carousel (post card + detail), Post detail, and the Scheduled posts screen.
import React, { useCallback, useEffect, useState } from 'react';
import { withParams } from '../components/RouteGuard';
import { SkeletonCard } from '../lib/motion';
import { Image } from 'react-native';
import { View, Text, ScrollView, StyleSheet, ActivityIndicator, NativeSyntheticEvent, NativeScrollEvent, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Segmented, useToast } from '../components/UI';
import { MediaTray } from '../components/MediaTray';
import { LocationPicker, PickedPlace } from '../components/LocationPicker';
import { useMediaTray, fromApiEdit } from '../lib/media';
import { useFeature, useLimit, useDefaults } from '../lib/config';
import { Media } from '../components/Lens';
import { EditedMedia } from '../components/EditedMedia';
import { VideoClip } from '../components/VideoClip';
import { call, useSession } from '../lib/api';
import { Linking } from 'react-native';
import { useSocial, Post } from '../store/useSocial';
import { mediaUri } from './Studio';
import { PostCard } from './Social';

export type MediaItem = { url: string; kind: 'image' | 'video' };

/** Swipeable carousel with page dots. Order = the order the author picked. */
export function Carousel({ items, h = 340, lens, place, hue = 200, edit, photos }: { items: MediaItem[]; h?: number; lens?: string | null; place?: string | null; hue?: number; edit?: any; photos?: (any | null)[] | null }) {
  const [w, setW] = useState(0); const [idx, setIdx] = useState(0); const win = useWindowDimensions();
  const width = w || win.width - 40;
  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => { const i = Math.round(e.nativeEvent.contentOffset.x / width); if (i !== idx) setIdx(i); };
  return (
    <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: h }}>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} onScroll={onScroll} scrollEventThrottle={32} accessibilityLabel={`Photo ${idx + 1} of ${items.length}`}>
        {items.map((m, i) => (
          <View key={m.url + i} style={{ width, height: h }}>
            {m.kind === 'video' ? <VideoClip uri={mediaUri(m.url)!} edit={i === 0 ? edit : undefined} lens={lens} city={place} h={h} active={i === idx} />
              : photos?.[i] ? <EditedMedia uri={mediaUri(m.url)!} edit={photos[i]} width={width} height={h} />  // Darkroom: per-photo size/crop/filter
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

export const PostDetail = withParams(PostDetailScreen, ['id'], 'Post');
function PostDetailScreen({ navigation, route }: any) {
  const id: string = route?.params?.id ?? '';
  const [p, setP] = useState<Post | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(true);
  const load = useCallback(() => { setBusy(true); setErr(null); call<Post>('GET', `/posts/${encodeURIComponent(id)}`).then(setP).catch(e => setErr(e.message ?? 'Could not load this post')).finally(() => setBusy(false)); }, [id]);
  useEffect(load, [load]);
  return (
    <Screen>
      <Header title="Drop" />
      {busy ? <SkeletonCard /> :
        err ? <Card><Text style={T.body}>{err}</Text><Btn small title="Try again" onPress={load} style={{ marginTop: 12 }} /></Card> :
        p ? (<>
          {p.scheduled ? <Card style={{ marginBottom: 12 }}><Text style={{ fontWeight: '700' }}>Scheduled for {fmt(p.publishAt!)}</Text><Text style={T.small}>Only you can see this until then.</Text></Card> : null}
          <PostCard p={p} navigation={navigation} />
          <DownloadCard post={p} />
        </>) : null}
    </Screen>
  );
}

/** §5 (vlq #325): download this Drop's media. Shown only when features.mediaDownloads is on and the server allows it.
 *  Standard download is watermarked and free; watermark-free / UHD are per-media unlocks priced by the server (price book),
 *  paid through the normal checkout — nothing unlocks on the client. Authors switch downloads on per Drop. */
function DownloadCard({ post }: { post: Post }) {
  const on = useFeature('mediaDownloads'); const { toast, show } = useToast();
  const [allowed, setAllowed] = useState<boolean | null>(null); const [need, setNeed] = useState<{ kind: string; sku: string; ref: string } | null>(null); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const open = (url: string) => Linking.openURL(useSession.getState().apiUrl.replace(/\/+$/, '') + url).catch(() => {});
  const get = async (q: string) => { setBusy(true); setNeed(null);
    try { const r = await call<any>('GET', `/posts/${encodeURIComponent(post.id)}/download?${q}`); open(r.url); show(r.watermark ? 'Downloading — the app shows the creator label' : 'Downloading'); }
    catch (e: any) { if (e.status === 402 && e.body?.detail?.sku) setNeed(e.body.detail); else show(e.message, 'err'); } finally { setBusy(false); } };
  const unlock = async () => { if (!need) return; setBusy(true);
    try { const q = await call<any>('POST', '/pricing/quote', { items: [{ code: need.sku, ref: need.ref }] });
      const r = await call<any>('POST', `/pricing/quotes/${q.id}/confirm`, {});
      if (r.payUrl) { Linking.openURL(r.payUrl).catch(() => {}); show(r.testMode ? 'Test checkout opened — unlocks after payment is confirmed' : 'Checkout opened — unlocks after payment is confirmed'); } }
    catch (e: any) { show(e.status === 400 ? 'This unlock isn’t on sale yet' : e.message, 'err'); } finally { setBusy(false); } };
  const toggle = async (v: boolean) => { try { const r = await call<any>('PUT', `/posts/${encodeURIComponent(post.id)}/download-settings`, { downloads: v }); setAllowed(r.downloads); show(v ? 'Downloads allowed' : 'Downloads off'); } catch (e: any) { show(e.message, 'err'); } };
  return (
    <Card style={{ marginTop: 12 }}>
      <Text style={T.h3}>Download</Text>
      {post.mine ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
        <Btn small title={allowed ? 'Downloads on' : 'Allow downloads'} kind={allowed ? 'ink' : undefined} onPress={() => toggle(!allowed)} />
      </View> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
        <Btn small title="Download" disabled={busy} onPress={() => get('item=0')} />
        <Btn small title="No watermark" kind="ink" disabled={busy} onPress={() => get('item=0&clean=1')} />
        <Btn small title="UHD" kind="ink" disabled={busy} onPress={() => get('item=0&quality=uhd')} />
      </View>
      {need ? <View style={{ marginTop: 8 }}><Text style={T.small}>{need.kind === 'uhd' ? 'UHD' : need.kind === 'clean' ? 'Watermark-free download' : 'This'} needs a one-time unlock for this media.</Text>
        <Btn small title="Unlock" disabled={busy} onPress={unlock} style={{ marginTop: 6 }} /></View> : null}
      <Text style={[T.small, { marginTop: 8 }]}>The creator label discourages re-sharing; it can’t stop a determined copier.</Text>
      {toast}
    </Card>
  );
}

/** V7: edit your own Drop after posting — caption, place, audience and the photos/videos themselves
 *  (add more, edit size/crop/filter, reorder, replace = re-upload, delete). Saves with PATCH /posts/{id}. */
/** #98 captions for a video Drop: generate with self-hosted whisper (features.autoCaptions), then edit every line. */
function CaptionsCard({ postId }: { postId: string }) {
  const on = useFeature('autoCaptions'); const { toast, show } = useToast();
  const [d, setD] = useState<{ status: string; error?: string | null; captions: any[] } | null>(null); const [rows, setRows] = useState<{ text: string; at: string }[]>([]); const [busy, setBusy] = useState(false);
  const load = () => call<any>('GET', `/posts/${postId}/captions`).then(r => { setD(r); setRows((r.captions ?? []).map((c: any) => ({ text: c.text, at: String(c.at ?? 0) }))); }).catch(() => setD(null));
  useEffect(() => { load(); }, [postId]);
  useEffect(() => { if (!d || !['queued', 'running'].includes(d.status)) return; const t = setTimeout(load, 4000); return () => clearTimeout(t); }, [d?.status]);
  const auto = () => { setBusy(true); call<any>('POST', `/posts/${postId}/captions/auto`).then(r => { setD(x => ({ ...(x ?? { captions: [] }), ...r })); if (r.status === 'unavailable') show(r.error, 'err'); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const save = () => { setBusy(true); call<any>('PUT', `/posts/${postId}/captions`, { captions: rows.filter(r => r.text.trim()).map(r => ({ text: r.text.trim(), at: Math.max(0, Number(r.at) || 0) })) })
    .then(r => { setRows(r.captions.map((c: any) => ({ text: c.text, at: String(c.at) }))); show('Captions saved'); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  if (!d) return null;
  return (
    <Card style={{ marginTop: 4 }}>
      <Text style={T.h3}>Captions</Text>
      <Text style={T.small}>{d.status === 'queued' || d.status === 'running' ? 'Listening to your video… this can take a minute.' : d.status === 'done' ? (d.error || 'Generated — check the words and timing below.') : d.status === 'unavailable' ? d.error : 'Words shown on your video at the times you set.'}</Text>
      {on ? <Btn small kind="ghost" icon="wand" title={d.status === 'queued' || d.status === 'running' ? 'Working…' : 'Auto captions from speech'} disabled={busy || ['queued', 'running'].includes(d.status)} style={{ marginTop: 8 }} onPress={auto} /> : null}
      {rows.map((r, i) => (
        <View key={i} style={{ flexDirection: 'row', gap: 6, alignItems: 'center', marginTop: 8 }}>
          <View style={{ width: 64 }}><Field label="At (s)" value={r.at} onChangeText={v => setRows(x => x.map((y, j) => (j === i ? { ...y, at: v.replace(/[^0-9.]/g, '') } : y)))} keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><Field label={`Line ${i + 1}`} value={r.text} onChangeText={v => setRows(x => x.map((y, j) => (j === i ? { ...y, text: v } : y)))} maxLength={80} /></View>
          <Btn small kind="ghost" title="✕" onPress={() => setRows(x => x.filter((_, j) => j !== i))} />
        </View>))}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
        <Btn small kind="ghost" icon="plus" title="Add line" onPress={() => setRows(x => [...x, { text: '', at: x.length ? String(Number(x[x.length - 1].at) + 2) : '0' }])} />
        <Btn small icon="check" title={busy ? 'Saving…' : 'Save captions'} disabled={busy} onPress={save} />
      </View>
      {toast}
    </Card>
  );
}

export function EditPost({ navigation, route }: any) {
  const id: string = route?.params?.id ?? ''; const { toast, show } = useToast();
  const [p, setP] = useState<Post | null>(null); const [text, setText] = useState(''); const [place, setPlace] = useState(''); const [audience, setAudience] = useState<'public' | 'circle' | 'quiet'>('public');
  const [locOpen, setLocOpen] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const maxPhotos = useLimit('maxPhotosPerPost', 10); const vidMax = useLimit('postVideoMaxSec', 60); const tray = useMediaTray(maxPhotos);
  const darkroomOn = useFeature('darkroom'); const glow = useDefaults()?.glow;
  useEffect(() => {
    call<Post>('GET', `/posts/${encodeURIComponent(id)}`).then(async x => {
      setP(x); setText(x.text); setPlace(x.place ?? ''); setAudience((x.audience as any) ?? 'public');
      const list = x.media?.length ? x.media : x.mediaUrl ? [{ url: x.mediaUrl, kind: (x.mediaKind === 'video' ? 'video' : 'image') as 'image' | 'video' }] : [];
      const sized = await Promise.all(list.map(m => new Promise<{ w?: number; h?: number }>(res => m.kind === 'image' ? Image.getSize(mediaUri(m.url)!, (w, h) => res({ w, h }), () => res({})) : res({}))));
      tray.addRemote(list.map((m, i) => ({ url: m.url, uri: mediaUri(m.url)!, kind: m.kind, width: sized[i].w, height: sized[i].h, edit: fromApiEdit(x.canvas?.photos?.[i]) })));
    }).catch(e => setErr(e.message ?? 'Could not load this post'));
  }, [id]);
  const hasMedia = p && (p.kind === 'photo' || p.kind === 'carousel' || p.kind === 'motion');
  const save = async () => {
    if (!text.trim()) return show('Write a caption first', 'err');
    if (hasMedia && !tray.items.length) return show('Keep at least one photo or video — or delete the post', 'err');
    setBusy(true);
    try {
      const body: any = { text: text.trim(), place: place || null, audience };
      if (hasMedia) { const urls = await tray.uploadAll(); body.media = urls.map(url => ({ url })); if (darkroomOn) body.photos = tray.apiEdits() ?? []; }
      const np = await call<Post>('PATCH', `/posts/${p!.id}`, body);
      useSocial.setState(s => ({ posts: s.posts.map(x => (x.id === np.id ? { ...x, ...np, by: x.by } : x)) }));
      show('Post updated'); setTimeout(() => navigation.goBack(), 600);
    } catch (e: any) { show(e.message ?? 'Could not save', 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title="Edit post" sub="Changes show everywhere your Drop appears" />
        {err ? <Card><Text style={T.body}>{err}</Text></Card> : !p ? <SkeletonCard /> : (<>
          {hasMedia ? <Card style={{ marginBottom: 12 }}>
            <Text style={[T.h3, { marginBottom: 8 }]}>Photos & videos</Text>
            <MediaTray tray={tray} maxVideoSec={vidMax} onError={m => show(m, 'err')} editable={darkroomOn} allowedFilters={Array.isArray(glow?.lenses) ? glow!.lenses : null} />
            {busy ? <Text style={[T.small, { marginTop: 6 }]}>Uploading {Math.round(tray.progress * 100)}%…</Text> : null}
          </Card> : null}
          <Field label="Caption" value={text} onChangeText={setText} multiline maxLength={2200} />
          {p.mediaKind === 'video' || p.kind === 'motion' ? <CaptionsCard postId={p.id} /> : null}
          <Card style={{ marginTop: 4 }}>
            <Row icon="pin" title={place || 'Add location'} sub={place ? 'Tap to change or remove' : 'Optional'} onPress={() => setLocOpen(true)} />
          </Card>
          <Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>WHO CAN SEE IT</Text>
          <Segmented options={[{ key: 'public', label: 'Everyone' }, { key: 'circle', label: 'Circle' }, { key: 'quiet', label: 'Only me' }]} value={audience} onChange={setAudience} />
          <Btn title={busy ? 'Saving…' : 'Save changes'} icon="check" disabled={busy} onPress={save} style={{ marginTop: S.xl }} />
          <LocationPicker visible={locOpen} onClose={() => setLocOpen(false)} current={place ? { place, lat: null, lng: null, approximate: true } : null} onPick={(x: PickedPlace | null) => setPlace(x?.place ?? '')} />
        </>)}
      </Screen>
      {toast}
    </View>
  );
}

export const fmt = (ms: number) => new Date(ms).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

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
          {p.media && p.media.length ? <View style={{ borderRadius: 16, overflow: 'hidden', marginBottom: 10 }}><Carousel items={p.media} h={180} lens={p.lens} hue={p.hue} photos={(p as any).canvas?.photos} /></View> : null}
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

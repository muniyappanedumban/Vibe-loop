import { CaptionFiles } from '../components/CaptionFiles';
import { rowAt } from '../lib/rtl';
import { usePageWindow } from '../lib/pageWidth';
import { sayWith } from '../lib/sayWith';
import { PostExtras } from '../components/PostExtras';
import { linkInk } from '../lib/linkInk';
import { PostIdeas } from '../ideas/Hooks';
import { PlaceCardPick } from '../components/ProfilePostMore';
import { VideoOwnerTools } from '../components/VideoMore'; import { ReelList } from '../components/FoundParts';
import { vfs, vsp } from '../theme/tokens';
import { useSession } from '../lib/api';
import { onPost } from '../lib/sync';
import { PostKeywords } from '../components/KeywordHelp';   // vl10 keyword view for the author (contentKeywords, OFF)
import { istDay, monthGrid, shiftMonth } from '../lib/dropCalendar';
import { AdultMark } from '../components/AdultMark';
import { PostTermsLine, PostTermsPick } from '../components/PostTerms';
import { TryOutCard } from './CreatorMemory';
import { liveSheet } from '../theme/liveSheet';
import { PhotoTags, Reposts } from '../components/PostR72'; import { ShareToStory } from '../components/PostCard';
import { FriendPhotos } from './MoreParts'; import { PostSelfie } from '../components/PostSelfie';
import { VoiceWait } from '../components/VoiceFx';
import { voiceFailed, waitsForVoice } from '../lib/voiceFx';
import { isGone } from '../lib/gone';
import { usePulled } from '../lib/usePulled';
import { Ev } from '../lib/motionEvent';
import { useAi } from '../lib/aiSwitch';
import { lostAnswer, tookCaptions, type Row as CapRow } from '../lib/captionPoll';
import { useRemoved } from '../lib/flash';
import { Mo } from '../lib/motionKit';
import { t as $t } from '../lib/config';
import { useScreenGuard } from '../lib/useScreenGuard';
import { useUnsavedGuard } from '../lib/unsaved';
import { ListSkeleton } from '../lib/motion';
import { captionMissing } from '../lib/captionRule';
// Multi-photo carousel (post card + detail), Post detail, and the Scheduled posts screen.
import { lensOf } from '../lib/config';
import { useDropWatch } from './useWatch';
import { StatusPanel } from '../components/SystemStates';
import { DropTags } from './CreatorLearn';
import { DropExpiry, FromYourLoop } from '../components/LoopRelease';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useIsFocused } from '@react-navigation/native';
import { withParams } from '../components/RouteGuard';
import { SkeletonCard } from '../lib/motion';
import { Image } from 'react-native';
import { View, Text, ScrollView, Pressable, StyleSheet, NativeSyntheticEvent, NativeScrollEvent, PanResponder } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Segmented, useToast, LoadError } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { CreatorBridge } from '../components/CreatorBridge';
import { MediaTray } from '../components/MediaTray';
import { RelatedPosts } from '../components/RelatedPosts';
import { Translate, ReadAloud } from '../components/ReadTranslate';
import { catalogOn, itemId } from '../lib/catalog10k';
import { AltTexts, useAltOn } from '../components/AltTexts';
import { editedMedia, type Alts } from '../lib/imageAlt';
import { untouched } from '../lib/travel';
import { Look360 } from '../components/Look360';
import { LocationPicker, PickedPlace } from '../components/LocationPicker';
import { useMediaTray, fromApiEdit } from '../lib/media';
import { useFeature, useLimit, useDefaults, useConfig, useSwitch } from '../lib/config';
import { useEngineValues } from '../lib/socialEngines';
import { MOVING, type Moving } from '../lib/movingWords';
import { moveName } from '../components/MovingWords';
import { useMyLockTiers } from '../lib/membersPosts'; import { offerMembers, editAudienceBody, membersLocked } from '../lib/membersPostsRules';
import { Chosen, chosenBody, chosenOn, chosenStop, NOBODY } from '../lib/chosenRules'; import { ChosenOfPost, ChosenPicker } from '../components/ChosenPicker';
import { Media } from '../components/Lens';
import { EditedMedia } from '../components/EditedMedia';
import { VideoClip } from '../components/VideoClip';
import { call } from '../lib/api';
import { useSocial, Post } from '../store/useSocial';
import { mediaUri } from '../lib/mediaUri';
import { posterOf } from '../lib/uploads';
import type { DualLayout } from '../lib/dual';
import { TwoWay } from '../components/TwoWay';
import { PostCard } from './Social';
import { MomentCard, useMoments } from '../components/MomentCard';
import { momentTrim } from '../lib/moment';
import { useFocus } from '../lib/focusView';
import { WorthAsk } from './GlowCreator';
import { ThoughtLinks } from './GlowProfile';
import { PostChapters } from '../components/PostChapters';
import { PostPair } from '../components/PostPair';
import { mediaChanged } from '../lib/postVersions';
import { dateTime } from '../lib/locale';     // R187 §19 (bg vibeloop4)

export type MediaItem = { url: string; kind: 'image' | 'video'; alt?: string; /** the cover of a video */ poster?: string };

/** How long the row of a carousel stands still before the clip on the page in sight starts. */
export const CAROUSEL_REST_MS = 140;
/** Swipeable carousel with page dots. Order = the order the author picked. */
export function Carousel({ items, h = 340, lens, place, hue = 200, edit, photos, sound = false, active = true, onIndex }: { sound?: boolean; active?: boolean; onIndex?: (i: number) => void; items: MediaItem[]; h?: number; lens?: string | null; place?: string | null; hue?: number; edit?: any; photos?: (any | null)[] | null }) {
  const [w, setW] = useState(0); const [idx, setIdx] = useState(0); const win = usePageWindow();
  const width = w || win.width - 40;
  // Owner 29 Dec (two videos in one post: the swipe did not work, the second never played). The dots follow the finger at once; the clip that plays changes
  // only when the row has come to rest, so starting a player never falls into the middle of the slide. The timer is the one way it always happens.
  const [play, setPlay] = useState(0); const rest = useRef<ReturnType<typeof setTimeout> | null>(null); useEffect(() => () => { if (rest.current) clearTimeout(rest.current); }, []);
  const pageOf = (e: NativeSyntheticEvent<NativeScrollEvent>) => Math.max(0, Math.min(items.length - 1, Math.round(rowAt(e.nativeEvent) / width)));
  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => { const i = pageOf(e); if (i !== idx) { setIdx(i); onIndex?.(i); } if (rest.current) clearTimeout(rest.current); rest.current = setTimeout(() => setPlay(i), CAROUSEL_REST_MS); };
  const onRest = (e: NativeSyntheticEvent<NativeScrollEvent>) => { const i = pageOf(e); if (rest.current) clearTimeout(rest.current); setPlay(i); if (i !== idx) { setIdx(i); onIndex?.(i); } };
  const many = items.length > 1, word = items[idx]?.kind === 'video' ? 'Video' : 'Photo';
  return (
    <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: h }}>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} onScroll={onScroll} onMomentumScrollEnd={onRest} scrollEventThrottle={32} accessibilityLabel={`${word} ${idx + 1} of ${items.length}`}>
        {items.map((m, i) => (
          <View key={m.url + i} style={{ width, height: h }} accessible={!!m.alt} accessibilityRole={m.alt ? 'image' : undefined} accessibilityLabel={m.alt || undefined}>
            {m.kind === 'video' ? <VideoClip uri={mediaUri(m.url)!} poster={posterOf({ media: items, edit }, i)} keepPlace edit={i === 0 ? edit : undefined} lens={lens} city={place} h={h} active={active && i === play} paged={many} sound={sound} localSound={!sound} low />
              : photos?.[i] ? <EditedMedia uri={mediaUri(m.url)!} edit={photos[i]} width={width} height={h} />  // Darkroom: per-photo size/crop/filter
              : <Media uri={mediaUri(m.url)} hue={hue} lens={lens} city={place?.split(',').pop()?.trim()} h={h} />}
            {m.kind === 'video' || !untouched(photos?.[i], lens) ? null : <Look360 uri={mediaUri(m.url)} />}
          </View>))}
      </ScrollView>
      {items.length > 1 ? (<>
        <View style={st.count}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{idx + 1}/{items.length}</Text></View>
        <View style={st.dots} pointerEvents="none">{items.map((_, i) => <Ev key={i} motionKey="glow.carousel_dots" kind="pop" when={i === idx} trigger={idx}><View style={[st.dot, i === idx && { backgroundColor: '#fff', width: 16 }]} /></Ev>)}</View>
      </>) : null}
    </View>
  );
}

/** Two photos as one picture: one in the other's corner (a tap on the small one swaps them), next to each other, or one above the other. */
/** Before and after (beforeAfter, OFF): the after photo over the before one, cut at a line people drag; arrows move it too. */
function BeforeAfter({ items, h, pic, width, onLayoutW }: { items: any[]; h: number; pic: (i: number, w: number, h: number) => React.ReactNode; width: number; onLayoutW: (w: number) => void }) {
  const [at, setAt] = useState(0.5); const x0 = useRef(0.5); const atRef = useRef(0.5); const wRef = useRef(width); wRef.current = width;
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderGrant: () => { x0.current = atRef.current; },
    onPanResponderMove: (_e, g) => { const v = Math.max(0.02, Math.min(0.98, x0.current + g.dx / Math.max(1, wRef.current))); atRef.current = v; setAt(v); } })).current;
  const move = (d: number) => { const v = Math.max(0.02, Math.min(0.98, atRef.current + d)); atRef.current = v; setAt(v); };
  return <View onLayout={e => onLayoutW(e.nativeEvent.layout.width)} style={{ height: h, overflow: 'hidden', direction: 'ltr' }} {...pan.panHandlers}
    accessible accessibilityRole="adjustable" accessibilityLabel={$t('app.screens.PostMedia.before_after', 'Before and after')} accessibilityValue={{ min: 0, max: 100, now: Math.round(at * 100) }}
    onAccessibilityAction={e => move(e.nativeEvent.actionName === 'increment' ? 0.1 : -0.1)} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}>
    {pic(0, width, h)}
    <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: width * at, overflow: 'hidden' }}>{pic(1, width, h)}</View>
    <View pointerEvents="none" style={{ position: 'absolute', top: 0, bottom: 0, left: width * at - 1, width: 2, backgroundColor: '#fff' }} />
    <View pointerEvents="none" style={{ position: 'absolute', top: h / 2 - 18, left: width * at - 18, width: 36, height: 36, borderRadius: 18, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontWeight: '800', color: '#0E1838' }}>{'<>'}</Text></View>
    <Text style={{ position: 'absolute', left: 10, bottom: 10, color: '#fff', fontWeight: '800', textShadowColor: 'rgba(0,0,0,0.7)', textShadowRadius: 4 }}>{$t('app.screens.PostMedia.after', 'After')}</Text>
    <Text style={{ position: 'absolute', right: 10, bottom: 10, color: '#fff', fontWeight: '800', textShadowColor: 'rgba(0,0,0,0.7)', textShadowRadius: 4 }}>{$t('app.screens.PostMedia.before', 'Before')}</Text>
  </View>;
}

export function DualPhoto({ layout = 'corner', items, h, lens, place, hue, photos, onIndex, onTap, labels, look }: { /** how the small one looks (features.twoWayPhoto) */ look?: any; /** L1157 Now & Then: a word on each photo */ labels?: string[] | null; layout?: DualLayout; onTap?: () => void; items: (Pick<MediaItem, 'url'> & { alt?: string | null })[]; h: number; lens?: string | null; place?: string | null; hue?: number; photos?: (any | null)[] | null; onIndex?: (i: number) => void }) {
  const twoWay = useFeature('twoWayPhoto'); const [big, setBig] = useState(0); const [w, setW] = useState(0); const win = usePageWindow(); const width = w || win.width - 40; const sw = Math.round(width * 0.3), sh = Math.round(sw * 4 / 3); const small = 1 - big;
  const pic = (i: number, pw: number, ph: number) => photos?.[i] ? <EditedMedia uri={mediaUri(items[i].url)!} edit={photos[i]} width={pw} height={ph} /> : <Media uri={mediaUri(items[i].url)} hue={hue ?? 200} lens={lens} city={place?.split(',').pop()?.trim()} h={ph} />;
  if (layout === 'slider') return <BeforeAfter items={items} h={h} pic={pic} width={width} onLayoutW={setW} />;
  if (layout !== 'corner') {   // each photo is a button: the one that was tapped opens, also with a mouse, a keyboard or a screen reader
    const side = layout === 'side', pw = side ? (width - 2) / 2 : width, ph = side ? h : (h - 2) / 2;
    return <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: h, flexDirection: side ? 'row' : 'column', gap: 2, overflow: 'hidden' }}>
      {[0, 1].map(i => <Pressable key={i} disabled={!onTap} onPress={() => { onIndex?.(i); onTap?.(); }} accessibilityRole="imagebutton" accessibilityLabel={items[i].alt || `Photo ${i + 1} of 2`} style={{ width: pw, height: ph, overflow: 'hidden' }}><View pointerEvents="none">{pic(i, pw, ph)}</View>{labels?.[i] ? <Text style={{ position: 'absolute', left: 10, bottom: 10, color: '#fff', backgroundColor: 'rgba(0,0,0,0.55)', paddingHorizontal: vsp(8), paddingVertical: vsp(3), borderRadius: 8, fontWeight: '800', fontSize: vfs(13) }}>{labels[i]}</Text> : null}</Pressable>)}</View>;
  }
  if (twoWay) return <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: h }}><TwoWay look={look} w={width} h={h} pic={pic} uris={items.map(i => mediaUri(i.url) ?? null)} plain={!photos?.some(Boolean)} alts={items.map(i => i.alt)} onSwap={onIndex} /></View>;
  return (
    <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: h, overflow: 'hidden' }}>
      {pic(big, width, h)}
      <Pressable onPress={() => { setBig(small); onIndex?.(small); }} accessibilityRole="button" accessibilityLabel={$t("app.screens.PostMedia.swap_photos", "Swap the two photos")} style={{ position: 'absolute', top: 12, left: 12, width: sw, height: sh, borderRadius: 14, borderWidth: 2, borderColor: '#fff', overflow: 'hidden' }}>
        <View pointerEvents="none">{pic(small, sw, sh)}</View>
      </Pressable>
    </View>
  );
}

export const PostDetail = withParams(PostDetailScreen, ['id'], 'Post');
function PostDetailScreen({ navigation, route }: any) {
  const tplOn = useFeature('postTemplate');   // 21 Dec (vibeloop8): a post's layout (never its words or pictures) opens in Make
  const me = useSession(s => s.activeId);
  const { toast, show } = useToast();
  const id: string = route?.params?.id ?? ''; const focused = useIsFocused();   // sound stops when another screen covers the post
  const [p, setP] = useState<Post | null>(null); const [err, setErr] = useState<string | null>(null); const [errStatus, setErrStatus] = useState<number | undefined>(); const [busy, setBusy] = useState(true);
  useScreenGuard('glow', !!p && !!(p as any).audience && (p as any).audience !== 'public');   // R44 #3: private posts only, admin AND person on
  const given: Post | undefined = route?.params?.post?.id === id ? route.params.post : undefined;   // opened by a private link: the server already gave the Drop
  const load = useCallback(() => { if (given) { setP(given); setBusy(false); return; } setBusy(true); setErr(null); call<Post>('GET', `/posts/${encodeURIComponent(id)}`).then(setP).catch(e => { setErrStatus(e.status); setErr(e.message ?? 'Could not load this post'); }).finally(() => setBusy(false)); }, [id, given]);
  usePulled(() => load());
  useEffect(load, [load]);
  useEffect(() => onPost(id, x => setP(q => (q ? { ...q, ...x } : q))), [id]);      // a like or a comment made here shows here, also when the post isn't in the feed's list
  const about: string | undefined = route?.params?.comment;   // a notification about a comment: the comments open on top of the post
  useEffect(() => { if (about && id) navigation.navigate('Comments', { id, comment: about }); }, [route?.params]);
  // Back from Edit (or anywhere else): the post as it is now, without the loading card. The first focus is the load above.
  const came = useRef(false); useEffect(() => { came.current = false; }, [id]);
  useEffect(() => { if (!focused) return; if (!came.current) { came.current = true; return; } let live = true; call<Post>('GET', `/posts/${encodeURIComponent(id)}`).then(x => { if (live) setP(x); }).catch(() => {}); return () => { live = false; }; }, [focused, id]);
  // Deleted from this page: go back instead of leaving an empty one.
  const deleted = useRemoved(x => x.map[id]) === 'deleted'; useEffect(() => { if (deleted && focused) { if (navigation.canGoBack()) navigation.goBack(); else navigation.navigate('Main'); } }, [deleted]);
  const w = useDropWatch(navigation, p); const gone = useSocial(s => isGone(s.blocked, p));
  // Opened from a shared moment: only that part plays here until the person asks for the whole Drop.
  const focus = useFocus(); const moments = useMoments(); const { t: mt, end: mEnd } = route?.params ?? {}; const [whole, setWhole] = useState(false); useEffect(() => { setWhole(false); }, [id, mt, mEnd]);
  const cut = React.useMemo(() => (moments && !whole && p && (p as any).mediaKind === 'video' && !(p as any).edit?.duetOf ? momentTrim((p as any).edit, mt, mEnd) : null), [moments, whole, p, mt, mEnd]);
  const shownPost = React.useMemo(() => (cut && p ? ({ ...p, edit: { ...((p as any).edit ?? {}), ...cut, own: { trimStart: (p as any).edit?.trimStart ?? 0, trimEnd: (p as any).edit?.trimEnd ?? 0 } } } as Post) : p), [cut, p]);
  return (
    <View style={{ flex: 1 }}><Screen>
      {w.view}
      <Header title={$t("app.screens.PostMedia.drop", "Drop")} right={focus.offered ? <Btn small kind={focus.on ? 'prism' : 'ghost'} title={focus.on ? $t("app.screens.PostMedia.focus_on", "Focus on") : $t("app.screens.PostMedia.focus", "Focus")} onPress={focus.toggle} /> : undefined} />
      {busy ? <SkeletonCard /> :
        err ? <Card><StatusPanel status={errStatus} message={err} onRetry={load} /></Card> :
        p && gone ? <Card><Text style={T.small}>{$t("app.screens.PostMedia.you_blocked_the_person_who_shared_this_y", "You blocked the person who shared this. You can undo it in Muted & blocked.")}</Text></Card> :
        p ? (<>
          <VoiceWait post={p} onDone={load} show={show} />
          {p.scheduled && !waitsForVoice(p) ? <Card style={{ marginBottom: 12 }}><Text style={{ fontWeight: '700', color: C.ink }}>{sayWith($t('app.screens.PostMedia.scheduled_for', "Scheduled for {x}"), fmt(p.publishAt!))}</Text><Text style={T.small}>{$t("app.screens.PostMedia.only_you_can_see_this_until_then", "Only you can see this until then.")}</Text></Card> : null}
          {cut ? <Btn small kind="ghost" title={$t("app.screens.PostMedia.whole_drop", "Moment playing. Play the whole Drop")} style={{ marginBottom: S.sm }} onPress={() => setWhole(true)} /> : null}
          <PostCard p={shownPost ?? p} navigation={navigation} inDetail active={focused && !w.open} onWatch={w.onWatch} onHide={w.onHide} />
          <MomentCard p={p} />
          {p.scheduled ? null : <ReelList pid={p.id} navigation={navigation} show={show} />}
          {tplOn ? <Btn small kind="ghost" icon="palette" title={$t('app.screens.PostMedia.use_layout', 'Use this layout')} style={{ marginBottom: S.sm }} onPress={() => call<any>('GET', `/posts/${p.id}/layout`).then(t => navigation.navigate('NewPost', { template: t })).catch(e => show(e?.message ?? 'Not available', 'err'))} /> : null}
          {p.by === me || p.by === 'me' ? <PostKeywords pid={p.id} /> : null}
          <ThoughtLinks p={p} show={show} />
          <PhotoTags p={p} navigation={navigation} show={show} />
          {p.scheduled ? null : <CreatorBridge postId={p.id} mine={!!(p as any).mine} navigation={navigation} show={show} />}
          <Reposts p={p} navigation={navigation} show={show} />
          {p.scheduled ? null : <ShareToStory p={p} navigation={navigation} />}
          {p.scheduled ? null : <FriendPhotos postId={p.id} show={show} />}
          <PostSelfie postId={p.id} mine={!!p.mine} show={show} />
          {p.scheduled ? null : <WorthAsk postId={p.id} mine={!!(p as any).mine} />}
          {p.text ? <View style={{ paddingHorizontal: S.xs }}><Translate text={p.text} /><ReadAloud text={p.text} /></View> : null}
          {p.scheduled ? null : <PostTermsLine postId={p.id} />}
          {p.scheduled ? null : <DropTags id={p.id} navigation={navigation} />}
          {p.scheduled ? null : <PostChapters id={p.id} mine={!!(p as any).mine} video={(p as any).mediaKind === 'video' || p.kind === 'motion'} show={show} />}
          {p.scheduled ? null : <PostPair id={p.id} mine={!!(p as any).mine} video={(p as any).mediaKind === 'video' || p.kind === 'motion'} show={show} />}
          {p.scheduled ? null : <RelatedPosts id={p.id} navigation={navigation} />}
        </>) : null}
    </Screen>{toast}</View>
  );
}

/** V7: edit your own Drop after posting — caption, place, audience and the photos/videos themselves
 *  (add more, edit size/crop/filter, reorder, replace = re-upload, delete). Saves with PATCH /posts/{id}. */
/** #98 captions for a video Drop: generate with self-hosted whisper (features.autoCaptions), then edit every line. */
function CaptionsCard({ postId }: { postId: string }) {
  const on = useFeature('autoCaptions'); const { ai } = useAi(); const off = ai.state !== 'on' && ai.state !== 'none'; const { toast, show } = useToast();
  const [d, setD] = useState<{ status: string; error?: string | null; captions: any[] } | null>(null); const [rows, setRows] = useState<{ text: string; at: string }[]>([]); const [busy, setBusy] = useState(false);
  const moves = useSwitch('captionStyles'); const { capStyles } = useEngineValues('captionStyles'); const [kind, setKind] = useState<string | null>(null); const look = kind ?? d?.captions?.[0]?.style ?? 'clean';      // one style for all lines
  const edited = useRef(false); const [made, setMade] = useState<CapRow[] | null>(null); const now = useRef(rows); now.current = rows;
  const edit = (f: (x: CapRow[]) => CapRow[]) => { edited.current = true; setRows(f); };
  const load = () => call<any>('GET', `/posts/${postId}/captions`).then(r => { const t = tookCaptions(now.current, edited.current, r); setD(r); setRows(x => (edited.current ? x : t.rows)); setMade(t.made); }).catch(() => setD(lostAnswer));
  usePulled(() => load());
  useEffect(() => { load(); }, [postId]);
  useEffect(() => { if (!d || !['queued', 'running'].includes(d.status)) return; const t = setTimeout(load, 4000); return () => clearTimeout(t); }, [d]);   // every answer, also the same one: a waiting job is asked for until it is done
  const auto = () => { setBusy(true); call<any>('POST', `/posts/${postId}/captions/auto`).then(r => { setD(x => ({ ...(x ?? { captions: [] }), ...r })); if (r.status === 'unavailable') show(r.error, 'err'); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const save = () => { setBusy(true); call<any>('PUT', `/posts/${postId}/captions`, { captions: rows.filter(r => r.text.trim()).map(r => ({ text: r.text.trim(), at: Math.max(0, Number(r.at) || 0), ...(moves ? { style: look } : {}) })) })
    .then(r => { edited.current = false; setMade(null); setRows(r.captions.map((c: any) => ({ text: c.text, at: String(c.at) }))); show('Captions saved'); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  if (!d) return null;
  return (
    <Card style={{ marginTop: 4 }}>
      <Text style={T.h3}>{$t("app.screens.PostMedia.captions", "Captions")}</Text>
      <Text style={T.small}>{d.status === 'queued' ? 'Waiting its turn on the server. You can leave this page.' : d.status === 'running' ? 'Listening to your video… this can take a minute.' : d.status === 'done' ? (d.error || 'Generated — check the words and timing below.') : d.status === 'unavailable' ? d.error : 'Words shown on your video at the times you set.'}</Text>
      {on && off ? <Text style={[T.small, { marginTop: 8 }]}>{ai.state === 'off' ? 'AI features are off in your settings, so captions aren’t made for you. You can type them below.' : ai.state === 'loading' ? 'Reading your settings…' : 'Whether AI features are on couldn’t be read, so captions aren’t made for you now. You can type them below.'}</Text> : on ? <Btn small kind="ghost" icon="wand" title={d.status === 'queued' || d.status === 'running' ? 'Working…' : 'Auto captions from speech'} disabled={busy || ['queued', 'running'].includes(d.status)} style={{ marginTop: 8 }} onPress={auto} /> : null}
      {made ? <Btn small kind="ghost" title={$t("app.screens.PostMedia.use_the_captions_made_for_you", "Use the captions made for you")} style={{ marginTop: 8 }} onPress={() => { edited.current = false; setRows(made); setMade(null); }} /> : null}
      {rows.map((r, i) => (
        <FieldRow key={i} style={{ gap: 6, marginTop: 8 }}>
          <View style={{ width: 64 }}><Field label={$t("app.screens.PostMedia.at_s", "At (sec)")} value={r.at} onChangeText={v => edit(x => x.map((y, j) => (j === i ? { ...y, at: v.replace(/[^0-9.]/g, '') } : y)))} keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><Field label={`Line ${i + 1}`} value={r.text} onChangeText={v => edit(x => x.map((y, j) => (j === i ? { ...y, text: v } : y)))} maxLength={80} /></View>
          <Btn small kind="ghost" iconOnly icon="close" title={$t('app.common.remove', 'Remove')} onPress={() => edit(x => x.filter((_, j) => j !== i))} />
        </FieldRow>))}
      {moves && rows.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }} accessibilityRole="radiogroup" accessibilityLabel={$t('app.screens.PostMedia.cap_look', 'How the words come')}>{['clean', ...MOVING.filter(k => capStyles.includes(k))].map(k => <Chip key={k} active={look === k} label={k === 'clean' ? $t('app.screens.PostMedia.cap_plain', 'Plain') : moveName(k as Moving)} onPress={() => setKind(k)} />)}</View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        <Btn small kind="ghost" icon="plus" title={$t("app.screens.PostMedia.add_line", "Add line")} onPress={() => edit(x => [...x, { text: '', at: x.length ? String(Number(x[x.length - 1].at) + 2) : '0' }])} />
        <Btn small icon="check" title={busy ? 'Saving…' : 'Save captions'} disabled={busy} onPress={save} />
      </View>
      {toast}
    </Card>
  );
}

/** L1636 translated caption tracks (features.captionTracks): our own model translates line by line with the same times; the author
 *  checks every line and saves before viewers see it (in their app language, with the original under it). */
const TRACK_LANGS: [string, string][] = [['hi', 'हिन्दी'], ['ta', 'தமிழ்'], ['te', 'తెలుగు'], ['bn', 'বাংলা'], ['mr', 'मराठी'], ['gu', 'ગુજરાતી'], ['kn', 'ಕನ್ನಡ'], ['ml', 'മലയാളം'], ['pa', 'ਪੰਜਾਬੀ'], ['or', 'ଓଡ଼ିଆ']];
function CaptionTracksCard({ postId }: { postId: string }) {
  const on = useFeature('captionTracks'); const { toast, show } = useToast();
  const [tracks, setTracks] = useState<Record<string, { captions: any[]; machine: boolean }>>({}); const [lang, setLang] = useState('hi'); const [rows, setRows] = useState<any[]>([]); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on) call<any>('GET', `/posts/${postId}/captions/tracks`).then(r => setTracks(r.tracks ?? {})).catch(() => {}); }, [postId, on]);
  useEffect(() => { setRows(tracks[lang]?.captions ?? []); }, [lang, tracks]);
  if (!on) return null;
  const done = (r: any) => { setTracks(x => { const y = { ...x }; if (r.captions.length) y[r.lang] = { captions: r.captions, machine: r.machine }; else delete y[r.lang]; return y; }); };
  const act = (f: Promise<any>, ok: string) => { setBusy(true); f.then(r => { done(r); show(ok); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const t = tracks[lang];
  return (
    <Card style={{ marginTop: 4 }}>
      <Text style={T.h3}>{$t('app.screens.PostMedia.tracks_title', 'Captions in other languages')}</Text>
      <Text style={T.small}>{$t('app.screens.PostMedia.tracks_sub', 'People whose app is in that language see your line with the original under it. Check every line, then save.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{TRACK_LANGS.map(([k, n]) => <Chip key={k} label={n} icon={tracks[k] ? 'check' : undefined} active={lang === k} onPress={() => setLang(k)} />)}</View>
      {t?.machine ? <Text style={[T.small, { marginTop: 8 }]}>{$t('app.screens.PostMedia.tracks_machine', 'Made by a machine. Not shown to anyone until you save it.')}</Text> : null}
      {rows.map((r, i) => <View key={i} style={{ marginTop: 8 }}><Field label={`${r.at}s`} value={r.text} maxLength={80} onChangeText={v => setRows(x => x.map((y, j) => (j === i ? { ...y, text: v } : y)))} /></View>)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        <Btn small kind="ghost" icon="spark" disabled={busy} title={$t('app.screens.PostMedia.tracks_translate', 'Translate my captions')} onPress={() => act(call('POST', `/posts/${postId}/captions/tracks/${lang}/translate`, undefined, 60000), $t('app.screens.PostMedia.tracks_made', 'Translated. Check the lines, then save.'))} />
        {rows.length ? <Btn small icon="check" disabled={busy} title={$t('app.screens.PostMedia.tracks_save', 'Save')} onPress={() => act(call('PUT', `/posts/${postId}/captions/tracks/${lang}`, { captions: rows.filter(r => r.text.trim()) }), $t('app.screens.PostMedia.tracks_saved', 'Saved'))} /> : null}
        {t ? <Btn small kind="ghost" disabled={busy} title={$t('app.screens.PostMedia.tracks_remove', 'Remove')} onPress={() => act(call('DELETE', `/posts/${postId}/captions/tracks/${lang}`), $t('app.screens.PostMedia.tracks_removed', 'Removed'))} /> : null}
      </View>
      {toast}
    </Card>
  );
}

/** R71 area 12 (vibeloop2 e2fc1708 + 7637cccc): the server suggests up to 6 cover frames (best first); picking one swaps the poster. OFF unless features.mediaHelpers === true. */
export const videoMediaId = (url: string) => (/\/media\/([0-9a-zA-Z_-]{6,64})\.(mp4|mov|webm|m4v)/.exec(url) || [])[1] ?? null;
function CoverPicker({ postId, mediaUrl }: { postId: string; mediaUrl: string }) {
  const on = useConfig(x => x.cfg.features.mediaHelpers === true); const mid = videoMediaId(mediaUrl);
  const [c, setC] = useState<{ at: number; url: string; score: number }[] | null>(null); const [picked, setPicked] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const ask = () => { if (!mid) return; setBusy(true); call<any>('POST', `/media/${encodeURIComponent(mid)}/thumbnails`).then(r => setC(Array.isArray(r?.candidates) ? r.candidates.slice(0, 6) : [])).catch(e => show(e?.status === 404 ? 'Cover suggestions are not available' : e.message, 'err')).finally(() => setBusy(false)); };
  const pick = (url: string) => { setBusy(true); call('PATCH', `/posts/${encodeURIComponent(postId)}`, { coverUrl: url }).then(() => { setPicked(url); show('Cover changed'); }).catch(e => show(e.message ?? 'Not changed', 'err')).finally(() => setBusy(false)); };
  if (!on || !mid) return null;
  return <Card style={{ marginTop: 12 }}><Text style={T.h3}>{$t("app.screens.PostMedia.cover", "Cover")}</Text><Text style={T.small}>{$t("app.screens.PostMedia.sharp_bright_pictures_from_your_video_be", "Sharp, bright pictures from your video. Best first.")}</Text>
    {c === null ? <Btn small kind="ghost" title={busy ? 'Looking…' : 'Suggest covers'} disabled={busy} style={{ marginTop: 8 }} onPress={ask} />
      : !c.length ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.PostMedia.no_suggestions_for_this_video", "No suggestions for this video.")}</Text>
      : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{c.map((x, i) => <View key={x.url} style={{ width: '30%' }}><Image source={{ uri: mediaUri(x.url)! }} style={{ width: '100%', aspectRatio: 9 / 16, borderRadius: 8, borderWidth: picked === x.url ? 3 : 0, borderColor: C.violet }} accessibilityLabel={`Cover option ${i + 1} at ${x.at.toFixed(1)} seconds`} />
          <Btn small kind={picked === x.url ? 'ink' : 'ghost'} title={picked === x.url ? 'Chosen' : 'Use'} disabled={busy} onPress={() => pick(x.url)} style={{ marginTop: 4 }} /></View>)}</View>}
    {toast}</Card>;
}

export function EditPost({ navigation, route }: any) {
  const id: string = route?.params?.id ?? ''; const { toast, show } = useToast(); const [savedN, setSavedN] = useState(0); const timelineOn = useConfig(x => x.cfg.features.videoTimeline === true);
  const [p, setP] = useState<Post | null>(null); const [text, setText] = useState(''); const [place, setPlace] = useState(''); const [audience, setAudience] = useState<'public' | 'circle' | 'quiet' | 'members' | 'chosen'>('public'); const [minTier, setMinTier] = useState<string | null>(null); const [audTouched, setAudTouched] = useState(false); const myTiers = useMyLockTiers(); const membersOk = useConfig(s => offerMembers(s.cfg.features as any, myTiers)); /* R105 (OFF) */
  const [locOpen, setLocOpen] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const maxPhotos = useLimit('maxPhotosPerPost', 10); const vidMax = useLimit('postVideoMaxSec', 60); const tray = useMediaTray(maxPhotos);
  const versionsOn = useConfig(x => x.cfg.features.postVersions === true); const origUrls = useRef<string[]>([]); const [askVersion, setAskVersion] = useState(false);   // R187 §19
  const darkroomOn = useFeature('darkroom'); const glow = useDefaults()?.glow; const altOn = useAltOn(); const [alts, setAlts] = useState<Alts>({}); const altsWas = useRef<Alts>({});
  const markClean = useUnsavedGuard(navigation, !!p && (text !== (p.text ?? '') || place !== (p.place ?? '') || audTouched));   // leaving with unsaved edits asks first
  const loadPost = () => {
    setErr(null); call<Post>('GET', `/posts/${encodeURIComponent(id)}`).then(async x => {
      setP(x); setText(x.text); setPlace(x.place ?? ''); setAudience((x.audience as any) ?? 'public'); setMinTier(null); setAudTouched(false);   /* the server doesn't return minTier: only a change by the person is sent */
      const list = x.media?.length ? x.media : x.mediaUrl ? [{ url: x.mediaUrl, kind: (x.mediaKind === 'video' ? 'video' : 'image') as 'image' | 'video' }] : [];
      const sized = await Promise.all(list.map(m => new Promise<{ w?: number; h?: number }>(res => m.kind === 'image' ? Image.getSize(mediaUri(m.url)!, (w, h) => res({ w, h }), () => res({})) : res({}))));
      origUrls.current = list.map(m => m.url);
      altsWas.current = Object.fromEntries(list.map(m => [mediaUri(m.url)!, (m as any).alt ?? ''])); setAlts(altsWas.current);
      tray.addRemote(list.map((m, i) => ({ url: m.url, uri: mediaUri(m.url)!, kind: m.kind, width: sized[i].w, height: sized[i].h, edit: fromApiEdit(x.canvas?.photos?.[i]) })));
    }).catch(e => setErr(e.message ?? 'Could not load this post'));
  };
  useEffect(loadPost, [id]);
  const hasMedia = p && (p.kind === 'photo' || p.kind === 'carousel' || p.kind === 'motion');
  const [chosen, setChosen] = useState<Chosen>(NOBODY); const wasChosen = (p as any)?.audience === 'chosen'; const chosenOk = useConfig(x => chosenOn(x.cfg.features as any, p?.mediaKind === 'video' || p?.kind === 'motion' ? 'video' : 'drop'));
  const save = async (sure = false) => {
    const stop = audTouched && !wasChosen ? chosenStop(audience, chosen, chosenOk) : null; if (stop) return show(stop, 'err');
    setAskVersion(false);
    if (captionMissing(text, !!hasMedia)) return show('Write something or add a photo or video', 'err');
    if (hasMedia && !tray.items.length) return show('Keep at least one photo or video — or delete the post', 'err');
    if (versionsOn && hasMedia && !sure && !tray.isLocked() && mediaChanged(origUrls.current, tray.items)) { setAskVersion(true); return; }      // said plainly before saving: a new media version
    if (tray.isLocked()) return;
    setBusy(true); const release = tray.hold();
    try {
      const body: any = { text: text.trim(), place: place || null, ...editAudienceBody(String((p as any)?.audience ?? 'public'), audience, minTier, audTouched, membersOk, myTiers), ...(audTouched && !wasChosen ? chosenBody(audience, chosen) : {}) };   // R105 (vibeloop7 read): never widens a members post
      if (hasMedia) { const urls = await tray.uploadAll(); body.media = editedMedia(urls, tray.current(), alts, altsWas.current, altOn); if (darkroomOn) body.photos = tray.apiEdits() ?? []; }
      const np = await call<Post>('PATCH', `/posts/${p!.id}`, body);
      // vlq #377: the feed shows this Drop from the server list too — keep the edited copy in the store so every list refreshes
      useSocial.setState(s => ({ posts: s.posts.some(x => x.id === np.id) ? s.posts.map(x => (x.id === np.id ? { ...x, ...np, by: x.by } : x)) : [{ ...(np as any), by: 'me' }, ...s.posts] }));
      show('Post updated'); setSavedN(n => n + 1); markClean(); setTimeout(() => navigation.goBack(), 600);
    } catch (e: any) { show(e.message ?? 'Could not save', 'err'); } finally { release(); setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.PostMedia.edit_post", "Edit post")} sub={$t("app.screens.PostMedia.changes_show_everywhere_your_drop_appear", "Changes show everywhere your Drop appears")} />
        {err ? <LoadError msg={err} onRetry={loadPost} /> : !p ? <SkeletonCard /> : (<>
          {hasMedia ? <Card style={{ marginBottom: 12 }}>
            <Text style={[T.h3, { marginBottom: 8 }]}>{$t("app.screens.PostMedia.photos_videos", "Photos & videos")}</Text>
            <MediaTray magic="post" tray={tray} maxVideoSec={vidMax} onError={m => show(m, 'err')} editable={darkroomOn} allowedFilters={Array.isArray(glow?.lenses) ? glow!.lenses : null} />
            <AltTexts items={tray.items} locked={tray.locked} alts={alts} onChange={setAlts} />
            {busy ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.PostMedia.uploading", "Uploading")} {Math.round(tray.progress * 100)}%…</Text> : null}
          </Card> : null}
          <Field label={$t("app.screens.PostMedia.caption", "Caption")} value={text} onChangeText={setText} multiline maxLength={2200} />
          {p.mediaKind === 'video' || p.kind === 'motion' ? <CaptionsCard postId={p.id} /> : null}
          {p.mediaKind === 'video' || p.kind === 'motion' ? <CaptionTracksCard postId={p.id} /> : null}
          {p.mediaKind === 'video' ? <CaptionFiles postId={p.id} /> : null}
          {p.mediaKind === 'video' && p.mediaUrl ? <CoverPicker postId={p.id} mediaUrl={p.mediaUrl} /> : null}
          {p.mediaKind === 'video' && timelineOn ? <Card style={{ marginBottom: 12 }}><Row icon="scissors" title={$t("app.screens.PostMedia.timeline", "Timeline")} sub={$t("app.screens.PostMedia.timeline_sub", "Cut parts, find pauses, add captions")} onPress={() => navigation.navigate('VideoTimeline', { id: p.id, mode: 'glow' })} /></Card> : null}
          <AdultMark postId={p.id} fail={e => show(e.message, 'err')} />
          <DropExpiry postId={p.id} initial={(p as any).expiresAt} />
          <FromYourLoop postId={p.id} />
          <PostTermsPick postId={p.id} say={show} /><TryOutCard postId={p.id} say={show} />
          {(p.mediaKind === 'video' || p.kind === 'motion') && catalogOn(itemId(51, 2, 1), 'glow') ? <CoverCard postId={p.id} /> : null}
          <Card style={{ marginTop: 4 }}>
            <Row icon="pin" title={place || 'Add location'} sub={place ? 'Tap to change or remove' : 'Optional'} onPress={() => setLocOpen(true)} />
          </Card>
          <Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>{$t("app.screens.PostMedia.who_can_see_it", "WHO CAN SEE IT")}</Text>
{membersLocked(String((p as any)?.audience ?? ''), membersOk) ? <Text style={T.small}>{$t("app.r105.members_locked", "Members-only. This can't be changed while memberships are off.")}</Text> : <>
          <Segmented options={[{ key: 'public', label: 'Everyone' }, { key: 'circle', label: 'Circle' }, { key: 'quiet', label: 'Only me' }, ...(membersOk ? [{ key: 'members', label: $t("app.r105.members", "Members") }] : []), ...(chosenOk || wasChosen ? [{ key: 'chosen', label: $t("app.screens.Studio.chosen", "Chosen people") }] : [])]} value={audience} onChange={(k: string) => { setAudience(k as typeof audience); setAudTouched(true); }} />
          {audience === 'chosen' ? wasChosen ? <ChosenOfPost postId={p.id} onSaid={show} /> : <ChosenPicker value={chosen} onChange={setChosen} /> : null}
          {audience === 'members' && membersOk ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>{!audTouched && (p as any)?.audience === 'members' ? <Text style={[T.small, { width: '100%' }]}>{$t("app.r105.keeps_tier", "Keeps its current tier unless you pick one.")}</Text> : null}<Chip label={$t("app.r105.any_member", "Any member")} active={audTouched && !minTier} onPress={() => { setMinTier(null); setAudTouched(true); }} />{myTiers.map(t => <Chip key={t.id} label={`${t.name}+`} active={minTier === t.id} onPress={() => { setMinTier(t.id); setAudTouched(true); }} />)}</View> : null}</>}
          {askVersion ? null : <Mo motionKey="glow.r72_glow_feed_edit_saved_shimmer" trigger={savedN}><Btn title={busy ? 'Saving…' : 'Save changes'} icon="check" disabled={busy} onPress={() => save()} style={{ marginTop: S.xl }} /></Mo>}{/* the question takes the button's place: below it, its answers were off the screen */}
          {askVersion ? <Card style={{ marginTop: S.md }}>
            <Text style={T.body} accessibilityLiveRegion="polite">{$t("app.r187.version_notice", "Changing the photos or videos makes a new version of this Drop. Its likes, comments and link stay; people will see “Media updated”. You can see earlier versions later.")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
              <Btn small title={$t("app.r187.save_new_version", "Save as a new version")} disabled={busy} onPress={() => save(true)} />
              <Btn small kind="ghost" title={$t("app.r187.keep_editing", "Keep editing")} disabled={busy} onPress={() => setAskVersion(false)} />
            </View>
          </Card> : null}
          <PostExtras post={p} /><PostIdeas post={p} navigation={navigation} />
          <PlaceCardPick post={p} show={show} />
          <VideoOwnerTools post={p} show={show} />
          <LocationPicker visible={locOpen} onClose={() => setLocOpen(false)} current={place ? { place, lat: null, lng: null, approximate: true } : null} onPick={(x: PickedPlace | null) => setPlace(x?.place ?? '')} />
        </>)}
      </Screen>
      {toast}
    </View>
  );
}

export const fmt = (ms: number) => dateTime(new Date(ms), { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

/** Quick picks for a publish time (no native date picker needed). */
export function schedulePresets(maxDays: number): { label: string; at: number }[] {
  const now = Date.now(); const at = (d: number, h: number) => { const x = new Date(); x.setDate(x.getDate() + d); x.setHours(h, 0, 0, 0); return x.getTime(); };
  const list = [{ label: 'In 1 hour', at: now + 3600_000 }, { label: 'In 3 hours', at: now + 3 * 3600_000 }, { label: 'Tonight 8 PM', at: at(0, 20) }, { label: 'Tomorrow 9 AM', at: at(1, 9) },
    { label: 'Tomorrow 6 PM', at: at(1, 18) }, { label: 'In 3 days', at: at(3, 10) }, { label: 'In a week', at: at(7, 10) }, { label: 'In 30 days', at: at(30, 10) }];
  return list.filter(x => x.at > now + 120_000 && x.at <= now + maxDays * 86_400_000);
}

/** L988: the month of my scheduled Drops; a day with Drops shows how many, and tapping it shows only that day's below. */
function DropMonth({ items, anchor, setAnchor, pick, setPick }: { items: Post[]; anchor: number; setAnchor: (n: number) => void; pick: string | null; setPick: (d: string | null) => void }) {
  const g = monthGrid(anchor, items.map(p => p.publishAt!).filter(Boolean));
  const wd = [$t("app.screens.PostMedia.cal_mon", "M"), $t("app.screens.PostMedia.cal_tue", "T"), $t("app.screens.PostMedia.cal_wed", "W"), $t("app.screens.PostMedia.cal_thu", "T"), $t("app.screens.PostMedia.cal_fri", "F"), $t("app.screens.PostMedia.cal_sat", "S"), $t("app.screens.PostMedia.cal_sun", "S")];
  return <Card style={{ marginBottom: S.md }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
      <Btn small kind="ghost" title={$t("app.screens.PostMedia.cal_prev", "Previous")} onPress={() => { setAnchor(shiftMonth(anchor, -1)); setPick(null); }} />
      <Text style={{ flexShrink: 1, fontWeight: '700', color: C.ink }}>{g.title}</Text>
      <Btn small kind="ghost" title={$t("app.screens.PostMedia.cal_next", "Next")} onPress={() => { setAnchor(shiftMonth(anchor, 1)); setPick(null); }} />
    </View>
    <View style={{ flexDirection: 'row', marginTop: S.xs }} accessible={false} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>{wd.map((d, i) => <Text key={i} style={[T.small, { flex: 1, textAlign: 'center' }]}>{d}</Text>)}</View>
    {g.weeks.map((w, i) => <View key={i} style={{ flexDirection: 'row' }}>{w.map(d => {
      const on = pick === d.key; const said = new Date(d.key + 'T12:00:00Z').toLocaleDateString('en-IN', { day: 'numeric', month: 'long', timeZone: 'UTC' });
      const label = d.count ? $t("app.screens.PostMedia.cal_day_n", "{day}: {n} scheduled").replace('{day}', said).replace('{n}', String(d.count)) : said;
      return <Pressable key={d.key} disabled={!d.count} onPress={() => setPick(on ? null : d.key)} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: on, disabled: !d.count }}
        style={{ flex: 1, alignItems: 'center', paddingVertical: S.xs, borderRadius: R.sm, backgroundColor: on ? C.violet + '26' : undefined, opacity: d.inMonth ? 1 : 0.35 }}>
        <Text style={[T.small, { color: C.ink, fontWeight: d.count ? '700' : '400' }]}>{d.day}</Text>
        {d.count ? <Text style={[T.small, { color: linkInk() }]}>{d.count}</Text> : <Text style={T.small}> </Text>}
      </Pressable>; })}</View>)}
    {pick ? <Btn small kind="ghost" title={$t("app.screens.PostMedia.cal_all", "Show all")} onPress={() => setPick(null)} style={{ marginTop: S.xs }} /> : null}
  </Card>;
}

export function Scheduled({ navigation }: any) {
  const [items, setItems] = useState<Post[] | null>(null); const [err, setErr] = useState<string | null>(null); const [maxDays, setMaxDays] = useState(30);
  const [editing, setEditing] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null); const { toast, show } = useToast();
  const focused = useIsFocused();
  const calOn = useConfig(c => (c.cfg.features as any).creatorCalendar === true);   // L988 Creator Calendar (OFF): a month of my scheduled Drops
  const [anchor, setAnchor] = useState(() => Date.now()); const [pickDay, setPickDay] = useState<string | null>(null);
  useEffect(() => { if (pickDay && items && !items.some(p => p.publishAt && istDay(p.publishAt) === pickDay)) setPickDay(null); }, [items, pickDay]);   // that day's last Drop went live or was removed
  const load = useCallback(() => { setErr(null); call<{ items: Post[]; maxDays: number }>('GET', '/posts/scheduled').then(r => { setItems(r.items); setMaxDays(r.maxDays); }).catch(e => setErr(e.message ?? 'Could not load')); }, []);
  useEffect(() => { load(); const unsub = navigation.addListener?.('focus', load); return unsub; }, [load, navigation]);
  useEffect(() => { if (!focused || !items?.some(p => waitsForVoice(p) && !voiceFailed(p))) return; const t = setTimeout(load, 15_000); return () => clearTimeout(t); }, [items, focused, load]);   // a voice effect is being made
  const act = async (pid: string, fn: () => Promise<any>, msg: string) => {
    setBusy(pid);
    try { await fn(); show(msg); load(); } catch (e: any) { show(e.message ?? 'Something went wrong', 'err'); } finally { setBusy(null); setEditing(null); }
  };
  return (
    <Screen>
      <Header title={$t("app.screens.PostMedia.scheduled", "Scheduled")} sub={$t("app.screens.PostMedia.drops_waiting_for_their_publish_time_onl", "Drops waiting for their publish time — only you can see them")} />
      {calOn && items && items.length ? <DropMonth items={items} anchor={anchor} setAnchor={setAnchor} pick={pickDay} setPick={setPickDay} /> : null}
      {err ? <Card><Text style={T.body}>{err}</Text><Btn small title={$t("app.screens.PostMedia.try_again", "Try again")} onPress={load} style={{ marginTop: 12 }} /></Card> :
       items == null ? <ListSkeleton rows={3} label={$t("app.screens.PostMedia.loading_scheduled_drops", "Loading scheduled Drops")} /> :
       items.length === 0 ? <Card><Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.PostMedia.nothing_scheduled", "Nothing scheduled")}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.PostMedia.when_you_publish_a_drop_pick_schedule_to", "When you publish a Drop, pick \"Schedule\" to choose a later time.")}</Text>
         <Btn small title={$t("app.screens.PostMedia.new_drop", "New post")} icon="plus" onPress={() => navigation.navigate('NewPost')} style={{ marginTop: 12 }} /></Card> :
       items.filter(p => !calOn || !pickDay || istDay(p.publishAt!) === pickDay).map(p => (
        <Card key={p.id} style={{ marginBottom: S.md }}>
          {p.media && p.media.length ? <View style={{ borderRadius: 16, overflow: 'hidden', marginBottom: 10 }}><Carousel items={p.media} h={180} lens={lensOf(p)} hue={p.hue} photos={(p as any).canvas?.photos} /></View> : null}
          <Text style={{ fontWeight: '700', color: C.ink }} numberOfLines={2}>{p.text}</Text>
          {waitsForVoice(p) ? <View style={{ marginTop: 8 }}><VoiceWait post={p} onDone={load} show={show} /><Btn small kind="ghost" icon="close" title={$t("app.screens.PostMedia.cancel", "Cancel")} disabled={busy === p.id} onPress={() => act(p.id, () => call('DELETE', `/posts/${p.id}/schedule`), 'Scheduled post cancelled')} /></View> : <>
          <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.PostMedia.goes_live", "Goes live")} {fmt(p.publishAt!)}{p.media && p.media.length > 1 ? ` · ${p.media.length} photos` : ''}</Text>
          {editing === p.id ? (
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
              {schedulePresets(maxDays).map(x => <Chip key={x.label} label={x.label} onPress={() => act(p.id, () => call('PATCH', `/posts/${p.id}/schedule`, { publishAt: x.at }), `Moved to ${fmt(x.at)}`)} />)}
              <Chip label={$t("app.screens.PostMedia.keep_time", "Keep time")} onPress={() => setEditing(null)} />
            </View>) : (
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
              <Btn small kind="ink" icon="clock" title={$t("app.screens.PostMedia.change_time", "Change time")} disabled={busy === p.id} onPress={() => setEditing(p.id)} style={{ flex: 1 }} />
              <Btn small icon="send" title={$t("app.screens.PostMedia.post_now", "Post now")} disabled={busy === p.id} onPress={() => act(p.id, async () => { const r = await call<Post>('POST', `/posts/${p.id}/publish-now`); useSocial.setState(s => ({ posts: [r, ...s.posts.filter(x => x.id !== r.id)] })); }, 'Posted')} style={{ flex: 1 }} />
              <Btn small kind="ghost" icon="close" title={$t("app.screens.PostMedia.cancel", "Cancel")} disabled={busy === p.id} onPress={() => act(p.id, () => call('DELETE', `/posts/${p.id}/schedule`), 'Scheduled post cancelled')} />
            </View>)}</>}
        </Card>))}
      {toast}
    </Screen>
  );
}

const st = liveSheet(() => StyleSheet.create({
  dots: { position: 'absolute', bottom: 12, alignSelf: 'center', flexDirection: 'row', gap: 5 },
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: 'rgba(255,255,255,.5)' },
  count: { position: 'absolute', top: 12, right: 12, backgroundColor: 'rgba(18,15,36,.55)', paddingHorizontal: vsp(9), paddingVertical: vsp(3), borderRadius: 999 },
}));

/** CAT10K M051.A02: pick which moment of your video is the cover in grids and previews. */
function CoverCard({ postId }: { postId: string }) {
  const [at, setAt] = useState('1'); const [poster, setPoster] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const go = () => { setBusy(true); call<any>('POST', `/posts/${postId}/cover`, { at: Math.max(0, Number(at) || 0) }).then(r => { setPoster(r.poster); show(`Cover set at ${r.at}s`); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginTop: 12 }}>
    <Text style={T.h3}>{$t("app.screens.PostMedia.cover_frame", "Cover frame")}</Text>
    <Field label={$t("app.screens.PostMedia.second_of_the_video_to_use", "Second of the video to use")} value={at} onChangeText={setAt} keyboardType="decimal-pad" maxLength={6} />
    {poster ? <Image source={{ uri: mediaUri(poster)! }} style={{ width: 120, height: 160, borderRadius: 10, marginBottom: 8 }} accessibilityLabel={$t("app.screens.PostMedia.new_cover", "New cover")} /> : null}
    <Btn small title={busy ? 'Setting…' : 'Use this moment'} disabled={busy} onPress={go} />{toast}
  </Card>;
}

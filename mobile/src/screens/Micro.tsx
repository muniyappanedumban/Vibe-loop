import { turn } from '../lib/rtl';
import { vsp, TAP44 } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { guardWords } from '../engines/guard';
import { PhotoPick } from '../components/StoryMore';
import { shown } from '../lib/gone';
import { toBox, fromBox, plainText } from '../lib/mojiText'; import { moodPlain } from '../lib/moodSet';
import { useSkyline } from '../theme/skylineHooks';
import { useCover } from '../lib/cover';
import { useKeyboardLift } from '../lib/useKeyboardLift'; import { liesOver, pulledShut, sheetHeight, takesPull } from '../lib/commentSheet';
import { usePulled } from '../lib/usePulled';
import { QuietHead, QuietThumb } from '../engines/QuietLook';
import { sendReport, reportWords, type ReportState } from '../lib/report';
import { kindly } from '../lib/kindNudge';
import { mentionQuery, applyMention } from '../lib/mentions';
import { threadFolded, countReplies } from '../lib/commentThreads';
import { t as $t } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Folded } from '../components/Folded';
import { canComment, COMMENTS_OFF } from '../lib/postInteractions';
// Small Gen-Z features: Comments (paged, like, delete), Love Trail, Save Stack collections, Mood Drop, Share sheet.
import { lensOf } from '../lib/config';
import { GalaxyDoor } from '../components/engines/live27/crowd';      // live engines, 26 Dec (each OFF)
import React, { useEffect, useState } from 'react';
import { MojiInline, mojiName } from '../components/MojiText';
import { MojiKeyButton, MojiKeyboard, useMojiField } from '../components/MojiKeyboard';
import { View, Text, Pressable, FlatList, Image, PanResponder, useWindowDimensions } from 'react-native'; import { SafeAreaInsetsContext, useSafeAreaInsets } from 'react-native-safe-area-context';
import { pickMedia } from '../lib/media';
import { uploadMedia, isVideoUrl, pictureOf } from '../lib/uploads';
import { VideoClip } from '../components/VideoClip';
import { ReactionSheet } from '../components/ReactionSheet';
import { useFeature, useConfig, useSwitch } from '../lib/config';
import { PlaylistPart } from '../components/PlaylistPart';
import { SwipeToReply } from '../components/SwipeRow';
import { AnswerVideo } from '../components/SocialExtras';
import { GifPicker } from '../chat/GifPicker';
import { useHushPrefs } from '../chat/hushPrefs';
import * as Clipboard from 'expo-clipboard';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Avatar, useToast, Tag, LoadState, Toggle, FooterHost, FixedFooter } from '../components/UI';
import { confirm } from '../lib/dialog';
import { FieldRow } from '../components/FieldRow';
import { useSession } from '../lib/api';
import { CommentToGroup } from '../components/FoundParts';
import { useNewest } from '../lib/newest';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { Media } from '../components/Lens';
import { mediaUri } from '../lib/mediaUri';
import { SuggestBar, stickerToken, parseSticker } from '../components/SuggestBar';
import { call, online } from '../lib/api';
import { MoreRows } from '../components/ShowMore';
import { arrived, retryId } from '../lib/retryId';
import { scope } from '../lib/accountScope';
import { pictureLabel } from '../lib/pictureLabel';
import { creator, useSocial } from '../store/useSocial';
import { ago } from '../lib/util';
import { VIBEMOJI, quickPicks } from '../lib/vibemoji';
import { isDoubleTap } from '../lib/doubleTap';
import { EchoPanel } from '../components/Signature';
import { CommentHelp } from '../handy/live/Glow';
import { hidesLater } from '../handy/live/seen';
import { useHandy } from '../handy/store';
import { controlsOn } from '../lib/postInteractions';
import { PostVoiceNote } from '../components/VoiceBits';

type Cm = { creatorHeart?: boolean; id: string; by: any; user?: any; text: string; at: number; likes: number; liked?: boolean; mine?: boolean; replyTo?: string | null; editedAt?: number | null; pinned?: boolean; mediaUrl?: string | null; moji?: number | null };
type Sort = 'old' | 'new' | 'top';
// Comments v2 — threads (one level), reply, edit, author pin, sort Top / Newest / Oldest.
/** Report somebody else's comment: the second tap sends it, so one slip of a finger doesn't. */
function ReportComment({ id, refused }: { id: string; refused: (words: string) => void }) {
  const [sure, setSure] = useState(false); const [st, setSt] = useState<ReportState>('idle');
  const words = reportWords(st, sure ? $t("app.screens.Micro.tap_again_to_report", "Tap again to report") : $t("app.screens.Micro.report", "Report"), $t("app.screens.Micro.reported", "Reported"));
  return <Pressable disabled={st !== 'idle'} onPress={() => { if (!sure) return setSure(true); sendReport(call, `comment:${id}`, 'Reported comment', setSt, refused); }} accessibilityRole="button" accessibilityLabel={words} hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }}><Text style={[T.small, sure && st === 'idle' && { color: C.danger, fontWeight: '700' }]}>{words}</Text></Pressable>;
}
/** Comments over the page they belong to (features.commentSheet, OFF): the post or video stays in sight above them. OFF: a page of its own, as before. */
export function Comments(p: any) {
  const sheet = useSwitch('commentSheet'); const { height } = useWindowDimensions(); const ins = useSafeAreaInsets(); const up = useKeyboardLift(sheet); const close = () => (p.navigation.canGoBack() ? p.navigation.goBack() : p.navigation.navigate('Main'));
  const pull = React.useRef(PanResponder.create({ onMoveShouldSetPanResponder: (_e, g) => takesPull(g.dx, g.dy), onPanResponderRelease: (_e, g) => { if (pulledShut(g.dy, g.vy)) out.current(); } })).current; const out = React.useRef(close); out.current = close;
  if (!liesOver(sheet, p.navigation.canGoBack())) return <CommentsPage {...p} />;
  return <View style={{ flex: 1, justifyContent: 'flex-end', paddingBottom: up }}><Covers />
    <Pressable onPress={close} accessibilityRole="button" accessibilityLabel={$t("app.screens.Micro.close_comments", "Close comments")} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,.45)' }} />
    <View accessibilityViewIsModal onAccessibilityEscape={close} style={{ height: sheetHeight(height, ins.top, up), borderTopLeftRadius: 24, borderTopRightRadius: 24, overflow: 'hidden', backgroundColor: C.bg }}>
      <View {...pull.panHandlers} style={{ height: 24, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: 40, height: 4, borderRadius: 2, backgroundColor: C.line }} /></View>
      <SafeAreaInsetsContext.Provider value={{ ...ins, top: 0 }}><CommentsPage {...p} sheet /></SafeAreaInsetsContext.Provider></View></View>;
}
const Covers = () => { useCover(); return null; };      // RAJI's round button stood on the answers
const SheetHost = ({ children }: { children: React.ReactNode }) => <FooterHost lifted>{children}</FooterHost>;
const PlainHost = ({ children }: { children: React.ReactNode }) => <View style={{ flex: 1 }}>{children}</View>;
function CommentsPage({ route, navigation, sheet }: any) {
  const sky = useSkyline('glow');   // Skyline ON: comment text in the module's ink (it had no colour: black on the dark and glass grounds)
  const copyOn = useSwitch('copyText');   // owner 12 Dec (d): Copy on each comment (OFF)
  const [waiting, setWaiting] = useState(0);   // comments only the author of the Drop can let through (comment_review.py)
  const pid = route?.params?.id; const about: string | undefined = route?.params?.comment;   // opened from a notification: that comment leads the list, marked
  const [all, setItems] = useState<Cm[]>([]); const blocked = useSocial(x => x.blocked); const items = shown(blocked, all); const [cursor, setCursor] = useState<number | null>(null); const [txt, setTxt] = useState(''); const mf = useMojiField(txt, setTxt); const { toast, show } = useToast();
  const [sort, setSort] = useState<Sort>('top'); const [replyTo, setReplyTo] = useState<Cm | null>(null); const [editing, setEditing] = useState<Cm | null>(null);
  const isAuthor = useSocial(s => s.posts.find(p => p.id === pid)?.by === 'me');
  const heartOn = useConfig(c => (c.cfg.features as any).creatorHeart === true); const postBy = useSocial(s => s.posts.find(p => p.id === pid)?.by);   // R72 creator heart (vibeloop8 1df194dd3, OFF)
  const commentsOff = useSocial(s => { const q = s.posts.find(p => p.id === pid); return q ? !canComment(q) : false; });
  const ctlOn = useConfig(c => controlsOn(c.cfg.features as any));
  const picOn = useSwitch('photoComment'); const set = useSocial(s => s.posts.find(p => p.id === pid) as any)?.media; const pics: any[] = picOn && Array.isArray(set) && set.length > 1 ? set : []; const [pic, setPic] = useState(Number(route?.params?.photo) || 0); const at = pics.length && pic ? { slide: pic } : {};   // owner 16 Dec (OFF): a comment about one photo; 0 = the whole post
  const load = async (more = false, so: Sort = sort) => { const r = await call<any>('GET', `/posts/${pid}/comments?sort=${so}${pics.length && pic ? `&slide=${pic}` : ''}${about ? `&first=${encodeURIComponent(about)}` : ''}${more && cursor ? `&cursor=${cursor}` : ''}`); setItems(x => (more ? [...x, ...r.items] : r.items)); if (about) setOpenT(o => { const n = { ...o }; for (let c = r.items.find((x: Cm) => x.id === about); c?.replyTo && !n[c.replyTo]; c = r.items.find((x: Cm) => x.id === c.replyTo)) n[c.replyTo] = true; return n; }); setCursor(r.nextCursor ?? null); setWaiting(r.waiting ?? 0); };
  // First-page state: spinner while loading, error card + retry on failure, offline note — the empty text only after a successful load.
  const [phase, setPhase] = useState<'loading' | 'ok' | 'err' | 'offline'>('loading'); const [loadErr, setLoadErr] = useState('');
  const reload = (so: Sort = sort) => { if (!online()) { setPhase('offline'); return; } setPhase('loading'); load(false, so).then(() => setPhase('ok')).catch(e => { setLoadErr(e?.message || 'Could not load comments'); setPhase('err'); }); };
  const [sureDel, setSureDel] = useState<string | null>(null);
  usePulled(() => reload());
  useEffect(() => { reload(); }, [pid, about, pics.length ? pic : 0]);
  const reset = () => { if (replyTo) setOpenT(o => ({ ...o, [replyTo.id]: true })); setTxt(''); setReplyTo(null); setEditing(null); };
  // Rich Replies (features.richReplies): a photo or a VibeMoji as the reply, with or without text.
  // R95 @mention suggestions (features.mentionSuggest, OFF): people from /search/v2 while typing "@name".
  const mentionOn = useConfig(c => (c.cfg.features as any).mentionSuggest === true); const mq = mentionOn ? mentionQuery(txt) : null; const [ment, setMent] = useState<any[]>([]);
  const askNames = useNewest(); useEffect(() => { if (!mentionOn || !mq || !online()) { askNames(Promise.resolve([]), setMent); return; } const t = setTimeout(() => askNames(call<any>('GET', `/search/v2?q=${encodeURIComponent(mq)}&type=people&limit=5`), r => setMent((r?.people ?? []).filter((p: any) => p?.handle).slice(0, 5)), () => setMent([])), 250); return () => clearTimeout(t); }, [mq, mentionOn]);
  const foldOn = useConfig(c => (c.cfg.features as any).commentThreads === true); const [openT, setOpenT] = useState<Record<string, boolean>>({});
  const cGifs = useSwitch('commentGifs'), gifLib = useSwitch('gifLibrary'), gifOn = cGifs && gifLib; const [gifOpen, setGifOpen] = useState(false); const vidOn = useSwitch('commentVideoAnswer'); const [ansFor, setAnsFor] = useState<Cm | null>(null);   // owner 15 Dec (OFF)
  const richOn = useFeature('richReplies'); const [mojiOpen, setMojiOpen] = useState(false); const [busyPhoto, setBusyPhoto] = useState(false);
  const sendRich = async (extra: { mediaUrl?: string; moji?: number }) => {
    try { await kindly(call)('POST', `/posts/${pid}/comments`, { id: 'cm_' + Date.now().toString(36), text: txt.trim() || undefined, replyTo: replyTo?.id, ...extra, ...at }); reset(); load(); }
    catch (e: any) { show(e.message, 'err'); }
  };
  const pickPhoto = async () => {
    try {
      const a = await pickMedia('gallery', 'all'); if (!a) return;  // photo or short video reply (EM-13-053)
      setBusyPhoto(true); const up = await uploadMedia(a.uri, a.mime, a.name); await sendRich({ mediaUrl: up.url });
    } catch (e: any) { show(e.message, 'err'); } finally { setBusyPhoto(false); }
  };
  const sending = React.useRef(false);      // a second tap on a slow connection
  const send = async (typed: string) => {
    if (!typed.trim() || sending.current) return; sending.current = true;
    try {
      const text = await guardWords(typed, { open: true }); if (text === null) return;      // privateGuard (OFF)
      const what = `${scope().account}:${pid}:${replyTo?.id ?? ''}:${text}`;
      if (editing) await call('PATCH', `/comments/${editing.id}`, { text });
      else { await kindly(call)('POST', `/posts/${pid}/comments`, { id: retryId(what), text, replyTo: replyTo?.id, ...at }); arrived(what); }
      reset(); load().catch(() => {});
    } catch (e: any) { show(e.message, 'err'); } finally { sending.current = false; }
  };
  const act = (fn: () => Promise<any>) => fn().then(() => load()).catch(e => show(e.message, 'err'));
  const roots = items.filter(c => !c.replyTo || !items.some(x => x.id === c.replyTo));
  const newestId = roots.reduce<Cm | null>((a, c) => (!a || (c as any).at > (a as any).at ? c : a), null)?.id;   // R72: only the newest comment slots in
  const repliesOf = (id: string) => items.filter(c => c.replyTo === id);
  const byId = (id?: string | null) => items.find(x => x.id === id);
  // Threads nest three levels deep; deeper replies line up under the third level with a "replying to" label.
  // R95 collapsible threads (features.commentThreads, OFF): replies fold under "View N replies"; your own reply opens its thread.
  const tree = (c: Cm, depth: number): React.ReactNode => { const rs = repliesOf(c.id); const folded = foldOn && threadFolded(rs.length, !!openT[c.id]);
    return <View key={c.id} style={{ marginLeft: depth === 0 ? 0 : 22 }}>{one(c, depth > 0)}
      {folded ? <Pressable onPress={() => setOpenT(o => ({ ...o, [c.id]: true }))} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center', marginLeft: 22 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{(n => n === 1 ? $t("app.screens.Micro.view_1_reply", "View 1 reply") : $t("app.screens.Micro.view_n_replies", "View {n} replies").replace('{n}', String(n)))(countReplies(items, c.id))}</Text></Pressable>
        : <Mo motionKey="glow.r72_glow_feed_thread_expand_line" trigger={!!openT[c.id]}>{rs.map(r => tree(r, Math.min(depth + 1, 2)))}{foldOn && rs.length ? <Pressable onPress={() => setOpenT(o => ({ ...o, [c.id]: false }))} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center', marginLeft: 22 }}><Text style={{ color: C.inkSoft, fontWeight: '700' }}>{$t("app.screens.Micro.hide_replies", "Hide replies")}</Text></Pressable> : null}</Mo>}</View>; };
  const pullMine = useHushPrefs(h => h.prefs.pullReply !== false); const pullOn = useConfig(c => (c.cfg.features as any).chatPullReply === true) && pullMine;   // pull a comment to reply (owner, 15 Dec, OFF)
  
  // CALLS_15DEC #26: two taps on a comment love it (the chats' double-tap switch and Hush setting); it never takes a like away.
  const tapMine = useHushPrefs(h => h.prefs.doubleTap !== false); const tapOn = useConfig(c => (c.cfg.features as any).chatDoubleTap === true) && tapMine; const lastTap = React.useRef({ id: '', at: 0 });
  const tapped = (c: Cm) => { const t = Date.now(); if (lastTap.current.id === c.id && isDoubleTap(t, lastTap.current.at)) { lastTap.current = { id: '', at: 0 }; if (!c.liked) act(() => call('POST', `/comments/${c.id}/like`)); } else lastTap.current = { id: c.id, at: t }; };
  useEffect(() => { if (pullOn || tapOn) useHushPrefs.getState().load(); }, [pullOn, tapOn]);
  const shieldOn = useHandy('play-spoiler-shield'), film = useSocial(s => s.posts.find(p => p.id === pid));      // OFF
  const one = (c: Cm, child = false) => { const u = c.user ?? (typeof c.by === 'string' ? creator(c.by) : c.by); const stk = parseSticker(c.text); return (
    <SwipeToReply on={pullOn} key={c.id} onReply={() => { setEditing(null); setReplyTo(c); }} icon={<Icon name="comment" size={20} color={C.violet} />}><View style={{ flexDirection: 'row', gap: 10, marginBottom: 14, ...(c.id === about ? { backgroundColor: C.violetSoft, borderRadius: 14, padding: vsp(8) } : {}) }}>
      <Avatar name={u?.name ?? '?'} hue={u?.hue ?? 200} size={child ? 28 : 34} uri={u?.avatar} />
      <Pressable style={{ flex: 1 }} accessible={false} onPress={tapOn ? () => tapped(c) : undefined} disabled={!tapOn}>
        <Mo motionKey="glow.r72_glow_feed_comment_pin_slide_top" trigger={!!c.pinned}>{c.pinned ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4, marginBottom: 2 }}><Icon name="pin" size={12} color={C.violet} /><Text style={[T.tiny, { color: linkInk() }]}>{$t("app.screens.Micro.pinned_by_author", "PINNED BY AUTHOR")}</Text></View> : null}</Mo>
        <Text style={{ fontWeight: '700', color: C.ink }} numberOfLines={1}>{u?.handle ?? 'someone'} <Text style={T.small}>{ago(c.at)}{c.editedAt ? ' · edited' : ''}{(c as any).newVoice ? ` · ${$t("app.handy.live.new_voice", "new voice")}` : ''}</Text></Text>
        <Mo motionKey="glow.r72_glow_feed_creator_heart_badge" trigger={!!(heartOn && c.creatorHeart)}>{heartOn && c.creatorHeart ? (() => { const a = typeof postBy === 'string' ? creator(postBy) : null; return <View accessibilityLabel={$t("app.screens.Micro.loved_by_the_creator", "Loved by the creator")} style={{ flexDirection: 'row', alignItems: 'center', gap: 4, marginTop: 2 }}><Avatar name={a?.name ?? '?'} hue={a?.hue ?? 200} size={16} uri={(a as any)?.avatar} /><Icon name="heart" size={12} color={C.danger} /><Text style={[T.tiny, { color: C.danger }]}>{$t("app.screens.Micro.creator", "Creator")}</Text></View>; })() : null}</Mo>
        {pics.length && !pic && (c as any).slide ? <Pressable onPress={() => setPic((c as any).slide)} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 12, right: 12 }}><Text style={[T.tiny, { color: linkInk() }]}>{$t("app.screens.Micro.on_photo", "About photo")} {(c as any).slide}</Text></Pressable> : null}
        {child && byId(c.replyTo) ? <Text style={[T.small, { color: linkInk() }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>↳ {(byId(c.replyTo)!.user ?? creator(byId(c.replyTo)!.by))?.handle ?? ''}</Text> : null}
        {stk ? <VibeMoji id={stk.id} size={44} /> : c.text ? <Folded folded={(c as any).folded} spoils={shieldOn && !isAuthor && !c.mine && hidesLater(c.text, film)} style={{ marginTop: 2, lineHeight: 20, ...(sky ? { color: sky.c.ink } : null) }}><MojiInline s={c.text} /></Folded> : null}
        {c.moji ? <View style={{ marginTop: 4 }}><VibeMoji id={c.moji} size={56} /></View> : null}
        {c.mediaUrl ? (isVideoUrl(c.mediaUrl) ? <View style={{ width: 200, marginTop: 6, borderRadius: 14, overflow: 'hidden' }} accessibilityLabel={$t("app.screens.Micro.video_reply", "Video reply")}><VideoClip uri={mediaUri(c.mediaUrl)!} h={260} localSound /></View>
          : <Image source={{ uri: mediaUri(c.mediaUrl)! }} style={{ width: 180, height: 180, borderRadius: 14, marginTop: 6, backgroundColor: C.line }} accessibilityLabel={$t("app.screens.Micro.photo_reply", "Photo reply")} />) : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 14, marginTop: 4 }}>
          <Pressable onPress={() => act(() => call('POST', `/comments/${c.id}/like`))} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }} accessibilityState={{ selected: !!c.liked }} accessibilityLabel={$t("app.screens.Micro.glow_comment", "Glow comment")}><Mo motionKey="glow.r72_glow_feed_comment_like_pip" trigger={c.liked}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}><Icon name="heart" size={14} color={c.liked ? C.violet : C.inkSoft} /><Text style={[T.small, c.liked && { color: linkInk() }]}>{c.likes || ''}</Text></View></Mo></Pressable>
          <Pressable onPress={() => { setEditing(null); setReplyTo(c); }} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }} accessibilityLabel={$t("app.screens.Micro.reply", "Reply")}><Text style={T.small}>{$t("app.screens.Micro.reply", "Reply")}</Text></Pressable>
          {copyOn && c.text && !stk ? <Pressable onPress={() => Clipboard.setStringAsync(c.text).then(() => show($t("app.screens.Micro.copied", "Copied")))} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }} accessibilityLabel={$t("app.screens.Micro.copy_comment", "Copy comment")}><Text style={T.small}>{$t("app.screens.Micro.copy", "Copy")}</Text></Pressable> : null}
          {vidOn && isAuthor && !c.mine ? <Pressable onPress={() => setAnsFor(c)} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }}><Text style={T.small}>{$t("app.screens.Micro.answer_video", "Answer with a video")}</Text></Pressable> : null}
          {!c.mine ? <ReportComment id={c.id} refused={w => show(w, 'err')} /> : null}
          {isAuthor && !child && pid ? <CommentToGroup pid={pid} cid={c.id} navigation={navigation} show={show} /> : null}
          {c.mine && !stk ? <Pressable onPress={() => { setReplyTo(null); setEditing(c); setTxt(c.text); }} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }} accessibilityLabel={$t("app.screens.Micro.edit_comment", "Edit comment")}><Text style={T.small}>{$t("app.screens.Micro.edit", "Edit")}</Text></Pressable> : null}
          {isAuthor && !child ? <Pressable onPress={() => act(() => call('POST', `/comments/${c.id}/pin`))} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }} accessibilityLabel={c.pinned ? 'Unpin comment' : 'Pin comment'}><Text style={T.small}>{c.pinned ? 'Unpin' : 'Pin'}</Text></Pressable> : null}
          {c.mine || isAuthor ? <Pressable onPress={() => { if (sureDel !== c.id) { setSureDel(c.id); return; } setSureDel(null); act(() => call('DELETE', `/comments/${c.id}`)); }} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }} accessibilityLabel={sureDel === c.id ? 'Confirm delete comment' : 'Delete comment'}><Text style={[T.small, sureDel === c.id && { color: C.danger, fontWeight: '700' }]}>{sureDel === c.id ? 'Tap again to delete' : 'Delete'}</Text></Pressable> : null}
        </View>
      </Pressable>
    </View></SwipeToReply>); };
  // What a comment says in the galaxy: the same as in this list. A folded one stays folded, a sticker or mood is its name.
  const starWords = (c: Cm) => { const f = (c as any).folded ?? (shieldOn && !isAuthor && !c.mine && hidesLater(c.text, film) ? { reason: $t('app.handy.live.later', 'This may tell what comes later') } : null); if (f) return f.reason || $t('app.screens.Micro.hidden_comment', 'Hidden comment'); const s = parseSticker(c.text ?? ''); return s ? mojiName(s.kind, s.id) : moodPlain(plainText(c.text ?? '')); };
  const Host = sheet ? SheetHost : PlainHost;
  const extras = <>
      <PostVoiceNote pid={pid} mine={isAuthor} />
      <EchoPanel postId={pid} isAuthor={isAuthor} show={show} />
      <CommentHelp pid={pid} items={items} isAuthor={isAuthor} controls={ctlOn} off={commentsOff} navigation={navigation} show={show} onReply={t => { setEditing(null); setReplyTo(null); setTxt(t); }} />
  </>;      // in the sheet the comments come first, these after them
  const write = <>
      {replyTo || editing ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: C.violetSoft, borderRadius: 12, padding: vsp(10), marginTop: S.sm }}>
        <Icon name={editing ? 'text' : 'comment'} size={16} color={C.violet} />
        <Text style={[T.small, { flex: 1, color: C.ink }]} numberOfLines={1}>{editing ? 'Editing your comment' : `Replying to ${(replyTo!.user ?? creator(replyTo!.by))?.handle ?? 'comment'}`}</Text>
        <Pressable hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} accessibilityRole="button" onPress={reset} accessibilityLabel={$t("app.screens.Micro.cancel", "Cancel")}><Icon name="close" size={16} color={C.inkSoft} /></Pressable></View> : null}
      <SuggestBar text={txt} kind="vibe" f={mf} onPick={m => send(stickerToken('vibe', m))} />
      {tapOn && !commentsOff && !editing && !txt ? <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 6 }}>{quickPicks().slice(0, 5).map(x => <Pressable key={x.key} onPress={() => send(stickerToken('vibe', x.id))} accessibilityRole="button" accessibilityLabel={$t('app.screens.Micro.answer_with', 'Answer with {name}').replace('{name}', x.label)} style={{ minWidth: 48, minHeight: 48, alignItems: 'center', justifyContent: 'center' }}><VibeMoji id={x.id} size={32} /></Pressable>)}</View> : null}
      {richOn && !editing ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 6 }}>
        <Chip icon="image" label={busyPhoto ? 'Uploading…' : 'Photo / video'} onPress={busyPhoto ? undefined : pickPhoto} />
        <Chip icon="smile" label={$t("app.screens.Micro.vibemoji", "VibeMoji")} onPress={() => setMojiOpen(true)} />
        {gifOn ? <Chip icon="image" label={$t("app.screens.Micro.gif", "GIF")} active={gifOpen} onPress={() => setGifOpen(!gifOpen)} /> : null}
      </View> : null}
      {gifOn && gifOpen && richOn && !editing ? <GifPicker onClose={() => setGifOpen(false)} onPick={url => { setGifOpen(false); sendRich({ mediaUrl: url }); }} /> : null}
      {ansFor ? <AnswerVideo comment={{ id: ansFor.id, text: ansFor.text, handle: ansFor.user?.handle }} onDone={() => setAnsFor(null)} show={show} /> : null}
      <ReactionSheet kind="vibe" open={mojiOpen} onClose={() => setMojiOpen(false)} onPick={m => { setMojiOpen(false); sendRich({ moji: m }); }} />
      {commentsOff ? <Text style={T.small}>{COMMENTS_OFF}</Text> : <FieldRow><View style={{ flex: 1 }}>{mentionOn && mq && ment.length ? <Mo motionKey="glow.r72_glow_feed_mention_autocomplete_rise" trigger={ment.length}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.xs }}>{ment.map((p: any) => <Chip key={p.id ?? p.handle} icon="user" label={`@${String(p.handle).replace(/^@/, '')}`} onPress={() => { setTxt(applyMention(txt, p.handle)); setMent([]); }} />)}</View></Mo> : null}<Field placeholder={replyTo ? 'Write a reply…' : 'Add a comment…'} value={toBox(txt)} onChangeText={v => setTxt(fromBox(v))} onSelectionChange={mf.onSelectionChange} onFocus={() => mf.setOpen(false)} maxLength={1000} /></View><MojiKeyButton f={mf} /><Btn small title={editing ? 'Save' : 'Post'} onPress={() => send(txt)} /></FieldRow>}
      {commentsOff ? null : <MojiKeyboard f={mf} />}
  </>;
  return (
    <Host><Screen bottom={sheet ? 24 : undefined}>
      {sheet ? <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: S.xs }}><Text accessibilityRole="header" style={[T.h3, { flex: 1 }]}>{$t("app.screens.Micro.comments", "Comments")}{items.length ? ` ${items.length}${cursor ? '+' : ''}` : ''}</Text><Pressable onPress={() => navigation.goBack()} accessibilityRole="button" accessibilityLabel={$t("app.screens.Micro.close_comments", "Close comments")} style={TAP44}><Icon name="close" size={20} color={C.ink} /></Pressable></View>
        : <Header title={$t("app.screens.Micro.comments", "Comments")} sub={$t("app.screens.Micro.be_kind_comment_guard_is_on", "Be kind — Comment Guard is on")} />}
      {sheet ? null : extras}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{([['top', 'Top'], ['new', 'Newest'], ['old', 'Oldest']] as const).map(([k, l]) => <Chip key={k} label={l} active={sort === k} onPress={() => { setSort(k); reload(k); }} />)}</View>
      {sheet ? null : <GalaxyDoor items={items} words={starWords} />}
      {pics.length ? <><PhotoPick media={pics} value={pic} onPick={setPic} />{pic ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.Micro.about_photo", "Comments about photo {n}. What you write is about this photo.").replace('{n}', String(pic))}</Text> : null}</> : null}
      <Mo motionKey="glow.r72_glow_feed_comment_posted_slot" trigger={newestId}>{roots.map(c => tree(c, 0))}</Mo>
      {cursor ? <Btn small kind="ghost" title={$t("app.screens.Micro.load_more", "Load more")} onPress={() => load(true)} /> : null}
      {waiting ? <Row icon="chat" title={$t("app.screens.Micro.to_review", "Comments to review")} sub={String(waiting)} onPress={() => navigation.navigate('HeldComments')} /> : null}
      {!items.length || phase !== 'ok' ? <LoadState offline={phase === 'offline'} loading={phase === 'loading' && !items.length} err={phase === 'err' ? loadErr : null} onRetry={() => reload()} empty={!items.length ? 'No comments yet — start it.' : null} /> : null}
      {sheet ? <View style={{ marginTop: S.md }}>{extras}<GalaxyDoor items={items} words={starWords} /></View> : write}
    </Screen>{sheet ? <FixedFooter><View style={{ flex: 1 }}>{write}</View></FixedFooter> : null}{toast}</Host>
  );
}

export function LoveTrail({ navigation }: any) {
  const [d, setD] = useState<any>(null); const items: any[] = Array.isArray(d) ? d : d?.items ?? []; const [phase, setPhase] = useState<'loading' | 'ok' | 'err' | 'offline'>('loading'); const [err, setErr] = useState('');
  const load = () => { if (!online()) { setPhase('offline'); return; } setPhase('loading'); call<any>('GET', '/me/likes').then(r => { setD(r); setPhase('ok'); }).catch(e => { setErr(e?.message || 'Could not load your Love Trail'); setPhase('err'); }); };
  usePulled(() => load());
  useEffect(load, []);
  const cell = (p: any) => <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={pictureLabel(p as any, creator(p.by, p.authors).name)} style={{ width: '31.5%' }} onPress={() => navigation.navigate('Comments', { id: p.id })}><Media uri={pictureOf(p)} hue={p.hue ?? 200} lens={lensOf(p)} h={130} radius={12} /></Pressable>;
  return (
    <Screen>
      <Header title={$t("app.screens.Micro.love_trail", "Love Trail")} sub={$t("app.screens.Micro.everything_you_reacted_to_private_to_you", "Everything you reacted to — private to you")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {items.map(cell)}<MoreRows path="/me/likes" first={d} row={cell} />
      </View>
      <LoadState offline={phase === 'offline'} loading={phase === 'loading'} err={phase === 'err' ? err : null} onRetry={load} empty={phase === 'ok' && !items.length ? "React to posts and they'll show up here." : null} />
    </Screen>
  );
}

export function SaveStack({ navigation, route, topSlot }: any) {
  const partsOn = useSwitch('boardParts'), playOn = useSwitch('videoPlaylists'); const [playing, setPlaying] = useState<string | null>(null); const add = route?.params?.add as string | undefined; const [cols, setCols] = useState<any[]>([]); const [name, setName] = useState(''); const { toast, show } = useToast();
  const [phase, setPhase] = useState<'loading' | 'ok' | 'err' | 'offline'>('loading'); const [err, setErr] = useState('');
  const load = () => { if (!online()) { setPhase('offline'); return; } if (!cols.length) setPhase('loading'); call<any[]>('GET', '/collections').then(r => { setCols(r); setPhase('ok'); }).catch(e => { setErr(e?.message || 'Could not load your stacks'); setPhase('err'); }); };
  usePulled(() => load());
  useEffect(load, []);
  // EM-14-013 Together: share a stack with friends (they can add and remove Drops)
  const [shareFor, setShareFor] = useState<string | null>(null); const [friends, setFriends] = useState<any[]>([]);
  const openShare = (id: string) => { setShareFor(shareFor === id ? null : id); if (!friends.length) call<any[]>('GET', '/friends').then(r => setFriends((r as any).friends ?? r)).catch(() => {}); };
  const share = (cid: string, uid: string) => call('POST', `/collections/${cid}/members`, { userId: uid }).then(() => { show('Shared'); load(); }).catch(e => show(e.message, 'err'));
  const unshare = (cid: string, uid: string) => call('DELETE', `/collections/${cid}/members/${uid}`).then(() => load()).catch(e => show(e.message, 'err'));
  // UX lane 1 (stackTools, OFF): rename, reorder, move saved posts between collections, private or shared
  const tools = useSwitch('stackTools') && !add;
  const moveCol = (i: number, dir: -1 | 1) => { const j = i + dir; if (j < 0 || j >= cols.length) return; const next = [...cols]; [next[i], next[j]] = [next[j], next[i]]; setCols(next);
    call('PATCH', '/collections', { order: next.map(c => c.id) }).catch(e => { show(e.message, 'err'); load(); }); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Micro.save_stack", "Save Stack")} sub={add ? 'Pick a stack for this post' : 'Your collections'} />
      {topSlot}
      {add ? null : <QuietHead who="saved" line={$t("app.engines.QuietLook.kept", "Everything you kept")} small={$t("app.engines.QuietLook.kept_small", "Only you see it, until you share it.")} />}
      <FieldRow><View style={{ flex: 1, minWidth: 0 }}><Field placeholder={$t("app.screens.Micro.new_stack_name_e_g_food_spots", "New stack name (e.g. Food spots)")} value={name} onChangeText={setName} maxLength={40} /></View><Btn small title={$t("app.screens.Micro.create", "Create")} disabled={!name.trim()} onPress={() => name.trim() && call('POST', '/collections', { name: name.trim() }).then(() => { setName(''); load(); }).catch(e => show(e.message, 'err'))} /></FieldRow>
      {cols.map(c => (
        <Card holds key={c.id} style={{ marginBottom: 10 }} onPress={add ? () => call('POST', `/collections/${c.id}/items`, { postId: add }).then(() => { show(`Saved to ${c.name}`); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, 'err')) : undefined}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><QuietThumb who={c.name} size={48} /><View style={{ flex: 1, minWidth: 0 }}><Row icon="bookmark" title={c.name} sub={`${c.count ?? (c.items?.length ?? 0)} saved${c.mine === false ? ` · shared by ${c.owner?.name ?? 'a friend'}` : c.shared ? ` · with ${c.members.map((m: any) => m.name.split(' ')[0]).join(', ')}` : ''}`} right={add ? <Tag label={$t("app.screens.Micro.add_here", "ADD HERE")} /> : undefined} /></View></View>
          {tools ? <StackTools c={c} i={cols.indexOf(c)} n={cols.length} cols={cols} moveCol={moveCol} reload={load} show={show} navigation={navigation} /> : null}
          {!add && c.mine !== false && !(tools && c.private) ? <Btn small kind="ghost" title={shareFor === c.id ? 'Done' : 'Share with friends'} onPress={() => openShare(c.id)} /> : null}
          {!add && c.mine === false ? <Btn small kind="ghost" title={$t("app.screens.Micro.leave", "Leave")} onPress={() => call('DELETE', `/collections/${c.id}/members/${useSession.getState().activeId}`).then(() => { show('Left the stack'); load(); }).catch(e => show(e.message, 'err'))} /> : null}
          {!add && partsOn ? <Btn small kind="ghost" title={$t('app.screens.Reads.open_board', 'Open the board')} onPress={() => navigation.navigate('BoardParts', { id: c.id })} /> : null}
          {!add && playOn ? <Btn small kind="ghost" style={{ marginTop: 8 }} title={playing === c.id ? $t('app.components.PlaylistPart.hide', 'Close the playlist') : $t('app.components.PlaylistPart.show', 'Play its videos')} onPress={() => setPlaying(playing === c.id ? null : c.id)} /> : null}
          {!add && playOn && playing === c.id ? <PlaylistPart id={c.id} navigation={navigation} /> : null}
          {shareFor === c.id ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
            {friends.slice(0, 30).map((f: any) => { const on = (c.members ?? []).some((m: any) => m.id === f.id); return <Chip key={f.id} label={f.name} active={on} onPress={() => (on ? unshare(c.id, f.id) : share(c.id, f.id))} />; })}
          </View> : null}
        </Card>))}
      <LoadState offline={phase === 'offline'} loading={phase === 'loading' && !cols.length} err={phase === 'err' ? err : null} onRetry={load} empty={phase === 'ok' && !cols.length ? 'No stacks yet — create one above.' : null} />
    </Screen>{toast}</View>
  );
}

/** UX lane 1 (stackTools): one collection's tools. Every change waits for the server; one tap at a time. */
function StackTools({ c, i, n, cols, moveCol, reload, show, navigation }: { c: any; i: number; n: number; cols: any[]; moveCol: (i: number, d: -1 | 1) => void; reload: () => void; show: (m: string, k?: any) => void; navigation: any }) {
  const K = 'app.screens.Micro.'; const mine = c.mine !== false;
  const [edit, setEdit] = useState(false); const [name, setName] = useState(c.name); const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false); const [posts, setPosts] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const [moving, setMoving] = useState<string | null>(null);
  const once = (f: () => Promise<any>) => { if (busy) return; setBusy(true); f().catch(e => show(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err')).finally(() => setBusy(false)); };
  const loadPosts = () => { setErr(null); call<{ posts: any[] }>('GET', `/collections/${encodeURIComponent(c.id)}/posts`).then(r => setPosts(r.posts)).catch(e => setErr(e?.message ?? $t(K + 'not_loaded', "That didn't load. Try again."))); };
  const rename = () => { const v = name.trim(); if (!v || v === c.name) { setEdit(false); return; } once(() => call('PATCH', `/collections/${encodeURIComponent(c.id)}`, { name: v }).then(() => { setEdit(false); show($t(K + 'renamed', 'Renamed')); reload(); })); };
  const privacy = async (v: boolean) => { if (v && c.shared && !(await confirm({ title: $t(K + 'make_private', 'Make it private?'), message: $t(K + 'make_private_sub', 'Friends you shared it with will no longer see it.'), ok: $t(K + 'make_private_ok', 'Make private'), cancel: $t(K + 'cancel', 'Cancel') }))) return;
    once(() => call('PATCH', `/collections/${encodeURIComponent(c.id)}`, { private: v }).then(() => { show(v ? $t(K + 'now_private', 'Only you can see it now') : $t(K + 'now_shared', 'You can share it with friends now')); reload(); })); };
  const move = (pid: string, to: any) => once(() => call('POST', `/collections/${encodeURIComponent(c.id)}/items/${encodeURIComponent(pid)}/move`, { to: to.id }).then(() => { setPosts(p => (p ?? []).filter(x => x.id !== pid)); setMoving(null); show($t(K + 'moved_to', 'Moved to {name}').replace('{name}', to.name)); reload(); }));
  const others = cols.filter(x => x.id !== c.id);
  return <View style={{ marginTop: 6, gap: 6 }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
      <Pressable disabled={i <= 0} onPress={() => moveCol(i, -1)} accessibilityRole="button" accessibilityState={{ disabled: i <= 0 }} accessibilityLabel={$t(K + 'move_up', 'Move {name} up').replace('{name}', c.name)} style={[TAP44, { opacity: i <= 0 ? 0.35 : 1 }]}><View style={{ transform: [{ rotate: turn('-90deg') }] }}><Icon name="chevron" size={18} color={C.inkSoft} /></View></Pressable>
      <Pressable disabled={i >= n - 1} onPress={() => moveCol(i, 1)} accessibilityRole="button" accessibilityState={{ disabled: i >= n - 1 }} accessibilityLabel={$t(K + 'move_down', 'Move {name} down').replace('{name}', c.name)} style={[TAP44, { opacity: i >= n - 1 ? 0.35 : 1 }]}><View style={{ transform: [{ rotate: turn('90deg') }] }}><Icon name="chevron" size={18} color={C.inkSoft} /></View></Pressable>
      {mine ? <Chip label={edit ? $t(K + 'cancel', 'Cancel') : $t(K + 'rename', 'Rename')} onPress={() => { setName(c.name); setEdit(!edit); }} /> : null}
      <Chip label={open ? $t(K + 'close_items', 'Hide posts') : $t(K + 'open_items', 'See posts')} onPress={() => { const o = !open; setOpen(o); if (o && !posts) loadPosts(); }} />
    </View>
    {edit ? <FieldRow><Field value={name} onChangeText={setName} maxLength={40} placeholder={$t(K + 'stack_name', 'Collection name')} /><Btn small title={busy ? $t(K + 'saving', 'Saving…') : $t(K + 'save', 'Save')} disabled={busy || !name.trim()} onPress={rename} /></FieldRow> : null}
    {mine ? <Row title={$t(K + 'private', 'Private')} sub={c.private ? $t(K + 'private_on', 'Only you can see it') : $t(K + 'private_off', 'You can share it with friends')} right={<Toggle label={$t(K + 'private', 'Private')} value={c.private === true} onChange={v => { if (!busy) privacy(v); }} />} /> : null}
    {open ? <View style={{ gap: 4 }}>
      <LoadState loading={!posts && !err} err={err} onRetry={loadPosts} empty={posts && !posts.length ? $t(K + 'stack_empty', 'Nothing saved here yet.') : null} />
      {(posts ?? []).map(p => <View key={p.id}>
        <Row icon="bookmark" title={(p.text || '').trim().slice(0, 60) || $t(K + 'a_post', 'A post')} sub={p.at ? ago(p.at) : undefined} onPress={() => navigation.navigate('Comments', { id: p.id })}
          right={others.length ? <Chip label={moving === p.id ? $t(K + 'cancel', 'Cancel') : $t(K + 'move', 'Move')} onPress={() => setMoving(moving === p.id ? null : p.id)} /> : undefined} />
        {moving === p.id ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, marginBottom: 6 }}><Text style={[T.small, { width: '100%' }]}>{$t(K + 'move_to', 'Move to')}</Text>{others.map(o => <Chip key={o.id} label={o.name} onPress={() => move(p.id, o)} />)}</View> : null}
      </View>)}
    </View> : null}
  </View>;
}

export function MoodDrop({ navigation }: any) {
  const choice = offered(VIBEMOJI, useHiddenMoji()); const [moji, setMoji] = useState(() => (choice.some(m => m.id === 118) ? 118 : choice[0]?.id ?? 118)); const [text, setText] = useState(''); const { toast, show } = useToast();
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Micro.mood_drop", "Mood Drop")} sub={$t("app.screens.Micro.today_s_vibe_in_one_emoji_lasts_24h", "Today's vibe in one emoji · lasts 24h")} />
      <Mo motionKey="glow.r72_squad_moods_hoods_mood_emoji_bloom" trigger={moji} style={{ alignItems: 'center', marginVertical: 12 }}><VibeMoji id={moji} size={110} /></Mo>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 4 }}>{choice.slice(0, 60).map(item => <Pressable accessibilityRole="button" key={item.id} onPress={() => setMoji(item.id)} style={{ padding: vsp(3), borderRadius: 10, backgroundColor: moji === item.id ? C.violetSoft : 'transparent' }} accessibilityLabel={item.name}><VibeMoji id={item.id} size={30} /></Pressable>)}</View>
      <View style={{ marginTop: S.lg }}><Field label={$t("app.screens.Micro.say_it_in_a_few_words_optional", "Say it in a few words (optional)")} value={text} onChangeText={setText} maxLength={40} placeholder={$t("app.screens.Micro.locked_in", "locked in")} /></View>
      <Btn title={$t("app.screens.Micro.drop_my_mood", "Drop my mood")} icon="smile" onPress={() => call('PUT', '/me/mood', { moji, text }).then(() => { show('Mood dropped for 24h'); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, 'err'))} />
    </Screen>{toast}</View>
  );
}

export { shareOutside } from '../lib/shareOutside';

import { sayWith } from '../../lib/sayWith';
import { withParams } from '../../components/RouteGuard';
import { vfs, vsp } from '../../theme/tokens';
import { isSimple } from '../../lib/simple';
import { SeenList } from '../../screens/MoreParts';
import { LightStatusBar } from '../../components/LightStatusBar';
// One Mood, full screen (owner, 3 Dec 2026), and the person's own Mood settings. What staff allow comes with GET /me/moods/rules.
import { patchHush, useHushPrefs } from '../hushPrefs';
import { gestureOn } from '../messageGestures';
import { isDoubleTap } from '../../lib/doubleTap';
import { HEART_MOJI } from '../bubblemoji';
import { inkOn } from '../../lib/contrast';
import { useSkyline } from '../../theme/skylineHooks';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Image, KeyboardAvoidingView, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { t as $t, useConfig, useFeature, useSwitch } from '../../lib/config';
import { ApiError, call, online, useSession } from '../../lib/api';
import { useMoodsOpened } from '../moodsOpened';
import { whyNot, type Fault } from '../../lib/mediaFault';
import { Fx, MoModal, useMotion } from '../../lib/motion';
import { dayOf, endChoices, left, step, together } from '../../lib/moodView';
import { date, dateTime } from '../../lib/locale';
import { tabAlias } from '../../lib/tabs';
import { LensOverlay } from '../../components/Lens'; import { LookPic } from '../../components/TrueLook';
import { isDark } from '../../theme/appearance';
import { R, S } from '../../theme/tokens';
import { CC } from '../theme';
import { VideoClip } from '../../components/VideoClip';
import { StoryLine } from '../../components/StoryLine';
import { ChatIcon, ChatIconName } from '../ChatIcon';
import { BubbleMoji } from '../BubbleMojiView';
import { CHAT_REACTIONS } from '../bubblemoji';
import { absUrl, useMediaViewer } from '../media';
import { dmWith, mayGoPlain, sealBy } from '../sealGate';
import { chat, normStatus, Status, useChat, useChatParts } from '../useChat';
import { CAvatar, CBtn, CCard, CHeader, CIconBtn, CInput, CScreen, CToggle, ct, useCToast, when } from '../ui';
import { FieldRow } from '../../components/FieldRow';
import { MoodShareButton, MoodInsightsCard } from '../MoodExtras';
import { VoicePlayer } from '../VoiceNote';
import { MoodReplies } from '../MoodReplies';
import { MoodSong } from '../MoodSong';
import { SignInNeeded } from './Chats';
import { Mo } from '../../lib/motionKit';

// simple version: the same names as the Glow story page (the word list would turn "My Squad" into "My Group", which is not who sees it)
export const audienceName = (a: string) => isSimple() && (a === 'close' || a === 'friends') ? (a === 'close' ? $t("app.chat.screens.Mood.close_friends", "Close friends") : $t("app.chat.screens.Mood.friends", "Friends")) : a === 'close' ? $t("app.chat.screens.Mood.inner_circle", "Inner Circle") : a === 'public' ? $t("app.chat.screens.Mood.everyone", "Everyone")
  : a === 'me' ? $t('app.chat.MoodReplies.only_me', 'Only me') : a === 'selected' ? $t("app.chat.screens.Mood.chosen_people", "Chosen people") : $t("app.chat.screens.Mood.my_squad", "My Squad");
const hoursText = (n: number) => n === 1 ? $t("app.chat.screens.Mood.1_hour", "1 hour") : `${n} ${$t("app.chat.screens.Mood.hours", "hours")}`;
const STAGE = '#0B1214';

function Sheet({ open, onClose, children }: { open: boolean; onClose: () => void; children: React.ReactNode }) {
  return <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose} statusBarTranslucent>
    <View style={{ flex: 1, justifyContent: 'flex-end' }}>
      <Pressable style={{ position: 'absolute', top: 0, bottom: 0, left: 0, right: 0, backgroundColor: 'rgba(5,15,20,.55)' }} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Mood.close", "Close")} />
      <View accessibilityViewIsModal style={{ backgroundColor: CC.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: vsp(18), gap: S.md, maxHeight: '80%', width: '100%', maxWidth: 560, alignSelf: 'center' }}>{children}</View>
    </View></MoModal>;
}
/** Red, readable on both themes. */
export function RedBtn({ title, icon, onPress, disabled }: { title: string; icon?: ChatIconName; onPress: () => void; disabled?: boolean }) {
  const dark = isDark('chat'); const fg = dark ? '#FFB4A3' : '#B3261E';
  const sky = useSkyline('hush');   // R190 full rebuild: Skyline danger pill
  return <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={title} accessibilityState={{ disabled: !!disabled }}
    style={({ pressed }) => ({ minHeight: sky ? 50 : 52, borderRadius: sky ? sky.radius.pill : 16, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: vsp(16), backgroundColor: dark ? '#3A1C1A' : '#FDEAE7', opacity: disabled ? 0.5 : pressed ? 0.75 : 1 })}>
    {icon ? <ChatIcon name={icon} size={19} color={fg} fill="transparent" /> : null}<Text maxFontSizeMultiplier={1.4} style={{ flexShrink: 1, color: fg, fontWeight: '700', fontSize: vfs(16) }}>{title}</Text></Pressable>;
}
function Note({ icon, title, text, btn, onPress }: { icon: ChatIconName; title: string; text: string; btn: string; onPress: () => void }) {
  return <View style={{ flex: 1, minHeight: 360, alignItems: 'center', justifyContent: 'center', gap: S.sm, paddingHorizontal: vsp(24) }}><ChatIcon name={icon} size={34} color={CC.inkSoft} fill="transparent" />
    <Text style={[ct.h3, { fontSize: vfs(18), textAlign: 'center' }]} accessibilityRole="header">{title}</Text><Text style={[ct.small, { textAlign: 'center', marginBottom: S.sm }]}>{text}</Text><CBtn small kind="ghost" title={btn} onPress={onPress} /></View>;
}

function StatusViewInner({ navigation, route }: any) {
  const id: string | undefined = route?.params?.id; const ins = useSafeAreaInsets(); const focused = useIsFocused(); const st = useChatParts('statuses'); const { toast, show } = useCToast();
  const moRep = useMotion('hush.report_sent'); const [reported, setReported] = useState(0); const circleOn = useFeature('moodCircle'); const repliesOn = useFeature('moodReplies');
  // The list has it, or it is asked for by itself (a link, Glow, an older one). The answer also has a fresh link to the file.
  const [got, setGot] = useState<Status | null>(null); const [gone, setGone] = useState<'ended' | 'net' | null>(null);
  const fresh = useCallback(() => { if (!id || !online()) return; setGone(null); call<any>('GET', `/status/${id}/mood`).then(r => setGot(normStatus(r))).catch(e => setGone(e instanceof ApiError && e.status === 404 ? 'ended' : 'net')); }, [id]);
  const v = got?.id === id ? got : st.statuses.find(x => x.id === id) ?? null;
  useEffect(() => { chat.ensure(); setGot(null); fresh(); }, [fresh]);
  const mine = !!v && typeof v.by === 'string'; const by = !v || typeof v.by === 'string' ? { id: '', name: $t("app.chat.screens.Mood.you", "You"), hue: 180 } : v.by as any;
  const kind = !v ? 'none' : !v.media ? 'words' : (v.media.kind as string) === 'audio' || /^audio\//.test(v.media.mime ?? '') ? 'audio' : v.media.kind;
  const same = v ? together(st.statuses, v) : []; const at = v ? same.findIndex(x => x.id === v.id) : 0;

  const [ran, setRan] = useState(false); const [fromStart, setFromStart] = useState(0); const [held, setHeld] = useState(false); const [ready, setReady] = useState(false); const [bad, setBad0] = useState(false); const [why, setWhy] = useState<Fault>('net'); const [tries, setTries] = useState(0);
  const hp = useHushPrefs(x => x.prefs); const heartOn = useConfig((x: any) => gestureOn(x.cfg.features.chatDoubleTap, true)) && hp.doubleTap !== false;
  const tapAt = useRef(0); const tapWait = useRef<ReturnType<typeof setTimeout> | null>(null); useEffect(() => () => { if (tapWait.current) clearTimeout(tapWait.current); }, []);
  const [sheet, setSheet] = useState<'views' | 'delete' | 'more' | null>(null); const [r, setR] = useState(''); const [reacted, setReacted] = useState<number | null>(null); const [h, setH] = useState(0);
  const [views, setViews] = useState<{ count: number; hidden?: boolean; reactions: number; items: any[] } | null>(null); const [awake, setAwake] = useState(true); const pic = useMediaViewer(); const w = useRef(1);
  useEffect(() => { const s = AppState.addEventListener('change', x => setAwake(x === 'active')); return () => s.remove(); }, []);
  useEffect(() => { setRan(false); setReady(false); setBad(false); setReacted(null); setR(''); setViews(null); }, [id]);
  const finder = useSwitch('storyFinder'); const known = v?.id; const loadViews = () => call<any>('GET', `/status/${known}/viewers`).then(setViews).catch(() => {});
  useEffect(() => { if (known && v && !mine) useMoodsOpened.getState().open(useSession.getState().activeId, known, v.expiresAt); }, [known, mine]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!known || !online()) return; if (mine) loadViews(); else call('POST', `/status/${known}/view`).catch(() => {}); }, [known, mine]);
  const plays = !!v && gone !== 'ended' && focused && awake && !held && !sheet && !r && !bad && !pic.isOpen && (kind === 'words' || (kind === 'image' && ready));
  const go = (d: 1 | -1) => { const n = v && step(st.statuses, v, d); if (n) navigation.setParams({ id: n.id }); else if (d === 1 && !mine) navigation.goBack(); else { setRan(d === 1); if (d !== 1) setFromStart(x => x + 1); } };      // my own last one stays open: its buttons are what I came for
  const setBad = (b: boolean) => { setBad0(b); setWhy('net'); if (b && v?.media?.url) whyNot(absUrl(v.media.url)).then(setWhy); };   // 404/403 are not a network problem
  const again = () => { setBad(false); setReady(false); setTries(x => x + 1); fresh(); };

  // ---- delete: asked first, sent once
  const back = () => (navigation.canGoBack() ? navigation.goBack() : navigation.navigate(tabAlias('Vibes')));
  const here = useRef<string | undefined>(id); here.current = id;
  const later = (f: () => void) => { const was = id; setTimeout(() => { if (navigation.isFocused() && here.current === was) f(); }, 900); };      // not if they already left, or went to another Mood
  const busy = useRef(false); const [deleting, setDeleting] = useState(false); const [failed, setFailed] = useState(false);
  const del = () => { if (busy.current) return; busy.current = true; setDeleting(true); setFailed(false);
    const next = v && (step(st.statuses, v, 1) ?? step(st.statuses, v, -1));
    chat.deleteStatus(v!.id).then(() => { setSheet(null); show($t("app.chat.screens.Mood.mood_deleted", "Mood deleted")); later(() => (next ? navigation.setParams({ id: next.id }) : back())); })
      .catch(e => { if (e instanceof ApiError && e.status === 404) { setSheet(null); setGone('ended'); chat.loadStatuses().catch(() => {}); } else setFailed(true); })
      .finally(() => { busy.current = false; setDeleting(false); }); };
  // ---- a reaction reaches their chat with you; where that can't be (no chat yet, an encrypted one, already sent) it stands beside your view
  const react = async (m: number) => { const was = reacted; setReacted(m);
    const c = dmWith(useChat.getState().convs, by.id), beside = () => call('POST', `/status/${v!.id}/view`, { moji: m });
    try { if (sealBy(c)) await beside(); else { await mayGoPlain(c, 'share');      // Cancel ends it here: nothing goes
      await call('POST', `/status/${v!.id}/react`, { moji: m }).catch(e => { if (e instanceof ApiError && [403, 404, 409].includes(e.status)) return beside(); throw e; }); } show($t("app.chat.screens.Mood.reaction_sent", "Reaction sent")); }
    catch (e: any) { setReacted(was); show(e.message, true); } };
  const [sending, setSending] = useState(false); const [replied, setReplied] = useState(0);
  const reply = () => { const t = r.trim(); if (!t || sending) return; setSending(true); chat.replyStatus(v!.id, t, by.id).then(() => { setR(''); setReplied(n => n + 1); show($t("app.chat.screens.Mood.reply_sent", "Reply sent to your chat")); }).catch(e => show(e.message, true)).finally(() => setSending(false)); };

  if (!online()) return <SignInNeeded navigation={navigation} />;
  if (gone === 'ended' && !deleting) return <View style={{ flex: 1 }}><CScreen><CHeader title={$t("app.chat.screens.Mood.moods", "Moods")} />
    <Note icon="clock" title={$t("app.chat.screens.Mood.this_mood_has_ended", "This Mood has ended")} text={$t("app.chat.screens.Mood.moods_disappear", "Moods disappear after the time their owner chose.")} btn={$t("app.chat.screens.Mood.back_to_moods", "Back to Moods")} onPress={back} /></CScreen>{toast}</View>;
  if (!v) return <CScreen><CHeader title={$t("app.chat.screens.Mood.moods", "Moods")} />{gone === 'net' ? <Note icon="globe" title={$t("app.chat.screens.Mood.this_mood_didn_t_load", "This Mood didn’t load")} text={why === 'gone' ? $t("app.chat.screens.Mood.gone", "This Mood was removed or is still being checked.") : why === 'denied' ? $t("app.chat.screens.Mood.denied", "You can't open this Mood.") : $t("app.chat.screens.Mood.check_your_connection", "Check your connection and try again.")} btn={$t("app.chat.screens.Mood.try_again", "Try again")} onPress={fresh} />
    : <Text style={[ct.small, { textAlign: 'center', marginTop: 160 }]}>{$t("app.chat.screens.Mood.loading", "Loading…")}</Text>}</CScreen>;

  const d = dayOf(v.at, Date.now()); const time = dateTime(v.at, { hour: '2-digit', minute: '2-digit', hour12: false });
  const day = d === 'today' ? $t("app.chat.screens.Mood.today", "Today") : d === 'yesterday' ? $t("app.chat.screens.Mood.yesterday", "Yesterday") : date(v.at, { day: 'numeric', month: 'short' });
  const sub = [`${day}, ${time}`, v.city, mine ? audienceName(v.audience) : null].filter(Boolean).join(' · ');
  const l = left(v.expiresAt, Date.now()); const ends = l ? sayWith($t('app.chat.screens.Mood.ends_in', "Ends in {x}"), l.unit === 'hours' ? hoursText(l.n) : `${l.n} ${$t("app.chat.screens.Mood.min", "min")}`) : '';
  const seen = !views ? $t("app.chat.screens.Mood.views", "Views") : views.hidden && !views.count ? $t("app.chat.screens.Mood.views_are_off", "Views are off") : !views.count ? $t("app.chat.screens.Mood.no_views_yet", "No views yet") : views.count === 1 ? $t("app.chat.screens.Mood.1_view", "1 view") : `${views.count} ${$t("app.chat.screens.Mood.views_many", "views")}`;
  // CALLS_15DEC #22: double tap the middle for a heart (the chats' own switch: features.chatDoubleTap and the person's Hush setting); it never replaces a reaction already chosen
  const pressOne = (x: number, w: number) => { if (x < w * 0.28) go(-1); else if (x > w * 0.72) go(1); else if (kind === 'image' && ready) pic.open({ uri: v.media!.url, kind: 'image', caption: v.text || undefined }); };
  const press = (x: number, w: number) => { const middle = x >= w * 0.28 && x <= w * 0.72;
    if (!middle || !heartOn || mine || v.canReact === false) return pressOne(x, w);
    const t = Date.now(); if (isDoubleTap(t, tapAt.current)) { tapAt.current = 0; if (tapWait.current) clearTimeout(tapWait.current); tapWait.current = null; if (reacted == null) react(HEART_MOJI); return; }
    tapAt.current = t; tapWait.current = setTimeout(() => { tapWait.current = null; pressOne(x, w); }, 320); };
  const dark = kind !== 'words';
  return (
    <View style={{ flex: 1, backgroundColor: CC.bg }}><KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false} contentContainerStyle={{ flexGrow: 1, paddingTop: ins.top + 8, paddingBottom: ins.bottom + 16, paddingHorizontal: vsp(16), gap: S.md, width: '100%', maxWidth: 720, alignSelf: 'center' }}>
        <View style={{ flexDirection: 'row', gap: 4 }} accessible accessibilityLabel={`${at + 1} / ${same.length}`}>{same.map((x, i) => <View key={x.id} style={{ flex: 1, height: 3, borderRadius: 2, backgroundColor: CC.line, overflow: 'hidden' }}>
          {i > at ? null : i < at ? <View style={{ height: 3, backgroundColor: CC.ink }} /> : <StoryLine id={`${id}:${fromStart}`} runs={plays} part={() => 0.1 / 6} onEnd={() => go(1)} full={ran || kind === 'video' || kind === 'audio'} style={{ height: 3, backgroundColor: CC.ink }} />}</View>)}</View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <CIconBtn size={44} name="back" label={$t("app.chat.screens.Mood.back", "Back")} onPress={back} /><CAvatar name={by.name} h={by.hue ?? 190} uri={by.avatar} size={38} />
          <View style={{ flex: 1 }}><Text style={[ct.h3, { color: CC.ink }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} accessibilityRole="header">{by.name}</Text><Text style={[ct.small, { color: CC.inkSoft }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{sub}</Text></View>
          {mine ? <CIconBtn size={44} name="gear" label={$t("app.chat.screens.Mood.mood_settings", "Mood settings")} onPress={() => navigation.navigate('MoodSettings')} /> : <CIconBtn size={44} name="more" label={$t("app.chat.screens.Mood.more", "More")} onPress={() => setSheet('more')} />}
        </View>
        <View onLayout={e => { setH(e.nativeEvent.layout.height); w.current = e.nativeEvent.layout.width; }} style={{ flex: 1, minHeight: 300, borderRadius: R.lg, overflow: 'hidden', backgroundColor: dark ? STAGE : v.bg ?? CC.teal }}>
          {kind === 'video' ? (h && !bad ? <VideoClip key={`${v.id}${tries}`} uri={absUrl(v.media!.url)} lens={v.media!.lens} h={h} fit="contain" sound seek ctlTop={12} player={{ hush: true, style: { top: 12 } }} active={focused && !sheet} onReady={() => setReady(true)} onError={() => setBad(true)} /> : null)
            : <Pressable onPress={e => press(e.nativeEvent.locationX, w.current)} onLongPress={() => setHeld(true)} onPressOut={() => setHeld(false)} delayLongPress={200} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}
                accessibilityRole="imagebutton" accessibilityLabel={kind === 'image' ? $t("app.chat.screens.Mood.photo_mood", "Photo Mood") : v.text || $t("app.chat.screens.Mood.mood", "Mood")} accessibilityHint={$t("app.chat.screens.Mood.hold_to_pause", "Hold to pause")}
                accessibilityActions={[{ name: 'increment', label: $t("app.chat.screens.Mood.next_mood", "Next Mood") }, { name: 'decrement', label: $t("app.chat.screens.Mood.previous_mood", "Previous Mood") }]} onAccessibilityAction={e => go(e.nativeEvent.actionName === 'increment' ? 1 : -1)}>
                {kind === 'image' ? (bad ? null : <>{/* no black bars beside a tall photo: the same photo, soft, fills the room behind it */}<Image source={{ uri: absUrl(v.media!.url) }} blurRadius={28} resizeMode="cover" accessible={false} style={[StyleSheet.absoluteFill, { opacity: 0.75 }]} /><LookPic lens={v.media!.lens} key={tries} source={{ uri: absUrl(v.media!.url) }} onLoad={() => setReady(true)} onError={() => setBad(true)} resizeMode="contain" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, width: '100%', height: '100%' }} />{v.media!.lens && ready ? <LensOverlay lens={v.media!.lens} live={false} /> : null}</>)
                  : kind === 'audio' ? <View style={{ width: '88%', padding: vsp(20), borderRadius: R.lg, backgroundColor: 'rgba(255,255,255,.12)' }}><VoicePlayer uri={absUrl(v.media!.url)} me durationSec={v.media!.durationSec ?? undefined} /></View>
                  : v.kind === 'mood' && v.moji ? <BubbleMoji id={v.moji} size={170} /> : <Text style={{ color: inkOn(v.bg ?? CC.teal), fontWeight: '700', fontSize: vfs(28), textAlign: 'center', padding: vsp(24) }}>{v.text}</Text>}
              </Pressable>}
          {bad ? <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, alignItems: 'center', justifyContent: 'center', gap: S.sm, padding: vsp(24) }} accessibilityRole="alert">
            <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(16), textAlign: 'center' }}>{kind === 'video' ? $t("app.chat.screens.Mood.this_video_didn_t_load", "This video didn’t load") : $t("app.chat.screens.Mood.this_photo_didn_t_load", "This photo didn’t load")}</Text>
            <Text style={{ color: '#D5DDE0', textAlign: 'center' }}>{$t("app.chat.screens.Mood.check_your_connection", "Check your connection and try again.")}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.Mood.try_again", "Try again")} onPress={again} /></View>
            : (kind === 'image' || kind === 'video') && !ready ? <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#D5DDE0' }}>{$t("app.chat.screens.Mood.loading", "Loading…")}</Text></View> : null}
        </View>
        {v.text && v.kind !== 'text' ? <Text style={{ color: CC.ink, fontSize: vfs(16), lineHeight: 22 }}>{v.text}</Text> : null}
        <MoodSong key={v.id} id={v.id} song={(v as any).song} mine={mine} onChange={song => setGot({ ...v, song } as any)} />
        {kind === 'video' && same.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' }}><CBtn small kind="ghost" disabled={at <= 0} title={$t("app.chat.screens.Mood.previous", "Previous")} onPress={() => go(-1)} /><CBtn small kind="ghost" disabled={at >= same.length - 1} title={$t("app.chat.screens.Mood.next", "Next")} onPress={() => go(1)} /></View> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.sm }}>
          {mine ? <Pressable onPress={() => { loadViews(); setSheet('views'); }} accessibilityRole="button" style={{ minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: S.sm, flexShrink: 1 }}><ChatIcon name="eye" size={20} color={CC.ink} fill="transparent" /><Text style={{ color: CC.ink, fontWeight: '600', fontSize: vfs(15), flexShrink: 1 }}>{seen}</Text></Pressable> : <View />}
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[ct.small, { color: CC.inkSoft }]}>{ends}</Text>{mine ? <CIconBtn size={44} name="trash" label={$t("app.chat.screens.Mood.delete_mood", "Delete Mood")} onPress={() => setSheet('delete')} /> : null}</View></View>
        {mine && repliesOn ? <MoodReplies v={v} navigation={navigation} names={audienceName} show={show} onChange={s => setGot(s)} /> : null}
        {mine ? null : <>
          {v.canReact !== false ? <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>{CHAT_REACTIONS.map(m => <Pressable key={m} accessibilityRole="button" accessibilityLabel={`${$t("app.chat.screens.Mood.react", "React")} ${m}`} accessibilityState={{ selected: reacted === m }} onPress={() => react(m)}
            style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 14, backgroundColor: reacted === m ? CC.tealSoft : 'transparent' }}><BubbleMoji id={m} size={28} /></Pressable>)}</View> : null}
          {v.canReply !== false ? <Mo motionKey="glow.r72_blinks_stories_reply_to_blink_sent" trigger={replied}><FieldRow><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.screens.Mood.reply_privately", "Reply privately")} value={r} onChangeText={setR} maxLength={1000} /></View><CBtn title={$t("app.chat.screens.Mood.send", "Send")} disabled={!r.trim() || sending} onPress={reply} /></FieldRow></Mo> : null}</>}
      </ScrollView></KeyboardAvoidingView>

      <Sheet open={sheet === 'delete'} onClose={() => { if (!busy.current) { setSheet(null); setFailed(false); } }}>
        <Text style={[ct.h3, { fontSize: vfs(19) }]} accessibilityRole="header">{failed ? $t("app.chat.screens.Mood.your_mood_wasn_t_deleted", "Your Mood wasn’t deleted") : $t("app.chat.screens.Mood.delete_this_mood", "Delete this Mood?")}</Text>
        <Text style={[ct.small, { fontSize: vfs(15), lineHeight: 22 }]}>{failed ? $t("app.chat.screens.Mood.check_your_connection", "Check your connection and try again.") : $t("app.chat.screens.Mood.it_disappears_for_everyone", "It disappears for everyone, with its views and reactions. You can’t get it back.")}</Text>
        <RedBtn icon="trash" disabled={deleting} title={deleting ? $t("app.chat.screens.Mood.deleting", "Deleting…") : failed ? $t("app.chat.screens.Mood.try_again", "Try again") : $t("app.chat.screens.Mood.delete_mood", "Delete Mood")} onPress={del} />
        <CBtn kind="ghost" disabled={deleting} title={$t("app.chat.screens.Mood.keep_it", "Keep it")} onPress={() => { setSheet(null); setFailed(false); }} />
      </Sheet>
      <Sheet open={sheet === 'views'} onClose={() => setSheet(null)}>
        <Text style={[ct.h3, { fontSize: vfs(19) }]} accessibilityRole="header">{$t("app.chat.screens.Mood.who_viewed", "Who viewed")}</Text>
        {views?.hidden ? <Text style={ct.small}>{$t("app.chat.screens.Mood.views_are_off_long", "Views are off. Only reactions show here.")}</Text> : null}
        {finder && views?.items.length ? <SeenList id={known ?? ''} list={views.items} show={(m, k) => show(m, k === 'err')} /> : views?.items.length ? <ScrollView style={{ flexShrink: 1 }}>{views.items.map(x => <View key={x.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(7) }}><CAvatar name={x.user.name} h={x.user.hue ?? 190} size={36} /><Text style={[ct.h3, { flex: 1, fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.user.name}</Text>{x.moji ? <BubbleMoji id={x.moji} size={26} /> : null}<Text style={ct.small}>{when(x.at)}</Text></View>)}</ScrollView>
          : views?.hidden ? null : <Text style={ct.small}>{$t("app.chat.screens.Mood.no_views_yet_long", "No views yet. People who see your Mood appear here, with their reactions.")}</Text>}
        <CBtn kind="ghost" title={$t("app.chat.screens.Mood.close", "Close")} onPress={() => setSheet(null)} />
      </Sheet>
      <Sheet open={sheet === 'more'} onClose={() => setSheet(null)}>
        {circleOn ? <CBtn kind="ghost" icon="mute" title={$t("app.chat.screens.Mood.mute_their_moods", "Mute their Moods")} onPress={() => call('POST', `/me/mood-mutes/${by.id}`).then(() => { setSheet(null); show($t("app.chat.screens.Mood.muted_unmute_in", "Muted. Unmute in Hush settings, Privacy.")); chat.loadStatuses().catch(() => {}); later(back); }).catch(e => { setSheet(null); show(e.message, true); })} /> : null}
        {!mine ? <MoodShareButton id={v.id} title={v.text} navigation={navigation} /> : null}
        <RedBtn icon="shield" title={$t("app.chat.screens.Mood.report_this_mood", "Report this Mood")} disabled={reported > 0} onPress={() => call('POST', '/reports', { target: `status:${v.id}`, reason: 'Reported Mood' }).then(() => { setSheet(null); setReported(x => x + 1); show($t("app.chat.screens.Mood.thanks_our_team", "Thanks. Our team will look at this Mood.")); }).catch(e => { setSheet(null); show(e.message, true); })} />
        <CBtn kind="ghost" title={$t("app.chat.screens.Mood.close", "Close")} onPress={() => setSheet(null)} />
      </Sheet>
      {pic.viewer}{reported ? <Fx on={moRep} kind="stamp" trigger={reported} style={{ position: 'absolute', top: 120, alignSelf: 'center' }}><ChatIcon name="check" size={34} color={CC.ink} /></Fx> : null}{toast}
    </View>
  );
}

export type MoodChoices = { post: boolean; audience: string; hours: number; glow: boolean; city: boolean; seen: boolean; react: string; reply: string };
export type MoodRules = { post: boolean; photo: boolean; video: boolean; voice: boolean; viewers: boolean; reactions: boolean; replies: boolean; videoSec: number; fileMB: number; moodGlow: boolean; moodCity: boolean; moodCircle: boolean; moodMedia: boolean; maxHours: number; city: string; mood: MoodChoices; archive?: Archive };
type Archive = { offered: boolean; on: boolean; kept: number; max: number; full: boolean };
export const loadMoodRules = () => call<MoodRules>('GET', '/me/moods/rules');

function Row({ title, sub, children, onPress, last }: { title: string; sub?: string; children?: React.ReactNode; onPress?: () => void; last?: boolean }) {
  const box = { minHeight: 56, flexDirection: 'row' as const, alignItems: 'center' as const, gap: S.md, paddingVertical: vsp(8), borderBottomWidth: last ? 0 : 1, borderBottomColor: CC.line };
  const inner = <><View style={{ flex: 1 }}><Text style={{ color: CC.ink, fontSize: vfs(15), fontWeight: '600' }}>{title}</Text>{sub ? <Text style={ct.small}>{sub}</Text> : null}</View>{children}</>;
  return onPress ? <Pressable onPress={onPress} accessibilityRole="button" style={box}>{inner}</Pressable> : <View style={box}>{inner}</View>;
}
/** Old Moods (mood_archive.py): my choice, off until I turn it on. When staff close it, only "delete all" is left, so that mine never stay without a way to delete them. */
function KeepOld({ a, set, navigation, show }: { a: Archive; set: (a: Archive) => void; navigation: any; show: (m: string, bad?: boolean) => void }) {
  const [ask, setAsk] = useState<'stop' | 'all' | null>(null); const busy = useRef(false); const [wait, setWait] = useState(false);
  if (!a.offered && !a.kept) return null;
  const go = (f: () => Promise<Archive>, said: string) => { if (busy.current) return; busy.current = true; setWait(true); f().then(x => { set(x); setAsk(null); show(said); }).catch(e => show(e.message, true)).finally(() => { busy.current = false; setWait(false); }); };
  const saved = $t('app.chat.screens.Mood.saved', 'Saved'), gone = $t('app.chat.screens.Mood.old_deleted', 'Your old Moods are deleted');
  const put = (on: boolean, all = false) => go(() => call<Archive>('PUT', '/me/moods/archive/setting', { on, delete: all }), all ? gone : saved);
  const name = $t('app.chat.screens.Mood.keep_old', 'Keep my old Moods');
  return <><Text style={[ct.small, { fontWeight: '700', marginTop: S.lg, marginBottom: S.sm }]} accessibilityRole="header">{$t('app.chat.screens.OldMoods.title', 'Old Moods')}</Text>
    <CCard style={{ paddingVertical: vsp(4) }}>
      {a.offered ? <><Row title={name} sub={$t('app.chat.screens.Mood.keep_old_sub', 'Only you can see them')}><CToggle label={name} value={a.on} onChange={x => (x ? put(true) : a.kept ? setAsk('stop') : put(false))} /></Row>
        <Text style={[ct.small, { paddingVertical: S.sm }]}>{$t('app.chat.screens.Mood.keep_old_how', 'Your Moods still disappear for everyone else. While this is on, yours also go to your Archive. Moods that are already gone can’t come back.')}</Text>
        <Row title={$t('app.chat.screens.Mood.open_old', 'Open my old Moods')} sub={a.full ? $t('app.chat.screens.OldMoods.full', 'Your old Moods are full') : `${a.kept} ${$t('app.chat.screens.Mood.kept', 'kept')}`} last={!a.kept} onPress={() => navigation.navigate('OldMoods')}><ChatIcon name="lock" size={20} color={CC.inkSoft} fill="transparent" /></Row></>
        : <Text style={[ct.small, { paddingVertical: S.sm }]}>{$t('app.chat.screens.Mood.old_closed', 'Old Moods can’t be opened right now. Yours are not deleted.')}</Text>}
      {a.kept ? <Row title={`${$t('app.chat.screens.Mood.delete_old', 'Delete all old Moods')} (${a.kept})`} last onPress={() => setAsk('all')}><ChatIcon name="trash" size={20} color={isDark('chat') ? '#FFB4A3' : '#B3261E'} fill="transparent" /></Row> : null}
    </CCard>
    <Sheet open={!!ask} onClose={() => { if (!busy.current) setAsk(null); }}><Text style={[ct.h3, { fontSize: vfs(19) }]} accessibilityRole="header">{ask === 'stop' ? $t('app.chat.screens.Mood.stop_keeping', 'Stop keeping old Moods?') : $t('app.chat.screens.Mood.delete_old_ask', 'Delete all your old Moods?')}</Text>
      <Text style={[ct.small, { fontSize: vfs(15), lineHeight: 22 }]}>{ask === 'stop' ? `${$t('app.chat.screens.Mood.stop_sub', 'New ones will no longer be kept. In your archive now:')} ${a.kept}.` : $t('app.chat.screens.Mood.delete_old_sub', 'They are removed from our server with their photos and videos. You can’t get them back.')}</Text>
      {ask === 'stop' ? <CBtn disabled={wait} title={`${$t('app.chat.screens.Mood.stop_keep', 'Stop, and keep these')} ${a.kept}`} onPress={() => put(false)} /> : null}
      <RedBtn icon="trash" disabled={wait} title={wait ? $t('app.chat.screens.Mood.deleting', 'Deleting…') : `${ask === 'stop' ? $t('app.chat.screens.Mood.stop_delete', 'Stop, and delete all') : $t('app.chat.screens.Mood.delete_all', 'Delete all')} ${a.kept}`} onPress={() => (ask === 'stop' ? put(false, true) : go(() => call<Archive>('DELETE', '/me/moods/archive'), gone))} />
      <CBtn kind="ghost" disabled={wait} title={$t('app.chat.screens.Mood.cancel', 'Cancel')} onPress={() => setAsk(null)} /></Sheet></>;
}
export function MoodSettings({ navigation }: any) {
  const [r, setRules] = useState<MoodRules | null>(null); const [err, setErr] = useState(false); const [pick, setPick] = useState<'audience' | 'react' | 'reply' | 'hours' | null>(null);
  const [ask, setAsk] = useState(false); const busy = useRef(false); const [wait, setWait] = useState(false); const { toast, show } = useCToast();
  const load = useCallback(() => { setErr(false); if (online()) loadMoodRules().then(setRules).catch(() => setErr(true)); }, []); useEffect(load, [load]);
  useEffect(() => navigation.addListener?.('focus', load), [navigation, load]);      // back from Old Moods: how many are kept may have changed
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const title = $t("app.chat.screens.Mood.mood_settings", "Mood settings");
  if (!r) return <CScreen><CHeader title={title} />{err ? <Note icon="globe" title={$t("app.chat.screens.Mood.settings_didn_t_load", "Your settings didn’t load")} text={$t("app.chat.screens.Mood.check_your_connection", "Check your connection and try again.")} btn={$t("app.chat.screens.Mood.try_again", "Try again")} onPress={load} /> : <Text style={ct.small}>{$t("app.chat.screens.Mood.loading", "Loading…")}</Text>}</CScreen>;
  const m = r.mood;
  const save = (p: Partial<MoodChoices>) => { if (busy.current) return; busy.current = true; setPick(null);      // what is shown is always what is saved
    patchHush<any>({ mood: p }).then(x => { setRules({ ...r, mood: x.settings.mood }); show($t("app.chat.screens.Mood.saved", "Saved")); }).catch(e => show(e.message, true)).finally(() => { busy.current = false; }); };
  const whoName = (w: string) => w === 'friends' ? $t("app.chat.screens.Mood.my_squad", "My Squad") : w === 'nobody' ? $t("app.chat.screens.Mood.nobody", "Nobody") : $t("app.chat.screens.Mood.everyone_who_sees_it", "Everyone who sees it");
  const pill = (s: string) => <View style={{ backgroundColor: CC.tealSoft, borderRadius: 12, paddingHorizontal: vsp(12), paddingVertical: vsp(8), maxWidth: '60%' }}><Text style={{ color: CC.ink, fontWeight: '700', textAlign: 'center' }} numberOfLines={2}>{s}</Text></View>;
  const hours = Math.min(m.hours || r.maxHours, r.maxHours);
  const opts: [string | number, string][] = pick === 'audience' ? ['friends', 'close', ...(r.moodCircle ? ['selected'] : []), 'public'].map(a => [a, audienceName(a)]) : pick === 'hours' ? endChoices(r.maxHours, hours).map(h => [h, hoursText(h)]) : ['everyone', 'friends', 'nobody'].map(a => [a, whoName(a)]);
  const names = { audience: $t("app.chat.screens.Mood.new_moods_are_for", "New Moods are for"), react: $t("app.chat.screens.Mood.who_can_react", "Who can react"), reply: $t("app.chat.screens.Mood.who_can_reply", "Who can reply"), hours: $t("app.chat.screens.Mood.moods_end_after", "Moods end after") };
  const head = (s: string) => <Text style={[ct.small, { fontWeight: '700', marginTop: S.lg, marginBottom: S.sm }]} accessibilityRole="header">{s}</Text>;
  const delAll = () => { if (busy.current) return; busy.current = true; setWait(true);
    call<any>('DELETE', '/me/moods').then(() => { show($t("app.chat.screens.Mood.your_moods_are_deleted", "Your Moods are deleted")); return chat.loadStatuses().catch(() => {}); }).catch(e => show(e.message, true)).finally(() => { busy.current = false; setWait(false); setAsk(false); }); };
  return <View style={{ flex: 1 }}><CScreen><CHeader title={title} /><MoodInsightsCard />
    {!r.post ? <CCard><Text style={ct.small}>{$t("app.chat.screens.Mood.you_can_t_post", "You can’t post Moods right now.")}</Text></CCard> : null}
    {head($t("app.chat.screens.Mood.who_can_see", "Who can see"))}
    <CCard style={{ paddingVertical: vsp(4) }}>
      <Row title={names.audience} onPress={() => setPick('audience')} last={!r.moodGlow && !r.moodCity}>{pill(audienceName(m.audience))}</Row>
      {r.moodGlow || m.glow ? <Row title={$t("app.chat.screens.Mood.also_show_in_glow", "Also show in Glow")} sub={$t("app.chat.screens.Mood.only_moods_for_everyone", "Only Moods for everyone")} last={!r.moodCity}><CToggle label={$t("app.chat.screens.Mood.also_show_in_glow", "Also show in Glow")} value={m.glow} onChange={x => save({ glow: x })} /></Row> : null}
      {r.moodCity || m.city ? <Row title={$t("app.chat.screens.Mood.show_my_city", "Show my city")} sub={r.city ? `${r.city}. ${$t("app.chat.screens.Mood.never_your_exact_place", "Never your exact place")}` : $t("app.chat.screens.Mood.add_your_city", "Add your city to your profile first")} last><CToggle label={$t("app.chat.screens.Mood.show_my_city", "Show my city")} value={m.city} onChange={x => save({ city: x })} /></Row> : null}
    </CCard>
    {head($t("app.chat.screens.Mood.views_and_replies", "Views and replies"))}
    <CCard style={{ paddingVertical: vsp(4) }}>
      <Row title={$t("app.chat.screens.Mood.tell_others", "Tell others I viewed their Mood")} sub={$t("app.chat.screens.Mood.off_you_don_t_see", "Off: you don’t see who viewed yours")}><CToggle label={$t("app.chat.screens.Mood.tell_others", "Tell others I viewed their Mood")} value={m.seen} onChange={x => save({ seen: x })} /></Row>
      {r.reactions ? <Row title={names.react} onPress={() => setPick('react')}>{pill(whoName(m.react))}</Row> : null}
      {r.replies ? <Row title={names.reply} onPress={() => setPick('reply')} last>{pill(whoName(m.reply))}</Row> : null}
    </CCard>
    {head($t("app.chat.screens.Mood.your_moods", "Your Moods"))}
    <CCard style={{ paddingVertical: vsp(4) }}>
      <Row title={$t("app.chat.screens.Mood.let_me_post_moods", "Let me post Moods")}><CToggle label={$t("app.chat.screens.Mood.let_me_post_moods", "Let me post Moods")} value={m.post} onChange={x => save({ post: x })} /></Row>
      <Row title={names.hours} onPress={() => setPick('hours')}>{pill(hoursText(hours))}</Row>
      <Row title={$t("app.chat.screens.Mood.delete_my_current_moods", "Delete my current Moods")} last onPress={() => setAsk(true)}><ChatIcon name="trash" size={20} color={isDark('chat') ? '#FFB4A3' : '#B3261E'} fill="transparent" /></Row>
    </CCard>
    {r.archive ? <KeepOld a={r.archive} set={x => setRules(o => o && { ...o, archive: x })} navigation={navigation} show={show} /> : null}</CScreen>
    <Sheet open={!!pick} onClose={() => setPick(null)}>{pick ? <><Text style={[ct.h3, { fontSize: vfs(19) }]} accessibilityRole="header">{names[pick]}</Text>
      <ScrollView style={{ flexShrink: 1 }}>{opts.map(([k, n]) => { const on = (pick === 'hours' ? hours : m[pick]) === k;
        return <Pressable key={k} accessibilityRole="radio" accessibilityState={{ checked: on }} onPress={() => save({ [pick]: k } as any)} style={{ minHeight: 48, flexDirection: 'row', alignItems: 'center' }}><Text style={{ flex: 1, color: CC.ink, fontSize: vfs(16), fontWeight: on ? '700' : '500' }}>{n}</Text>{on ? <ChatIcon name="check" size={20} color={CC.ink} /> : null}</Pressable>; })}</ScrollView></> : null}</Sheet>
    <Sheet open={ask} onClose={() => { if (!busy.current) setAsk(false); }}><Text style={[ct.h3, { fontSize: vfs(19) }]} accessibilityRole="header">{$t("app.chat.screens.Mood.delete_all_your_moods", "Delete all your current Moods?")}</Text>
      <Text style={[ct.small, { fontSize: vfs(15), lineHeight: 22 }]}>{$t("app.chat.screens.Mood.they_disappear_for_everyone", "They disappear for everyone, with their views and reactions. You can’t get them back.")}</Text>
      <RedBtn icon="trash" disabled={wait} title={wait ? $t("app.chat.screens.Mood.deleting", "Deleting…") : $t("app.chat.screens.Mood.delete_moods", "Delete Moods")} onPress={delAll} /><CBtn kind="ghost" disabled={wait} title={$t("app.chat.screens.Mood.keep_them", "Keep them")} onPress={() => setAsk(false)} /></Sheet>
    {toast}</View>;
}

/** L1794: a Mood/Blink plays on black: light clock and icons. */
function StatusViewBody(p: any) { return <><LightStatusBar /><StatusViewInner {...p} /></>; }
export const StatusView = withParams(StatusViewBody, ['id'], 'Update');

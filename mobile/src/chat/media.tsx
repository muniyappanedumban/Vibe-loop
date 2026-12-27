// Hush photos & videos: picker (gallery + camera), inline chat bubble, and a fullscreen viewer.
// Files go through the resumable upload + offline outbox (chat.send / chat.postStatus with a file).
import { topEdge } from '../lib/topEdge';
import { useOneSound } from '../lib/oneSound';
import { vfs, vsp } from '../theme/tokens';
import { MovingOver } from '../components/MovingPhoto';
import { useStyles } from '../theme/useStyles';
import { picture } from '../lib/picture';
import { clipSource, showUrl } from '../lib/showUrl';
import { t as $t } from '../lib/config';
import { MoModal, reduceMotion, useMotion } from '../lib/motion';
import { useConfig } from '../lib/config';
import { DUR } from '../theme/motionTokens';
import React, { useState } from 'react';
import { View, Text, Pressable, Image, Modal, StyleSheet, ActivityIndicator, PanResponder, useWindowDimensions, Animated } from 'react-native';
import { Icon } from '../components/Icon';
import { useVideoPlayer, VideoView } from 'expo-video';
import { VideoControls } from '../components/VideoControls';
import { OpenInPlayer } from '../components/OpenInPlayer';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { ChatIcon } from './ChatIcon';
import { CC } from './theme';
import { useCovered } from '../components/VaultGate';
import { ensurePlaybackMode, startsMuted, useFlickMuted } from '../lib/sound';
import { SpeakerBtn } from '../components/SpeakerBtn';
import { trimOf, correct, nextLook } from '../lib/trim';
import { usePlayerSwitches } from '../lib/playerSwitches';
import { untouched } from '../lib/travel';
import { LensOverlay } from '../components/Lens'; import { LookPic } from '../components/TrueLook';
import { Look360 } from '../components/Look360';
import { EditedMedia } from '../components/EditedMedia';
import { MediaViewer as SharedViewer, useViewerOn } from '../components/MediaViewer';

// The picker lives in lib/media (one picker for the whole app); re-exported here for existing Hush callers.
export { MAX_VIDEO_SEC, pickMedia } from '../lib/media';
export type { PickedMedia } from '../lib/media';

export const absUrl = (u?: string | null) => showUrl(u) ?? '';   // for showing only

export const isMediaAtt = (att?: { kind?: string; mime?: string } | null) => !!att && (att.kind === 'image' || att.kind === 'video' || /^(image|video)\//.test(att.mime ?? ''));
export const mediaKind = (att: { kind?: string; mime?: string }) => (att.kind === 'video' || (att.mime ?? '').startsWith('video/') ? 'video' : 'image');

function InlineVideo({ uri, h, onError }: { uri: string; h: number; onError?: () => void }) {
  const err = React.useRef(onError); err.current = onError;
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = true; p.muted = true; try { p.bufferOptions = { preferredForwardBufferDuration: 3 }; } catch {} });  // first frame only; plays fullscreen on tap
  React.useEffect(() => { let sub: any; try { sub = player.addListener('statusChange', (e: any) => { if (e?.status === 'error') err.current?.(); }); if (player.status === 'error') err.current?.(); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player]);
  return <VideoView player={player} style={{ width: '100%', height: h }} contentFit="cover" nativeControls={false} />;
}

/** A round video message: one tap plays it here with sound, the next stops it. */
export function RoundVideo({ att, onBroken }: { att: { url: string | null; durationSec?: number }; onBroken?: () => Promise<unknown> | void }) {
  const D = 190, uri = absUrl(att.url); const [on, setOn] = useState(false), [bad, setBad] = useState(false); const back = React.useRef(onBroken); back.current = onBroken;
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = false; p.muted = false; }); useOneSound(player);   // one sound app-wide, stops behind other screens
  const [muted, setMuted] = useFlickMuted(); React.useEffect(() => { try { player.muted = muted; } catch {} }, [player, muted]);
  React.useEffect(() => { setBad(false); setOn(false); const subs: any[] = []; try { subs.push(player.addListener('playToEnd', () => { setOn(false); try { player.currentTime = 0; } catch {} }), player.addListener('statusChange', (e: any) => { if (e?.status === 'error') setBad(true); })); } catch {} return () => { subs.forEach(s => { try { s.remove(); } catch {} }); }; }, [player]);
  const tap = async () => {
    if (bad) { await back.current?.(); setBad(false); return; }
    if (on) { try { player.pause(); } catch {} setOn(false); return; }
    await ensurePlaybackMode(); safePlay(player); setOn(true);
  };
  return <View style={{ width: D, height: D }}><Pressable onPress={tap} accessibilityRole="button" accessibilityLabel={bad ? $t('app.chat.media.round_again', 'Couldn’t load. Tap to try again') : on ? $t('app.chat.media.round_stop', 'Stop the video message') : $t('app.chat.media.round_play', 'Play the video message')}
    style={{ width: D, height: D, borderRadius: D / 2, overflow: 'hidden', borderWidth: 3, borderColor: CC.teal, backgroundColor: '#14161c', alignItems: 'center', justifyContent: 'center' }}>
    {uri && !bad ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><VideoView player={player} style={StyleSheet.absoluteFill} contentFit="cover" nativeControls={false} /></View> : null}
    {bad ? <Text style={{ color: '#fff', fontWeight: '700', textAlign: 'center', paddingHorizontal: vsp(20) }}>{$t('app.chat.media.round_again', 'Couldn’t load. Tap to try again')}</Text> : on ? null : <View style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: 'rgba(0,0,0,.5)', alignItems: 'center', justifyContent: 'center' }}><Icon name="play" size={22} color="#fff" /></View>}
    {att.durationSec && !on ? <Text style={{ position: 'absolute', bottom: 14, color: '#fff', fontSize: vfs(13), fontWeight: '700', backgroundColor: 'rgba(0,0,0,.5)', borderRadius: 8, overflow: 'hidden', paddingHorizontal: vsp(7), paddingVertical: vsp(2) }}>{fmtDur(att.durationSec)}</Text> : null}
  </Pressable>{on && !bad ? <SpeakerBtn muted={muted} onPress={() => setMuted(!muted)} style={{ position: 'absolute', right: -4, bottom: -4 }} /> : null}</View>;
}

/** Inline photo/video in a chat bubble. Pending (outbox) items show the local file with an upload overlay. */
export function ChatMediaBubble({ att, caption, me, pending, progress, failed, onOpen, hold, onLoad, onBroken, round }: { round?: boolean; onBroken?: () => Promise<unknown> | void; att: { url: string | null; kind?: string; mime?: string; durationSec?: number; size?: number; poster?: string | null }; caption?: string; me: boolean; pending?: boolean; progress?: number; failed?: string; onOpen: () => void; hold?: boolean; onLoad?: () => void }) {
  const st = useStyles(make_st, 'chat.media.st');
  const uri = absUrl(att.url); const kind = mediaKind(att); const h = 220; const [bad, setBad] = useState(false); const tried = React.useRef(false);
  React.useEffect(() => { setBad(false); }, [uri]);   // a fresh link: try again
  const broke = () => { if (pending) return; if (tried.current || !onBroken) return setBad(true); tried.current = true; Promise.resolve(onBroken()).catch(() => {}).finally(() => setBad(true)); };
  const again = () => { setBad(false); tried.current = false; };
  if (hold && !pending) return (  // Hush auto-download off for this network: nothing is fetched until the user taps
    <View style={{ width: 230 }}>
      <Pressable onPress={onLoad} accessibilityRole="button" accessibilityLabel={`Load ${kind === 'video' ? 'video' : 'photo'}`} style={[st.frame, { height: 120, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,.08)' }]}>
        <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.ink }}>{$t("app.chat.media.tap_to_load", "Tap to load")} {kind === 'video' ? 'video' : 'photo'}</Text>
        {att.size ? <Text style={{ fontSize: vfs(11), color: me ? 'rgba(255,255,255,.8)' : CC.inkSoft, marginTop: 4 }}>{(att.size / 1048576).toFixed(1)} {$t("app.chat.media.mb", "MB")}</Text> : null}
      </Pressable>
      {caption ? <Text style={{ marginTop: 6, color: me ? '#fff' : CC.ink, fontWeight: '600' }}>{caption}</Text> : null}
    </View>
  );
  return (
    <View style={{ width: round ? 112 : 230 }}>
      <Pressable onPress={pending ? undefined : bad ? again : onOpen} accessibilityRole="button" accessibilityLabel={bad ? 'Couldn’t load. Tap to try again' : round ? $t("app.chat.media.open_selfie", "Open selfie reaction") : kind === 'video' ? $t('app.chat.media.play_video', 'Play video') : $t('app.chat.media.open_photo', 'Open photo')} style={round ? [st.frame, { width: 112, height: 112, borderRadius: 56 }] : st.frame}>
        {!uri ? null : bad ? <View style={[st.center, { padding: vsp(14) }]}><Text style={st.pendT}>{$t("app.chat.media.this", "This")} {kind === 'video' ? 'video' : 'photo'} {$t("app.chat.media.couldn_t_be_loaded_it_may_still_be_in_a_", "couldn’t be loaded. It may still be in a safety check, or removed. Tap to try again.")}</Text></View> : kind === 'image' ? <Image source={{ uri: picture(uri, 220) }} resizeMethod="resize" onError={broke} style={{ width: '100%', height: h }} resizeMode="cover" /> : (att.poster ? <Image source={{ uri: absUrl(att.poster)! }} style={{ width: '100%', height: h }} resizeMode="cover" accessibilityIgnoresInvertColors /> : <InlineVideo uri={uri} h={h} onError={broke} />)}
        {kind === 'video' && !pending && !bad ? <View style={st.center}><View style={st.play}><Icon name="play" size={22} color="#fff" /></View></View> : null}
        {kind === 'image' && !pending && !bad ? <MovingOver uri={uri} h={h} /> : null}
        {kind === 'video' && att.durationSec ? <View style={st.badge}><Text style={st.badgeT}>{fmtDur(att.durationSec)}</Text></View> : null}
        {pending ? <View style={[st.center, { backgroundColor: 'rgba(0,0,0,.35)' }]}>{failed ? <Text style={st.pendT}>{$t("app.chat.media.not_sent", "Not sent")}</Text> : <><ActivityIndicator color="#fff" /><Text style={st.pendT}>{progress ? `Uploading ${Math.round(progress * 100)}%` : 'Waiting to send…'}</Text></>}</View> : null}
      </Pressable>
      {caption ? <Text style={{ marginTop: 6, color: me ? '#fff' : CC.ink, fontWeight: '600' }}>{caption}</Text> : null}
    </View>
  );
}
/** web: play() returns a promise that rejects with "play() interrupted" when the element is paused/unmounted first — swallow it. */
const safePlay = (p: any) => { try { const r = p.play(); (r as any)?.catch?.(() => {}); } catch { /* ignore */ } };
const fmtDur = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`;

type ViewMedia = { uri: string; kind: 'image' | 'video'; caption?: string; edit?: { trimStart?: number; trimEnd?: number; speed?: number } | null; photoEdit?: any };
function FullVideo({ uri, edit, cap, hush, onClose }: { hush: boolean; onClose: () => void; uri: string; edit?: ViewMedia['edit']; cap?: boolean }) {
  const ins = useSafeAreaInsets();
  const tr = trimOf(edit);
  const sw = usePlayerSwitches();      // R184 item 3: presentation switches (app-enforced)
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = !tr; p.playbackRate = edit?.speed || 1; p.muted = startsMuted(sw.soundOnDefault); if (tr?.a) p.currentTime = tr.a; }); useOneSound(player);   // one sound app-wide, stops behind other screens
  React.useEffect(() => { let on = true; ensurePlaybackMode().then(() => on && safePlay(player)); return () => { on = false; }; }, [player]);
  // the author's trim holds here too: seeking past it or looping goes back to the trimmed start
  React.useEffect(() => {
    if (!tr) return; let h: any, sub: any;
    const look = () => { let t = 0; try { t = player.currentTime; const c = correct(tr, t); if (c != null) { player.currentTime = c; t = c; } } catch {} h = setTimeout(look, nextLook(tr, t, edit?.speed)); };
    look(); try { sub = player.addListener('playToEnd', () => { try { player.currentTime = tr.a; safePlay(player); } catch {} }); } catch {}
    return () => { clearTimeout(h); try { sub?.remove(); } catch {} };
  }, [player, tr?.a, tr?.b, edit?.speed]);
  return <View style={StyleSheet.absoluteFill}><View style={StyleSheet.absoluteFill} accessible accessibilityRole="image" accessibilityLabel={$t('app.components.MediaViewer.video', 'Video')}><VideoView player={player} style={StyleSheet.absoluteFill} contentFit="contain" nativeControls={false} /></View><VideoControls player={player} trim={tr} speed={edit?.speed || 1} speeds={sw.speedChip} bottom={ins.bottom + (cap ? 100 : 12)} />{tr || edit?.speed ? null : <OpenInPlayer uri={uri} hush={hush} before={onClose} at={() => player.currentTime} style={{ position: 'absolute', left: 16, top: ins.top + 44, minHeight: 44, borderRadius: 22 }} />}</View>;   // the app's own buttons (owner, 15 Dec)
}
/** Pinch to zoom (1×–4×), drag while zoomed, double tap toggles 2× — core PanResponder, no extra native module. */
export function ZoomImage({ uri, edit }: { uri: string; edit?: any }) {
  const { width: W } = useWindowDimensions();
  const [t, setT] = useState({ k: 1, x: 0, y: 0 }); const g = React.useRef({ d0: 0, k0: 1, x0: 0, y0: 0, tap: 0 }); const cur = React.useRef(t); cur.current = t;
  const dist = (e: any) => { const [a, b] = e.nativeEvent.touches; return Math.hypot(a.pageX - b.pageX, a.pageY - b.pageY); };
  const pr = React.useMemo(() => PanResponder.create({
    onPanResponderTerminationRequest: () => cur.current.k <= 1.02 && g.current.d0 === 0,      // zoomed in or mid-pinch: the picture keeps the touch (viewerSwipeDown can't take it)
    onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true,
    onPanResponderGrant: e => { const n = Date.now(); if (n - g.current.tap < 280 && e.nativeEvent.touches.length < 2) setT(c => c.k > 1 ? { k: 1, x: 0, y: 0 } : { ...c, k: 2 }); g.current.tap = n; g.current.d0 = 0; g.current.k0 = cur.current.k; g.current.x0 = cur.current.x; g.current.y0 = cur.current.y; },
    onPanResponderMove: (e, s) => {
      if (e.nativeEvent.touches.length >= 2) { const d = dist(e); if (!g.current.d0) g.current.d0 = d; else setT(c => ({ ...c, k: Math.max(1, Math.min(4, g.current.k0 * d / g.current.d0)) })); }
      else setT(c => c.k > 1 ? { ...c, x: g.current.x0 + s.dx, y: g.current.y0 + s.dy } : c);
    },
    onPanResponderRelease: () => setT(c => c.k <= 1.02 ? { k: 1, x: 0, y: 0 } : c),
  }), []);
  return <View style={StyleSheet.absoluteFill} {...pr.panHandlers}><View accessible accessibilityLabel={$t("app.chat.media.photo_pinch_to_zoom", "Photo, pinch to zoom")} style={[StyleSheet.absoluteFill, { justifyContent: 'center', transform: [{ translateX: t.x }, { translateY: t.y }, { scale: t.k }] }]}>
    {edit ? <EditedMedia uri={uri} edit={edit} width={W} /> : <Image source={{ uri }} resizeMode="contain" style={StyleSheet.absoluteFill} />}</View></View>;
}
/** Fullscreen viewer for a photo or video (tap ✕ or back to close). */
/** features.viewerSwipeDown (OFF): pull the picture down to close the viewer. One finger, mostly downwards, past a quarter of the screen.
 *  With the motion place hush.r72_hush_media_private_media_viewer_swipe_down on (and Reduce Motion off) it shrinks away; otherwise it just closes.
 *  The close button stays, so nobody needs the gesture. */
function SwipeDown({ onClose, children }: { onClose: () => void; children: React.ReactNode }) {
  const on = useConfig(c => (c.cfg.features as any).viewerSwipeDown === true); const moves = useMotion('hush.r72_hush_media_private_media_viewer_swipe_down');
  const { height } = useWindowDimensions(); const dy = React.useRef(new Animated.Value(0)).current;
  const back = () => { if (reduceMotion()) dy.setValue(0); else Animated.spring(dy, { toValue: 0, useNativeDriver: true }).start(); };      // Less motion: back in place at once
  const pan = React.useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (e, g) => on && e.nativeEvent.touches.length <= 1 && g.dy > 12 && Math.abs(g.dy) > 2 * Math.abs(g.dx),
    onPanResponderMove: (_, g) => dy.setValue(Math.max(0, g.dy)),
    onPanResponderRelease: (_, g) => {
      if (g.dy > height / 4) { if (moves) Animated.timing(dy, { toValue: height, duration: DUR.micro, useNativeDriver: true }).start(() => { dy.setValue(0); onClose(); }); else { dy.setValue(0); onClose(); } }
      else back();
    },
    onPanResponderTerminate: back,
  }), [on, moves, height, onClose, dy]);
  const scale = dy.interpolate({ inputRange: [0, height], outputRange: [1, 0.6], extrapolate: 'clamp' });
  return <Animated.View {...(on ? pan.panHandlers : {})} style={{ flex: 1, backgroundColor: '#000', transform: on ? [{ translateY: dy }, { scale }] : [] }}>{children}</Animated.View>;
}
export function MediaViewer({ media, onClose, theme = 'hush' }: { media: ViewMedia | null; onClose: () => void; theme?: 'hush' | 'glow' }) {
  const st = useStyles(make_st, 'chat.media.st');
  const covered = useCovered(); const shared = useViewerOn();
  // #685: with the admin's mediaViewer switch on, chat uses the app's one viewer (rotate, pinch, double tap). Off = the simple viewer below.
  // Hush media closes when the app leaves the screen, and never shows over a cover.
  if (shared) return <SharedViewer onClose={onClose} source={media && !covered ? { items: [{ key: media.uri, kind: media.kind, uri: absUrl(media.uri), caption: media.caption, edit: media.edit, photoEdit: media.photoEdit }], currentKey: media.uri, set: media.uri, theme, closeOnBackground: theme === 'hush' } : null} />;
  return (
    <MoModal visible={!!media && !covered} transparent={false} animationType="fade" onRequestClose={onClose} statusBarTranslucent>
      <SwipeDown onClose={onClose}>
        {media ? (media.kind === 'image' ? <ZoomImage uri={absUrl(media.uri)} edit={media.photoEdit} /> : <FullVideo uri={absUrl(media.uri)} edit={media.edit} cap={!!media.caption} hush={theme === 'hush'} onClose={onClose} />) : null}
        {media && untouched(media.photoEdit, media.edit) ? <Look360 uri={absUrl(media.uri)} kind={media.kind} side={theme} style={{ bottom: media.caption ? 110 : 40 }} /> : null}
        {media?.caption ? <View style={st.cap}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(16) }}>{media.caption}</Text></View> : null}
        {media ? <Text accessibilityRole="header" style={{ position: 'absolute', top: topEdge(52), alignSelf: 'center', color: '#fff', fontWeight: '700', fontSize: vfs(16) }}>{media.kind === 'video' ? $t('app.components.MediaViewer.video', 'Video') : $t('app.components.MediaViewer.photo', 'Photo')}</Text> : null}
        <Pressable onPress={onClose} style={st.close} accessibilityLabel={$t("app.chat.media.close_viewer", "Close viewer")} accessibilityRole="button"><ChatIcon name="close" size={22} color="#fff" /></Pressable>
      </SwipeDown>
    </MoModal>
  );
}
/** Small hook: `open(...)` + `<viewer />` element to drop in any screen. */
export function useMediaViewer(theme: 'hush' | 'glow' = 'hush') {
  const [media, setMedia] = useState<ViewMedia | null>(null);
  return { open: setMedia, isOpen: !!media, viewer: <MediaViewer media={media} theme={theme} onClose={() => setMedia(null)} /> };
}

/** Autoplaying full-bleed video for Mood viewing (loops; sound as last chosen, with the speaker in the corner). */
export function MoodVideo({ uri, h }: { uri: string; h: number }) {
  const player = useVideoPlayer(clipSource(absUrl(uri)), p => { p.loop = true; }); useOneSound(player);   // one sound app-wide, stops behind other screens
  React.useEffect(() => { let on = true; ensurePlaybackMode().then(() => on && safePlay(player)); return () => { on = false; }; }, [player]);
  const [muted, setMuted] = useFlickMuted(); React.useEffect(() => { try { player.muted = muted; } catch {} }, [player, muted]);
  return <View style={{ width: '100%', height: h }}><VideoView player={player} style={{ width: '100%', height: h, borderRadius: 22 }} contentFit="contain" nativeControls={false} /><SpeakerBtn muted={muted} onPress={() => setMuted(!muted)} style={{ position: 'absolute', right: 8, top: 8 }} /></View>;
}
export function MoodThumb({ uri, kind, lens }: { uri: string; kind: 'image' | 'video'; lens?: string }) {
  const st = useStyles(make_st, 'chat.media.st');
  if (kind === 'image') return <><LookPic lens={lens} source={{ uri: absUrl(uri) }} style={StyleSheet.absoluteFill} resizeMode="cover" />{lens ? <LensOverlay lens={lens} live={false} /> : null}</>;
  // call budget (vibeloop6/7): a tile never starts a video download; the Mood opens it. The server sends no poster yet, so a plain tile with play.
  return <View style={[StyleSheet.absoluteFill, { backgroundColor: 'rgba(0,0,0,.35)' }]}><View style={st.center}><View style={st.play}><Icon name="play" size={18} color="#fff" /></View></View></View>;
}

const make_st = () => StyleSheet.create({
  frame: { width: '100%', height: 220, borderRadius: 16, overflow: 'hidden', backgroundColor: '#0B1F24' },
  center: { position: "absolute", left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center', gap: 6 },
  play: { width: 52, height: 52, borderRadius: 26, backgroundColor: 'rgba(0,0,0,.55)', alignItems: 'center', justifyContent: 'center' },
  badge: { position: 'absolute', right: 8, bottom: 8, backgroundColor: 'rgba(0,0,0,.6)', borderRadius: 8, paddingHorizontal: vsp(6), paddingVertical: vsp(2) }, badgeT: { color: '#fff', fontSize: vfs(11), fontWeight: '700' },
  pendT: { color: '#fff', fontWeight: '700', fontSize: vfs(12), textAlign: 'center', paddingHorizontal: vsp(10) },
  close: { position: 'absolute', top: topEdge(44), right: 16, width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(255,255,255,.18)', alignItems: 'center', justifyContent: 'center' },
  cap: { position: 'absolute', left: 16, right: 16, bottom: 40, backgroundColor: 'rgba(0,0,0,.5)', borderRadius: 12, padding: vsp(12) },
});

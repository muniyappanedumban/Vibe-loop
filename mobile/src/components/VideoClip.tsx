// Plays a posted/recorded clip with its non-destructive edit: trim window, speed and timed captions (Auto Words style).
// The original file is never modified — the edit is metadata applied at playback (PRD: non-destructive edits).
import { ClipCover, useVideoWait, VideoWait } from './VideoWait';
import { ahead, capAt, drawAgain, goOnAt, running, type Spot } from '../lib/clipShow';
import { DubSound, useDub } from '../ideas/dub';
import { useOneSound, useScreenFocused } from '../lib/oneSound';
import { vfs, vsp } from '../theme/tokens';
import { noGreen } from '../theme/skylineTheme';
import type { Place } from '../lib/nearScreen';
import { liveSheet } from '../theme/liveSheet';
import { clipSource } from '../lib/showUrl';
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, Pressable, AppState, ViewStyle, Animated, PanResponder, Platform } from 'react-native';
import { flickFit, pinchScale, type FlickFit } from '../lib/flickFit';
import { SpeakerBtn, SpeakerIcon, speakerWord } from './SpeakerBtn';
import { Icon } from './Icon';
import { useFlickMuted, ensurePlaybackMode } from '../lib/sound';
import { oneVoice } from '../lib/smallRules';
import { useVideoPlayer, VideoView } from 'expo-video';
import { OpenInPlayer } from './OpenInPlayer';
import { usePlaying } from '../lib/playingNow';
import { LensOverlay } from './Lens';
import { LookBox, useLook } from './TrueLook';
import { SlowZoom } from './SlowZoom';
import { lensFx } from '../lib/lensFx';
import { SeekBar } from './SeekBar';
import { PlaySample, SeekLink } from '../lib/seek';
import { trimOf, correct, nextLook, ownEdit, pastEnd } from '../lib/trim';
import { useStream, useQuality } from '../lib/stream';
import { useWatchTune } from '../lib/soundNative';
import { useConfig, useSwitch, shownLang, t as $t } from '../lib/config';
import { call } from '../lib/api';
import { mmss } from '../lib/captionTrack';
import { trackLine } from '../lib/captionTrack';
import { ClipControls, SideVolume } from './ClipControls';
import { untouched } from '../lib/travel';
import { Look360 } from './Look360';
import { FlickParts } from './FlickParts';
import { Mo } from '../lib/motionKit';
import { reduceMotion, useMotion } from '../lib/motion';
import { usePlayerSwitches } from '../lib/playerSwitches';
import { endOf, isMoving, type Moving } from '../lib/movingWords';
import { MovingWords } from './MovingWords';
import { watchedTo } from '../handy/live/seen';

export type Caption = { text: string; align: 'left' | 'center' | 'right'; at: number; style: 'pop' | 'clean' | 'neon' | Moving; until?: number; alt?: string; /** px from the bottom, where words cover the lower part (video ads) */ up?: number };
export type VideoEdit = { trimStart: number; trimEnd: number; speed: number; captions: Caption[]; coverAt?: number; /** R171 video tools (render-time, features.videoTools) */ bright?: number; contrast?: number; saturation?: number; rotate?: 0 | 90 | 180 | 270; quality?: 'auto' | 'hd' | 'sd'; own?: { trimStart: number; trimEnd: number }; denoise?: boolean; loudness?: 'off' | 'auto'; voice?: 'deep' | 'high' | 'robot' | 'echo'; /** clear sound and picture (components/CleanVideo) */ noise?: 'off' | 'less' | 'least'; eq?: number[]; picture?: number; /** percent of the sound as filmed; 0 = posted without sound (features.postVolume) */ volume?: number };  // denoise/loudness: R71 area 12 (server applies only while features.mediaHelpers is ON)  // coverAt: #366 cover frame (source s)

export function CaptionView({ c, sec, until }: { c: Caption; /** where the video is, and when this caption is over: a moving caption needs both */ sec?: number; until?: number }) {
  const moves = useSwitch('captionStyles');      // OFF: a caption saved with a moving style reads like a plain one
  if (moves && isMoving(c.style) && sec !== undefined && until !== undefined) return <View pointerEvents="none" accessible accessibilityLabel={c.text} style={[s.capWrap, { alignItems: c.align === 'left' ? 'flex-start' : c.align === 'right' ? 'flex-end' : 'center' }]}>
    <MovingWords key={c.at} text={c.text} kind={c.style} at={c.at} until={until} sec={sec} />{c.alt ? <Text style={[s.altT, { textAlign: c.align }]}>{c.alt}</Text> : null}</View>;
  const box = c.style === 'pop' ? [s.pop, { backgroundColor: noGreen('#2FB67C') }] : c.style === 'neon' ? s.neon : s.clean;
  const txt = c.style === 'pop' ? s.popT : c.style === 'neon' ? s.neonT : s.cleanT;
  return <View style={[s.capWrap, c.up ? { bottom: c.up } : null, { alignItems: c.align === 'left' ? 'flex-start' : c.align === 'right' ? 'flex-end' : 'center' }]}><View style={box}><Text style={[txt, { textAlign: c.align }]}>{c.text}</Text>{c.alt ? <Text style={[s.altT, { textAlign: c.align }]}>{c.alt}</Text> : null}</View></View>;
}

// muted: fixed mute (feed cards, previews). sound: use the remembered Flick sound setting and show the speaker button.
// localSound: feed cards — muted until the viewer taps the speaker; unmuting one clip mutes every other feed clip (one voice at a time).
// once: a one-time link (Zap): no HLS lookup, no playback statistics. onReady: first frame, once per clip. onError: the clip can't be loaded.
// seek: play/pause and a seek bar inside the trim, never on a `once` clip (a Zap can't be wound back). seekBottom: its distance from the bottom. ctlTop: top of the speaker button (64 without it).
// frame: where the picture sits when the viewer can turn it (set from the first render: Android can only turn a textureView, and the kind can't change later).
// active: false pauses the clip (off-screen pages), so two clips never play sound together.
// poster: the video's cover picture, on the screen until the first frame is there. keepPlace: when the page comes back from behind another one, the video goes on where it was.
const voice = oneVoice();
function useLocalVoice(on: boolean) {
  const me = React.useRef(Symbol('clip')).current; const [, bump] = useState(0);
  useEffect(() => { if (!on) return; return voice.join(me, () => bump(x => x + 1)); }, [on, me]);
  return [voice.muted(me), (unmute: boolean) => voice.set(me, unmute), () => voice.take(me)] as const;
}

/** Opening a post from the feed: the card behind it must go quiet. */
export const silenceFeed = voice.silence;

/** Where the card around a clip is (feeds set it): a clip far off the screen holds no player and downloads nothing. */
export const ClipPlace = React.createContext<Place>('here');
export function VideoClip(props: Parameters<typeof Clip>[0]) {
  const at = React.useContext(ClipPlace); const focused = useScreenFocused();   // owner 20 Dec: a clip behind another screen kept playing
  const spot = React.useRef<Spot | null>(null); if (at === 'far') spot.current = null;      // scrolled away: it starts anew, as always
  if (at === 'far' || !focused) return <View style={{ width: '100%', height: props.h ?? 420, backgroundColor: '#000', overflow: 'hidden' }}>{props.poster && at !== 'far' ? <ClipCover uri={props.poster} fit={props.fit} whole={!props.flick && props.fit !== 'contain'} /> : null}</View>;
  return <Clip {...props} spot={props.keepPlace ? spot : undefined} active={(props.active ?? true) && at === 'here'} />;
}
function Clip({ poster, keepPlace: _keep, spot, flick, uri, edit, lens, city, side, player: host, h = 420, autoPlay: autoPlayAsked = true, muted: fixedMuted = true, sound = false, ownSpeaker = true, localSound = false, low: lowAsked = false, active = true, once = false, fit = 'cover', seek = false, seekBottom, ctlTop, ctlLeft, sideTop, sideBar = true, frame, onReady, onError, onEnd, onLength, resumeId, resumeNow, bleed, paged }: { /** one of several in a row that slides sideways (a post with more than one video): drawn in the page so it slides with it, and a finger on it reaches the row (owner 29 Dec: the swipe did not work on videos) */ paged?: boolean; /** the cover picture (uploads.posterOf) */ poster?: string | null; /** go on at the same second after another page was in front (never for a one-time video) */ keepPlace?: boolean; /** only from VideoClip */ spot?: { current: Spot | null }; /** owner 21 Dec, Videos looks: the picture always fills the screen, no bands, no Fit button */ bleed?: boolean; /** the clip's real length in seconds, once known (Stories run as long as their video) */ onLength?: (sec: number) => void; /** the Videos page: the volume stands alone at this height on the left; the small buttons sit in one row under the title */ sideTop?: number; /** room for the bar above it */ sideBar?: boolean; /** item 30: a Drop's id; a long video offers to carry on where I stopped (features.library) */ resumeNow?: boolean; resumeId?: string; /** R72 slice 3: the Flicks page's player parts (FlickParts); onTap = the page's own tap */ flick?: { onTap: () => void; paused?: boolean; plain?: boolean; /** the buttons are away: only the picture */ clean?: boolean }; /** the clip plays once and then says so (ads) */ onEnd?: () => void; side?: 'glow' | 'hush'; frame?: ViewStyle; seek?: boolean; seekBottom?: number; ctlTop?: number; /** the sound and quality buttons on the left (Videos: the right side has the rail) */ ctlLeft?: number; once?: boolean; fit?: 'cover' | 'contain'; onReady?: () => void; onError?: (m: string) => void; uri: string; edit?: VideoEdit | null; lens?: string | null; city?: string | null; h?: number; autoPlay?: boolean; muted?: boolean; sound?: boolean; /** false: the page draws the speaker itself (RailSpeaker); the sound still follows the person's choice */ ownSpeaker?: boolean; localSound?: boolean; /** a video among other things on a page: its speaker sits in the bottom right corner (always so with localSound) */ low?: boolean; active?: boolean; /** offers the app's player (OpenInPlayer); hush: a private video. A trimmed or decorated video stays here, where its edit is shown */ player?: { title?: string; post?: string; hush?: boolean; list?: any[]; before?: () => void; style?: any } }) {
  // L1801: a wide video in a tall feed box was cropped to its middle. In a feed card (not a Flick, not a fixed frame) a landscape video fits whole.
  const [wide, setWide] = useState(false);
  const [prefMuted, setPrefMuted] = useFlickMuted(); const stopAtEnd = useConfig(c => (c.cfg.features as any).flicksWatchAgain === true) && !!flick; const karaoke = useMotion('glow.r72_flicks_video_caption_line_karaoke');   // only then is the caption wrapped (off: the tree as before)
  const [localMuted, setLocal, takeVoice] = useLocalVoice(localSound); const feedMemo = useConfig(c => (c.cfg.features as any).vidFeedSound === true);      // vl5: a feed card follows the last sound tap
  const [onceMuted, setOnceMuted] = useState(once && !sound && fixedMuted);   // a Zap starts with sound and never changes the Flicks preference; a shop banner (once, muted) starts without
  const low = lowAsked || localSound; const [tapped, setTapped] = useState(false); useEffect(() => { setTapped(false); }, [uri]);
  const sw = usePlayerSwitches();      // R184 item 3: the playerAutoplay switch folds into autoPlay (app-enforced)
  const autoPlay = tapped || (autoPlayAsked && (sw.autoplay || once));      // a video that doesn't start by itself has a play button (it stood still for good before); a one-time video always plays, its time is running
  const vol = edit?.volume ?? 100; const dubUrl = useDub(d => d.by[uri] ?? null); const wantsMute = vol === 0 || (once ? onceMuted : sound ? prefMuted : localSound ? localMuted : fixedMuted); const muted = vol === 0 || wantsMute || !!dubUrl;      // ideas26 #5: another voice plays instead of the video's own sound
  const toggle = () => once ? setOnceMuted(!wantsMute) : sound ? setPrefMuted(!wantsMute) : setLocal(wantsMute);
  const [front, setFg] = useState(AppState.currentState !== 'background');
  useEffect(() => { const sub = AppState.addEventListener('change', st => setFg(st === 'active')); return () => sub.remove(); }, []);
  const [paused, setPaused] = useState(false);   // only the seek bar sets it
  const hostOn = usePlaying(s => s.playing && s.q.at >= 0) && !muted; const fg = front && !hostOn;      // the app's player is heard: a video with sound under it waits
  const wants = autoPlay && active && fg; const playing = wants && !paused && !flick?.paused;
  useEffect(() => { if (feedMemo && localSound && playing && voice.wants()) takeVoice(); }, [feedMemo, localSound, playing]);
  const pausedNow = React.useRef(paused); pausedNow.current = paused; const speedNow = React.useRef(1); speedNow.current = edit?.speed || 1;
  const link = React.useRef(new SeekLink()); const sample = React.useRef<PlaySample | null>(null);
  const pauseBy = (p: boolean) => { sample.current?.pause(p); setPaused(p); }; const seekBy = (at: number) => { sample.current?.seeked(Date.now()); link.current.asked(at, Date.now()); };
  useEffect(() => { link.current.reset(); setWide(false); }, [uri]);   // L1801: a recycled card forgets the last clip's shape
  useEffect(() => { sample.current?.pause(false); }, [uri, active]);
  useEffect(() => { setPaused(false); }, [uri, active]);   // another clip, or coming back to this one, starts as it always did
  const [late, setLate] = useState(false); useEffect(() => { setLate(false); }, [uri, edit?.trimStart]);   // a moment past the end: the Drop plays as its author left it
  if (late) edit = ownEdit(edit);
  const e: VideoEdit = { trimStart: 0, trimEnd: 0, speed: 1, ...(edit ?? {}), captions: Array.isArray(edit?.captions) ? edit!.captions : [] };   // render worker writes partial edit {render:'queued'}
  const tr = trimOf(e);
  const stream = useStream(once ? '' : uri); const src = once ? uri : stream.src; const [quality, setQuality] = useQuality();
  const goTo = React.useRef<number | null>(once ? null : goOnAt(spot?.current, uri)); const wentOn = React.useRef(goTo.current !== null).current;   // back from another page: the second it was at
  const watched = active && autoPlay; const ran = React.useRef(false);
  const source = React.useMemo(() => clipSource(uri), [uri]);   // asked for once: with a renewed sign-in the same private video was loaded again and began from its start
  const player = useVideoPlayer(source, p => { p.loop = !tr && !onEnd && !stopAtEnd; p.muted = muted; p.playbackRate = e.speed || 1; if (!once) p.bufferOptions = ahead(watched, false, Platform.OS === 'ios'); const from = goTo.current ?? e.trimStart; if (from) p.currentTime = from; if (playing) p.play(); }); useOneSound(player);   // one sound app-wide, stops behind other screens
  useEffect(() => { let sub: any; try { sub = player.addListener('videoTrackChange', (ev: any) => { const z = ev?.videoTrack?.size; setWide(!!z && z.width > z.height * 1.05); if (z) setDims({ width: z.width, height: z.height }); }); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player]);
  const fitOn = useConfig(c => (c.cfg.features as any).flickFit === true) && !!flick;
  const [dims, setDims] = useState<{ width: number; height: number } | null>(null); const [choice, setChoice] = useState<FlickFit | null>(null);
  useEffect(() => { setChoice(null); setDims(null); }, [uri]);
  const zoom = React.useRef(new Animated.Value(1)).current; const d0 = React.useRef(0);
  const pinch = React.useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: e => fitOn && e.nativeEvent.touches.length === 2, onMoveShouldSetPanResponder: e => fitOn && e.nativeEvent.touches.length === 2,
    onPanResponderGrant: e => { const t = e.nativeEvent.touches; d0.current = t.length === 2 ? Math.hypot(t[0].pageX - t[1].pageX, t[0].pageY - t[1].pageY) : 0; },
    onPanResponderMove: e => { const t = e.nativeEvent.touches; if (t.length === 2) zoom.setValue(pinchScale(d0.current, Math.hypot(t[0].pageX - t[1].pageX, t[0].pageY - t[1].pageY))); },
    onPanResponderRelease: () => { if (reduceMotion()) zoom.setValue(1); else Animated.spring(zoom, { toValue: 1, useNativeDriver: true }).start(); }, onPanResponderTerminate: () => zoom.setValue(1),      // Less motion: back to size at once
  }), [fitOn, zoom]);
  const shownFit = bleed ? 'cover' : fitOn ? flickFit(true, dims, choice) : fit === 'cover' && wide && !flick && !frame ? 'contain' : fit;
  // Switch to the HLS stream (or another rung) once known, keeping the play position.
  useEffect(() => { if (once || (src === uri && !stream.renditions.length)) return; try { const now = goTo.current ?? player.currentTime ?? 0; const at = seek ? link.current.switching(now, Date.now()) : now; player.replace(clipSource(src)); player.currentTime = at; if (playing) player.play(); else player.pause(); } catch {} }, [src]);   // replace() starts by itself on the web
  // With the bar: the place is set again once the new source can play (set right after replace() it can be lost).
  useEffect(() => { if (!seek) return; let sub: any; try { sub = player.addListener('statusChange', (ev: any) => { if (ev?.status !== 'readyToPlay') return; const at = link.current.ready(player.duration, player.currentTime, Date.now(), speedNow.current); if (at !== null) try { player.currentTime = at; } catch {} }); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player, seek]);
  const cb = React.useRef({ onReady, onError, ready: false }); cb.current.onReady = onReady; cb.current.onError = onError;
  useEffect(() => { cb.current.ready = false; if (!cb.current.onError) return; let sub: any; try { sub = player.addListener('statusChange', (ev: any) => { if (ev?.status === 'error') cb.current.onError?.(ev.error?.message ?? 'Could not play this video'); }); if (player.status === 'error') cb.current.onError('Could not play this video'); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player]);
  const lenCb = React.useRef(onLength); lenCb.current = onLength;
  useEffect(() => { if (!lenCb.current) return; let sub: any; const tell = () => { try { const d = player.duration; if (d > 0) lenCb.current?.(d); } catch {} }; try { sub = player.addListener('statusChange', (ev: any) => { if (ev?.status === 'readyToPlay') tell(); }); tell(); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player]);
  const wait = useVideoWait(player, uri, (!!flick || localSound) && !once, playing);      // pages with their own loading and error words keep them
  const again = () => { wait.tell('again'); try { player.replace(clipSource(src)); if (playing) player.play(); } catch { wait.tell('error'); } };
  useWatchTune(player, playing && !muted && !once);   // the person's equaliser and volume (soundWatch, OFF)
  const extra = useConfig(c => (c.cfg.features as any).videoControls === true) && seek && !once;   // start again and volume, OFF until the admin turns it on
  const barOn = useConfig(c => (c.cfg.features as any).videoControls === true);
  const speedChip = useConfig(c => { const f = c.cfg.features as any; return f.flicksSpeedChip === true && !(flick?.plain && f.flicksMoreSheet === true); }); const rowAt = speedChip ? 72 : 16;      // Videos: speed, size and Fit stand in one row, none on another
  const [t, setT] = useState(goTo.current ?? (e.trimStart || 0)); const drawn = React.useRef({ t, caps: e.captions, bar: false }); drawn.current.caps = e.captions; drawn.current.bar = seek && !once;
  useEffect(() => { if (!once) try { player.bufferOptions = ahead(watched, ran.current, Platform.OS === 'ios'); } catch { /* released */ } }, [player, watched]);   // the video being watched gets the line, its neighbours only what a start needs
  // Back from another page: a player that lost the place while loading (a browser has none before its <video> is there) is set to it as soon as it can play.
  useEffect(() => { if (goTo.current === null) return; let sub: any; const jump = (ev?: { status?: string }) => { try { if ((ev?.status ?? player.status) !== 'readyToPlay' || goTo.current === null) return; const to = goTo.current, d = player.duration; goTo.current = null; if (Math.abs((player.currentTime ?? 0) - to) > 0.5 && !(d > 0 && to > d - 0.5)) player.currentTime = to; } catch { /* released */ } };
    try { sub = player.addListener('statusChange', jump); } catch {} jump(); return () => { try { sub?.remove(); } catch {} }; }, [player]);
  const libOn = useConfig(c => (c.cfg.features as any).library === true) && !!resumeId && !once; const [resumeAt, setResumeAt] = useState<number | null>(null);
  useEffect(() => { setResumeAt(null); if (!libOn || wentOn) return; call<any>('GET', `/me/library/resume/${resumeId}`).then(r => setResumeAt(typeof r?.at === 'number' ? r.at : null)).catch(() => {}); }, [resumeId, libOn]);
  // Opened from "Continue watching": it goes to the place by itself, as soon as the video can play (the event says so: the web player changes its own status only after telling). If that fails, the button stays.
  useEffect(() => { if (!resumeNow || !resumeAt) return; let sub: any; const jump = (e?: { status?: string }) => { try { if ((e?.status ?? player.status) !== 'readyToPlay') return;  player.currentTime = resumeAt; setResumeAt(null); } catch { /* released */ } };
    try { sub = player.addListener('statusChange', jump); } catch {} jump(); return () => { try { sub?.remove(); } catch {} }; }, [resumeNow, resumeAt, player]);
  useEffect(() => { if (!libOn) return; const save = () => { try { const d = player.duration, at = player.currentTime; if (d >= 60 && at > 0) call('PUT', `/me/library/resume/${resumeId}`, { at, dur: d }).catch(() => {}); } catch { /* released */ } };
    const iv = setInterval(save, 15000); return () => { clearInterval(iv); save(); }; }, [resumeId, libOn, player]);
  const soft = !!useLook(lens) || !!paged;   // a recoloured video is drawn in the page, not behind it (Android)
  const tracksOn = useConfig(c => (c.cfg.features as any).captionTracks === true); const myLang = useConfig(c => shownLang(c.cfg));
  const track = tracksOn && myLang !== 'en' ? (edit as any)?.captionTracks?.[myLang] : null;
  // Web: expo-video's play() inside the setup runs before the <video> element mounts (no-op) → start it after mount.
  // Also the single place that applies mute changes and pauses on scroll-away / app background (no audio overlap or leak).
  useEffect(() => {
    try { player.muted = muted; } catch {}
    if (!muted) ensurePlaybackMode();
    if (!playing) { try { player.pause(); } catch {} return; }
    // Play only once the clip is ready: play() before that showed a frozen first frame or nothing (round D fix).
    let sub: any; const go = () => { try { player.muted = muted; player.play(); } catch {} };
    const h = setTimeout(() => { try { if (player.status === 'readyToPlay' || player.status == null) go(); else sub = player.addListener('statusChange', (ev: any) => { if ((ev?.status ?? ev) === 'readyToPlay') { sub?.remove(); sub = null; go(); } }); } catch { go(); } }, 50);
    return () => { clearTimeout(h); try { sub?.remove(); } catch {} };
  }, [player, playing, muted, late]);
  useEffect(() => { if (edit?.volume == null) return; try { player.volume = Math.min(1, vol / 100); } catch {} }, [player, vol]);   // until the file itself carries it; louder than filmed is heard once it is posted
  useEffect(() => () => { try { player.pause(); } catch {} }, [player]);
  // #381 playback quality (Flicks only, aggregate): time from play request to first frame, and how often it stalled.
  useEffect(() => {
    if (!sound || !wants || once) return;   // not `playing`: a pause by the viewer is not a new start
    const s1 = new PlaySample(Date.now(), pausedNow.current); sample.current = s1;
    const subs: any[] = [];
    try {
      subs.push(player.addListener('playingChange', (ev: any) => { if (ev?.isPlaying ?? ev) s1.playing(Date.now()); }));
      subs.push(player.addListener('statusChange', (ev: any) => { if ((ev?.status ?? ev) === 'loading') s1.loading(Date.now()); }));
    } catch {}
    return () => { subs.forEach(x => { try { x.remove(); } catch {} }); if (sample.current === s1) sample.current = null; const got = s1.result(); if (got) { try { require('../lib/telemetry').trackPlayback(got.started, got.stalls); } catch {} } };
  }, [player, wants, sound]);
  useEffect(() => {
    try { player.loop = !tr && !onEnd && !stopAtEnd; } catch {}   // the native loop restarts at 0, outside the trim
    let h: any, was = -1, runs = 0; ran.current = false; const look = () => { let ct = 0; try { if (pastEnd(edit, player.duration)) { setLate(true); player.currentTime = ownEdit(edit)?.trimStart || 0; return; } ct = player.currentTime ?? 0; const c = correct(tr, ct); if (c != null) { player.currentTime = c; ct = c; } } catch {}
      if (!ran.current && was >= 0) { runs = running(was, ct) ? runs + 1 : 0; if (runs > 1) { ran.current = true; wait.tell('frame'); if (!once) try { player.bufferOptions = ahead(true, true, Platform.OS === 'ios'); } catch { /* released */ } } }   // it runs: the cover goes, also on a phone that never tells of its first frame
      was = ct; if (spot && goTo.current === null && ct > 0) spot.current = { uri, at: ct };
      if (goTo.current === null) { try { watchedTo(uri, ct, player.duration); } catch { /* released */ } }
      const d = drawn.current; if (drawAgain(d.caps, d.t, ct, d.bar)) { d.t = ct; setT(ct); } h = setTimeout(look, nextLook(tr, ct, e.speed)); };
    look(); return () => clearTimeout(h);
  }, [player, e.trimStart, e.trimEnd, e.speed, stopAtEnd]);
  useEffect(() => { if (!tr) return; let sub: any; try { sub = player.addListener('playToEnd', () => { try { player.currentTime = tr.a; if (playing) player.play(); } catch {} }); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player, playing, e.trimStart, e.trimEnd]);
  const endCb = React.useRef(onEnd); endCb.current = onEnd;
  useEffect(() => { if (!endCb.current) return; let sub: any; try { sub = player.addListener('playToEnd', () => endCb.current?.()); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player]);
  useEffect(() => { player.playbackRate = e.speed || 1; }, [e.speed]);
  const cap0 = capAt(e.captions, t);   // L1101: a hook caption ends at until
  const cap = cap0 && track ? trackLine(track, cap0) : cap0;   // L1636: the viewer's language first, the original under it
  return (
    <View style={{ width: '100%', height: h, backgroundColor: '#000', overflow: 'hidden' }}>
      <Animated.View {...(fitOn ? pinch.panHandlers : null)} pointerEvents={paged ? 'none' : 'auto'} style={[StyleSheet.absoluteFill, fitOn ? { transform: [{ scale: zoom }] } : null]}><SlowZoom on={!!lensFx(lens).zoom}><LookBox lens={lens}><VideoView player={player} style={frame ?? s.fill} surfaceType={frame || soft ? 'textureView' : 'surfaceView'} contentFit={shownFit} nativeControls={false} onFirstFrameRender={() => { wait.tell('frame'); if (!cb.current.ready) { cb.current.ready = true; cb.current.onReady?.(); } }} /></LookBox></SlowZoom></Animated.View>
      {poster && !wait.shown ? <ClipCover uri={poster} fit={shownFit} whole={fit === 'cover' && !flick && !frame} /> : null}
      {fitOn && !bleed && !flick?.clean ? <Pressable onPress={() => setChoice(shownFit === 'cover' ? 'contain' : 'cover')} accessibilityRole="button" accessibilityLabel={shownFit === 'cover' ? $t('app.components.VideoClip.show_whole', 'Show the whole video') : $t('app.components.VideoClip.fill_screen', 'Fill the screen')} hitSlop={8} style={[s.fitBtn, !!flick && ctlTop != null && { left: rowAt + (stream.renditions.length ? 72 : 0), bottom: 'auto', top: ctlTop, height: 36, justifyContent: 'center' }]}><Text style={s.fitTxt}>{shownFit === 'cover' ? $t('app.components.VideoClip.fit', 'Fit') : $t('app.components.VideoClip.fill', 'Fill')}</Text></Pressable> : null}
      <LensOverlay lens={lens} city={city} live={false} video />
      {dubUrl && active ? <DubSound key={dubUrl} url={dubUrl} video={player} playing={playing} muted={wantsMute} /> : null}
      {!autoPlay && active ? <Pressable onPress={() => setTapped(true)} accessibilityRole="button" accessibilityLabel={$t('app.components.VideoClip.play', 'Play the video')} style={[StyleSheet.absoluteFill, s.tap]}><View style={s.tapI}><Icon name="play" size={28} color="#fff" /></View></Pressable> : null}
      {resumeAt ? <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} accessibilityRole="button" onPress={() => { try { player.currentTime = resumeAt; } catch { /* not ready */ } setResumeAt(null); }} style={s.resume}><Text style={s.resumeT}>{$t('app.components.VideoClip.resume', 'Carry on from {at}').replace('{at}', mmss(resumeAt))}</Text></Pressable> : null}
      {seek && !once ? <SeekBar key={uri} player={player} t={t} trim={tr} paused={paused} onPaused={pauseBy} onSeek={seekBy} bottom={seekBottom} /> : null}
      {extra ? <ClipControls player={player} muted={wantsMute} top={(ctlTop ?? 64) + (stream.renditions.length ? 88 : 44)} onReplay={() => { const at = tr?.a ?? 0; seekBy(at); try { player.currentTime = at; } catch {} pauseBy(false); }} /> : null}
      {host && !flick?.clean && !once && active && untouched(edit, lens) ? <OpenInPlayer uri={uri} {...host} at={() => player.currentTime} style={[{ position: 'absolute', left: 14, top: (ctlTop ?? 64) }, host.style]} /> : null}
      {cap ? (sound && karaoke ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><Mo motionKey="glow.r72_flicks_video_caption_line_karaoke" now trigger={cap.at} key={cap.at} style={StyleSheet.absoluteFill}><CaptionView c={cap} sec={t} until={endOf(cap, e.captions)} /></Mo></View> : <CaptionView c={cap} sec={t} until={endOf(cap, e.captions)} />) : null}
      {flick ? <FlickParts player={player} uri={uri} baseSpeed={e.speed || 1} trimmed={!!tr} chipStyle={ctlTop != null ? { right: 'auto', left: 16, top: ctlTop, height: 36, borderRadius: 18, minWidth: 48 } : undefined} onTap={flick.onTap} plain={flick.plain} clean={flick.clean} /> : null}
      {/* above the tap layer and the name and text of the Videos page: Try again must take the tap */}
      <VideoWait seen={wait.seen} onAgain={again} up={flick ? h * 0.3 : 0} />
      {once || flick?.clean || !active || !untouched(edit, lens) ? null : <Look360 uri={uri} kind="video" side={side} player={player} style={seek ? { bottom: (seekBottom ?? 60) + 60 } : flick && ctlTop != null ? { bottom: 'auto', right: 'auto', left: 16, top: ctlTop + 88 } : sound ? { bottom: undefined, top: 150 } : null} />}
      {sound && (ownSpeaker || (!!flick && !bleed)) && !flick?.clean && stream.renditions.length ? <Pressable onPress={() => { const opts = ['auto', ...stream.renditions]; setQuality(opts[(opts.indexOf(quality) + 1) % opts.length]); }} hitSlop={12} accessibilityRole="button"
        accessibilityLabel={`Video quality: ${quality === 'auto' ? 'automatic' : quality}. Tap to change`} style={[s.snd, { top: ctlTop == null ? 108 : ctlTop + 44, width: undefined, paddingHorizontal: vsp(10) }, ctlLeft != null && { left: ctlLeft, right: undefined }, !!flick && ctlTop != null && { top: ctlTop, left: rowAt, right: 'auto', minWidth: 64, paddingHorizontal: 4 }]}>
        <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{quality === 'auto' ? 'Auto' : quality}</Text></Pressable> : null}
      {sideTop != null ? <SideVolume player={player} muted={wantsMute} onMute={toggle} most={Math.min(1, vol / 100)} bar={barOn && sideBar && !flick?.clean} style={{ left: 16, top: sideTop }} />   /* owner 21 Dec: the speaker stays visible in the clean picture too; only the volume bar hides */ : ((sound && ownSpeaker) || localSound) && vol ? /* posted without sound: nothing to turn on */ <SpeakerBtn muted={wantsMute} onPress={toggle} style={[s.spk, low && !seek && ctlTop == null ? { bottom: 10 } : { top: (ctlTop ?? (low ? 14 : 64)) - 4 }, ctlLeft != null && { left: ctlLeft - 4, right: undefined }]}>
        <Ev motionKey="glow.mute_toggle" kind="pop" when={sound && !once && !seek} trigger={wantsMute}><SpeakerIcon muted={wantsMute} /></Ev></SpeakerBtn> : null}
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  fill: { position: 'absolute', left: 0, top: 0, width: '100%', height: '100%' },
  fitBtn: { position: 'absolute', left: 14, bottom: 150, paddingHorizontal: vsp(12), paddingVertical: vsp(6), borderRadius: 999, backgroundColor: 'rgba(0,0,0,0.45)' }, fitTxt: { color: '#fff', fontWeight: '700', fontSize: vfs(13) },   // a browser's <video> keeps its own size unless it is given one
  spk: { position: 'absolute', right: 10 }, tap: { alignItems: 'center', justifyContent: 'center' }, tapI: { width: 60, height: 60, borderRadius: 30, paddingLeft: 3, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.55)' },
  snd: { position: 'absolute', right: 14, top: 64, width: 36, height: 36, borderRadius: 18, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' },
  capWrap: { position: 'absolute', left: 16, right: 16, bottom: 70 }, resume: { position: 'absolute', top: 16, alignSelf: 'center', backgroundColor: 'rgba(0,0,0,0.6)', paddingHorizontal: vsp(14), paddingVertical: vsp(8), borderRadius: 18 }, resumeT: { color: '#fff', fontWeight: '700', fontSize: vfs(14) }, altT: { color: 'rgba(255,255,255,0.8)', fontWeight: '500', fontSize: vfs(13), marginTop: 2 },
  pop: { backgroundColor: '#2FB67C', paddingHorizontal: vsp(12), paddingVertical: vsp(6), borderRadius: 10, transform: [{ rotate: '-2deg' }] }, popT: { color: '#0E1838', fontWeight: '700', fontSize: vfs(20) },
  clean: { backgroundColor: 'rgba(0,0,0,0.55)', paddingHorizontal: vsp(12), paddingVertical: vsp(6), borderRadius: 8 }, cleanT: { color: '#fff', fontWeight: '700', fontSize: vfs(17) },
  neon: { paddingHorizontal: vsp(8) }, neonT: { color: '#fff', fontWeight: '700', fontSize: vfs(22), textShadowColor: '#FF3D9A', textShadowRadius: 12 },
}));

/** Sound on or off among the buttons at the side of the Videos page: one choice, kept for the next video. */
export function RailSpeaker({ style, size = 26, word }: { style?: any; size?: number; /** the look of the word under it, as the other side buttons have */ word?: any }) {
  const [muted, set] = useFlickMuted();
  return <Pressable onPress={() => set(!muted)} hitSlop={6} accessibilityRole="button" accessibilityLabel={speakerWord(muted)} style={{ alignItems: 'center', gap: 4 }}>
    <View style={style}><SpeakerIcon muted={muted} size={size} /></View>
    {word ? <Text style={word}>{muted ? $t('app.components.VideoClip.sound_is_off', 'Sound off') : $t('app.components.VideoClip.sound_is_on', 'Sound on')}</Text> : null}</Pressable>;
}

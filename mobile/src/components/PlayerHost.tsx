// The media player everywhere (lib/playingNow holds the queue; owner approved 15 Dec): the whole page, and the small bar while other pages are used.
// One expo-video player for both, so the sound never breaks between them. Sound choices are SoundControls', captions and sizes are lib/stream's.
import { claimSound, releaseSound } from '../lib/soundOwner';
import { useFlickMuted } from '../lib/sound';
import { SpeakerBtn } from './SpeakerBtn';
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Linking, PanResponder, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import NetInfo from '@react-native-community/netinfo';
import { useVideoPlayer, VideoAirPlayButton, VideoView } from 'expo-video';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { mediaUri } from '../lib/mediaUri';
import { PostChapters } from './PostChapters';
import { has, keepSpeed, useVideoMore, VideoExtras } from './VideoMore';
import { useLightSignal } from '../lib/lowSignal';
import { isVideoUrl } from '../lib/uploads';
import { flash } from '../lib/flash';
import { clipSource } from '../lib/showUrl';
import { holdQuiet, inCall, onCallsOver, openRoute, useRoute } from '../lib/guard';
import { lowBatteryNow } from '../lib/lowBattery';
import { MoModal } from '../lib/motion';
import { useSession } from '../lib/api';
import { clock, SPEEDS } from '../lib/playerState';
import { can, useHeadset, useWatchTune } from '../lib/soundNative';
import { useSound } from '../lib/soundPrefs';
import { useQuality, useStream } from '../lib/stream';
import * as P from '../lib/playing';
import { tvPause } from '../lib/tv';
import { close, keep, placeNow, play, playerCfg, usePlayerCfg, usePlaying } from '../lib/playingNow';
import { Btn, Chip } from './UI';
import { Icon } from './Icon';
import { SaveMedia } from './SaveMedia';
import { TvList, TvRemote, tvFits, useOnTv } from './OnTv';
import { SeekBar } from './SeekBar';
import { SoundControls } from './SoundControls';
import { Level, Pill, Round, Touch } from './VideoControls';
import { liveSheet } from '../theme/liveSheet';
import { C, S, T } from '../theme/tokens';

const K = 'app.components.PlayerHost.';
/** Files another app hands over ("Open with LoopVib"). Only for a signed-in person who has the part. */
export function openOutside(url: string | null | undefined): boolean {
  const it = P.fromOutside(url); if (!it || !useSession.getState().token) return false;
  if (playerCfg()?.openWith && play(it)) return true;
  flash($t(K + 'not_here', 'Playing files from your phone is not available right now.'), 'err'); return false;
}

export function PlayerHost() {
  const c = usePlayerCfg(); const it = usePlaying(s => P.now(s.q)); const token = useSession(s => s.token);
  useEffect(() => {
    if (Platform.OS === 'web' || !token) return;
    Linking.getInitialURL().then(u => { if (u && u !== opened) { opened = u; openOutside(u); } }).catch(() => {});
    const l = Linking.addEventListener('url', e => { openOutside(e.url); }); return () => l.remove();
  }, [token]);
  useEffect(() => { if (it && (!c || !token)) close(); }, [!c, !token]);      // switched off, or signed out: nothing goes on
  return c && it ? <Playing c={c} it={it} /> : null;
}
let opened: string | null = null;
let afterCall: (() => void) | null = null; onCallsOver(() => afterCall?.());      // one listener for the app's life: guard keeps every one it is given

function Playing({ c, it }: { c: P.PlayerCfg; it: P.Item }) {
  const { q, open, playing, stop, prefs } = usePlaying(); const set = usePlaying.setState; const safe = useSafeAreaInsets();
  const [picked, pick] = useQuality(); const [wifi, setWifi] = useState(true); const vm = useVideoMore(it.hush ? undefined : it.post); const weak = useLightSignal(), low = useConfig(s => lowBatteryNow(s.cfg)) || weak || (!!vm?.dataSaver && has(vm, 'vidDataSaver') && !wifi);      // vl5 vidDataSaver: smallest picture on mobile data
  useEffect(() => NetInfo.addEventListener(n => setWifi(n.type !== 'cellular')), []);
  const { src: url, renditions } = useStream(it.uri, (q, all) => P.sizeFor(q, all, { maxHeight: c.limits.maxHeight, wifiHd: prefs.wifiHd, wifi, low }));
  const [t, setT] = useState(0); const [len, setLen] = useState(0); const [bad, setBad] = useState(false); const [speed, setSpeed] = useState(1); const [muted, setMuted] = useFlickMuted();   // one remembered sound choice for every player
  const [sheet, setSheet] = useState<null | 'sound' | 'more' | 'save' | 'tv'>(null); const [tint, setTint] = useState<P.TintKey>('none'); const [locked, setLocked] = useState(false); const [shade, setShade] = useState(0); const [bars, setBars] = useState(true); const [fill, setFill] = useState(false);
  const view = useRef<any>(null); const at = useRef({ key: it.key, t: 0, len: 0 });
  const bg = c.background && prefs.background && !it.hush, pip = c.window && prefs.window && it.kind === 'video' && !it.hush; const [vol, setVol] = useState(1); const [callVol, setCallVol] = useState<number | null>(null);
  const player = useVideoPlayer(source(it, url, bg), p => { p.timeUpdateEventInterval = 0.5; p.preservesPitch = true; });
  const keepNow = () => { const a = at.current; if (a.t && !it.hush) keep(a.key, a.t, a.len); };

  // another video, or another size of the same one: its kept place (or where we are)
  useEffect(() => {
    const same = at.current.key === it.key && at.current.t > 0; const from = same ? at.current.t : usePlaying.getState().from ?? (it.hush ? 0 : placeNow(it.key)); set({ from: null });
    if (!same) { setBad(false); setSpeed(1); } at.current = { key: it.key, t: from, len: same ? at.current.len : 0 }; setT(from);
    try { if (from) player.currentTime = from; } catch {}
  }, [player, it.key]);
  useEffect(() => {
    let settle: any; const subs = [
      player.addListener('statusChange', (e: any) => { if (e.status === 'readyToPlay') { const d = player.duration || 0; at.current.len = d; setLen(d); setBad(false); } if (e.status === 'error') setBad(true); }),
      player.addListener('timeUpdate', (e: any) => { at.current.t = e.currentTime; setT(e.currentTime); const d = player.duration || 0; if (d && d !== at.current.len) { at.current.len = d; setLen(d); } if (P.due(usePlaying.getState().stop, Date.now())) set({ playing: false, stop: null }); }),
      player.addListener('playingChange', (e: any) => { clearTimeout(settle); settle = setTimeout(() => { try { if (player.status === 'readyToPlay' && player.playing !== usePlaying.getState().playing) set({ playing: player.playing }); } catch {} }, 500); }),      // the lock screen and headset buttons. Not at once: between the small and the large picture it stops for a moment
      player.addListener('playToEnd', () => { const s = usePlaying.getState(); if (!it.hush) keep(it.key, at.current.len, at.current.len); if (s.stop !== 'end' && s.prefs.autoNext && P.hasNext(s.q)) set({ q: P.next(s.q), playing: true }); else set({ playing: false, stop: null }); }),
    ];
    return () => { clearTimeout(settle); subs.forEach(x => { try { x.remove(); } catch {} }); };
  }, [player]);
  useEffect(() => { try { player.staysActiveInBackground = bg; player.showNowPlayingNotification = bg; } catch {} }, [player, bg]);
  useEffect(() => { try { player.muted = muted; player.playbackRate = speed; } catch {} }, [player, muted, speed]);
  useEffect(() => { if (vm?.speed && has(vm, 'vidSpeedMemo')) setSpeed(vm.speed); }, [vm]);      // vl5 vidSpeedMemo
  useEffect(() => { if (!muted || !has(vm, 'vidMuteCaps')) return; const h = setTimeout(() => { try { if (!player.subtitleTrack && player.availableSubtitleTracks?.length) player.subtitleTrack = player.availableSubtitleTracks[0]; } catch {} }, 800); return () => clearTimeout(h); }, [player, muted, vm, len]);      // vl5 vidMuteCaps
  useEffect(() => {
    if (playing && !P.mayPlay(c, prefs, inCall())) { set({ playing: false }); return; }
    try { player.audioMixingMode = inCall() ? 'mixWithOthers' : 'auto'; if (playing) player.play(); else player.pause(); } catch {}
    if (!playing) keepNow();
  }, [player, playing]);
  // one sound at a time (lib/oneSound): heard here = the other players pause; another one is heard = this one pauses. Its own rule for the background stays: it may go on there.
  useEffect(() => { if (!playing || muted) return; const me = { stop: () => set({ playing: false }) }; claimSound(me); return () => releaseSound(me); }, [playing, muted, it.key]);
  // a call starts: pause, or go on quietly beside it when the admin and the person chose that
  const route = useRoute(s => s.name);
  useEffect(() => { if (!inCall()) return; if (!P.mayPlay(c, prefs, true)) set({ playing: false }); else try { player.audioMixingMode = 'mixWithOthers'; } catch {} }, [route]);
  useEffect(() => { afterCall = () => { try { player.audioMixingMode = 'auto'; } catch {} }; return () => { afterCall = null; }; }, [player]);
  useEffect(() => { const h = setInterval(() => { if (usePlaying.getState().playing) keepNow(); }, 10_000); const a = AppState.addEventListener('change', s => { if (s !== 'active') keepNow(); }); return () => { clearInterval(h); a.remove(); keepNow(); }; }, []);
  const talking = inCall(); useEffect(() => { try { player.volume = P.levelOf(vol, talking, callVol); } catch {} }, [player, vol, talking, callVol, route]);
  useEffect(() => { if (!it.hush) return; const a = AppState.addEventListener('change', s => { if (s === 'background') close(); }); return () => a.remove(); }, [it.hush]);      // private: as the chat's own viewer does
  useEffect(() => { if (low && renditions.length && usePlaying.getState().playing) flash($t(K + 'lighter', 'Your battery is low. Playing a smaller picture to save it.'), 'ok'); }, [low, !renditions.length]);
  // headphones taken off: never out loud in a bus
  const head = useHeadset(); const was = useRef(head); useEffect(() => { if (was.current !== 'none' && head === 'none') set({ playing: false }); was.current = head; }, [head]);
  useWatchTune(player, playing && !muted);
  // small to large and back draws a new picture: stay where we were (a browser starts it again)
  useEffect(() => { const was = at.current.t, key = at.current.key; if (was < 1) return; const h = setTimeout(() => { try { if (at.current.key === key && player.currentTime < was - 1) player.currentTime = was; if (usePlaying.getState().playing && !player.playing) player.play(); } catch {} }, 250); return () => clearTimeout(h); }, [open]);
  useEffect(() => open ? holdQuiet() : undefined, [open]);
  useEffect(() => { if (!open || !bars || !playing || sheet || it.kind === 'audio') return; const h = setTimeout(() => setBars(false), 4000); return () => clearTimeout(h); }, [open, bars, playing, sheet, t < 1]);

  const saves = useConfig(s => (s.cfg.features as any).mediaDownloads === true);      // who may save what, with or without the watermark: SaveMedia and the server
  // RAJI's words, after the person's tap
  const ask = usePlaying(s => s.ask); useEffect(() => { if (!ask) return; set({ ask: null }); if (ask === 'mute' || ask === 'unmute') setMuted(ask === 'mute'); else if (ask === 'sound') setSheet('sound'); else if (ask === 'save') { if (it.post && saves) setSheet('save'); else flash($t(K + 'no_save', 'This one can\'t be saved from here.'), 'err'); } else setShade(v => Math.max(0, Math.min(0.8, v + (ask === 'darker' ? 0.2 : -0.2)))); }, [ask]);
  const seek = (to: number) => { const x = Math.max(0, Math.min(at.current.len || to, to)); at.current.t = x; setT(x); try { player.currentTime = x; } catch {} };
  const back = () => { keepNow(); const r = P.previous(q, at.current.t); if (r.restart) seek(0); else set({ q: r.q, playing: true }); };
  const fwd = () => { keepNow(); set({ q: P.next(q), playing: true }); };
  const end = () => { keepNow(); close(); };
  const tv = useOnTv({ it, on: !!c.tv && prefs.tv, playing, place: () => at.current.t, onPlace: (x, d) => { at.current.t = x; if (d) at.current.len = d; setT(x); if (P.due(usePlaying.getState().stop, Date.now())) { tvPause(); set({ stop: null }); } },
    onBack: x => { if (x) seek(x); }, onEnd: () => { const s = usePlaying.getState(); keep(it.key, at.current.len, at.current.len); if (s.stop !== 'end' && s.prefs.autoNext && P.hasNext(s.q)) set({ q: P.next(s.q), playing: true }); else set({ stop: null }); } });
  const L = { play: $t(K + 'play', 'Play'), pause: $t(K + 'pause', 'Pause'), close: $t(K + 'close', 'Close the player'), open: $t(K + 'open', 'Open the player'), small: $t(K + 'small', 'Make the player small') };

  const chat = route === 'ChatRoom' || route === 'TownRoom';      // in a chat it sits on top, so the writing line stays free
  if (!open) return inFull(route) ? null : <View style={[st.mini, chat ? { top: safe.top + 64 } : { bottom: safe.bottom + 84 }, { backgroundColor: C.surface, borderColor: C.line }]}>
    <Pressable onPress={() => set({ open: true })} accessibilityRole="button" accessibilityLabel={L.open} style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
      <View style={[st.pic, chat && { width: 128, height: 76 }]}>{it.kind === 'video' ? <VideoView player={player} style={st.whole} nativeControls={false} contentFit="cover" /> : <Icon name="wave" size={22} color="#fff" />}</View>
      <View style={{ flex: 1 }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[T.body, { fontWeight: '700' }]}>{it.title || $t(K + 'untitled', 'Video')}</Text><Text style={T.small}>{clock(t)}{len ? ' / ' + clock(len) : ''}</Text></View></Pressable>
    <Round name={playing ? 'pause' : 'play'} label={playing ? L.pause : L.play} color={C.ink} onPress={() => set({ playing: !playing })} /><Round name="close" label={L.close} color={C.ink} onPress={end} />
  </View>;

  const up = q.items.slice(q.at + 1, q.at + 6); const shown = bars || it.kind === 'audio' || bad;
  return <MoModal visible typed animationType="fade" supportedOrientations={['portrait', 'landscape']} onRequestClose={() => sheet ? setSheet(null) : locked ? undefined : set({ open: false })}>
    <View style={{ flex: 1, backgroundColor: '#000' }} testID="player-page">
      {it.kind === 'video' ? <VideoView ref={view} player={player} style={st.whole} nativeControls={false} contentFit={fill ? 'cover' : 'contain'} allowsPictureInPicture={pip} startsPictureInPictureAutomatically={pip} />
        : <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><Icon name="wave" size={120} color="#6FA8FF" /></View>}
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: '#000', opacity: shade }]} />
      {bad ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: '#000' }]} /> : null}
      {tint !== 'none' ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: P.TINTS[tint] }]} /> : null}
      <Touch locked={locked} onMid={c.tapPause && prefs.tapPause ? () => { set({ playing: !usePlaying.getState().playing }); setBars(true); } : undefined} onTap={() => setBars(b => !b)} onSkip={by => seek(at.current.t + by)} onShade={setShade} shade={shade} onVol={setVol} vol={vol} />
      <Level shade={shade} vol={vol} />
      {locked ? (shown ? <View style={[st.top, { paddingTop: safe.top + S.sm }]}><View style={{ flex: 1 }} /><Round name="lock" label={$t(K + 'unlock', 'Unlock the controls')} onPress={() => setLocked(false)} /></View> : null) : shown ? <>
        <View style={[st.top, { paddingTop: safe.top + S.sm }]}><Round name="back" label={L.small} onPress={() => set({ open: false })} /><Text numberOfLines={1} style={[st.txt, { flex: 1, fontSize: vfs(16) }]}>{it.title || $t(K + 'untitled', 'Video')}</Text>
          <Round name="lock" label={$t(K + 'lock', 'Lock the controls')} onPress={() => setLocked(true)} /><Round name="close" label={L.close} onPress={end} /></View>
        {bad ? <View style={st.mid}><View style={{ alignItems: 'center', gap: S.md, padding: S.lg }}><Text accessibilityRole="alert" style={[st.txt, { textAlign: 'center' }]}>{it.phone ? $t(K + 'bad_phone', 'This file can\'t be opened. It may have been moved, or this phone can\'t play its type.') : $t(K + 'bad', 'This video can\'t play right now.')}</Text>
            <Pressable accessibilityRole="button" onPress={() => { setBad(false); try { void player.replaceAsync(source(it, url, bg)).then(() => { player.currentTime = at.current.t; if (playing) player.play(); }); } catch {} }} style={{ minHeight: 44, paddingHorizontal: S.lg, borderRadius: 999, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#111827', fontWeight: '700' }}>{$t(K + 'again', 'Try again')}</Text></Pressable>{/* owner 20 Dec: always light on the dark player (the themed button went dark on dark) */}</View></View>
          : <View pointerEvents="box-none" style={st.mid}><Round name="chevron" flip label={$t(K + 'previous', 'Previous, or from the start')} onPress={back} /><Round text="−10" label={$t(K + 'back10', 'Back 10 seconds')} onPress={() => seek(at.current.t - 10)} />
            <Round big name={playing ? 'pause' : 'play'} label={playing ? L.pause : L.play} onPress={() => set({ playing: !playing })} />
            <Round text="+10" label={$t(K + 'fwd10', 'Forward 10 seconds')} onPress={() => seek(at.current.t + 10)} /><Round name="chevron" label={$t(K + 'next', 'Next')} disabled={!P.hasNext(q)} onPress={fwd} /></View>}
        <View style={[st.foot, { paddingBottom: safe.bottom + S.sm }]}><View style={{ height: 48 }}><SeekBar key={it.key} player={player} t={t} trim={null} paused={!playing} onPaused={p => set({ playing: !p })} onSeek={x => { at.current.t = x; setT(x); }} bottom={0} /></View>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, alignItems: 'center' }}>
            <SpeakerBtn bar muted={muted} onPress={() => setMuted(!muted)} /><Pill label={$t(K + 'sound', 'Sound')} onPress={() => setSheet('sound')} />
            <Pill label={`${speed}×`} say={$t(K + 'speed', 'Speed')} onPress={() => setSheet('more')} />
            {it.post && saves ? <Pill label={$t(K + 'save', 'Save')} onPress={() => setSheet('save')} /> : null}
            {it.kind === 'video' ? <Pill label={fill ? $t(K + 'fit', 'Whole picture') : $t(K + 'fill', 'Fill the screen')} onPress={() => setFill(!fill)} /> : null}
            {c.tv && prefs.tv && tvFits(it) ? <Pill label={$t(K + 'tv', 'Play on a TV')} onPress={() => setSheet('tv')} /> : null}
            {c.tv && prefs.tv && Platform.OS === 'ios' && it.kind === 'video' ? <VideoAirPlayButton tint="#fff" prioritizeVideoDevices style={{ width: 44, height: 44 }} /> : null}
            {pip && Platform.OS !== 'web' ? <Pill label={$t(K + 'window', 'Small window')} onPress={() => { try { void Promise.resolve(view.current?.startPictureInPicture()).catch(() => {}); } catch {} }} /> : null}
            <Pill label={stop === 'end' ? $t(K + 'stop_end', 'Stops at the end') : stop ? `${P.minutesLeft(stop, Date.now())} ${$t(K + 'min_left', 'min left')}` : $t(K + 'more', 'More')} onPress={() => setSheet('more')} /></ScrollView></View></> : null}
      {tv ? <TvRemote device={tv} onBack={() => set({ open: false })} onNext={P.hasNext(q) ? fwd : undefined} /> : null}
      {sheet ? <Sheet title={sheet === 'tv' ? $t(K + 'tv', 'Play on a TV') : sheet === 'save' ? $t(K + 'save', 'Save') : sheet === 'sound' ? $t(K + 'sound', 'Sound') : $t(K + 'more', 'More')} onClose={() => setSheet(null)}>{sheet === 'tv' ? <TvList done={() => setSheet(null)} /> : sheet === 'save' && it.post ? <><SaveMedia postId={it.post} done={() => setSheet(null)} /><Text style={T.small}>{$t(K + 'save_note', 'What you can save depends on the person who posted it and on your plan.')}</Text></> : sheet === 'sound' ? <SoundPart vol={vol} onVol={v => { setVol(v); setMuted(false); }} /> : <>
        {talking ? <><Title t={$t(K + 'call_level', 'Video sound during this call')} /><Chips list={P.CALL_LEVELS.map(x => [String(x), `${x * 100}%`])} at={String(callVol ?? 0.4)} onPick={v => setCallVol(Number(v))} /></> : null}
        <Title t={$t(K + 'speed', 'Speed')} /><Chips list={SPEEDS.map(x => [String(x), `${x}×`])} at={String(speed)} onPick={v => { setSpeed(Number(v)); keepSpeed(vm, Number(v)); }} />
        {renditions.length ? <><Title t={$t(K + 'picture', 'Picture')} /><Chips list={['auto', ...P.sizes(renditions, c.limits.maxHeight)].map(x => [x, x === 'auto' ? $t(K + 'auto', 'Auto') : parseInt(x, 10) >= 720 ? `${x} HD` : x])} at={picked} onPick={pick} /></> : null}
        {it.kind === 'video' ? <><Title t={$t(K + 'tint', 'Colour of the picture')} /><Chips list={[['none', $t(K + 'tint_none', 'As it is')], ['warm', $t(K + 'tint_warm', 'Warm')], ['cool', $t(K + 'tint_cool', 'Cool')], ['rest', $t(K + 'tint_rest', 'Easy on the eyes')]]} at={tint} onPick={v => setTint(v as P.TintKey)} /></> : null}
        <Tracks player={player} />
        <Title t={$t(K + 'stop_after', 'Stop playing after')} /><Chips list={[['off', $t(K + 'off', 'Off')], ...P.STOPS.map(m => [String(m), `${m} ${$t(K + 'min', 'min')}`] as [string, string]), ['end', $t(K + 'this_one', 'This one')]]} at={stop === 'end' ? 'end' : stop ? '' : 'off'} onPick={v => set({ stop: v === 'off' ? null : v === 'end' ? 'end' : { at: Date.now() + Number(v) * 60_000 } })} />
        {it.post && !it.hush && it.kind === 'video' ? <PostChapters id={it.post} mine={false} video onJump={x => { seek(x); setSheet(null); }} /> : null}{/* vl2's chapters (studioChapters OFF): tap to jump */}
        {it.post ? <VideoExtras m={vm} post={it.post} at={t} pick={x => { keepNow(); play(x, [x]); setSheet(null); }} /> : null}
        <MoreLike post={it.hush ? undefined : it.post} pick={x => { keepNow(); play(x, [x]); setSheet(null); }} />
        {c.next && prefs.next && up.length ? <><Title t={$t(K + 'up_next', 'Next')} />{up.map((x, i) => <Pressable key={x.key} accessibilityRole="button" onPress={() => { keepNow(); set({ q: { ...q, at: q.at + 1 + i }, playing: true }); setSheet(null); }} style={{ minHeight: 44, justifyContent: 'center' }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={T.body}>{x.title}</Text></Pressable>)}</> : null}
        <Btn small kind="ghost" title={$t(K + 'settings', 'Player settings')} onPress={() => { setSheet(null); set({ open: false }); openRoute('PlayerSettings'); }} /></>}</Sheet> : null}
    </View>
  </MoModal>;
}

const source = (it: P.Item, url: string, bg: boolean): any => { const s: any = clipSource(url); return !bg || !s ? s : { ...(typeof s === 'string' ? { uri: s } : s), metadata: { title: it.title || 'LoopVib', artist: 'LoopVib' } }; };
/** Pages with their own full-screen picture: the small bar would cover their buttons. */
const inFull = (route: string | null) => !!route && /^(SignIn|Onboarding|AppPin|Studio|LiveCamera|BlinkViewer)$/.test(route);

/** Volume always; the equaliser and noise control where this phone's app has them (lib/soundNative). */
function SoundPart({ vol, onVol }: { vol: number; onVol: (v: number) => void }) {
  const [c, p] = useSound(); const more = !!c?.watch && can.watch;
  return <><Title t={$t(K + 'volume', 'Volume')} /><Chips list={[0.25, 0.5, 0.75, 1].map(x => [String(x), `${x * 100}%`])} at={String(vol)} onPick={v => onVol(Number(v))} />
    {more ? <SoundControls c={c!} p={p} place="watch" /> : <Text style={T.small}>{$t(K + 'no_sound', 'For louder than this, use the volume buttons on your phone. Bass, theatre sound and noise control are not available on this phone yet.')}</Text>}</>;
}
/** Languages and subtitles that are inside the file itself. */
function Tracks({ player }: { player: any }) {
  const [, draw] = useState(0); let audio: any[] = [], subs: any[] = [], a: any = null, s: any = null;
  try { audio = player.availableAudioTracks ?? []; subs = player.availableSubtitleTracks ?? []; a = player.audioTrack; s = player.subtitleTrack; } catch {}
  const name = (x: any, i: number) => x?.label || x?.language || String(i + 1); const pick = (k: 'audioTrack' | 'subtitleTrack', v: any) => { try { player[k] = v; } catch {} setTimeout(() => draw(n => n + 1), 150); };
  return <>{subs.length ? <><Title t={$t(K + 'subtitles', 'Subtitles')} /><Chips list={[['-1', $t(K + 'off', 'Off')], ...subs.map((x, i) => [String(i), name(x, i)] as [string, string])]} at={String(subs.findIndex(x => s && (x.id ?? x.label) === (s.id ?? s.label)))} onPick={v => pick('subtitleTrack', v === '-1' ? null : subs[Number(v)])} /></> : null}
    {audio.length > 1 ? <><Title t={$t(K + 'sound_lang', 'Language of the sound')} /><Chips list={audio.map((x, i) => [String(i), name(x, i)])} at={String(audio.findIndex(x => a && (x.id ?? x.label) === (a.id ?? a.label)))} onPick={v => pick('audioTrack', audio[Number(v)])} /></> : null}</>;
}
const Title = ({ t }: { t: string }) => <Text style={T.h3}>{t}</Text>;
const Chips = ({ list, at, onPick }: { list: [string, string][]; at: string; onPick: (k: string) => void }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{list.map(([k, l]) => <Chip key={k} label={l} active={at === k} onPress={() => onPick(k)} />)}</View>;
function Sheet({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const safe = useSafeAreaInsets();
  return <View style={StyleSheet.absoluteFill}><Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'done', 'Done')} onPress={onClose} style={{ flex: 1 }} />
    <View style={{ maxHeight: '70%', backgroundColor: C.bg, borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: S.lg, paddingBottom: safe.bottom + S.md, gap: S.md }}><Text accessibilityRole="header" style={T.h2}>{title}</Text>
      <ScrollView style={{ flexShrink: 1 }} contentContainerStyle={{ gap: S.sm }}>{children}</ScrollView><Btn title={$t(K + 'done', 'Done')} onPress={onClose} /></View></View>;
}
const st = liveSheet(() => StyleSheet.create({
  whole: { position: 'absolute', left: 0, top: 0, width: '100%', height: '100%' },      // a browser's <video> keeps its own size unless it is given one
  mini: { position: 'absolute', left: 12, right: 12, flexDirection: 'row', alignItems: 'center', borderRadius: 18, borderWidth: 1, padding: vsp(8), elevation: 8, shadowColor: '#14286E', shadowOpacity: 0.2, shadowRadius: 14, shadowOffset: { width: 0, height: 6 } },
  pic: { width: 72, height: 46, borderRadius: 10, overflow: 'hidden', backgroundColor: '#0C1638', alignItems: 'center', justifyContent: 'center' },
  top: { position: 'absolute', top: 0, left: 0, right: 0, flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: vsp(12), paddingBottom: vsp(10), backgroundColor: 'rgba(0,0,0,0.45)' },
  mid: { position: 'absolute', left: 0, right: 0, top: '42%', flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 12 },
  foot: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: vsp(12), paddingTop: vsp(6), gap: 8, backgroundColor: 'rgba(0,0,0,0.55)' },
  pill: { minHeight: 44, paddingHorizontal: vsp(14), borderRadius: 999, backgroundColor: 'rgba(255,255,255,0.16)', justifyContent: 'center' }, txt: { color: '#fff', fontWeight: '700', fontSize: vfs(14) },
}));

/** Owner 21 Dec ("like YouTube"): the watch page's "More like this", from the existing G17 list (features.relatedPosts, OFF); videos only, never Hush. */
function MoreLike({ post, pick }: { post?: string; pick: (x: { key: string; uri: string; title: string; kind: 'video'; post: string }) => void }) {
  const on = useConfig(s => (s.cfg.features as any).relatedPosts === true); const [items, setItems] = useState<any[]>([]);
  useEffect(() => { setItems([]); if (!on || !post || !online()) return; let live = true;
    call<{ items: any[] }>('GET', `/posts/${encodeURIComponent(post)}/related?limit=9`).then(r => { if (live) setItems((r.items ?? []).filter(p => p.mediaUrl && (p.mediaKind === 'video' || isVideoUrl(p.mediaUrl)))); }).catch(() => {});
    return () => { live = false; }; }, [on, post]);
  if (!items.length) return null;
  return <><Title t={$t(K + 'more_like', 'More like this')} />{items.map(p => <Pressable key={p.id} accessibilityRole="button" onPress={() => pick({ key: `post:${p.id}`, uri: mediaUri(p.mediaUrl)!, title: p.text || '', kind: 'video', post: p.id })} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff' }} numberOfLines={1} adjustsFontSizeToFit>{p.text || $t(K + 'video', 'Video')}</Text></Pressable>)}</>;
}

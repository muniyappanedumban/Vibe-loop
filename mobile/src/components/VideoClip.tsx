// Plays a posted/recorded clip with its non-destructive edit: trim window, speed and timed captions (Auto Words style).
// The original file is never modified — the edit is metadata applied at playback (PRD: non-destructive edits).
import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, Pressable, AppState } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useFlickMuted, ensurePlaybackMode } from '../lib/sound';
import { useVideoPlayer, VideoView } from 'expo-video';
import { LensOverlay } from './Lens';
import { Fx, useMotion } from '../lib/motion';
import { trimOf, correct, nextLook } from '../lib/trim';
import { useStream, useQuality } from '../lib/stream';

export type Caption = { text: string; align: 'left' | 'center' | 'right'; at: number; style: 'pop' | 'clean' | 'neon' };
export type VideoEdit = { trimStart: number; trimEnd: number; speed: number; captions: Caption[]; coverAt?: number };  // coverAt: #366 cover frame (source s)

export function CaptionView({ c }: { c: Caption }) {
  const box = c.style === 'pop' ? s.pop : c.style === 'neon' ? s.neon : s.clean;
  const txt = c.style === 'pop' ? s.popT : c.style === 'neon' ? s.neonT : s.cleanT;
  return <View style={[s.capWrap, { alignItems: c.align === 'left' ? 'flex-start' : c.align === 'right' ? 'flex-end' : 'center' }]}><View style={box}><Text style={[txt, { textAlign: c.align }]}>{c.text}</Text></View></View>;
}

// muted: fixed mute (feed cards, previews). sound: use the remembered Flick sound setting and show the speaker button.
// localSound: feed cards — muted until the viewer taps the speaker; unmuting one clip mutes every other feed clip (one voice at a time).
// once: a one-time link (Zap): no HLS lookup, no playback statistics. onReady: first frame, once per clip. onError: the clip can't be loaded.
// active: false pauses the clip (off-screen pages), so two clips never play sound together.
let voiceOwner: symbol | null = null; const voiceSubs = new Set<() => void>();
function useLocalVoice(on: boolean) {
  const me = React.useRef(Symbol('clip')).current; const [, bump] = useState(0);
  useEffect(() => { if (!on) return; const f = () => bump(x => x + 1); voiceSubs.add(f); return () => { voiceSubs.delete(f); if (voiceOwner === me) voiceOwner = null; }; }, [on, me]);
  const set = (unmute: boolean) => { voiceOwner = unmute ? me : voiceOwner === me ? null : voiceOwner; voiceSubs.forEach(f => f()); };
  return [voiceOwner !== me, set] as const;
}

/** Opening a post from the feed: the card behind it must go quiet. */
export const silenceFeed = () => { voiceOwner = null; voiceSubs.forEach(f => f()); };

export function VideoClip({ uri, edit, lens, city, h = 420, autoPlay = true, muted: fixedMuted = true, sound = false, localSound = false, active = true, once = false, fit = 'cover', onReady, onError }: { once?: boolean; fit?: 'cover' | 'contain'; onReady?: () => void; onError?: (m: string) => void; uri: string; edit?: VideoEdit | null; lens?: string | null; city?: string | null; h?: number; autoPlay?: boolean; muted?: boolean; sound?: boolean; localSound?: boolean; active?: boolean }) {
  const [prefMuted, setPrefMuted] = useFlickMuted();
  const [localMuted, setLocal] = useLocalVoice(localSound);
  const [onceMuted, setOnceMuted] = useState(false);   // a Zap starts with sound and never changes the Flicks preference
  const muted = once ? onceMuted : sound ? prefMuted : localSound ? localMuted : fixedMuted;
  const toggle = () => once ? setOnceMuted(!muted) : sound ? setPrefMuted(!muted) : setLocal(muted);
  const [fg, setFg] = useState(AppState.currentState !== 'background');
  useEffect(() => { const sub = AppState.addEventListener('change', st => setFg(st === 'active')); return () => sub.remove(); }, []);
  const playing = autoPlay && active && fg;
  const e: VideoEdit = { trimStart: 0, trimEnd: 0, speed: 1, ...(edit ?? {}), captions: Array.isArray(edit?.captions) ? edit!.captions : [] };   // render worker writes partial edit {render:'queued'}
  const tr = trimOf(e);
  const stream = useStream(once ? '' : uri); const src = once ? uri : stream.src; const [quality, setQuality] = useQuality();
  const player = useVideoPlayer(uri, p => { p.loop = !tr; p.muted = muted; p.playbackRate = e.speed || 1; if (e.trimStart) p.currentTime = e.trimStart; if (playing) p.play(); });
  // Switch to the HLS stream (or another rung) once known, keeping the play position.
  useEffect(() => { if (once || (src === uri && !stream.renditions.length)) return; try { const at = player.currentTime ?? 0; player.replace(src); player.currentTime = at; if (playing) player.play(); } catch {} }, [src]);
  const cb = React.useRef({ onReady, onError, ready: false }); cb.current.onReady = onReady; cb.current.onError = onError;
  useEffect(() => { cb.current.ready = false; if (!cb.current.onError) return; let sub: any; try { sub = player.addListener('statusChange', (ev: any) => { if (ev?.status === 'error') cb.current.onError?.(ev.error?.message ?? 'Could not play this video'); }); if (player.status === 'error') cb.current.onError('Could not play this video'); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player]);
  const [t, setT] = useState(e.trimStart || 0);
  // Web: expo-video's play() inside the setup runs before the <video> element mounts (no-op) → start it after mount.
  // Also the single place that applies mute changes and pauses on scroll-away / app background (no audio overlap or leak).
  useEffect(() => {
    try { player.muted = muted; } catch {}
    if (!muted) ensurePlaybackMode();
    if (!playing) { try { player.pause(); } catch {} return; }
    const h = setTimeout(() => { try { player.muted = muted; player.play(); } catch {} }, 50); return () => clearTimeout(h);
  }, [player, playing, muted]);
  useEffect(() => () => { try { player.pause(); } catch {} }, [player]);
  // #381 playback quality (Flicks only, aggregate): time from play request to first frame, and how often it stalled.
  useEffect(() => {
    if (!sound || !playing || once) return;
    const t0 = Date.now(); let started = -1; let rebuf = 0;
    const subs: any[] = [];
    try {
      subs.push(player.addListener('playingChange', (ev: any) => { if ((ev?.isPlaying ?? ev) && started < 0) started = Date.now() - t0; }));
      subs.push(player.addListener('statusChange', (ev: any) => { if (started >= 0 && (ev?.status ?? ev) === 'loading') rebuf += 1; }));
    } catch {}
    return () => { subs.forEach(x => { try { x.remove(); } catch {} }); if (started >= 0) { try { require('../lib/telemetry').trackPlayback(started, rebuf); } catch {} } };
  }, [player, playing, sound]);
  useEffect(() => {
    try { player.loop = !tr; } catch {}   // the native loop restarts at 0, outside the trim
    let h: any; const look = () => { let ct = 0; try { ct = player.currentTime ?? 0; const c = correct(tr, ct); if (c != null) { player.currentTime = c; ct = c; } } catch {} setT(ct); h = setTimeout(look, nextLook(tr, ct, e.speed)); };
    look(); return () => clearTimeout(h);
  }, [player, e.trimStart, e.trimEnd, e.speed]);
  useEffect(() => { if (!tr) return; let sub: any; try { sub = player.addListener('playToEnd', () => { try { player.currentTime = tr.a; if (playing) player.play(); } catch {} }); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player, playing, e.trimStart, e.trimEnd]);
  useEffect(() => { player.playbackRate = e.speed || 1; }, [e.speed]);
  const cap = [...e.captions].filter(c => c.at <= t).sort((a, b) => b.at - a.at)[0];
  const moMute = useMotion('glow.mute_toggle'); const moCap = useMotion('glow.captions'); const moScrub = useMotion('glow.scrub');
  const [barW, setBarW] = useState(0); const [grab, setGrab] = useState(0);
  const dur = (e.trimEnd > e.trimStart ? e.trimEnd : (player as any).duration) || 0; const start = e.trimEnd > e.trimStart ? e.trimStart : 0;
  const seek = (x: number) => { if (!barW || !dur) return; const at = start + Math.max(0, Math.min(1, x / barW)) * (dur - start); try { player.currentTime = at; } catch {} setT(at); setGrab(g => g + 1); };
  return (
    <View style={{ width: '100%', height: h, backgroundColor: '#000', overflow: 'hidden' }}>
      <VideoView player={player} style={StyleSheet.absoluteFill} contentFit={fit} nativeControls={false} onFirstFrameRender={() => { if (!cb.current.ready) { cb.current.ready = true; cb.current.onReady?.(); } }} />
      <LensOverlay lens={lens} city={city} />
      {cap ? <Fx on={moCap} kind="pop" trigger={cap.at} style={StyleSheet.absoluteFill} pointerEvents="none"><CaptionView c={cap} /></Fx> : null}
      {sound && stream.renditions.length ? <Pressable onPress={() => { const opts = ['auto', ...stream.renditions]; setQuality(opts[(opts.indexOf(quality) + 1) % opts.length]); }} hitSlop={12} accessibilityRole="button"
        accessibilityLabel={`Video quality: ${quality === 'auto' ? 'automatic' : quality}. Tap to change`} style={[s.snd, { top: 108, width: undefined, paddingHorizontal: 10 }]}>
        <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>{quality === 'auto' ? 'Auto' : quality}</Text></Pressable> : null}
      {sound && dur > 0 ? <Pressable onPress={ev => seek(ev.nativeEvent.locationX)} onLayout={ev => setBarW(ev.nativeEvent.layout.width)} accessibilityRole="adjustable" accessibilityLabel="Video position" accessibilityValue={{ min: 0, max: Math.round(dur - start), now: Math.round(t - start) }}
        hitSlop={{ top: 14, bottom: 14 }} style={{ position: 'absolute', left: 14, right: 14, bottom: 22, height: 4, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.3)' }}>
        <View style={{ height: 4, borderRadius: 2, backgroundColor: '#fff', width: `${Math.max(0, Math.min(100, ((t - start) / Math.max(0.1, dur - start)) * 100))}%` }} />
        <Fx on={moScrub && grab > 0} kind="pop" trigger={grab} pointerEvents="none" style={{ position: 'absolute', top: -5, left: `${Math.max(0, Math.min(100, ((t - start) / Math.max(0.1, dur - start)) * 100))}%`, marginLeft: -7, width: 14, height: 14, borderRadius: 7, backgroundColor: '#fff' }}><View /></Fx>
      </Pressable> : null}
      {sound || localSound ? <Pressable onPress={toggle} hitSlop={12} accessibilityRole="button" accessibilityLabel={muted ? 'Turn sound on' : 'Turn sound off'} accessibilityState={{ checked: !muted }} style={s.snd}>
        <Fx on={moMute} kind="pop" trigger={muted}><Svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><Path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />{muted ? <Path d="m16 9.5 5 5m0-5-5 5" /> : <Path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />}</Svg></Fx></Pressable> : null}
    </View>
  );
}
const s = StyleSheet.create({
  snd: { position: 'absolute', right: 14, top: 64, width: 36, height: 36, borderRadius: 18, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' },
  capWrap: { position: 'absolute', left: 16, right: 16, bottom: 70 },
  pop: { backgroundColor: '#2FB67C', paddingHorizontal: 12, paddingVertical: 6, borderRadius: 10, transform: [{ rotate: '-2deg' }] }, popT: { color: '#0E1838', fontWeight: '700', fontSize: 20 },
  clean: { backgroundColor: 'rgba(0,0,0,0.55)', paddingHorizontal: 12, paddingVertical: 6, borderRadius: 8 }, cleanT: { color: '#fff', fontWeight: '700', fontSize: 17 },
  neon: { paddingHorizontal: 8 }, neonT: { color: '#fff', fontWeight: '700', fontSize: 22, textShadowColor: '#FF3D9A', textShadowRadius: 12 },
});

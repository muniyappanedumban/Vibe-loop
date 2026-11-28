// Plays a posted/recorded clip with its non-destructive edit: trim window, speed and timed captions (Auto Words style).
// The original file is never modified — the edit is metadata applied at playback (PRD: non-destructive edits).
import { useAutoplayAllowed } from '../lib/mediaPrefs';
import { useA11yPrefs, CAPTION_BG } from '../lib/a11yPrefs';
import { catalogOn, itemId } from '../lib/catalog10k';
import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, Pressable, AppState } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useFlickMuted, ensurePlaybackMode } from '../lib/sound';
import { useVideoPlayer, VideoView } from 'expo-video';
import { LensOverlay } from './Lens';

export type Caption = { text: string; align: 'left' | 'center' | 'right'; at: number; style: 'pop' | 'clean' | 'neon' };
export type VideoEdit = { trimStart: number; trimEnd: number; speed: number; captions: Caption[] };

export function CaptionView({ c }: { c: Caption }) {
  const bg = useA11yPrefs(p => p.captionBg); const over = catalogOn(itemId(93, 6, 2), 'glow') ? CAPTION_BG[bg] : null;   // CAT10K M093.A06
  const base = c.style === 'pop' ? s.pop : c.style === 'neon' ? s.neon : s.clean; const box = over ? [base, over] : base;
  const txt = c.style === 'pop' ? s.popT : c.style === 'neon' ? s.neonT : s.cleanT;
  return <View style={[s.capWrap, { alignItems: c.align === 'left' ? 'flex-start' : c.align === 'right' ? 'flex-end' : 'center' }]}><View style={box}><Text style={[txt, { textAlign: c.align }]}>{c.text}</Text></View></View>;
}

// muted: fixed mute (feed cards, previews). sound: use the remembered Flick sound setting and show the speaker button.
// active: false pauses the clip (off-screen pages), so two clips never play sound together.
export function VideoClip({ uri, edit, lens, city, h = 420, autoPlay = true, muted: fixedMuted = true, sound = false, active = true }: { uri: string; edit?: VideoEdit | null; lens?: string | null; city?: string | null; h?: number; autoPlay?: boolean; muted?: boolean; sound?: boolean; active?: boolean }) {
  const [prefMuted, setPrefMuted] = useFlickMuted();
  const muted = sound ? prefMuted : fixedMuted;
  const [fg, setFg] = useState(AppState.currentState !== 'background');
  useEffect(() => { const sub = AppState.addEventListener('change', st => setFg(st === 'active')); return () => sub.remove(); }, []);
  const autoOk = useAutoplayAllowed();   // CAT10K M098.A06: Always / Wi-Fi only / Never — tap to play when autoplay is off
  const [tapped, setTapped] = useState(false);
  const playing = autoPlay && (autoOk || tapped) && active && fg;
  const e: VideoEdit = { trimStart: 0, trimEnd: 0, speed: 1, ...(edit ?? {}), captions: Array.isArray(edit?.captions) ? edit!.captions : [] };   // render worker writes partial edit {render:'queued'}
  const player = useVideoPlayer(uri, p => { p.loop = true; p.muted = muted; p.playbackRate = e.speed || 1; if (e.trimStart) p.currentTime = e.trimStart; if (playing) p.play(); });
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
  useEffect(() => {
    const i = setInterval(() => {
      const ct = player.currentTime ?? 0; setT(ct);
      if (e.trimEnd > e.trimStart && ct >= e.trimEnd) player.currentTime = e.trimStart || 0;   // loop inside the trim window
    }, 200);
    return () => clearInterval(i);
  }, [player, e.trimStart, e.trimEnd]);
  useEffect(() => { player.playbackRate = e.speed || 1; }, [e.speed]);
  const cap = [...e.captions].filter(c => c.at <= t).sort((a, b) => b.at - a.at)[0];
  return (
    <View style={{ width: '100%', height: h, backgroundColor: '#000', overflow: 'hidden' }}>
      <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="cover" nativeControls={false} />
      <LensOverlay lens={lens} city={city} />
      {cap ? <CaptionView c={cap} /> : null}
      {autoPlay && !autoOk && !tapped ? <Pressable onPress={() => setTapped(true)} accessibilityRole="button" accessibilityLabel="Play video" style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.25)' }]}>
        <Svg width={56} height={56} viewBox="0 0 24 24"><Path d="M8 5.5v13l10-6.5z" fill="#fff" /></Svg></Pressable> : null}
      {sound ? <Pressable onPress={() => setPrefMuted(!muted)} hitSlop={12} accessibilityRole="button" accessibilityLabel={muted ? 'Turn sound on' : 'Turn sound off'} accessibilityState={{ checked: !muted }} style={s.snd}>
        <Svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><Path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />{muted ? <Path d="m16 9.5 5 5m0-5-5 5" /> : <Path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />}</Svg></Pressable> : null}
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

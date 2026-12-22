// LoopVib's own buttons on a full-screen video (owner, 15 Dec: Android's own bar looked like an outside player). One set for every page that plays one video:
// play, 10 seconds back and forward, the bar, mute, speed. Slide up or down on the left for a darker or brighter picture, on the right for the volume.
import { useFlickMuted, setFlickMuted } from '../lib/sound';
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Animated, PanResponder, Pressable, StyleSheet, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { useReduceMotion } from '../lib/motion';
import type { Trim } from '../lib/trim';
import { DUR } from '../theme/motionTokens';
import { SPEEDS } from '../lib/playerState';
import { Icon } from './Icon';
import { SeekBar } from './SeekBar';
import { liveSheet } from '../theme/liveSheet';

const K = 'app.components.VideoControls.'; const HIDE_MS = 4000;
export const slideTo = (from: number, dy: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, from + dy / 400));

/** Tap: show or hide the buttons. Two taps on a side: 10 seconds. A slide on a side changes the picture or the volume; the middle stays free for "swipe down to close". */
export function Touch({ locked = false, inline = false, onMid, onTap, onSkip, onShade, shade, onVol, vol }: { locked?: boolean; /** on a page that scrolls: no slides, the page keeps them */ inline?: boolean; /** two taps in the middle */ onMid?: () => void; onTap: () => void; onSkip: (by: number) => void; onShade: (v: number) => void; shade: number; onVol: (v: number) => void; vol: number }) {
  const w = useRef(1), last = useRef({ at: 0, side: 0 }), wait = useRef<any>(null), from = useRef({ shade: 0, vol: 1, side: 0 }); const L = useRef<any>(null); L.current = { locked, inline, onMid, onTap, onSkip, onShade, shade, onVol, vol };
  useEffect(() => () => clearTimeout(wait.current), []);
  const sideOf = (x: number) => { const r = x / w.current; return r < 0.35 ? -1 : r > 0.65 ? 1 : 0; };
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: e => e.nativeEvent.touches.length < 2, onPanResponderTerminationRequest: () => L.current.inline || !from.current.side,
    onPanResponderGrant: e => { from.current = { shade: L.current.shade, vol: L.current.vol, side: sideOf(e.nativeEvent.locationX) }; },
    onPanResponderMove: (_, g) => { const f = from.current; if (L.current.locked || L.current.inline || !f.side || Math.abs(g.dy) <= 12) return; if (f.side > 0) L.current.onVol(slideTo(f.vol, -g.dy, 0, 1)); else L.current.onShade(slideTo(f.shade, g.dy, 0, 0.8)); },
    onPanResponderRelease: (_, g) => {
      if (Math.abs(g.dy) > 12 || Math.abs(g.dx) > 12) return; const side = from.current.side, now = Date.now();
      if (!L.current.locked && side && last.current.side === side && now - last.current.at < 300) { clearTimeout(wait.current); last.current.at = now; L.current.onSkip(side * 10); return; }
      if (!L.current.locked && !side && L.current.onMid && last.current.side === 0 && now - last.current.at < 300) { clearTimeout(wait.current); last.current.at = 0; L.current.onMid(); return; }
      last.current = { at: now, side }; clearTimeout(wait.current); wait.current = setTimeout(() => L.current.onTap(), side || L.current.onMid ? 300 : 0);
    },
  })).current;
  return <View {...pan.panHandlers} onLayout={e => { w.current = e.nativeEvent.layout.width || 1; }} style={StyleSheet.absoluteFill} accessible accessibilityRole="button" accessibilityLabel={$t(K + 'buttons', 'Show or hide the buttons')} onAccessibilityTap={onTap} />;
}
/** Says for a moment what a slide changed. */
export function Level({ shade, vol }: { shade: number; vol: number }) {
  const [say, setSay] = useState(''); const was = useRef({ shade, vol });
  useEffect(() => { const b = was.current.shade !== shade, v = was.current.vol !== vol; was.current = { shade, vol }; if (!b && !v) return; setSay(b ? `${$t(K + 'bright', 'Brightness')} ${Math.round((1 - shade) * 100)}%` : `${$t(K + 'volume', 'Volume')} ${Math.round(vol * 100)}%`); const h = setTimeout(() => setSay(''), 900); return () => clearTimeout(h); }, [shade, vol]);
  return say ? <View pointerEvents="none" style={st.say}><Text style={st.txt}>{say}</Text></View> : null;
}
export function Round({ name, text, label, onPress, big, flip, disabled, color = '#fff' }: { name?: any; text?: string; label: string; onPress: () => void; big?: boolean; flip?: boolean; disabled?: boolean; color?: string }) {
  const w = big ? 68 : 46;
  return <Pressable onPress={onPress} disabled={disabled} hitSlop={4} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!disabled }} style={{ width: w, height: w, borderRadius: w / 2, alignItems: 'center', justifyContent: 'center', opacity: disabled ? 0.35 : 1, backgroundColor: big ? '#fff' : color === '#fff' ? 'rgba(10,18,48,0.55)' : 'transparent' }}>
    {text ? <Text style={st.txt}>{text}</Text> : <View style={flip ? { transform: [{ scaleX: -1 }] } : undefined}><Icon name={name} size={big ? 30 : 22} color={big ? '#0E1C44' : color} /></View>}</Pressable>;
}
export const Pill = ({ label, say, on, onPress }: { label: string; say?: string; on?: boolean; onPress: () => void }) => <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={say ? `${say} ${label}` : label} accessibilityState={{ selected: !!on }} style={[st.pill, on && { backgroundColor: '#2F6BFF' }]}><Text style={st.txt}>{label}</Text></Pressable>;

/** Lies over a VideoView (nativeControls={false}) inside the same box. bottom: free room under the buttons (the phone's own bar, a caption). */
export function VideoControls({ player, trim = null, bottom = 12, speeds = true, speed: first = 1, inline }: { inline?: boolean; player: any; trim?: Trim | null; bottom?: number; speeds?: boolean; speed?: number }) {
  const read = <T,>(f: () => T, d: T): T => { try { return f() ?? d; } catch { return d; } };
  const [t, setT] = useState(0); const [playing, setPlaying] = useState(read(() => player.playing, false)); const [muted, setMuted] = useState(read(() => player.muted, false)); const [speed, setSpeed] = useState(first);
  const [shown, setShown] = useState(true); const [shade, setShade] = useState(0); const [vol, setVol] = useState(1); const at = useRef(0); const seen = useRef(true);
  useEffect(() => { seen.current = shown || !!inline; if (seen.current) setT(at.current); }, [shown, inline]);
  useEffect(() => {
    try { player.timeUpdateEventInterval = 0.5; } catch {} const subs: any[] = [];
    const on = (ev: string, f: (e: any) => void) => { try { subs.push(player.addListener(ev, f)); } catch {} };
    on('timeUpdate', e => { at.current = e.currentTime; if (seen.current) setT(e.currentTime); });   // hidden bar: no redraw every half second (the screen can rest; vl2 2005 'never idle')
    on('playingChange', e => setPlaying(!!(e?.isPlaying ?? e))); on('mutedChange', e => setMuted(!!(e?.muted ?? e)));      // vl5: the icons follow the player, whoever changed it
    return () => subs.forEach(x => { try { x?.remove(); } catch {} });
  }, [player]);
  useEffect(() => { if (!shown || !playing) return; const h = setTimeout(() => setShown(false), HIDE_MS); return () => clearTimeout(h); }, [shown, playing, muted, speed, Math.floor(vol * 10)]);
  const lo = trim?.a ?? 0, end = () => read(() => player.duration, 0) || Infinity;
  const go = (to: number) => { const x = Math.max(lo, Math.min(trim?.b || end(), to)); at.current = x; setT(x); try { player.currentTime = x; } catch {} };
  const toggle = (pause = playing) => { try { if (pause) player.pause(); else { if (at.current >= (trim?.b || end()) - 0.3) go(lo); const r: any = player.play(); r?.catch?.(() => {}); } setPlaying(!pause); } catch {} };
  const mute = (m: boolean) => { setMuted(m); setFlickMuted(m); try { player.muted = m; } catch {} };   // remembered for every player
  const loud = (v: number) => { setVol(v); try { player.volume = v; } catch {} if (muted && v > 0) mute(false); };
  return <View style={StyleSheet.absoluteFill} pointerEvents="box-none" testID="video-controls">
    <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: '#000', opacity: shade }]} />
    <Touch inline={inline} onTap={() => setShown(s => !s)} onSkip={by => go(at.current + by)} shade={shade} onShade={setShade} vol={vol} onVol={loud} />
    <Level shade={shade} vol={vol} />
    {shown ? <Fade>
      <View pointerEvents="box-none" style={st.mid}><Round text="−10" label={$t(K + 'back10', 'Back 10 seconds')} onPress={() => go(at.current - 10)} />
        <Round big name={playing ? 'pause' : 'play'} label={playing ? $t(K + 'pause', 'Pause') : $t(K + 'play', 'Play')} onPress={() => toggle()} />
        <Round text="+10" label={$t(K + 'fwd10', 'Forward 10 seconds')} onPress={() => go(at.current + 10)} /></View>
      <View style={[st.foot, { paddingBottom: bottom }]}><View style={{ height: 48 }}><SeekBar player={player} t={t} trim={trim} paused={!playing} onPaused={p => toggle(p)} onSeek={x => { at.current = x; setT(x); }} bottom={0} /></View>
        <View style={{ flexDirection: 'row', gap: 8 }}><Pill label={muted ? $t(K + 'sound_on', 'Sound on') : $t(K + 'mute', 'Mute')} on={muted} onPress={() => mute(!muted)} />
          {speeds ? <Pill label={`${speed}×`} say={$t(K + 'speed', 'Speed')} on={speed !== 1} onPress={() => { const v = SPEEDS[(SPEEDS.indexOf(speed as any) + 1) % SPEEDS.length]; setSpeed(v); try { player.playbackRate = v; } catch {} }} /> : null}</View></View></Fade> : null}
  </View>;
}
function Fade({ children }: { children: React.ReactNode }) {
  const still = useReduceMotion(); const v = useRef(new Animated.Value(still ? 1 : 0)).current;
  useEffect(() => { if (!still) Animated.timing(v, { toValue: 1, duration: DUR.micro, useNativeDriver: true }).start(); }, []);
  return <Animated.View pointerEvents="box-none" style={[StyleSheet.absoluteFill, { opacity: v }]}>{children}</Animated.View>;
}
const st = liveSheet(() => StyleSheet.create({
  say: { position: 'absolute', top: '24%', alignSelf: 'center', paddingHorizontal: vsp(16), paddingVertical: vsp(10), borderRadius: 14, backgroundColor: 'rgba(10,18,48,0.75)' },
  mid: { position: 'absolute', left: 0, right: 0, top: '42%', flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 22 },
  foot: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: vsp(12), paddingTop: vsp(6), gap: 8, backgroundColor: 'rgba(10,18,48,0.6)' },
  pill: { minHeight: 44, paddingHorizontal: vsp(16), borderRadius: 999, backgroundColor: 'rgba(255,255,255,0.16)', justifyContent: 'center' }, txt: { color: '#fff', fontWeight: '700', fontSize: vfs(14) },
}));

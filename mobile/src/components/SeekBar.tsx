// Play/pause, a draggable bar and the time, for VideoClip's `seek` mode. All of its state lives here, so clips without it pay nothing.
import { vfs } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { Icon } from './Icon';
import * as K from '../lib/seek';
import type { Trim } from '../lib/trim';

let keysTo: object | null = null;   // the bar the keyboard steers on the web: the one that played last

export function SeekBar({ player, t, trim, paused, onPaused, onSeek, bottom = 16 }: { player: any; t: number; trim: Trim | null; paused: boolean; onPaused: (p: boolean) => void; onSeek?: (t: number) => void; bottom?: number }) {
  // The length is unknown while another quality loads: the last one stays, so a drag in progress keeps its bar. (VideoClip gives each clip its own bar.)
  const known = useRef(0); const [, look] = useState(0);
  useEffect(() => { const subs: any[] = []; for (const ev of ['sourceLoad', 'statusChange']) try { subs.push(player.addListener(ev, () => look(n => n + 1))); } catch {} return () => subs.forEach(u => { try { u?.remove(); } catch {} }); }, [player]);
  try { const d = player.duration; if (Number.isFinite(d) && d > 0) known.current = d; } catch {}
  const dur = known.current;
  const r = K.range(dur, trim?.a, trim?.b);
  const [hold, setHold] = useState<{ t: number; at: number | null } | null>(null);   // at null = finger down; a time = let go, waiting for the player
  const shownT = hold ? hold.t : t; const w = useRef(1); const x0 = useRef(0);
  useEffect(() => { if (hold && hold.at !== null && K.settled(hold.t, t, Date.now() - hold.at)) setHold(null); }, [t, hold]);
  useEffect(() => { if (!hold || hold.at === null) return; const h = setTimeout(() => setHold(null), K.SETTLE_MS); return () => clearTimeout(h); }, [hold]);
  useEffect(() => { setHold(null); }, [player]);
  useEffect(() => { if (!r) setHold(null); }, [!r]);   // no bar, no finger on it
  const to = (at: number) => { if (!r) return; const c = K.clampTo(r, at); onSeek?.(c); try { player.currentTime = c; } catch {} setHold({ t: c, at: Date.now() }); };
  const said = useRef<number | null>(null);
  const L = useRef<any>(null); L.current = { r, to, t: shownT, paused, onPaused };
  // On the web the keyboard works the bar too: space or k plays and pauses, the arrow keys step back and forward. Only the bar that played last listens, and never while a field has the focus.
  const me = useRef({});
  useEffect(() => { keysTo = me.current; return () => { if (keysTo === me.current) keysTo = null; }; }, []);
  useEffect(() => { if (!paused) keysTo = me.current; }, [paused]);
  useEffect(() => {
    if (Platform.OS !== 'web' || typeof window === 'undefined') return;
    const h = (e: any) => {
      if (keysTo !== me.current) return; const el = e.target; const tag = String(el?.tagName ?? '').toLowerCase(); if (tag === 'input' || tag === 'textarea' || tag === 'select' || el?.isContentEditable) return;
      const c = L.current; if (!c.r) return;
      if (e.key === ' ' || e.key === 'k') { e.preventDefault(); c.onPaused(!c.paused); }
      else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); c.to(K.stepBy(c.r, c.t, e.key === 'ArrowRight' ? 1 : -1)); }
    };
    window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h);
  }, []);
  // Takes the touch when it starts on the bar and keeps it, so the viewer behind never sees a swipe, double tap or long press from here.
  const pr = useMemo(() => {
    const at = (x: number) => (L.current.r ? K.timeAt(L.current.r, x, w.current) : 0);
    return PanResponder.create({
      onStartShouldSetPanResponder: () => true, onStartShouldSetPanResponderCapture: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onShouldBlockNativeResponder: () => true,
      onPanResponderGrant: e => { x0.current = e.nativeEvent.locationX; setHold({ t: at(x0.current), at: null }); },
      onPanResponderMove: (_, s) => setHold({ t: at(x0.current + s.dx), at: null }),
      onPanResponderRelease: (_, s) => L.current.to(at(x0.current + s.dx)),
      onPanResponderTerminate: () => setHold(null),
    });
  }, []);
  if (!r) return null;
  said.current = K.spoken(said.current, shownT, paused || !!hold);
  const pct = `${K.frac(r, shownT) * 100}%` as any; const text = K.label(r, shownT);
  return (
    <View style={[x.row, { bottom }]}>
      <Pressable onPress={() => onPaused(!paused)} accessibilityRole="button" accessibilityLabel={paused ? $t('app.components.SeekBar.play', 'Play') : $t('app.components.SeekBar.pause', 'Pause')} style={x.play}><Icon name={paused ? 'play' : 'pause'} size={18} color="#fff" /></Pressable>
      <View {...pr.panHandlers} onLayout={e => { w.current = e.nativeEvent.layout.width; }} style={x.hit} accessible accessibilityRole="adjustable" accessibilityLabel={$t("app.components.SeekBar.position_in_the_video", "Position in the video")} accessibilityValue={{ text: K.label(r, said.current ?? shownT) }}
        accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => to(K.stepBy(r, shownT, e.nativeEvent.actionName === 'increment' ? 1 : -1))}>
        <View pointerEvents="none" style={x.track}><View style={[x.fill, { width: pct }]} /></View>
        <View pointerEvents="none" style={[x.knob, { left: pct, backgroundColor: 'transparent' }]}><Ev motionKey="glow.scrub" kind="pop" when={!!hold && hold.at === null} trigger={!!hold && hold.at === null}><View style={[x.knob, { position: 'relative', marginLeft: 0 }]} /></Ev></View>
      </View>
      <Text style={x.time} accessibilityElementsHidden importantForAccessibility="no">{text.replace(' of ', ' / ')}</Text>
    </View>
  );
}
const x = liveSheet(() => StyleSheet.create({
  row: { position: 'absolute', left: 14, right: 14, flexDirection: 'row', alignItems: 'center', gap: 10, direction: 'ltr' },
  play: { width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(0,0,0,.5)', alignItems: 'center', justifyContent: 'center' }, pt: { color: '#fff', fontSize: vfs(14), fontWeight: '800' },
  hit: { flex: 1, height: 44, justifyContent: 'center' }, track: { height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,.3)', overflow: 'hidden' }, fill: { height: 3, backgroundColor: '#FFB21E' },
  knob: { position: 'absolute', width: 14, height: 14, borderRadius: 7, marginLeft: -7, backgroundColor: '#FFB21E' }, time: { color: '#fff', fontWeight: '700', fontSize: vfs(12), minWidth: 78, textAlign: 'right', textShadowColor: '#000', textShadowRadius: 4 },
}));

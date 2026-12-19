// Start again and volume for a video that has the seek bar (owner, media spec §3). features.videoControls, OFF. The volume is this app's own for its
// videos: the phone's volume is not touched. It stays for the next video until the app closes.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { Icon } from './Icon';
import { nextLevel } from '../lib/seek';
import { setSound, useSoundPrefs } from '../lib/soundPrefs';

let level = 1;
export function ClipControls({ player, muted, top, onReplay }: { player: any; muted: boolean; top: number; onReplay: () => void }) {
  const [v, setV] = useState(level);
  useEffect(() => { try { player.volume = v; } catch {} }, [player, v]);
  const pct = `${Math.round(v * 100)}%`;
  return (<>
    <Pressable onPress={onReplay} hitSlop={4} accessibilityRole="button" accessibilityLabel={$t("app.components.ClipControls.start_again", "Start again")} style={[x.b, { top }]}><Icon name="undo" size={18} color="#fff" /></Pressable>
    {muted ? null : <Pressable onPress={() => { level = nextLevel(v); setV(level); }} hitSlop={4} accessibilityRole="button" accessibilityLabel={$t("app.components.ClipControls.volume", "Volume. Tap to change")} accessibilityValue={{ text: pct }}
      style={[x.b, x.wide, { top: top + 44 }]}><Text style={x.t}>{pct}</Text></Pressable>}
  </>);
}
/** The Videos page (owner, 15 Dec 2026): the volume stands alone on the left, clear of every other button. Tap the speaker = sound on or off; with
 *  features.videoControls the bar above it sets how loud; hold the speaker = hide or show the bar. `most` = the loudness its maker chose (0 to 1). */
const TALL = 112;
export function SideVolume({ player, muted, onMute, bar, most, style }: { player: any; muted: boolean; onMute: () => void; bar: boolean; most: number; style?: any }) {
  const [v, setV] = useState(level); const pref = useSoundPrefs(s => s.p); const shown = pref.bar; const now = useRef({ v, muted, onMute }); now.current = { v, muted, onMute }; const from = useRef(0);
  useEffect(() => { try { player.volume = Math.min(1, v * most); } catch {} }, [player, v, most]);
  const set = (n: number) => { const q = Math.max(0, Math.min(1, Math.round(n * 20) / 20)); level = q; setV(q); if ((q === 0) !== now.current.muted) now.current.onMute(); };
  const drag = useMemo(() => PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { from.current = 1 - e.nativeEvent.locationY / TALL; set(from.current); }, onPanResponderMove: (_, g) => set(from.current - g.dy / TALL) }), []);
  const heard = muted ? 0 : v; const pct = `${Math.round(heard * 100)}%`;
  return <View style={[x.side, style]}>
    {bar && shown ? <><Text style={[x.t, { marginTop: 8 }]}>{pct}</Text><View {...drag.panHandlers} accessible accessibilityRole="adjustable" accessibilityLabel={$t('app.components.ClipControls.volume_bar', 'Volume')} accessibilityValue={{ min: 0, max: 100, now: Math.round(heard * 100), text: pct }}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => set(heard + (e.nativeEvent.actionName === 'increment' ? 0.1 : -0.1))} style={x.track}>
      <View pointerEvents="none" style={x.line}><View style={[x.fill, { height: `${heard * 100}%` }]} /></View><View pointerEvents="none" style={[x.knob, { bottom: heard * (TALL - 18) }]} /></View></> : null}
    <Pressable onPress={onMute} onLongPress={bar ? () => setSound({ ...pref, bar: !shown }) : undefined} accessibilityRole="button" accessibilityLabel={muted ? 'Turn sound on' : 'Turn sound off'} accessibilityState={{ checked: !muted }} style={x.spk}>
      <Svg width={22} height={22} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><Path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />{muted ? <Path d="m16 9.5 5 5m0-5-5 5" /> : <Path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />}</Svg></Pressable>
  </View>;
}
const x = liveSheet(() => StyleSheet.create({
  b: { position: 'absolute', right: 14, width: 36, height: 36, borderRadius: 18, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' },
  side: { position: 'absolute', width: 48, borderRadius: 24, paddingTop: vsp(2), backgroundColor: 'rgba(0,0,0,0.5)', alignItems: 'center' }, spk: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  track: { width: 48, height: TALL, marginTop: 6, alignItems: 'center' }, line: { width: 6, height: TALL, borderRadius: 3, backgroundColor: 'rgba(255,255,255,0.35)', justifyContent: 'flex-end', overflow: 'hidden' }, fill: { width: 6, backgroundColor: '#fff' }, knob: { position: 'absolute', width: 18, height: 18, borderRadius: 9, backgroundColor: '#fff' },
  wide: { width: undefined, minWidth: 36, paddingHorizontal: vsp(10) }, t: { color: '#fff', fontWeight: '700', fontSize: vfs(12) },
}));

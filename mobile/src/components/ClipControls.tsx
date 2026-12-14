// Start again and volume for a video that has the seek bar (owner, media spec §3). features.videoControls, OFF. The volume is this app's own for its
// videos: the phone's volume is not touched. It stays for the next video until the app closes.
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import { Icon } from './Icon';
import { nextLevel } from '../lib/seek';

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
const x = liveSheet(() => StyleSheet.create({
  b: { position: 'absolute', right: 14, width: 36, height: 36, borderRadius: 18, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' },
  wide: { width: undefined, minWidth: 36, paddingHorizontal: 10 }, t: { color: '#fff', fontWeight: '700', fontSize: 12 },
}));

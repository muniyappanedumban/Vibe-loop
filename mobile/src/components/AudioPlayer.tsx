// Inline audio player for audio posts, sound pages and previews (expo-audio). Relative /media URLs are resolved
// against the signed-in API. Speed 1× / 1.5× / 2×.
import { inkOn } from '../lib/contrast';
import { useOneSound } from '../lib/oneSound';
import { vfs } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { clipSource, showUrl } from '../lib/showUrl';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { ensurePlaybackMode } from '../lib/sound';
import { useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import { C } from '../theme/tokens';
import { Icon } from './Icon';
import { useCovered } from './VaultGate';

export const mediaUri = (u: string) => showUrl(u) ?? u;

export function AudioPlayer({ url, title, sub, durationSec, dark, start }: { url: string; title?: string; sub?: string; durationSec?: number; dark?: boolean; start?: boolean }) {
  const player = useAudioPlayer(clipSource(mediaUri(url))); const st = useAudioPlayerStatus(player); const [rate, setRate] = useState(1); useOneSound(player);   // one sound app-wide, stops behind other screens
  const covered = useCovered(); useEffect(() => { if (covered) try { player.pause(); } catch {} }, [covered]);
  useEffect(() => { try { player.setPlaybackRate(rate); } catch {} }, [rate]);
  const dur = st.duration || durationSec || 0; const pct = dur ? Math.min(100, ((st.currentTime || 0) / dur) * 100) : 0;
  const fg = dark ? '#fff' : C.ink; const soft = dark ? 'rgba(255,255,255,.25)' : C.line;
  const toggle = async () => {
    await ensurePlaybackMode();
    if (st.playing) player.pause(); else { if (dur && (st.currentTime || 0) >= dur - 0.1) player.seekTo(0); player.play(); }
  };
  useEffect(() => { if (start) toggle(); }, []);   // start: the tap that opened this player was the tap to play
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <Pressable onPress={toggle} accessibilityRole="button" accessibilityLabel={st.playing ? 'Pause' : 'Play'}
        style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center' }}>
        <Icon name={st.playing ? 'pause' : 'play'} size={20} color={inkOn(C.violet)} />
      </Pressable>
      <View style={{ flex: 1 }}>
        {title ? <Text numberOfLines={1} style={{ color: fg, fontWeight: '700' }}>{title}</Text> : null}
        {sub ? <Text numberOfLines={1} style={{ color: dark ? '#cfcfe0' : C.inkSoft, fontSize: vfs(12) }}>{sub}</Text> : null}
        <View style={{ height: 4, borderRadius: 2, backgroundColor: soft, marginTop: 6 }}><View style={{ width: `${pct}%`, height: 4, borderRadius: 2, backgroundColor: C.violet }} /></View>
        <Text style={{ color: dark ? '#cfcfe0' : C.inkSoft, fontSize: vfs(11), marginTop: 4 }}>{Math.round(st.currentTime || 0)}s / {Math.round(dur)}s</Text>
      </View>
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => setRate(r => (r === 1 ? 1.5 : r === 1.5 ? 2 : 1))} accessibilityLabel={$t("app.components.AudioPlayer.playback_speed", "Playback speed")}><Text style={{ color: fg, fontWeight: '700' }}>{rate}×</Text></Pressable>
    </View>
  );
}

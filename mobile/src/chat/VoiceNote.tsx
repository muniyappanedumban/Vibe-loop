// Voice notes: hold-to-record (expo-audio), sent via the offline-safe outbox; playback with 1×/1.5×/2× speed (Voice Speed).
import { useOneSound } from '../lib/oneSound';
import { vfs } from '../theme/tokens';
import { opening } from '../lib/ownWindow';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { useAudioRecorder, RecordingPresets, AudioModule, useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import { File } from 'expo-file-system';
import { recordCtl } from '../lib/recordCtl';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { audio } from '../lib/sound';
import { offInSettings } from '../lib/permission';
import { useLimit } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { useCovered } from '../components/VaultGate';

export function useVoiceRecorder(onDone: (file: { uri: string; durationSec: number }) => void, onError: (m: string) => void, maxOverride?: number) {
  const rec = useAudioRecorder(RecordingPresets.HIGH_QUALITY); const [on, setOn] = useState(false); const noteMax = useLimit('voiceNoteMaxSec', 300); const maxSec = maxOverride ?? noteMax;   // L992 Namma Voice passes its own limit
  const covered = useCovered(); const now = useRef({ rec, covered, maxSec, onDone, onError }); now.current = { rec, covered, maxSec, onDone, onError };
  const held = useRef(false); const release = () => { if (held.current) { held.current = false; audio.endRecording(); } };
  useEffect(() => release, []);  // leaving the screen mid-recording gives the speaker back
  const gone = useRef(false); useEffect(() => { gone.current = false; return () => { gone.current = true; stop(false); }; }, []);   // left the screen, also while the recorder was starting: ended, dropped, never sent
  const [{ start, stop }] = useState(() => recordCtl({
    allow: async () => { let p = await AudioModule.getRecordingPermissionsAsync(); if (!p.granted) { opening(); p = await AudioModule.requestRecordingPermissionsAsync(); } if (!p.granted && !p.canAskAgain) offInSettings('mic'); return p.granted; },
    begin: async () => { await audio.beginRecording(); held.current = true; try { const r = now.current.rec; await r.prepareToRecordAsync(); r.record(); } catch (e) { release(); throw e; } },
    end: async () => { try { const r = now.current.rec; await r.stop(); return r.uri; } finally { release(); } },
    drop: uri => { try { new File(uri).delete(); } catch {} },
    covered: () => gone.current || now.current.covered, now: Date.now, maxSec: () => now.current.maxSec, onState: setOn, onDone: f => now.current.onDone(f), onError: m => now.current.onError(m),
  }));
  useEffect(() => { if (covered) stop(false); }, [covered, stop]);   // under the vault pad: stop and discard, never send
  useEffect(() => { if (!on) return; const t = setTimeout(() => stop(true), maxSec * 1000); return () => clearTimeout(t); }, [on, maxSec]);  // auto-stop at the admin limit
  return { on, start, stop };
}
export function VoicePlayer({ uri, me, durationSec }: { uri: string; me: boolean; durationSec?: number }) {
  const player = useAudioPlayer(uri); const st = useAudioPlayerStatus(player); const [rate, setRate] = useState(1); useOneSound(player);   // one sound app-wide, stops behind other screens
  const covered = useCovered(); useEffect(() => { if (covered) try { player.pause(); } catch {} }, [covered]);
  useEffect(() => { try { player.setPlaybackRate(rate); } catch {} }, [rate]);
  const fg = me ? '#fff' : CC.ink; const pct = st.duration ? (st.currentTime / st.duration) * 100 : 0;
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 220 }}>
      <Pressable accessibilityRole="button" onPress={() => (st.playing ? player.pause() : (st.currentTime >= (st.duration || 0) - 0.1 && player.seekTo(0), audio.playback().then(() => player.play())))} accessibilityLabel={st.playing ? 'Pause voice note' : 'Play voice note'} hitSlop={5} style={{ width: 38, height: 38, borderRadius: 19, backgroundColor: me ? 'rgba(255,255,255,.2)' : CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}>
        <Ev motionKey="hush.voice_playback" kind="pop" trigger={st.playing}><ChatIcon name={st.playing ? 'pause' : 'play'} size={18} color={me ? '#fff' : CC.teal} /></Ev>
      </Pressable>
      <View style={{ flex: 1 }}>
        <View style={{ height: 4, borderRadius: 2, backgroundColor: me ? 'rgba(255,255,255,.3)' : CC.line }}><View style={{ width: `${pct}%`, height: 4, borderRadius: 2, backgroundColor: me ? '#fff' : CC.teal }} /></View>
        <Text style={{ color: fg, fontSize: vfs(11), marginTop: 4 }}>{Math.round(st.currentTime || 0)}s / {Math.round(st.duration || durationSec || 0)}s</Text>
      </View>
      <Pressable accessibilityRole="button" onPress={() => setRate(r => (r === 1 ? 1.5 : r === 1.5 ? 2 : 1))} accessibilityLabel={$t("app.chat.VoiceNote.voice_speed", "Voice speed")}><Ev motionKey="hush.voice_speed" kind="pop" trigger={rate}><Text style={{ color: fg, fontWeight: '700' }}>{rate}×</Text></Ev></Pressable>
    </View>
  );
}

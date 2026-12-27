// Voice notes: hold-to-record (expo-audio), sent via the offline-safe outbox; playback with 1×/1.5×/2× speed (Voice Speed).
import { useOneSound } from '../lib/oneSound';
import { vfs } from '../theme/tokens';
import { opening } from '../lib/ownWindow';
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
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
import { useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { useEngineValues } from '../lib/socialEngines';
import { nextSpeed, packWave, readWave } from '../lib/voiceWave';
import { VoiceWave } from '../components/engines/VoiceWave';
import { VoiceSculpture } from '../components/engines/LiveReal';
import { StoryLamp } from '../components/engines/live27/homeChat';
import { MoModal } from '../lib/motion';
import { loopWorn } from '../theme/skyline'; import { ON_SUN, SUN } from './loopRoom';

export function useVoiceRecorder(onDone: (file: { uri: string; durationSec: number; /** how loud it was (voiceLooks) */ wave?: string; /** loudness in decibels, one for every 60 ms (only when asked for) */ loud?: number[] }) => void, onError: (m: string) => void, maxOverride?: number, /** also hand over how loud it was: lips follow it (moving people) */ meter?: boolean) {
  const looks = useSwitch('voiceLooks') || !!meter; const rec = useAudioRecorder(looks ? METERED : RecordingPresets.HIGH_QUALITY); const loud = useRef<number[]>([]); const [on, setOn] = useState(false); const noteMax = useLimit('voiceNoteMaxSec', 300); const maxSec = maxOverride ?? noteMax;   // L992 Namma Voice passes its own limit
  const covered = useCovered(); const now = useRef({ rec, covered, maxSec, onDone, onError }); now.current = { rec, covered, maxSec, onDone, onError };
  const held = useRef(false); const release = () => { if (held.current) { held.current = false; audio.endRecording(); } };
  useEffect(() => release, []);  // leaving the screen mid-recording gives the speaker back
  const gone = useRef(false); useEffect(() => { gone.current = false; return () => { gone.current = true; stop(false); }; }, []);   // left the screen, also while the recorder was starting: ended, dropped, never sent
  const [{ start, stop }] = useState(() => recordCtl({
    allow: async () => { let p = await AudioModule.getRecordingPermissionsAsync(); if (!p.granted) { opening(); p = await AudioModule.requestRecordingPermissionsAsync(); } if (!p.granted && !p.canAskAgain) offInSettings('mic'); return p.granted; },
    begin: async () => { await audio.beginRecording(); held.current = true; try { const r = now.current.rec; loud.current = []; await r.prepareToRecordAsync(); r.record(); } catch (e) { release(); throw e; } },
    end: async () => { try { const r = now.current.rec; await r.stop(); return r.uri; } finally { release(); } },
    drop: uri => { try { new File(uri).delete(); } catch {} },
    covered: () => gone.current || now.current.covered, now: Date.now, maxSec: () => now.current.maxSec, onState: setOn, onDone: f => { const wave = packWave(loud.current); now.current.onDone({ ...f, ...(wave ? { wave } : {}), ...(meter ? { loud: loud.current } : {}) }); }, onError: m => now.current.onError(m),
  }));
  useEffect(() => { if (covered) stop(false); }, [covered, stop]);   // under the vault pad: stop and discard, never send
  useEffect(() => { if (!on) return; const t = setTimeout(() => stop(true), maxSec * 1000); return () => clearTimeout(t); }, [on, maxSec]);  // auto-stop at the admin limit
  useEffect(() => { if (!on || !looks) return; const t = setInterval(() => { try { const m = now.current.rec.getStatus().metering; if (typeof m === 'number') loud.current.push(m); } catch {} }, meter ? 60 : 100); return () => clearInterval(t); }, [on, looks]);
  return { on, start, stop };
}
const METERED = { ...RecordingPresets.HIGH_QUALITY, isMeteringEnabled: true };
const WAVES = new Map<string, string | null>();      // this session: a note is measured once
export function VoicePlayer({ uri, me, durationSec, msgId, wave, onAt }: { uri: string; me: boolean; durationSec?: number; /** a note in a chat: the server knows its sound */ msgId?: string; /** or it came with the message */ wave?: string; /** 0 to 1 while it plays (moving words), and whether it plays now */ onAt?: (at: number, playing: boolean) => void }) {
  const shapeOn = useSwitch('voiceSculpture'), lampOn = useSwitch('storyLamp') && !!(msgId || wave), [shape, setShape] = useState<'' | 'shape' | 'lamp'>(''); const looks = useSwitch('voiceLooks'), own = useEngineValues('voiceLooks'); const [seen, setSeen] = useState<string | null>(wave ?? (msgId && WAVES.get(msgId)) ?? null);
  useEffect(() => { if (!looks || seen || !msgId) return; if (WAVES.has(msgId)) { setSeen(WAVES.get(msgId) ?? null); return; } let live = true; call<{ wave: string | null }>('GET', `/messages/${msgId}/wave`).then(r => { WAVES.set(msgId, r.wave); if (live) setSeen(r.wave); }).catch(() => {}); return () => { live = false; }; }, [looks, msgId]);
  const levels = useMemo(() => readWave(seen), [seen]);
  const player = useAudioPlayer(uri, looks ? { updateInterval: 120 } : undefined); const st = useAudioPlayerStatus(player); const [rate, setRate] = useState(1); useOneSound(player);   // one sound app-wide, stops behind other screens
  const covered = useCovered(); useEffect(() => { if (covered) try { player.pause(); } catch {} if (covered) setShape(''); }, [covered]);
  useEffect(() => { try { player.setPlaybackRate(rate); } catch {} }, [rate]);
  const fg = me ? '#fff' : CC.ink; const pct = st.duration ? (st.currentTime / st.duration) * 100 : 0; useEffect(() => { onAt?.(pct / 100, !!st.playing); }, [pct, st.playing]);
  const jump = (at: number) => { const all = st.duration || durationSec || 0; if (all) player.seekTo(at * all); };
  const press = () => (st.playing ? player.pause() : (st.currentTime >= (st.duration || 0) - 0.1 && player.seekTo(0), audio.playback().then(() => player.play())));
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 220 }}>
      <Pressable accessibilityRole="button" onPress={press} accessibilityLabel={st.playing ? 'Pause voice note' : 'Play voice note'} hitSlop={5} style={{ width: loopWorn() ? 42 : 38, height: loopWorn() ? 42 : 38, borderRadius: 21, backgroundColor: loopWorn() ? SUN : me ? 'rgba(255,255,255,.2)' : CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}>
        <Ev motionKey="hush.voice_playback" kind="pop" trigger={st.playing}><ChatIcon name={st.playing ? 'pause' : 'play'} size={18} color={loopWorn() ? ON_SUN : me ? '#fff' : CC.teal} /></Ev>
      </Pressable>
      <View style={{ flex: 1 }}>
        {looks ? <VoiceWave levels={levels} at={pct / 100} look={own.voiceLook} color={me ? '#fff' : CC.teal} dim={me ? 'rgba(255,255,255,.45)' : CC.line} onJump={jump} />
          : <View style={{ height: 4, borderRadius: 2, backgroundColor: me ? 'rgba(255,255,255,.3)' : CC.line }}><View style={{ width: `${pct}%`, height: 4, borderRadius: 2, backgroundColor: me ? '#fff' : CC.teal }} /></View>}
        <Text style={{ color: fg, fontSize: vfs(11), marginTop: 4 }}>{Math.round(st.currentTime || 0)}s / {Math.round(st.duration || durationSec || 0)}s</Text>
      </View>
      <Pressable accessibilityRole="button" hitSlop={12} onPress={() => setRate(r => (looks ? nextSpeed(r, own.voiceTop) : r === 1 ? 1.5 : r === 1.5 ? 2 : 1))} accessibilityLabel={$t("app.chat.VoiceNote.voice_speed", "Voice speed")}><Ev motionKey="hush.voice_speed" kind="pop" trigger={rate}><Text style={{ color: fg, fontWeight: '700' }}>{rate}×</Text></Ev></Pressable>
      {shapeOn && looks && levels ? <Pressable accessibilityRole="button" hitSlop={12} onPress={() => setShape('shape')} accessibilityLabel={$t('app.chat.VoiceNote.shape', 'See this voice note as a shape')}><ChatIcon name="star" size={18} color={fg} /></Pressable> : null}
      {lampOn ? <Pressable accessibilityRole="button" hitSlop={12} onPress={() => setShape('lamp')} accessibilityLabel={$t('app.chat.VoiceNote.lamp', 'Play this voice note with a story lamp')}><ChatIcon name="spark" size={18} color={fg} /></Pressable> : null}
      {shape === 'lamp' || (shape && levels) ? <MoModal visible transparent animationType="fade" onRequestClose={() => setShape('')}><View style={{ flex: 1, justifyContent: 'center', padding: 16, gap: 12, backgroundColor: 'rgba(4,4,9,.94)' }}>{shape === 'lamp' ? <StoryLamp sec={st.duration || durationSec || 0} at={st.playing ? pct / 100 : null} /> : <VoiceSculpture levels={levels!} sec={st.duration || durationSec || 0} at={st.playing ? pct / 100 : null} />}
        <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 28 }}><Pressable accessibilityRole="button" onPress={press} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '700' }}>{st.playing ? $t('app.chat.VoiceNote.pause', 'Pause') : $t('app.chat.VoiceNote.play', 'Play')}</Text></Pressable><Pressable accessibilityRole="button" onPress={() => setShape('')} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '700' }}>{$t('app.chat.VoiceNote.close', 'Close')}</Text></Pressable></View></View></MoModal> : null}
    </View>
  );
}

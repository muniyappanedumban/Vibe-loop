// AI-area gaps (GAPS_BY_AREA, tab vibeloop4): voice intro on a profile (L1272, features.voiceIntro), a voice note on one's own photo post (L1166,
// features.voiceCaption), plain reasons after a low Loop Score (L1627, features.loopWhy) and Talk Card (L1266, features.talkCard + speechInput:
// a voice note turned into words with our own speech-to-text). Every part hides itself while its switch is off; nothing here is a paid service.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { AudioPlayer } from './AudioPlayer';
import { Btn, Card, Chip } from './UI';
import { C, S, T } from '../theme/tokens';

const on = (k: string) => (c: any) => c.cfg.features?.[k] === true;
type Clip = { url: string; sec?: number };

function Recorder({ title, onClip, show }: { title: string; onClip: (c: Clip) => Promise<unknown>; show: (m: string) => void }) {
  const [busy, setBusy] = useState(false);
  const rec = useVoiceRecorder(async f => {
    setBusy(true);
    try { const up = await uploadMedia(f.uri, 'audio/m4a', 'voice.m4a'); await onClip({ url: up.url, sec: f.durationSec }); }
    catch (e: any) { show(e?.message ?? 'Not saved'); } finally { setBusy(false); }
  }, show);
  return <Btn small kind={rec.on ? 'danger' : 'ghost'} icon="mic" disabled={busy} title={busy ? $t("app.components.VoiceBits.saving", "Saving…") : rec.on ? $t("app.components.VoiceBits.stop", "Stop and save") : title}
    onPress={() => (rec.on ? rec.stop(true) : rec.start())} />;
}

/** EditProfile: record, replace or remove one's voice intro (30 s at most; the server checks). */
export function VoiceIntroEditor({ me }: { me?: string }) {
  const ok = useConfig(on('voiceIntro')); const [clip, setClip] = useState<Clip | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (ok && me && online()) call<Clip>('GET', `/users/${me}/voice-intro`).then(setClip).catch(() => setClip(null)); }, [ok, me]);
  if (!ok) return null;
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{$t("app.components.VoiceBits.voice_intro", "Voice intro")}</Text>
    <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.components.VoiceBits.voice_intro_sub", "Say hello in up to 30 seconds. Only people who can see your profile hear it.")}</Text>
    {clip ? <AudioPlayer url={clip.url} title={$t("app.components.VoiceBits.voice_intro", "Voice intro")} durationSec={clip.sec} /> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}>
      <Recorder title={clip ? $t("app.components.VoiceBits.record_again", "Record again") : $t("app.components.VoiceBits.record", "Record")} show={setMsg}
        onClip={c => call<Clip>('PUT', '/me/voice-intro', { mediaUrl: c.url }).then(setClip)} />
      {clip ? <Btn small kind="ghost" title={$t("app.components.VoiceBits.remove", "Remove")} onPress={() => call('DELETE', '/me/voice-intro').then(() => setClip(null)).catch(e => setMsg(e.message))} /> : null}
    </View>
    {msg ? <Text style={[T.small, { color: C.danger, marginTop: 6 }]}>{msg}</Text> : null}
  </Card>;
}

/** Someone's profile: their voice intro, when there is one and you may see the profile. */
export function VoiceIntroPlayer({ uid }: { uid?: string }) {
  const ok = useConfig(on('voiceIntro')); const [clip, setClip] = useState<Clip | null>(null);
  useEffect(() => { setClip(null); if (ok && uid && online()) call<Clip>('GET', `/users/${uid}/voice-intro`).then(setClip).catch(() => {}); }, [ok, uid]);
  if (!ok || !clip) return null;
  return <View style={{ marginTop: S.md }}><AudioPlayer url={clip.url} title={$t("app.components.VoiceBits.voice_intro", "Voice intro")} durationSec={clip.sec} /></View>;
}

/** A photo post opened on its own (Comments): its voice note, and for its author a way to add or remove one. */
export function PostVoiceNote({ pid, mine }: { pid?: string; mine?: boolean }) {
  const ok = useConfig(on('voiceCaption')); const [clip, setClip] = useState<Clip | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { setClip(null); if (ok && pid && online()) call<Clip>('GET', `/posts/${pid}/voice-caption`).then(setClip).catch(() => {}); }, [ok, pid]);
  if (!ok || (!clip && !mine)) return null;
  return <View style={{ marginBottom: S.md }}>
    {clip ? <AudioPlayer url={clip.url} title={$t("app.components.VoiceBits.voice_note", "Voice note")} durationSec={clip.sec} /> : null}
    {mine ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}>
      <Recorder title={clip ? $t("app.components.VoiceBits.record_again", "Record again") : $t("app.components.VoiceBits.add_voice_note", "Add a voice note")} show={setMsg}
        onClip={c => call<Clip>('PUT', `/posts/${pid}/voice-caption`, { mediaUrl: c.url }).then(setClip)} />
      {clip ? <Btn small kind="ghost" title={$t("app.components.VoiceBits.remove", "Remove")} onPress={() => call('DELETE', `/posts/${pid}/voice-caption`).then(() => setClip(null)).catch(e => setMsg(e.message))} /> : null}
    </View> : null}
    {msg ? <Text style={[T.small, { color: C.danger }]}>{msg}</Text> : null}
  </View>;
}

/** LoopDetail, for its creator: why the score is low, in plain words. */
export function LoopWhyCard({ lid }: { lid?: string }) {
  const ok = useConfig(on('loopWhy')); const [d, setD] = useState<{ reasons: string[] } | null>(null);
  useEffect(() => { setD(null); if (ok && lid && online()) call<{ reasons: string[] }>('GET', `/loops/${lid}/why`).then(setD).catch(() => {}); }, [ok, lid]);
  if (!ok || !d || !d.reasons.length) return null;
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.components.VoiceBits.why_low", "Why this Loop scored low")}</Text>
    {d.reasons.map(r => <Text key={r} style={[T.small, { marginTop: 6 }]}>• {r}</Text>)}
  </Card>;
}

/** Talk Card: say it, and the words come back to write on a Mood or a Drop (our own speech-to-text; the clip is deleted after). */
// Talk Card styles (21 Dec, vibeloop8; talkCardStyles OFF): after speaking, one tap puts the words on a ready card look.
const TALK_STYLES: [string, () => string, string][] = [['calm', () => $t('app.components.VoiceBits.style_calm', 'Calm'), '#0E1838'], ['loud', () => $t('app.components.VoiceBits.style_loud', 'Loud'), '#FF3D9A'], ['sunny', () => $t('app.components.VoiceBits.style_sunny', 'Sunny'), '#FFC23D'], ['fresh', () => $t('app.components.VoiceBits.style_fresh', 'Fresh'), '#14B88D'], ['deep', () => $t('app.components.VoiceBits.style_deep', 'Deep'), '#6C3BFF']];
export function TalkCardButton({ onText, onStyle }: { onText: (t: string) => void; onStyle?: (bg: string) => void }) {
  const ok = useConfig(c => c.cfg.features?.talkCard === true && c.cfg.features?.speechInput === true);
  const styled = useConfig(c => c.cfg.features?.talkCardStyles === true) && !!onStyle; const [said, setSaid] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  if (!ok) return null;
  return <View style={{ marginVertical: 6 }}>
    <Recorder title={$t("app.components.VoiceBits.talk_card", "Say it instead")} show={setMsg}
      onClip={c => call<{ text: string }>('POST', '/speech/transcribe', { url: c.url }).then(r => r.text ? (onText(r.text), setSaid(true)) : setMsg($t("app.components.VoiceBits.not_heard", "Didn't catch that. Try again.")))} />
    {styled && said ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{TALK_STYLES.map(([k, name, bg]) => <Chip key={k} label={name()} onPress={() => onStyle!(bg)} />)}</View> : null}
    {msg ? <Text style={[T.small, { color: C.danger }]}>{msg}</Text> : null}
  </View>;
}

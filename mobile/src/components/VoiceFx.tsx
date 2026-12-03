// Voice changer (A/M26): the choice while making a video Drop, and what its author sees while the Drop waits. Strict OFF: features.voiceEffects.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { Btn, Card, Chip } from './UI';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { VOICES, voiceFailed, voiceOf, waitsForVoice, type Voice, type VoiceStop } from '../lib/voiceFx';

const name = (v: Voice) => ({ deep: $t("app.components.VoiceFx.deep", "Deep"), high: $t("app.components.VoiceFx.high", "High"), robot: $t("app.components.VoiceFx.robot", "Robot"), echo: $t("app.components.VoiceFx.echo", "Echo") })[v];
export const stopText = (s: VoiceStop) => s === 'blink' ? $t("app.components.VoiceFx.only_drops", "A voice effect works on a Drop only. Choose Normal to go on.")
  : s === 'one' ? $t("app.components.VoiceFx.one_video", "A voice effect needs one video by itself. Remove the others or choose Normal.") : $t("app.components.VoiceFx.no_collab", "A video with a voice effect can't have a co-creator. Remove them or choose Normal.");

/** Stays on the page while a voice is chosen, so it can always be taken back. */
export function VoicePick({ edit, drop, onPick }: { edit: any; drop: boolean; onPick: (v: Voice | undefined) => void }) {
  const on = useConfig(x => (x.cfg.features as any).voiceEffects === true && (x.cfg.features as any).videoRender !== false); const now = voiceOf(edit);
  if (!now && !(on && drop)) return null;
  return <><Text style={[T.tiny, { marginTop: 12, marginBottom: 6 }]}>{$t("app.components.VoiceFx.voice", "VOICE")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
      <Chip label={$t("app.components.VoiceFx.normal", "Normal")} active={!now} onPress={() => onPick(undefined)} />
      {VOICES.map(v => <Chip key={v} label={name(v)} active={now === v} onPress={() => onPick(v)} />)}
    </View>
    <Text style={[T.small, { marginTop: 6 }]}>{$t("app.components.VoiceFx.not_a_disguise", "For fun, not a disguise: somebody could work out your real voice. Your Drop goes out once the effect is made.")}</Text></>;
}

/** Instead of a publish time: what the Drop waits for and, if the effect didn't work, the way out. */
export function VoiceWait({ post, onDone, show }: { post: any; onDone: () => void; show: (m: string, k?: 'ok' | 'err') => void }) {
  const [busy, setBusy] = useState(false); const [sure, setSure] = useState(false);
  if (!waitsForVoice(post)) return null;
  const off = () => { if (busy) return; setBusy(true); call('POST', `/posts/${encodeURIComponent(post.id)}/voice-off`).then(() => { show($t("app.components.VoiceFx.goes_out", "It goes out with your own voice in a moment, or at the time you chose")); onDone(); }, e => show(e.message, 'err')).finally(() => { setBusy(false); setSure(false); }); };
  return <Card style={{ marginBottom: 12 }}>
    <Text style={{ fontWeight: '700', color: C.ink }}>{voiceFailed(post) ? $t("app.components.VoiceFx.failed", "The voice effect didn't work") : $t("app.components.VoiceFx.being_made", "The voice effect is being made")}</Text>
    <Text style={T.small}>{voiceFailed(post) ? $t("app.components.VoiceFx.failed_sub", "Nobody else has seen this Drop. You can publish it with your own voice, or delete it.") : $t("app.components.VoiceFx.being_made_sub", "Only you can see this Drop until then. It goes out by itself, or at the time you chose.")}</Text>
    {!voiceFailed(post) ? null : !sure ? <Btn small title={$t("app.components.VoiceFx.without", "Publish without the effect")} onPress={() => setSure(true)} style={{ marginTop: 10, alignSelf: 'flex-start' }} />
      : <><Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 10 }]}>{$t("app.components.VoiceFx.sure", "People will hear your real voice.")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small disabled={busy} title={$t("app.components.VoiceFx.publish", "Publish")} onPress={off} /><Btn small kind="ghost" disabled={busy} title={$t("app.components.VoiceFx.keep", "Not now")} onPress={() => setSure(false)} /></View></>}
  </Card>;
}

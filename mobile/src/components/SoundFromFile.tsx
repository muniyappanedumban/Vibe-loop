// Soundlab: a part of a song of yours, or the sound of one of your videos (POST /sounds/clip; features.soundClips, OFF).
// The result goes through the same rights form and check as a recording. Everyone can turn this off for themselves.
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { Card, Btn, Toggle } from './UI';
import { T } from '../theme/tokens';
import { TrimBar } from './TrimBar';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';

export type FileSound = { uri: string; url: string; sec: number };
type Src = { url: string; name: string; dur: number; start: number; end: number };

export function SoundFromFile({ maxSec, disabled, onClip }: { maxSec: number; disabled?: boolean; onClip: (c: FileSound) => void }) {
  const [src, setSrc] = useState<Src | null>(null); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState(''); const [mine, setMine] = useState<boolean | null>(null);
  const here = useRef(true); useEffect(() => { here.current = true; call<any>('GET', '/me/profile').then(p => { if (here.current) setMine(p.sound_clips !== false); }, () => {}); return () => { here.current = false; }; }, []);
  const run = async (what: string, f: () => Promise<void>) => { if (busy) return; setBusy(what); setMsg(''); try { await f(); } catch (e: any) { if (here.current) setMsg(e?.message ?? $t("app.components.SoundFromFile.did_not_work", "That didn't work. Try again.")); } finally { if (here.current) setBusy(''); } };
  const pick = (kind: 'audio' | 'video') => run($t("app.components.SoundFromFile.uploading", "Uploading…"), async () => {
    let m: { uri: string; mime: string; name: string } | null = null;
    if (kind === 'video') m = await pickMedia('gallery', 'videos');
    else { const r = await require('expo-document-picker').getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true, multiple: false }); const a = r.canceled ? null : r.assets[0]; if (a) m = { uri: a.uri, mime: a.mimeType ?? 'audio/mp4', name: a.name }; }
    if (!m || !here.current) return;
    const up = await uploadMedia(m.uri, m.mime, m.name); if (!here.current) return; const dur = Number(up.durationSec) || 0;
    if (dur < 1) { setSrc(null); setMsg($t("app.components.SoundFromFile.no_length", "The length of this file can't be read. Try another one.")); return; }
    setSrc({ url: up.url, name: m.name, dur, start: 0, end: Math.min(dur, maxSec) });
  });
  const cut = () => run($t("app.components.SoundFromFile.cutting", "Cutting…"), async () => {
    const r = await call<{ mediaUrl: string; view?: string; durationSec?: number }>('POST', '/sounds/clip', { mediaUrl: src!.url, start: src!.start, end: src!.end });
    if (!here.current) return; onClip({ uri: r.view ?? r.mediaUrl, url: r.mediaUrl, sec: Math.round(r.durationSec ?? src!.end - src!.start) }); setSrc(null);
  });
  const turn = (v: boolean) => run($t("app.components.SoundFromFile.saving", "Saving…"), async () => { await call('PATCH', '/me/profile', { sound_clips: v }); if (here.current) { setMine(v); if (!v) setSrc(null); } });
  return <Card style={{ marginTop: 14 }}><View testID="sound-from-file">
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <View style={{ flex: 1 }}><Text style={T.h3}>{$t("app.components.SoundFromFile.title", "Sound from a file")}</Text><Text style={T.small}>{$t("app.components.SoundFromFile.sub", "Cut a part of a song, or take the sound from a video of yours")}</Text></View>
      {mine === null ? null : <Toggle value={mine} onChange={turn} label={$t("app.components.SoundFromFile.title", "Sound from a file")} />}
    </View>
    {mine === false ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
      <Btn small kind="ghost" icon="music" title={$t("app.components.SoundFromFile.song", "Choose a song")} disabled={!!busy || disabled} onPress={() => pick('audio')} />
      <Btn small kind="ghost" icon="film" title={$t("app.components.SoundFromFile.video", "Choose a video")} disabled={!!busy || disabled} onPress={() => pick('video')} />
    </View>}
    {src ? <View style={{ marginTop: 8 }}><Text numberOfLines={1} style={T.small}>{src.name}</Text>
      <TrimBar key={src.url} duration={src.dur} start={src.start} end={src.end} maxLen={maxSec} onChange={(start, end) => setSrc(s => (s ? { ...s, start, end } : s))} />
      <Btn small title={$t("app.components.SoundFromFile.use", "Use this part")} disabled={!!busy || disabled} onPress={cut} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></View> : null}
    {busy || msg ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8 }]}>{busy || msg}</Text> : null}
  </View></Card>;
}

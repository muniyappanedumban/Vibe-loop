// CALLS_15DEC #13: trim a video before sending it in a chat (features.chatVideoTrim, OFF). Pull the two ends of TrimBar to keep a part,
// or mute it. The server makes a new private copy (POST /media/chat-clip); the original is not changed.
// "Send as is" skips it, so the chat's usual send, offline queue and progress stay the same.
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Platform, ScrollView, Switch, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useVideoPlayer, VideoView } from 'expo-video';
import { MoModal } from '../lib/motion';
import { t as $t } from '../lib/config';
import { call, useSession } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import { clipSource } from '../lib/showUrl';
import { TrimBar } from '../components/TrimBar';
import { Btn } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import type { PickedMedia } from '../lib/media';
import { clipBody } from './videoTrim';

const K = 'app.chat.VideoTrimSheet.';
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

async function fetchCopy(url: string, mime: string, ext: string): Promise<{ uri: string; size?: number }> {
  const { apiUrl, token } = useSession.getState(); const headers = { authorization: `Bearer ${token}` };
  if (Platform.OS === 'web') { const r = await fetch(apiUrl + url, { headers }); if (!r.ok) throw new Error('fetch'); const b = await r.blob(); return { uri: URL.createObjectURL(b), size: b.size }; }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + url, new Directory(Paths.cache), { headers }); return { uri: f.uri, size: f.size ?? undefined };
}

/** Resolves with the video to send (trimmed, or as it was), or null when the person cancels. */
export function VideoTrimSheet({ video, onDone }: { video: PickedMedia | null; onDone: (v: PickedMedia | null) => void }) {
  const ins = useSafeAreaInsets(); const dur = video?.durationSec ?? 0;
  const [start, setStart] = useState(0); const [end, setEnd] = useState(dur); const [mute, setMute] = useState(false); const cover = false;   // chat videos have no cover yet: the server can make one (coverAt), the chat can't show it
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { setStart(0); setEnd(video?.durationSec ?? 0); setMute(false); setErr(''); setBusy(false); }, [video?.uri]);
  const player = useVideoPlayer(video ? clipSource(video.uri) : null, p => { p.loop = true; p.muted = true; });
  useEffect(() => { try { player.muted = mute; player.currentTime = start; } catch {} }, [player, start, mute]);
  if (!video) return null;
  const changed = clipBody('x', dur, start, end, mute, cover) !== null;
  const send = async () => {
    if (!changed) return onDone(video);
    setBusy(true); setErr('');
    try {
      const up = (await uploadMedia(video.uri, video.mime, video.name)).url;
      const r = await call<{ url: string; cover?: string }>('POST', '/media/chat-clip', clipBody(up, dur, start, end, mute, cover), 120000);
      const got = await fetchCopy(r.url, 'video/mp4', 'mp4');
      onDone({ ...video, uri: got.uri, size: got.size ?? video.size, name: `trimmed-${Date.now()}.mp4`, mime: 'video/mp4', durationSec: end - start, ...(r.cover ? { coverUrl: r.cover } : {}) } as PickedMedia);
    } catch (e: any) { setErr(e?.message && e.message !== 'fetch' ? e.message : $t(K + 'failed', 'The video could not be trimmed. Try again, or send it as it is.')); setBusy(false); }
  };
  return <MoModal visible animationType="slide" onRequestClose={() => onDone(null)}><View style={{ flex: 1, backgroundColor: C.bg }}>
    <ScrollView style={{ flex: 1 }} contentContainerStyle={{ padding: S.lg, paddingTop: S.xl + ins.top }}>
      <Text style={T.h2}>{$t(K + 'title', 'Trim the video')}</Text>
      <View style={{ marginTop: S.md, borderRadius: 12, overflow: 'hidden', backgroundColor: C.night, aspectRatio: video.width && video.height ? video.width / video.height : 16 / 9, maxHeight: 360 }}>
        <VideoView player={player} style={{ flex: 1 }} contentFit="contain" nativeControls={false} accessibilityLabel={$t(K + 'video', 'The video you picked')} />
      </View>
      {dur > 1 ? <View style={{ marginTop: S.md }}>
        <TrimBar duration={dur} start={start} end={end} maxLen={dur} onChange={(s, e) => { setStart(s); setEnd(e); }} />
        <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'keeps', 'Keeps {a} to {b}').replace('{a}', mmss(start)).replace('{b}', mmss(end))}</Text>
      </View> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.md, minHeight: 44 }}>
        <Text style={T.body}>{$t(K + 'mute', 'Send without sound')}</Text><Switch value={mute} onValueChange={setMute} accessibilityLabel={$t(K + 'mute', 'Send without sound')} />
      </View>
    </ScrollView>
    <View style={{ backgroundColor: C.bg, paddingHorizontal: S.lg, paddingTop: S.sm, paddingBottom: S.md + ins.bottom }}>
      {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
        {busy ? <ActivityIndicator /> : <Btn title={changed ? $t(K + 'send_trimmed', 'Send trimmed video') : $t(K + 'send_plain', 'Send as is')} onPress={send} />}
        <Btn kind="ghost" title={$t(K + 'cancel', 'Cancel')} disabled={busy} onPress={() => onDone(null)} />
      </View>
    </View>
  </View></MoModal>;
}

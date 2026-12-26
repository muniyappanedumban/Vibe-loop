// CALLS_15DEC #13: trim a video before sending it in a chat (features.chatVideoTrim, OFF). Pull the two ends of TrimBar to keep a part,
// mute it, put words and stickers over it, or take a cover picture from the middle of the kept part (the chat shows it). The server makes a new private copy (POST /media/chat-clip); the original is not changed.
// "Send as is" skips it, so the chat's usual send, offline queue and progress stay the same.
import { useOneSound } from '../lib/oneSound';
import { PAGE_COL, PAGE_MAX } from '../lib/sheetRoom';
import React, { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, ScrollView, Switch, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useVideoPlayer, VideoView } from 'expo-video';
import { MoModal } from '../lib/motion';
import { t as $t, useFeature } from '../lib/config';
import { BinSpot, TouchBar, TouchLayers } from '../components/TouchLayers';
import { ScrollHostCtx } from '../components/ScrollHost';
import { HINT, frame, toLayers } from '../lib/touchLayers';
import { MAX_DROP, type Layer } from '../lib/layers';
import type { EdLayer } from '../lib/layerDoc';
import { ARTS } from './MarkupSheet';
import { CanvasArt } from '../components/CanvasArt';
import { call, useSession } from '../lib/api';
import { madeFrom } from '../lib/mineMark';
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
  if (Platform.OS === 'web') { const r = await fetch(apiUrl + url, { headers }); if (!r.ok) throw new Error('fetch'); const b = await r.blob(); return { uri: madeFrom(URL.createObjectURL(b), url), size: b.size }; }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + url, new Directory(Paths.cache), { headers }); return { uri: madeFrom(f.uri, url), size: f.size ?? undefined };
}

/** Resolves with the video to send (trimmed, or as it was), or null when the person cancels. */
export function VideoTrimSheet({ video, onDone }: { video: PickedMedia | null; onDone: (v: PickedMedia | null) => void }) {
  const ins = useSafeAreaInsets(); const dur = video?.durationSec ?? 0;
  const [start, setStart] = useState(0); const [end, setEnd] = useState(dur); const [mute, setMute] = useState(false); const [cover, setCover] = useState(false);
  // words and stickers over the clip: the same hand tools as a chat photo (features.chatPhotoLayers, under chatMarkup)
  const layersOn = useFeature('chatPhotoLayers'), markupOn = useFeature('chatMarkup'); const handOn = layersOn && markupOn; const [hand, setHand] = useState<Layer[]>([]); const [hAt, setHAt] = useState(-1); const [hEdit, setHEdit] = useState(false);
  const [bin, setBin] = useState<boolean | null>(null); const [hold, setHold] = useState(false); const win = useWindowDimensions();
  const host = useMemo(() => ({ reveal: () => {}, hold: setHold }), []); const fit = useState<{ current: (l: EdLayer) => EdLayer }>(() => ({ current: l => l }))[0];
  const box = frame(video?.width && video?.height ? video.width / video.height : 16 / 9, Math.min(win.width, PAGE_MAX) - 2 * S.lg, 360); const hands = toLayers(hand);
  const addHand = (l: Partial<Layer>) => { if (hand.length >= MAX_DROP) return; const n = { id: `h${Date.now()}`, x: 0.5, y: 0.5, scale: l.kind === 'art' ? 2 : 1, ...l } as unknown as Layer; setHand(h => [...h, n]); setHAt(hand.length); setHEdit(l.kind === 'text'); };
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { setStart(0); setEnd(video?.durationSec ?? 0); setMute(false); setCover(false); setHand([]); setHAt(-1); setHEdit(false); setErr(''); setBusy(false); }, [video?.uri]);
  const player = useVideoPlayer(video ? clipSource(video.uri) : null, p => { p.loop = true; p.muted = true; }); useOneSound(player);
  useEffect(() => { try { player.muted = mute; player.currentTime = start; } catch {} }, [player, start, mute]);
  if (!video) return null;
  const changed = clipBody('x', dur, start, end, mute, cover, hands) !== null;
  const send = async () => {
    if (!changed) return onDone(video);
    setBusy(true); setErr('');
    try {
      const up = (await uploadMedia(video.uri, video.mime, video.name)).url;
      const r = await call<{ url: string; cover?: string }>('POST', '/media/chat-clip', clipBody(up, dur, start, end, mute, cover, hands), 120000);
      const got = await fetchCopy(r.url, 'video/mp4', 'mp4');
      onDone({ ...video, uri: got.uri, size: got.size ?? video.size, name: `trimmed-${Date.now()}.mp4`, mime: 'video/mp4', durationSec: end - start, ...(r.cover ? { coverUrl: r.cover } : {}) } as PickedMedia);
    } catch (e: any) { setErr(e?.message && e.message !== 'fetch' ? e.message : $t(K + 'failed', 'The video could not be trimmed. Try again, or send it as it is.')); setBusy(false); }
  };
  return <MoModal typed visible animationType="slide" onRequestClose={() => onDone(null)}><View style={{ flex: 1, backgroundColor: C.bg }}>
    <ScrollHostCtx.Provider value={host}><ScrollView keyboardShouldPersistTaps="handled" scrollEnabled={!hold} style={{ flex: 1 }} contentContainerStyle={{ ...PAGE_COL, padding: S.lg, paddingTop: S.xl + ins.top }}>
      <Text style={T.h2}>{$t(K + 'title', 'Trim the video')}</Text>
      <View style={{ marginTop: S.md, alignSelf: 'center' }}>
        <View style={{ width: box.w, height: box.h, borderRadius: 12, overflow: 'hidden', backgroundColor: C.night }}>
          <VideoView player={player} style={{ width: box.w, height: box.h }} contentFit="contain" nativeControls={false} accessibilityLabel={$t(K + 'video', 'The video you picked')} />
          {handOn ? <TouchLayers list={hand} onChange={setHand} w={box.w} h={box.h} at={hAt} setAt={i => { setHAt(i); setHEdit(false); }} onUndo={() => setHand(h => h.slice(0, -1))} onBin={setBin} fit={fit} locked={[]} onEdit={() => setHEdit(true)} onSize={l => setHand(h => h.map(x => ((x as any).id === (l as any).id ? (l as unknown as Layer) : x)))} /> : null}
        </View>{handOn ? <BinSpot over={bin} w={box.w} h={box.h} /> : null}
      </View>
      {handOn ? <View>
        <TouchBar list={hand} onChange={setHand} at={hAt} setAt={setHAt} onAddText={() => addHand({ kind: 'text', value: $t('app.screens.Studio.your_text', 'Your text') + HINT, color: '#FFFFFF', outline: true })} editing={hEdit} setEditing={setHEdit} locked={[]} fit={fit} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }} accessibilityLabel={$t('app.chat.MarkupSheet.stickers', 'Stickers')}>
          {ARTS.map(a => <Pressable key={a} onPress={() => addHand({ kind: 'art', value: a })} accessibilityRole="button" accessibilityLabel={$t('app.chat.MarkupSheet.add_sticker', 'Add {e}').replace('{e}', a)} style={{ width: 52, height: 52, alignItems: 'center', justifyContent: 'center', borderRadius: 14, backgroundColor: C.surface }}><CanvasArt art={a} size={40} /></Pressable>)}
        </View>
      </View> : null}
      {dur > 1 ? <View style={{ marginTop: S.md }}>
        <TrimBar duration={dur} start={start} end={end} maxLen={dur} onChange={(s, e) => { setStart(s); setEnd(e); }} />
        <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'keeps', 'Keeps {a} to {b}').replace('{a}', mmss(start)).replace('{b}', mmss(end))}</Text>
      </View> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.md, minHeight: 44 }}>
        <Text style={T.body}>{$t(K + 'mute', 'Send without sound')}</Text><Switch value={mute} onValueChange={setMute} accessibilityLabel={$t(K + 'mute', 'Send without sound')} />
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 44 }}>
        <Text style={T.body}>{$t(K + 'cover', 'Cover picture from the middle')}</Text><Switch value={cover} onValueChange={setCover} accessibilityLabel={$t(K + 'cover', 'Cover picture from the middle')} />
      </View>
    </ScrollView></ScrollHostCtx.Provider>
    <View style={{ backgroundColor: C.bg, paddingHorizontal: S.lg, paddingTop: S.sm, paddingBottom: S.md + ins.bottom }}>
      {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
        {busy ? <ActivityIndicator /> : <Btn title={changed ? $t(K + 'send_trimmed', 'Send trimmed video') : $t(K + 'send_plain', 'Send as is')} onPress={send} />}
        <Btn kind="ghost" title={$t(K + 'cancel', 'Cancel')} disabled={busy} onPress={() => onDone(null)} />
      </View>
    </View>
  </View></MoModal>;
}

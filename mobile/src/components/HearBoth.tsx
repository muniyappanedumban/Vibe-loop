// Making a video: 8 seconds as filmed and with the choices, side by side in time (backend /sound/try). The video is sent once; a new choice only asks again.
import { useOneSound } from '../lib/oneSound';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import { saveBase64 } from '../lib/soundNative';
import { audio } from '../lib/sound';
import { SpeakerBtn } from './SpeakerBtn';
import { Btn, Segmented } from './UI';
import { R, S, T } from '../theme/tokens';

const K = 'app.components.HearBoth.';
type Both = { before: string; after: string; key: string };
export function HearBoth({ file, edit }: { file: { uri: string; mime?: string; name?: string }; edit: any }) {
  const [both, setBoth] = useState<Both | null>(null); const [side, setSide] = useState<'before' | 'after'>('after'); const [busy, setBusy] = useState(''); const [err, setErr] = useState('');
  const sent = useRef<string | null>(null); const gone = useRef(false); useEffect(() => { gone.current = false; return () => { gone.current = true; }; }, []);
  const ask = { at: Math.max(0, edit.trimStart ?? 0), noise: edit.noise ?? 'off', eq: edit.eq ?? null, picture: edit.picture ?? 0, denoise: !!edit.denoise, loudness: edit.loudness ?? 'off' }; const key = JSON.stringify(ask);
  const player = useVideoPlayer(null, p => { p.loop = true; }); useOneSound(player); const [quiet, setQuiet] = useState(false);      // asked for to be heard: it starts with sound
  const play = (b: Both, s: 'before' | 'after', from = 0) => { try { player.replace(b[s]); player.currentTime = from; audio.playback().then(() => { if (!gone.current) player.play(); }).catch(() => {}); } catch { /* left the page */ } };
  const make = async () => { setErr(''); try {
    if (!sent.current) { setBusy($t(K + 'sending', 'Sending your video…')); sent.current = (await uploadMedia(file.uri, file.mime ?? 'video/mp4', file.name ?? (file.mime?.includes('quicktime') ? 'clip.mov' : file.mime?.includes('webm') ? 'clip.webm' : 'clip.mp4'))).url; }
    if (gone.current) return; setBusy($t(K + 'making', 'Making both versions…'));
    const r = await call<{ before: string; after: string }>('POST', '/sound/try', { url: sent.current, ...ask }); const b = { before: await saveBase64(r.before, 'video/mp4', 'mp4'), after: await saveBase64(r.after, 'video/mp4', 'mp4'), key };
    if (gone.current) return; setBoth(b); setSide('after'); play(b, 'after');
  } catch (e: any) { if (!gone.current) setErr(e?.message ?? $t(K + 'failed', 'It didn\'t work. Please try again.')); } finally { if (!gone.current) setBusy(''); } };
  const flip = (s: 'before' | 'after') => { if (!both || s === side) return; setSide(s); let at = 0; try { at = player.currentTime; } catch {} play(both, s, at); };
  return <View style={{ gap: S.sm }}>
    {both ? <><View><VideoView player={player} nativeControls={false} contentFit="contain" style={{ width: '100%', height: 220, borderRadius: R.md, backgroundColor: '#000' }} /><SpeakerBtn muted={quiet} onPress={() => { const q = !quiet; setQuiet(q); try { player.muted = q; } catch { /* left the page */ } }} style={{ position: 'absolute', right: 10, bottom: 10 }} /></View>
      <Segmented options={[{ key: 'before', label: $t(K + 'before', 'Before') }, { key: 'after', label: $t(K + 'after', 'After') }]} value={side} onChange={flip} /></> : null}
    {both && both.key === key ? null : <Btn small kind="ghost" disabled={!!busy} title={busy || (both ? $t(K + 'again', 'Hear the new choices') : $t(K + 'hear', 'Hear before and after'))} onPress={make} />}
    {err ? <Text accessibilityRole="alert" style={T.small}>{err}</Text> : null}
    {!both ? <Text style={T.small}>{$t(K + 'note', 'Eight seconds. Your video is sent to our server for this; only you can see it.')}</Text> : null}
  </View>;
}

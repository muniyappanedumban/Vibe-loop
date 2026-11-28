// Side-by-side Drop ("Duet", EM-13-052): record or pick your clip, our server joins it next to the original, then you
// post it with a credit to the creator. Off unless features.duets is on; creators can turn duets off for their Drops.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { T, S } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, useToast, NotReady } from '../components/UI';
import { VideoClip } from '../components/VideoClip';
import { call } from '../lib/api';
import { useFeature } from '../lib/config';
import { pickMany } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from './Studio';

export function Duet({ navigation, route }: any) {
  const pid: string = route?.params?.id; const on = useFeature('duets'); const { toast, show } = useToast();
  const [job, setJob] = useState<{ id: string; status: string; url?: string; error?: string; credit?: string } | null>(null);
  const [busy, setBusy] = useState(false); const [text, setText] = useState('');
  useEffect(() => { if (!job || !['queued', 'running'].includes(job.status)) return; const t = setTimeout(() => call<any>('GET', `/duets/${job.id}`).then(r => setJob(j => ({ ...j!, ...r }))).catch(() => {}), 2000); return () => clearTimeout(t); }, [job]);
  if (!on) return <Screen><Header title="Duet" /><NotReady always feature="Duets" why="Duets are switched off right now." /></Screen>;
  const start = async (source: 'camera' | 'gallery') => {
    try {
      const [f] = await pickMany(source, { allow: 'videos', max: 1 }); if (!f) return;
      setBusy(true); const up = await uploadMedia(f.uri, f.mime, f.name);
      const r = await call<any>('POST', `/posts/${pid}/duet`, { mediaUrl: up.url }); setJob(r); setText(r.credit ?? '');
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const post = async () => {
    setBusy(true);
    try { const p = await call<any>('POST', '/posts', { kind: 'motion', text: text.trim() || job!.credit, mediaUrl: job!.url, mediaKind: 'video' }); show('Posted'); setTimeout(() => navigation.replace('PostDetail', { id: p.id }), 500); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <Screen>
      <Header title="Duet" sub="Your clip next to theirs" />
      {!job ? <Card>
        <Text style={T.body}>Record or pick a video (up to 60 seconds). It plays on the right of the original, with their sound on top.</Text>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md }}>
          <Btn title={busy ? 'Uploading…' : 'Record'} disabled={busy} onPress={() => start('camera')} /><Btn kind="ghost" title="Pick a video" disabled={busy} onPress={() => start('gallery')} /></View>
      </Card> : job.status === 'done' && job.url ? <>
        <VideoClip uri={mediaUri(job.url)!} h={260} sound />
        <Field label="Caption" value={text} onChangeText={setText} maxLength={2200} />
        <Btn title={busy ? 'Posting…' : 'Post Duet'} disabled={busy} onPress={post} />
      </> : job.status === 'failed' ? <Card><Text style={T.body}>{job.error ?? 'Could not make the duet'}</Text><Btn small kind="ghost" title="Try another clip" onPress={() => setJob(null)} /></Card>
        : <Card><Text style={T.body}>Joining the clips… this takes about as long as the video.</Text></Card>}
      {toast}
    </Screen>
  );
}

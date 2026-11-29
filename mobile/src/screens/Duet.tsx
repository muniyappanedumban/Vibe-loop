// Duets (EM-13-052, API on dendo-01's task/duet-dendo-01): record or pick your own video to play side by side with a
// public video Drop. The server checks permission (author + account switch, no teens, no duet of a duet) and joins the
// two clips in the render worker; until that's done the feed plays both clips side by side.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useStore } from '../store/useStore';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from './Studio';
import { VideoClip } from '../components/VideoClip';

const why = (e: any) => e?.status === 503 ? 'Duets are switched off right now.' : e?.status === 403 ? 'The creator doesn\'t allow duets on this video.' : e?.status === 404 ? 'This video isn\'t available.' : e?.message ?? 'Something went wrong';

/** Side-by-side player for a duet Drop that hasn't been rendered yet. Returns null for anything else. */
export function DuetPlayer({ post, h = 360 }: { post: any; h?: number }) {
  const e = post?.edit; if (!e?.duetOf || e.rendered || !e.duetMediaUrl || !post.mediaUrl) return null;
  const top = e.duetLayout === 'top';
  return (
    <View style={{ flexDirection: top ? 'column' : 'row', height: h, gap: 2, backgroundColor: '#000', borderRadius: 14, overflow: 'hidden' }}>
      <View style={{ flex: 1 }}><VideoClip uri={mediaUri(e.duetMediaUrl)!} h={top ? h / 2 : h} /></View>
      <View style={{ flex: 1 }}><VideoClip uri={mediaUri(post.mediaUrl)!} h={top ? h / 2 : h} sound /></View>
    </View>
  );
}

export function Duet({ navigation, route }: any) {
  const pid: string = route?.params?.id; const { toast, show } = useToast();
  const [layout, setLayout] = useState<'side' | 'top'>('side'); const [text, setText] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const [duets, setDuets] = useState<any[] | null>(null);
  useEffect(() => { call<{ items: any[] }>('GET', `/posts/${pid}/duets`).then(r => setDuets(r.items)).catch(() => setDuets(null)); }, [pid]);
  const make = async (src: 'camera' | 'gallery') => {
    try {
      const m = await pickMedia(src, 'videos'); if (!m) return;
      setBusy('Uploading…'); const up = await uploadMedia(m.uri, m.mime, m.name, p => setBusy(`Uploading ${Math.round(p * 100)}%`));
      setBusy('Posting…'); const d = await call<any>('POST', `/posts/${pid}/duet`, { mediaUrl: up.url, text: text.trim(), layout });
      show('Duet posted'); navigation.replace?.('PostDetail', { id: d.id }) ?? navigation.goBack();
    } catch (e: any) { show(why(e), 'err'); } finally { setBusy(null); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Duet" sub="Your video next to theirs" />
      <Card style={{ marginBottom: 10 }}>
        <Text style={[T.h3, { marginBottom: 6 }]}>Layout</Text>
        <View style={{ flexDirection: 'row', gap: 8, marginBottom: 10 }}>
          <Chip label="Side by side" active={layout === 'side'} onPress={() => setLayout('side')} /><Chip label="Top and bottom" active={layout === 'top'} onPress={() => setLayout('top')} />
        </View>
        <Field value={text} onChangeText={setText} placeholder="Say something (optional)" maxLength={300} />
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
          <Btn title="Record" icon="camera" disabled={!!busy} onPress={() => make('camera')} /><Btn kind="ghost" title="Pick a video" disabled={!!busy} onPress={() => make('gallery')} />
        </View>
        {busy ? <Text style={[T.small, { marginTop: 8 }]}>{busy}</Text> : null}
        <Text style={[T.small, { marginTop: 8 }]}>Only your own video is uploaded. The original creator is credited and can turn duets off.</Text>
      </Card>
      {duets?.length ? <Card><Text style={[T.h3, { marginBottom: 6 }]}>Duets of this video</Text>
        {duets.map(d => <Row key={d.id} icon="play" title={d.text || 'Duet'} sub={d.author?.name ?? d.by ?? ''} onPress={() => navigation.navigate('PostDetail', { id: d.id })} />)}</Card> : null}
    </Screen>{toast}</View>
  );
}

/** Settings → who can duet my videos (account-wide; teens are always off on the server). */
export function DuetSettings() {
  // What is saved (it comes with the settings; not there = never changed = on). It changes here only when the server has said yes.
  const allow = useStore(s => (s.settings as any).allowDuets !== false); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const set = (v: boolean) => { if (busy) return; setBusy(true); call('PUT', '/me/duet-settings', { allow: v }).then(() => { useStore.setState(s => ({ settings: { ...s.settings, allowDuets: v } as any })); show(v ? 'Duets allowed' : 'Duets turned off'); }).catch(e => show(why(e), 'err')).finally(() => setBusy(false)); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Duets" sub="Let others put their video next to yours" />
      <Card><Row icon="play" title="Allow duets on my videos" sub="You can also turn it off for a single video from its ⋯ menu" right={<Toggle value={allow} onChange={set} label="Allow duets" />} /></Card>
    </Screen>{toast}</View>
  );
}

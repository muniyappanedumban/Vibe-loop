// V2 F014 Community Premiere (vlq #349): a scheduled public viewing that everyone watches at the same second — the
// server says where the video should be; the app re-syncs every 15 s. Optional slow-mode chat. OFF = ended safely.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { useSocial } from '../store/useSocial';

type Prem = { id: string; postId: string; title: string; startAt: number; durationSec: number; status: 'upcoming' | 'live' | 'ended'; serverNow: number; positionSec: number;
  viewers: number; chat: boolean; mine: boolean; host: { name: string } | null; messages?: { id: string; name: string; text: string; at: number }[] };
export const usePremiereOn = () => useConfig(s => s.cfg.features.communityPremiere === true);
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });

export function Premieres({ navigation }: any) {
  const [list, setList] = useState<Prem[] | null>(null); const [make, setMake] = useState(false); const { toast, show } = useToast();
  const posts = useSocial(s => s.posts); const mine = React.useMemo(() => posts.filter(p => p.by === 'me' && (p as any).mediaKind === 'video'), [posts]); const [pick, setPick] = useState<string | null>(null); const [inH, setInH] = useState(1);
  const load = useCallback(() => { call<Prem[]>('GET', '/premieres').then(setList).catch(e => { setList([]); show(e.message, 'err'); }); }, []);
  useEffect(load, [load]);
  const create = () => call<Prem>('POST', '/premieres', { postId: pick, startAt: Date.now() + inH * 3_600_000, chat: true }).then(p => { setMake(false); navigation.navigate('PremiereView', { id: p.id }); }).catch(e => show(e.message, 'err'));
  return (
    <Screen>
      <Header title="Premieres" sub="Watch together, at the same moment" right={mine.length ? <Btn small kind="ghost" title="Schedule" icon="plus" onPress={() => setMake(!make)} /> : undefined} />
      {make ? <Card style={{ marginBottom: S.md }}>
        <Text style={T.tiny}>YOUR VIDEO</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{mine.map(p => <Chip key={p.id} label={(p.text || p.id).slice(0, 24)} active={pick === p.id} onPress={() => setPick(p.id)} />)}</View>
        <Text style={T.tiny}>STARTS IN</Text>
        <View style={{ flexDirection: 'row', gap: 6, marginVertical: 6 }}>{[1, 3, 24].map(h => <Chip key={h} label={h === 24 ? '1 day' : `${h} h`} active={inH === h} onPress={() => setInH(h)} />)}</View>
        <Btn small title="Schedule premiere" disabled={!pick} onPress={create} /></Card> : null}
      {list === null ? <Text style={T.small}>Loading…</Text> : !list.length ? <Card><Text style={T.body}>No premieres scheduled.</Text></Card> : list.map(p => (
        <Card key={p.id} style={{ marginBottom: 10 }} onPress={() => navigation.navigate('PremiereView', { id: p.id })}>
          <Text style={T.h3}>{p.title || 'Premiere'}</Text>
          <Text style={T.small}>{p.host?.name} · {p.status === 'live' ? `LIVE now · ${p.viewers} watching` : `starts ${when(p.startAt)}`}</Text>
        </Card>))}
      {toast}
    </Screen>
  );
}

function Synced({ uri, pos, live }: { uri: string; pos: number; live: boolean }) {
  const player = useVideoPlayer(uri, p => { p.loop = false; p.muted = false; });
  useEffect(() => { try { player.currentTime = pos; if (live) player.play(); else player.pause(); } catch {} }, [pos, live, player]);
  return <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="contain" nativeControls={false} />;
}

export function PremiereView({ navigation, route }: any) {
  const id: string = route?.params?.id; const [p, setP] = useState<Prem | null>(null); const [media, setMedia] = useState<string | null>(null); const [msg, setMsg] = useState('');
  const { toast, show } = useToast(); const base = useSession(s => s.apiUrl); const joined = useRef(false);
  const load = useCallback(() => call<Prem>('GET', `/premieres/${id}`).then(x => {
    setP(x); if (!joined.current && x.status !== 'ended') { joined.current = true; call('POST', `/premieres/${id}/join`).catch(e => show(e.message, 'err')); }
    if (!media) call<any>('GET', `/posts/${x.postId}`).then(post => setMedia(post.mediaUrl?.startsWith('/') ? base + post.mediaUrl : post.mediaUrl)).catch(() => {});
  }).catch(e => show(e.message, 'err')), [id, media]);
  useEffect(() => { load(); const t = setInterval(load, 15_000); return () => clearInterval(t); }, [load]);
  const send = () => call('POST', `/premieres/${id}/chat`, { text: msg }).then(() => { setMsg(''); load(); }).catch(e => show(e.message, 'err'));
  return (
    <Screen>
      <Header title={p?.title || 'Premiere'} sub={p ? (p.status === 'live' ? `LIVE · ${p.viewers} watching` : p.status === 'upcoming' ? `Starts ${when(p.startAt)}` : 'Ended') : undefined} />
      <View style={{ height: 240, backgroundColor: '#000', borderRadius: 16, overflow: 'hidden', marginBottom: S.md, alignItems: 'center', justifyContent: 'center' }}>
        {p?.status === 'live' && media ? <Synced uri={media} pos={p.positionSec} live /> : <Text style={{ color: '#fff' }}>{p?.status === 'ended' ? 'This premiere has ended' : 'Waiting for the start…'}</Text>}
      </View>
      {p?.mine && p.status === 'upcoming' ? <Btn small kind="ghost" title="Cancel premiere" onPress={() => call('DELETE', `/premieres/${id}`).then(() => navigation.goBack()).catch(e => show(e.message, 'err'))} /> : null}
      {p?.chat ? <Card>
        <Text style={T.h3}>Chat</Text>
        {(p.messages ?? []).slice(-30).map(m => <Text key={m.id} style={[T.small, { marginTop: 4 }]}><Text style={{ fontWeight: '700', color: C.ink }}>{m.name}</Text> {m.text}</Text>)}
        {p.status === 'live' ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 8, alignItems: 'flex-end' }}><Field label="Say something" value={msg} onChangeText={setMsg} maxLength={200} style={{ flex: 1 }} /><Btn small title="Send" disabled={!msg.trim()} onPress={send} /></View> : null}
      </Card> : null}
      {toast}
    </Screen>
  );
}

// Glow Live (ENT-6, API in vibeloop1's #284): live now list, go live, watch, comments, end.
// The API signs a short-lived room token for our self-hosted LiveKit-class media server; video uses the LiveKit JS
// client when it is in the build (web today). Without it — or without the media server keys in Admin → Plugs — the
// screen says so plainly; it never pretends a broadcast is playing.
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Platform, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, useToast } from '../components/UI';
import { call, online } from '../lib/api';

type Live = { id: string; title: string; hostId: string; host?: { handle: string; name: string }; status: string; audience: string; startedAt: number; peakViewers?: number; url?: string; token?: string };
const lk = () => { try { return require('livekit-client'); } catch { return null; } };

/** Live now (GET /live) + Go live (POST /live). Shown at the top of Live Lane. */
export function LiveNow({ navigation }: any) {
  const [rows, setRows] = useState<Live[] | null>(null); const [err, setErr] = useState<string | null>(null); const [title, setTitle] = useState(''); const [aud, setAud] = useState<'everyone' | 'followers'>('everyone');
  const { toast, show } = useToast();
  const load = () => { if (!online()) return setErr('Sign in to see who is live.'); call<Live[]>('GET', '/live').then(r => { setRows(r); setErr(null); }).catch(e => setErr(e.status === 403 || e.status === 404 ? 'Live is switched off right now.' : e.message)); };
  useEffect(load, []);
  const start = () => call<Live>('POST', '/live', { title: title.trim(), audience: aud }).then(v => navigation.navigate('LiveRoom', { id: v.id, live: v })).catch(e => show(e.message, 'err'));
  if (err) return <Card style={{ marginBottom: 10 }}><Text style={T.small}>{err}</Text></Card>;
  return (
    <View>
      <Card style={{ marginBottom: 10 }}>
        <Text style={[T.h3, { marginBottom: 6 }]}>Go live</Text>
        <Field value={title} onChangeText={setTitle} placeholder="What's your live about?" maxLength={120} />
        <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{(['everyone', 'followers'] as const).map(a => <Chip key={a} label={a === 'everyone' ? 'Everyone' : 'Followers'} active={aud === a} onPress={() => setAud(a)} />)}</View>
        <Btn title="Start live" icon="live" disabled={title.trim().length < 3} onPress={start} />
      </Card>
      {rows?.length ? rows.map(v => <Card key={v.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('LiveRoom', { id: v.id })}>
        <Row icon="live" title={v.title} sub={`${v.host?.name ?? 'Live'} · LIVE${v.peakViewers ? ` · ${v.peakViewers} watching at peak` : ''}`} /></Card>)
        : rows ? <Text style={[T.small, { marginBottom: 10 }]}>Nobody is live right now.</Text> : null}
      {toast}
    </View>
  );
}

export function LiveRoom({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useToast();
  const [v, setV] = useState<Live | null>(route?.params?.live ?? null); const [err, setErr] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<{ id: number; text: string; by: string; at: number }[]>([]); const [txt, setTxt] = useState('');
  const [media, setMedia] = useState<'none' | 'connecting' | 'on' | 'unsupported'>('none'); const roomRef = useRef<any>(null); const box = useRef<any>(null);
  const after = useRef(0);
  const mine = v?.token && route?.params?.live;  // came from Go live
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const j: Live = route?.params?.live ?? await call<Live>('POST', `/live/${id}/join`);
        if (!alive) return; setV(j);
        const L = Platform.OS === 'web' ? lk() : null;
        if (!L || !j.url || !j.token) { setMedia('unsupported'); return; }
        setMedia('connecting');
        const room = new L.Room(); roomRef.current = room;
        room.on(L.RoomEvent.TrackSubscribed, (track: any) => { if (box.current && track.kind !== 'data') box.current.appendChild(track.attach()); });
        await room.connect(j.url, j.token);
        if (route?.params?.live) { await room.localParticipant.enableCameraAndMicrophone(); const t = room.localParticipant.getTrackPublications?.()[0]?.track; if (t && box.current) box.current.appendChild(t.attach()); }
        setMedia('on');
      } catch (e: any) { setErr(e?.status === 410 ? 'This live has ended.' : e?.message ?? 'Could not join'); }
    })();
    const poll = setInterval(() => { call<any[]>('GET', `/live/${id}/comments?after=${after.current}`).then(r => { if (r.length) { after.current = r[r.length - 1].at; setMsgs(m => [...m, ...r].slice(-200)); } }).catch(() => {}); }, 3000);
    const peak = setInterval(() => { const n = roomRef.current?.remoteParticipants?.size; if (mine && typeof n === 'number') call('POST', `/live/${id}/viewers`, { viewers: n }).catch(() => {}); }, 15000);
    return () => { alive = false; clearInterval(poll); clearInterval(peak); try { roomRef.current?.disconnect(); } catch {} };
  }, [id]);
  const send = () => { const t = txt.trim(); if (!t) return; setTxt(''); call('POST', `/live/${id}/comments`, { text: t }).catch(e => show(e.message, 'err')); };
  const end = () => call('POST', `/live/${id}/end`).then(() => { show('Live ended'); navigation.goBack(); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={v?.title ?? 'Live'} sub={v?.host ? `${v.host.name} · LIVE` : 'LIVE'} />
      {err ? <Card><Text style={T.small}>{err}</Text></Card> : <>
        <View style={{ height: 260, borderRadius: 18, backgroundColor: '#111', alignItems: 'center', justifyContent: 'center', overflow: 'hidden', marginBottom: 10 }}>
          {Platform.OS === 'web' ? <View ref={box} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }} /> : null}
          {media !== 'on' ? <Text style={{ color: '#fff', textAlign: 'center', padding: 20 }}>{media === 'connecting' ? 'Connecting…' : media === 'unsupported' ? 'Video for lives isn\'t in this app build yet — comments work. (Needs the media client; the live is real on the server.)' : 'Loading…'}</Text> : null}
        </View>
        <Card style={{ maxHeight: 260, marginBottom: 8 }}><ScrollView>{msgs.length ? msgs.map(m => <Text key={m.id} style={[T.small, { marginBottom: 4 }]}><Text style={{ fontWeight: '700', color: C.ink }}>@{m.by.replace(/^@/, '')}</Text> {m.text}</Text>) : <Text style={T.small}>No comments yet.</Text>}</ScrollView></Card>
        <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}><View style={{ flex: 1 }}><Field value={txt} onChangeText={setTxt} placeholder="Say something nice" maxLength={300} /></View><Btn small title="Send" onPress={send} /></View>
        {mine ? <Btn kind="ghost" title="End live" style={{ marginTop: S.md }} onPress={end} /> : null}
      </>}
    </Screen>{toast}</View>
  );
}

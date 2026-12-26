// Community Premiere (audit B/59; server: glow_premiere.py): a public video everybody watches at the same second. The server says where the
// video is; the phone asks again every 15 seconds while the screen is open. Switch: features.communityPremiere (off).
import { SpeakerBtn } from '../components/SpeakerBtn';
import { useFlickMuted, setFlickMuted } from '../lib/sound';
import { useOneSound } from '../lib/oneSound';
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { clipSource } from '../lib/showUrl';
import React, { useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { jumpTo } from '../lib/glowFinds';
import { useGet } from '../lib/useGet';
import type { Post } from '../store/useSocial';
import { mediaUri } from '../lib/mediaUri';
import { dateTime } from '../lib/locale';

type Msg = { id: string; by: string; name: string; text: string };
type Prem = { id: string; postId: string; title: string; startAt: number; status: 'upcoming' | 'live' | 'ended'; positionSec: number; viewers: number; chat: boolean; mine: boolean; host: { name: string } | null; messages?: Msg[] };
const when = (ms: number) => dateTime(new Date(ms), { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
const video = (p?: Post | null) => (p && (p.media?.[0]?.kind === 'video' || p.mediaKind === 'video') ? mediaUri(p.media?.[0]?.url ?? p.mediaUrl) : null);

export function Premieres({ navigation }: any) {
  const { d, err, load } = useGet<Prem[]>('/premieres'); const { toast, show } = useToast(); const me = useSession(s => s.activeId);
  const [make, setMake] = useState(false); const own = useGet<{ items: Post[] }>(make && me ? `/users/${me}/posts` : null); const mine = (own.d?.items ?? []).filter(p => video(p) && (p.audience ?? 'public') === 'public').slice(0, 20);
  const [pick, setPick] = useState<string | null>(null); const [h, setH] = useState(1); const [busy, setBusy] = useState(false);
  useEffect(() => navigation?.addListener?.('focus', load), [navigation, load]);
  const create = async () => { if (busy) return; setBusy(true); try { const p = await call<Prem>('POST', '/premieres', { postId: pick, startAt: Date.now() + h * 3_600_000, chat: true }); setMake(false); setPick(null); navigation.navigate('PremiereView', { id: p.id }); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={$t("app.screens.Premieres.premieres", "Premieres")} sub={$t("app.screens.Premieres.watch_together_at_the_same_moment", "Watch together, at the same moment")} right={<Btn small kind="ghost" title={make ? 'Close' : 'Plan one'} icon={make ? 'close' : 'plus'} onPress={() => setMake(!make)} />} />
    {make ? <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.Premieres.your_video", "Your video")}</Text>
      {mine.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.sm }}>{mine.map(p => <Chip key={p.id} label={(p.text || 'Video').slice(0, 30)} active={pick === p.id} onPress={() => setPick(p.id)} />)}</View> : <LoadState loading={!own.d && !own.err} err={own.err} onRetry={own.load} empty={own.d ? 'You have no public video posts yet.' : null} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} />}
      <Text style={T.h3}>{$t("app.screens.Premieres.starts_in", "Starts in")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.sm }}>{[1, 3, 24].map(x => <Chip key={x} label={x === 24 ? '1 day' : `${x} h`} active={h === x} onPress={() => setH(x)} />)}</View>
      <Btn small title={$t("app.screens.Premieres.plan_premiere", "Plan premiere")} disabled={busy || !pick} onPress={create} /></Card> : null}
    {d?.map(p => <Card key={p.id} style={{ marginBottom: S.md }} onPress={() => navigation.navigate('PremiereView', { id: p.id })}>
      <Text style={T.h3}>{p.title || 'Premiere'}</Text><Text style={T.small}>{[p.host?.name, p.status === 'live' ? 'live now' : `starts ${when(p.startAt)}`].filter(Boolean).join(' · ')}</Text></Card>)}
    {!d?.length ? <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? 'No premieres planned.' : null} /> : null}
  </Screen>{toast}</View>;
}

function Together({ uri, at, playing }: { uri: string; at: { sec: number; got: number }; playing: boolean }) {
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = false; }); useOneSound(player);   // one sound app-wide, stops behind other screens
  useEffect(() => { try { const to = jumpTo(player.currentTime, at.sec + (Date.now() - at.got) / 1000); if (to !== null) player.currentTime = to; if (playing) player.play(); else player.pause(); } catch { /* the player is gone */ } }, [at, playing, player]);
  const [muted, setMuted] = useFlickMuted(); useEffect(() => { try { player.muted = muted; } catch { /* gone */ } }, [player, muted]); const mute = () => setMuted(!muted);
  return <><VideoView player={player} style={StyleSheet.absoluteFill} contentFit="contain" nativeControls={false} />
    <View style={{ position: 'absolute', right: S.sm, bottom: S.sm }}><SpeakerBtn muted={muted} onPress={mute} /></View></>;
}

export function PremiereView({ navigation, route }: any) {
  const id = encodeURIComponent(route?.params?.id ?? ''); const { d: p, err, load } = useGet<Prem>(`/premieres/${id}`); const post = useGet<Post>(p ? `/posts/${encodeURIComponent(p.postId)}` : null); const uri = video(post.d);
  const open = useIsFocused(); const { toast, show } = useToast(); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [sure, setSure] = useState(false); const joined = useRef('');
  const at = React.useMemo(() => ({ sec: p?.positionSec ?? 0, got: Date.now() }), [p]); const over = p?.status === 'ended';
  useEffect(() => { if (!open || over) return; const t = setInterval(load, 15_000); return () => clearInterval(t); }, [open, over, load]);
  useEffect(() => { if (!p || over || joined.current === id) return; joined.current = id; call('POST', `/premieres/${id}/join`).catch(e => { joined.current = ''; show(e.message, 'err'); }); }, [p?.id, over]);
  const act = async (f: () => Promise<any>, then: () => void) => { if (busy) return; setBusy(true); try { await f(); then(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={p?.title || 'Premiere'} sub={p ? (p.status === 'live' ? `Live · ${p.viewers} joined` : over ? 'Ended' : `Starts ${when(p.startAt)}`) : undefined} />
    {!p ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      <View style={{ height: 320, backgroundColor: '#000', borderRadius: 16, overflow: 'hidden', marginBottom: S.md, alignItems: 'center', justifyContent: 'center' }}>
        {p.status === 'live' && uri ? <Together uri={uri} at={at} playing={open} /> : <Text style={{ color: '#fff' }}>{over ? 'This premiere has ended' : p.status === 'live' ? post.err ?? 'Loading…' : 'Waiting for the start'}</Text>}</View>
      {over ? <Btn small kind="ghost" title={$t("app.screens.Premieres.open_the_drop", "Open the Drop")} onPress={() => navigation.navigate('PostDetail', { id: p.postId })} /> : null}
      {p.mine && !over ? <Btn small kind="ghost" icon="close" title={sure ? 'Tap again to end it for everyone' : 'End premiere'} disabled={busy} onPress={() => (sure ? act(() => call('DELETE', `/premieres/${id}`), () => navigation.goBack()) : setSure(true))} /> : null}
      {p.chat ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t("app.screens.Premieres.chat", "Chat")}</Text>
        {(p.messages ?? []).slice(-30).map(m => <View key={m.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.sm }}>
          <Text style={[T.body, { flex: 1 }]}><Text style={{ fontWeight: '700', color: C.ink }}>{m.name}</Text> {m.text}</Text>
          {p.mine ? <Chip label={$t("app.screens.Premieres.hide", "Hide")} onPress={() => act(() => call('POST', `/premieres/${id}/chat/${m.id}/hide`), load)} /> : <Chip icon="flag" label={$t("app.screens.Premieres.report", "Report")} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'user', id: m.by } })} />}</View>)}
        {p.status === 'live' ? <View style={{ marginTop: S.md }}><Field label={$t("app.screens.Premieres.say_something", "Say something")} value={msg} onChangeText={setMsg} maxLength={200} /><Btn small title={$t("app.screens.Premieres.send", "Send")} disabled={busy || !msg.trim()} onPress={() => act(() => call('POST', `/premieres/${id}/chat`, { text: msg }), () => { setMsg(''); load(); })} /></View> : <Text style={T.small}>{over ? 'The chat is closed.' : 'The chat opens when it starts.'}</Text>}</Card> : null}</>}
  </Screen>{toast}</View>;
}

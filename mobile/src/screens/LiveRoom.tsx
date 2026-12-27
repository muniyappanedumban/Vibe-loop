import { LiveTicket } from '../components/LiveTicket';
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { useIsFocused } from '@react-navigation/native';
import { useSwitch } from '../lib/config';
import { ChargeDoor, DialDoor, HotSeatDoor, LiquidDoor } from '../components/engines/live27/crowd';      // live engines, 26 Dec (each OFF)
// Glow Live (ENT-6, API in vibeloop1's #284): live now list, go live, watch, comments, end.
// The API signs a short-lived room token for our self-hosted LiveKit-class media server; video uses the LiveKit JS
// client when it is in the build (web today). Without it — or without the media server keys in Admin → Plugs — the
// screen says so plainly; it never pretends a broadcast is playing.
import { Ev } from '../lib/motionEvent';
import { Mo } from '../lib/motionKit';
import { useReduceMotion } from '../lib/motion';
import { usePulled } from '../lib/usePulled';
import { t as $t } from '../lib/config';
import { LiveHearts, type HeartsRef } from '../components/engines/LiveHearts';
import { SlideBar } from '../components/SlideBar';
import { ReportFlag } from '../components/ReportFlag';
import { KeptSpeaker } from '../components/SpeakerBtn';
import { useFlickMuted } from '../lib/sound';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, View, Text, Platform, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, LoadError, LoadState, Row, Toggle, useToast } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { call, online, useSession } from '../lib/api';
import { confirm } from '../lib/dialog';
import { addNew, atEnd } from '../lib/liveTalk';
import { mediaWords } from '../chat/callWords';
import { LiveHelpers } from '../components/FoundParts';
import { StageCard } from './VibeStage';
import { CrowdLights } from '../components/engines/live27/craft';
import { StreetDoor, StreetHost } from '../components/engines/live27/city';

type Live = { id: string; title: string; mode?: 'video' | 'audio'; hostId: string; host?: { handle: string; name: string }; status: string; audience: string; startedAt: number; peakViewers?: number; url?: string; token?: string };
const lk = () => { try { return require('livekit-client'); } catch { return null; } };

/** Live now (GET /live) + Go live (POST /live). Shown at the top of Live Lane. */
export function LiveNow({ navigation }: any) {
  const [rows, setRows] = useState<Live[] | null>(null); const [err, setErr] = useState<string | null>(null); const [again, setAgain] = useState(false); const [title, setTitle] = useState(''); const [aud, setAud] = useState<'everyone' | 'followers'>('everyone'); const [mode, setMode] = useState<'video' | 'audio'>('video');
  const { toast, show } = useToast(); const [joining, setJoining] = useState('');
  const load = () => { if (!online()) return setErr($t('app.screens.LiveRoom.sign_in', 'Sign in to see who is live.')); call<Live[]>('GET', '/live').then(r => { setRows(r); setErr(null); }).catch(e => { const off = e.status === 403 || e.status === 404; setAgain(!off); setErr(off ? $t('app.screens.LiveRoom.is_off', 'Live is switched off right now.') : e.message); }); };
  usePulled(() => load());
  useEffect(load, []);
  const start = () => call<Live>('POST', '/live', { title: title.trim(), audience: aud, mode }).then(v => navigation.navigate('LiveRoom', { id: v.id, live: v })).catch(e => show(e.message, 'err'));
  if (err) return again ? <LoadState err={err} onRetry={load} /> : <Card style={{ marginBottom: 10 }}><Text style={T.small}>{err}</Text></Card>;
  return (
    <View>
      <Card style={{ marginBottom: 10 }}>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.LiveRoom.go_live", "Go live")}</Text>
        <Field value={title} onChangeText={setTitle} placeholder={$t("app.screens.LiveRoom.what_s_your_live_about", "What's your live about?")} maxLength={120} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{(['everyone', 'followers'] as const).map(a => <Chip key={a} label={a === 'everyone' ? $t('app.screens.LiveRoom.everyone', 'Everyone') : $t('app.screens.LiveRoom.followers', 'Followers')} active={aud === a} onPress={() => setAud(a)} />)}</View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{(['video', 'audio'] as const).map(m => <Chip key={m} label={m === 'video' ? $t('app.screens.LiveRoom.video', 'Video') : $t('app.screens.LiveRoom.audio_room', 'Audio room')} active={mode === m} onPress={() => setMode(m)} />)}</View>
        <Btn title={$t("app.screens.LiveRoom.start_live", "Start live")} icon="live" disabled={title.trim().length < 3} onPress={start} />
      </Card>
      {rows ? <StreetDoor navigation={navigation} /> : null}
      {rows?.length ? <DialDoor navigation={navigation} /> : null}
      {rows?.length ? rows.map(v => <Mo key={v.id} motionKey="glow.r72_glow_live_join_live_zoom" trigger={joining === v.id}><Card style={{ marginBottom: 8 }} onPress={() => { setJoining(v.id); navigation.navigate('LiveRoom', { id: v.id }); }}>
        <Row icon="live" title={v.title} sub={`${v.host?.name ?? $t('app.screens.LiveRoom.live', 'Live')} · ${v.mode === 'audio' ? $t('app.screens.LiveRoom.tag_audio', 'AUDIO') : $t('app.screens.LiveRoom.tag_live', 'LIVE')}${v.peakViewers ? ` · ${$t('app.screens.LiveRoom.at_peak', '{n} watching at peak').replace('{n}', String(v.peakViewers))}` : ''}`} /></Card></Mo>)
        : rows ? <Text style={[T.small, { marginBottom: 10 }]}>{$t("app.screens.LiveRoom.nobody_is_live_right_now", "Nobody is live right now.")}</Text> : null}
      {toast}
    </View>
  );
}

export function LiveRoom({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useToast();
  const [v, setV] = useState<Live | null>(route?.params?.live ?? null); const [err, setErr] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<{ id: number; text: string; by: string; at: number; mine?: boolean }[]>([]); const [txt, setTxt] = useState('');
  const [media, setMedia] = useState<'none' | 'connecting' | 'on' | 'unsupported'>('none'); const roomRef = useRef<any>(null); const box = useRef<any>(null);
  const [quiet] = useFlickMuted(); const quietNow = useRef(quiet); quietNow.current = quiet; const hush = () => box.current?.querySelectorAll?.('video,audio').forEach((e: any) => { e.muted = quietNow.current; }); useEffect(hush, [quiet]);      // the kept sound choice
  const after = useRef(0); const opened = useRef<number | null>(null);   // the newest comment when the room opened: only later ones move
  const me = useSession(s => s.activeId); const mine = !!v?.token && v.hostId === me;  // also when the host comes back to a live that is still on
  const over = useRef(false), host = useRef(false); const [turn, setTurn] = useState(0); const [retry, setRetry] = useState(false);      // could not join, but the live may still be on: Try again
  // R72 slice 3, each OFF until the admin turns it on: liveSignalBars (the host's connection, from the live room itself, shown when weak)
  // and liveNewFollowers (the host sees how many people followed them since this live opened; a count only, no names).
  const sigOn = useSwitch('liveSignalBars'), folOn = useSwitch('liveNewFollowers'); const [sig, setSig] = useState<string | null>(null); const [newFol, setNewFol] = useState(0); const baseFol = useRef<number | null>(null);
  const sigRef = useRef(sigOn); sigRef.current = sigOn;
  // Comments: one look at a time (on a slow line two of them brought the same words twice), the newest in view until the person scrolls up, and a line when they stop coming.
  const still = useReduceMotion(); const list = useRef<React.ComponentRef<typeof ScrollView>>(null), low = useRef(true), asking = useRef(false), missed = useRef(0); const [stuck, setStuck] = useState(false);
  const look = () => { if (asking.current) return; asking.current = true;
    call<any[]>('GET', `/live/${id}/comments?after=${after.current}`).then(r => { missed.current = 0; setStuck(false); if (opened.current === null) opened.current = r.length ? r[r.length - 1].at : 0; if (r.length) { after.current = r[r.length - 1].at; setMsgs(m => addNew(m, r)); } })
      .catch(() => { if (++missed.current > 2) setStuck(true); }).finally(() => { asking.current = false; }); };
  const seen = useIsFocused();
  useEffect(() => { if (!folOn || !mine || !seen || !online()) return; let base: number | null = baseFol.current;
    const look = () => call<{ followers: number }>('GET', '/me/followers-count').then(r => { const n = Number(r?.followers ?? 0); if (baseFol.current === null) baseFol.current = n; if (base === null) base = n; else setNewFol(Math.max(0, n - base)); }).catch(() => {});
    look(); const t = setInterval(look, 30000); return () => clearInterval(t); }, [folOn, mine, seen]);   // only while this screen is in front
  useEffect(() => {
    let alive = true, again: any = null;
    const said = (e: any) => [403, 404, 410].includes(e?.status);
    const gone = (e: any) => { if (!alive || over.current) return; setRetry(!said(e)); setErr(e?.status === 410 ? $t('app.screens.LiveRoom.has_ended', 'This live has ended.') : mediaWords(e, route?.params?.live?.mode ?? 'video') ?? e?.message ?? $t('app.screens.LiveRoom.could_not_join', 'Could not join')); try { roomRef.current?.disconnect(); } catch {} };
    const go = async (first: boolean) => {
      try {
        const j: Live = (first && route?.params?.live) || await call<Live>('POST', `/live/${id}/join`);
        if (!alive) return; setV(j); host.current = j.hostId === me;
        const L = Platform.OS === 'web' ? lk() : null;
        if (!L || !j.url || !j.token) { setMedia('unsupported'); return; }
        setMedia('connecting'); box.current?.replaceChildren?.();
        const room = new L.Room(); roomRef.current = room;
        if (sigRef.current && L.RoomEvent.ConnectionQualityChanged) room.on(L.RoomEvent.ConnectionQualityChanged, (q: any, p: any) => { if (p?.identity === j.hostId || (p?.isLocal && host.current)) setSig(String(q)); });
        room.on(L.RoomEvent.TrackSubscribed, (track: any) => { if (box.current && track.kind !== 'data') { box.current.appendChild(track.attach()); hush(); } });
        room.on(L.RoomEvent.Disconnected, (why: any) => { if (why === 2 && alive && roomRef.current === room) { over.current = true; setErr($t("app.screens.LiveRoom.open_elsewhere", "This live is open on another device or tab. It goes on there.")); return; }   // 2 = the same account joined again: coming back would throw the other one out
          if (alive && !over.current && roomRef.current === room) { setMedia('connecting'); clearTimeout(again); again = setTimeout(() => go(false), 3000); } });   // the live goes on: back in, or told that it ended
        await room.connect(j.url, j.token); if (!alive) { room.disconnect(); return; }
        const pub = host.current || (j as any).guest;
        if (pub && j.mode === 'audio') await room.localParticipant.setMicrophoneEnabled(true);
        else if (pub) { await room.localParticipant.enableCameraAndMicrophone(); const t = room.localParticipant.getTrackPublications?.()[0]?.track; if (t && box.current) box.current.appendChild(t.attach()); }
        setMedia('on');
      } catch (e: any) { if (first || said(e)) gone(e); else if (alive && !over.current) { clearTimeout(again); again = setTimeout(() => go(false), 5000); } }
    };
    go(true);
    const poll = setInterval(look, 3000);
    let n15 = 0;
    const beat = () => { if (over.current) return;
      if (host.current) call<any>('POST', `/live/${id}/viewers`, { viewers: roomRef.current?.remoteParticipants?.size }).then(r => { if (r?.status && r.status !== 'live') gone({ status: 410 }); }).catch(() => {});   // the server ends a live whose host isn't heard of for 3 minutes
      else if (++n15 % 2 === 0) call('POST', `/live/${id}/join`).catch(e => { if (said(e)) gone(e); }); };
    const peak = setInterval(beat, 15000);
    return () => { alive = false; clearTimeout(again); clearInterval(poll); clearInterval(peak); try { roomRef.current?.disconnect(); } catch {} };
  }, [id, turn]);
  const send = () => { const t = txt.trim(); if (!t) return; setTxt(''); low.current = true; call('POST', `/live/${id}/comments`, { text: t }).then(look).catch(e => { setTxt(now => now || t); show(e.message, 'err'); }); };      // my own words are there at once, not at the next look
  const hearts = useSwitch('liveHearts'); const flying = useRef<HeartsRef>(null); const [tots, setTots] = useState<Record<string, number> | null>(null);      // OFF: only the reaction chips under the picture
  const [ended, setEnded] = useState(false); const [rp, setRp] = useState<string | null>(null);
  const end = async () => { if (!(await confirm({ title: $t('app.screens.LiveRoom.end_ask', 'End this live?'), message: $t('app.screens.LiveRoom.end_what', 'Everybody who is watching leaves. You cannot start it again.'), ok: $t('app.screens.LiveRoom.end_live', 'End live'), destructive: true }))) return; over.current = true; call('POST', `/live/${id}/end`).then(() => { show($t('app.screens.LiveRoom.ended', 'Live ended')); setEnded(true); }).catch(e => { over.current = false; show(e.message, 'err'); }); };
  const replay = async () => {
    try {
      const { pickMedia } = require('../lib/media'); const { uploadMedia } = require('../lib/uploads');
      const m = await pickMedia('gallery', 'videos'); if (!m) return;
      setRp($t('app.screens.LiveRoom.uploading', 'Uploading…')); const up = await uploadMedia(m.uri, m.mime, m.name, (p: number) => setRp($t('app.screens.LiveRoom.uploading_p', 'Uploading {n}%').replace('{n}', String(Math.round(p * 100)))));
      const r = await call<{ postId: string | null }>('POST', `/live/${id}/replay`, { mediaUrl: up.url }); setRp(null); show($t('app.screens.LiveRoom.replay_posted', 'Replay posted as a video'));
      if (r?.postId) navigation.navigate('PostDetail', { id: r.postId });
    } catch (e: any) { setRp(null); show(e?.status === 400 ? $t('app.screens.LiveRoom.own_recording', 'Pick your own recording of this live') : e.message, 'err'); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={v?.title ?? $t('app.screens.LiveRoom.live', 'Live')} sub={err && !retry ? undefined : v?.host ? `${v.host.name} · ${$t('app.screens.LiveRoom.tag_live', 'LIVE')}` : $t('app.screens.LiveRoom.tag_live', 'LIVE')} />
      {err ? <Ev motionKey="glow.r72_glow_live_live_ended_fade_card" kind="rise" when={!retry}><Card><Text style={T.body} accessibilityLiveRegion="polite">{err}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{retry ? <Btn small title={$t('app.components.UI.try_again', 'Try again')} onPress={() => { setErr(null); setRetry(false); setMedia('none'); setTurn(n => n + 1); }} /> : null}<Btn small kind="ghost" title={$t('app.components.Gate.go_back', 'Go back')} onPress={() => navigation.goBack()} /></View>{retry && id ? <LiveTicket id={id} onOpen={() => { setErr(null); setRetry(false); setMedia('none'); setTurn(n => n + 1); }} /> : null}</Card></Ev> : <>
        {v?.mode === 'audio' ? <Card style={{ marginBottom: 10, alignItems: 'center', paddingVertical: vsp(30) }}><Text style={T.h3}>{$t("app.screens.LiveRoom.audio_room", "Audio room")}</Text><Text style={T.small}>{media === 'on' ? $t('app.screens.LiveRoom.listening', 'Listening live') : media === 'connecting' ? $t('app.screens.LiveRoom.connecting', 'Connecting…') : $t('app.screens.LiveRoom.no_listen', 'You can’t listen here. Comments work.')}</Text>{Platform.OS === 'web' ? <View ref={box} style={{ height: 0, overflow: 'hidden' }} /> : null}{hearts && !ended ? <LiveHearts ref={flying} id={id} onTotals={setTots} show={show} /> : null}{media === 'on' ? <KeptSpeaker style={{ marginTop: S.sm }} /> : null}</Card> : <View style={{ height: 260, borderRadius: 18, backgroundColor: '#111', alignItems: 'center', justifyContent: 'center', overflow: 'hidden', marginBottom: 10 }}>
          {Platform.OS === 'web' ? <View ref={box} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }} /> : null}
          {media !== 'on' ? <Text style={{ color: '#fff', textAlign: 'center', padding: vsp(20) }}>{media === 'connecting' ? $t('app.screens.LiveRoom.connecting', 'Connecting…') : media === 'unsupported' ? $t('app.screens.LiveRoom.no_watch', 'You can’t watch here. Comments work.') : $t('app.screens.LiveRoom.loading', 'Loading…')}</Text> : null}
          {hearts && !ended ? <LiveHearts ref={flying} id={id} onTotals={setTots} show={show} /> : null}{/* under the speaker button, which stays reachable */}
          {media === 'on' ? <KeptSpeaker style={{ position: 'absolute', right: 10, bottom: 10 }} /> : null}
        </View>}
        {sigOn && (sig === 'poor' || sig === 'lost') ? <Mo motionKey="glow.r72_glow_live_connection_weak_bars" style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 3, marginBottom: 8 }}>
          {[6, 10, 14].map((h, i) => <View key={h} style={{ width: 5, height: h, borderRadius: 2, backgroundColor: i === 0 && sig === 'poor' ? C.tangerine : C.line }} />)}
          <Text style={[T.small, { marginLeft: 6 }]} accessibilityLiveRegion="polite">{mine ? $t("app.screens.LiveRoom.your_signal_weak", "Your connection is weak") : $t("app.screens.LiveRoom.host_signal_weak", "The host's connection is weak")}</Text></Mo> : null}
        {folOn && mine && newFol > 0 ? <Mo motionKey="glow.r72_glow_live_new_follower_toast" trigger={newFol} style={{ alignSelf: 'flex-start', marginBottom: 8 }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{(newFol === 1 ? $t("app.screens.LiveRoom.one_new_follower", "1 new follower since you went live") : $t("app.screens.LiveRoom.n_new_followers", "{n} new followers since you went live")).replace('{n}', String(newFol))}</Text></Mo> : null}
        <StageCard id={id} host={!!mine} show={show} />
        <LiveExtras id={id} host={!!mine} show={show} fresh={tots} onTotals={t => flying.current?.total(Number(t.heart) || 0)} />
        {mine && !ended ? <StreetHost id={id} /> : null}
        {mine && !ended ? <LiveShield id={id} show={show} /> : null}
        {(v as any)?.guest ? <Ev motionKey="glow.host_joins_guest" kind="rise"><Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.LiveRoom.you_re_a_guest_on_this_live_your_camera_", "You're a guest on this live — your camera and mic are on.")}</Text></Ev> : null}
        <Card style={{ maxHeight: 260, marginBottom: 8 }}>{stuck ? <Text style={[T.small, { marginBottom: 6, color: C.tangerine }]} accessibilityLiveRegion="polite">{$t('app.screens.LiveRoom.stuck', 'New comments are not coming in. Trying again…')}</Text> : null}<ScrollView ref={list} nestedScrollEnabled scrollEventThrottle={100} onScroll={e => { low.current = atEnd(e.nativeEvent); }} onContentSizeChange={() => { if (low.current) list.current?.scrollToEnd({ animated: !still }); }}>{msgs.length ? msgs.map(m => <Ev key={m.id} motionKey="glow.live_comments" kind="rise" when={m.at > (opened.current ?? Infinity)}><Text style={[T.small, { marginBottom: 4 }]}><Text style={{ fontWeight: '700', color: C.ink }}>@{m.by.replace(/^@/, '')}</Text> {m.text}</Text><ReportFlag id={`livecomment:${m.id}`} mine={m.mine} /></Ev>) : <Text style={T.small}>{$t("app.screens.LiveRoom.no_comments_yet", "No comments yet.")}</Text>}</ScrollView></Card>
        <FieldRow><View style={{ flex: 1 }}><Field value={txt} onChangeText={setTxt} placeholder={$t("app.screens.LiveRoom.say_something_nice", "Say something nice")} maxLength={300} /></View><Btn small title={$t("app.screens.LiveRoom.send", "Send")} onPress={send} /></FieldRow>
        {mine && !ended ? <Btn kind="ghost" title={$t("app.screens.LiveRoom.end_live", "End live")} style={{ marginTop: S.md }} onPress={end} /> : null}
        {mine && ended ? <Ev motionKey="glow.end_of_live_summary" kind="rise"><Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t("app.screens.LiveRoom.post_a_replay", "Post a replay?")}</Text>
          <Text style={[T.small, { marginVertical: 6 }]}>{$t("app.screens.LiveRoom.vibeloop_doesn_t_record_lives_if_you_sav", "LoopVib doesn't record lives. If you saved your own recording, you can post it as a Flick.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={rp ?? $t('app.screens.LiveRoom.pick_recording', 'Pick recording')} disabled={!!rp} onPress={replay} /><Btn small kind="ghost" title={$t("app.screens.LiveRoom.done", "Done")} onPress={() => navigation.goBack()} /></View></Card></Ev> : null}
      </>}
    </Screen>{toast}</View>
  );
}

const REACTS: [string, string][] = [['heart', '❤️'], ['fire', '🔥'], ['laugh', '😂'], ['clap', '👏'], ['wow', '😮']];
type Q = { id: string; text: string; author: { handle: string; name: string } | null; votes: number; mine: boolean; upvoted: boolean; answered: boolean; at: number };
type Vote = { id: string; question: string; options: { text: string; votes: number }[]; open: boolean; myChoice: number | null; total: number } | null;

/** Reactions, Live Questions and Live Vote (vibeloop1 #284). Each part hides itself if the server doesn't have it. */
function LiveExtras({ id, host, show, fresh, onTotals }: { id: string; host: boolean; show: (m: string, k?: any) => void; /** counted meanwhile by the taps on the picture */ fresh?: Record<string, number> | null; onTotals?: (t: Record<string, number>) => void }) {
  const [tot, setTot] = useState<Record<string, number> | null>(null); const [qs, setQs] = useState<Q[] | null>(null); const [vote, setVote] = useState<Vote | undefined>(undefined);
  useEffect(() => { if (fresh) setTot(fresh); }, [fresh]); useEffect(() => { if (tot) onTotals?.(tot); }, [tot]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [q, setQ] = useState(''); const [vq, setVq] = useState(''); const [opts, setOpts] = useState(['', '']);
  const off = (hide: () => void) => (e: any) => { if (e?.status === 403 || e?.status === 404) hide(); };   // switched off; a short network gap hides nothing
  const load = () => {
    call<any>('GET', `/live/${id}/reactions`).then(r => setTot(r?.totals ?? r)).catch(off(() => setTot(null)));
    call<Q[]>('GET', `/live/${id}/questions`).then(setQs).catch(off(() => setQs(null)));
    call<{ vote: Vote }>('GET', `/live/${id}/vote`).then(r => setVote(r.vote)).catch(off(() => setVote(undefined)));
  };
  useEffect(() => { load(); const t = setInterval(() => { if (AppState.currentState !== 'background') load(); }, 5000); return () => clearInterval(t); }, [id]);
  const err = (e: any) => show(e?.status === 429 ? $t('app.screens.LiveRoom.slow_down', 'Slow down a little') : e.message, 'err');
  const react = (k: string) => call<any>('POST', `/live/${id}/reactions`, { key: k }).then(r => setTot(r?.totals ?? r)).catch(err);
  const ask = () => { const t = q.trim(); if (t.length < 3) return; call<Q[]>('POST', `/live/${id}/questions`, { text: t }).then(r => { setQ(''); setQs(r); }).catch(err); };
  const act = (path: string, body?: any) => call('POST', `/live/${id}/${path}`, body).then(load).catch(err);
  const startVote = () => { const o = opts.map(x => x.trim()).filter(Boolean); if (vq.trim().length < 3 || o.length < 2) return show($t('app.screens.LiveRoom.vote_needs', 'Add a question and at least 2 options'), 'err'); call('POST', `/live/${id}/vote`, { question: vq.trim(), options: o }).then(() => { setVq(''); setOpts(['', '']); load(); }).catch(err); };
  return (<>
    {tot ? <View style={{ flexDirection: 'row', gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>{REACTS.map(([k, e]) => <Ev key={k} motionKey="glow.r72_glow_live_hearts_stream_right" kind="pop" trigger={tot[k] ?? 0}><Chip label={`${e} ${tot[k] ?? 0}`} onPress={() => react(k)} /></Ev>)}</View> : null}
    {tot ? <ChargeDoor totals={tot} heart={() => react('heart')} /> : null}
    {tot ? <CrowdLights sent={tot} react={react} /> : null}
    {vote !== undefined ? <Card style={{ marginBottom: 8 }}>
      <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.LiveRoom.live_vote", "Live vote")}</Text>
      {vote ? <>
        <Text style={[T.body, { marginBottom: 6 }]}>{vote.question}</Text>
        {vote.options.map((o, i) => <Row key={i} icon={vote.myChoice === i ? 'check' : 'chart'} title={o.text} sub={vote.myChoice != null || !vote.open || host ? `${(o.votes === 1 ? $t('app.screens.LiveRoom.one_vote', '1 vote') : $t('app.screens.LiveRoom.n_votes', '{n} votes')).replace('{n}', String(o.votes))}${vote.total ? ` · ${Math.round(o.votes * 100 / vote.total)}%` : ''}` : $t('app.screens.LiveRoom.tap_to_vote', 'Tap to vote')}
          onPress={vote.open && vote.myChoice == null && !host ? () => act(`vote/${vote.id}`, { option: i }) : undefined} />)}
        <LiquidDoor key={vote.id} q={vote.question} options={vote.options} mine={vote.myChoice} open={vote.open && vote.myChoice == null && !host} shown={vote.myChoice != null || !vote.open || host} vote={i => act(`vote/${vote.id}`, { option: i })} />
        {host && vote.open ? <Btn small kind="ghost" title={$t("app.screens.LiveRoom.close_vote", "Close vote")} onPress={() => act(`vote/${vote.id}/close`)} /> : !vote.open ? <Text style={T.small}>{$t("app.screens.LiveRoom.voting_closed", "Voting closed")}</Text> : null}
      </> : !host ? <Text style={T.small}>{$t("app.screens.LiveRoom.no_vote_running", "No vote running.")}</Text> : null}
      {host ? <View style={{ marginTop: 8 }}>
        <Field value={vq} onChangeText={setVq} placeholder={$t("app.screens.LiveRoom.ask_your_viewers", "Ask your viewers…")} maxLength={120} />
        {opts.map((o, i) => <Field key={i} value={o} onChangeText={t => setOpts(x => x.map((y, j) => (j === i ? t : y)))} placeholder={$t('app.screens.LiveRoom.option_n', 'Option {n}').replace('{n}', String(i + 1))} maxLength={60} />)}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{opts.length < 4 ? <Btn small kind="ghost" title={$t("app.screens.LiveRoom.add_option", "Add option")} onPress={() => setOpts(x => [...x, ''])} /> : null}<Btn small title={vote ? $t('app.screens.LiveRoom.replace_vote', 'Replace vote') : $t('app.screens.LiveRoom.start_vote', 'Start vote')} onPress={startVote} /></View>
      </View> : null}
    </Card> : null}
    {qs ? <Card style={{ marginBottom: 8 }}>
      <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.LiveRoom.questions", "Questions")}</Text>
      <HotSeatDoor qs={qs} host={host} act={act} />
      {qs.length ? qs.map(x => <Ev key={x.id} motionKey="glow.r72_glow_live_qa_question_card_slide" kind="slide"><View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 6, opacity: x.answered ? 0.55 : 1 }}>
        <View style={{ flex: 1 }}><Text style={T.body}>{x.text}</Text><Text style={T.small}>{x.mine ? $t('app.screens.LiveRoom.you', 'You') : x.author ? `@${x.author.handle.replace(/^@/, '')}` : $t('app.screens.LiveRoom.a_viewer', 'A viewer')} · {x.votes} {$t("app.screens.LiveRoom.up", "up")}{x.answered ? ` · ${$t('app.screens.LiveRoom.is_answered', 'answered')}` : ''}</Text></View>
        {!x.mine && !x.answered ? <Chip label={x.upvoted ? $t('app.screens.LiveRoom.upvoted', '▲ Upvoted') : $t('app.screens.LiveRoom.upvote', '▲ Upvote')} active={x.upvoted} onPress={() => act(`questions/${x.id}/upvote`)} /> : null}
        {host && !x.answered ? <><Chip label={$t("app.screens.LiveRoom.answered", "Answered")} onPress={() => act(`questions/${x.id}`, { action: 'answered' })} /><Chip label={$t("app.screens.LiveRoom.hide", "Hide")} onPress={() => act(`questions/${x.id}`, { action: 'hide' })} /></> : null}
      </View></Ev>) : <Text style={T.small}>{$t("app.screens.LiveRoom.no_questions_yet", "No questions yet.")}</Text>}
      {!host ? <FieldRow style={{ gap: 8, marginTop: 4 }}><View style={{ flex: 1 }}><Field value={q} onChangeText={setQ} placeholder={$t("app.screens.LiveRoom.ask_the_host_a_question", "Ask the host a question")} maxLength={200} /></View><Btn small title={$t("app.screens.LiveRoom.ask", "Ask")} onPress={ask} /></FieldRow> : null}
    </Card> : null}
  </>);
}

/** Host controls (SOC-100 Live Shield + guests, vibeloop1 #284): remove/let back viewers, up to 3 guests, word filter. */
function LiveShield({ id, show }: { id: string; show: (m: string, k?: any) => void }) {
  const [sh, setSh] = useState<{ removed: string[]; guests: string[]; mods?: string[]; words: string[]; slow?: number; clean?: boolean } | null>(null); const calmOn = useSwitch('liveHearts');
  const calm = (slow: number, clean: boolean) => { setSh(x => (x ? { ...x, slow, clean } : x)); call<any>('PUT', `/live/${id}/calm`, { slow, clean }).then(setSh).catch(e => { show(e.message, 'err'); load(); }); };
  const [h, setH] = useState(''); const [w, setW] = useState('');
  const [bad, setBad] = useState<string | null>(null);
  const load = () => call<any>('GET', `/live/${id}/shield`).then(r => { setSh(r); setBad(null); }).catch(e => { if (e?.status !== 403 && e?.status !== 404) setBad(e?.message ?? $t('app.screens.LiveRoom.shield_failed', 'Host controls could not be loaded.')); });      // what was loaded stays; a host always sees why the controls are missing
  usePulled(() => load());
  useEffect(() => { load(); }, [id]);
  const handle = () => h.trim().replace(/^@/, '');
  const act = (path: string, body: any, ok: string) => call('POST', `/live/${id}/${path}`, body).then(() => { show(ok); setH(''); load(); }).catch(e => show(e.message, 'err'));
  const saveWords = (words: string[]) => call('PUT', `/live/${id}/filter`, { words }).then(() => { setW(''); load(); }).catch(e => show(e.message, 'err'));
  if (!sh) return bad ? <LoadError msg={bad} onRetry={load} style={{ marginBottom: S.sm }} /> : null;
  return (
    <Card style={{ marginBottom: 8 }}>
      <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.LiveRoom.host_controls", "Host controls")}</Text>
      <Field value={h} onChangeText={setH} placeholder="@handle" maxLength={40} autoCapitalize="none" />
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>
        <Btn small kind="danger" title={$t("app.screens.LiveRoom.remove_viewer", "Remove viewer")} disabled={!handle()} onPress={() => act('remove', { handle: handle() }, $t('app.screens.LiveRoom.removed_now', 'Removed from this live'))} />
        <Btn small kind="ghost" title={$t("app.screens.LiveRoom.invite_as_guest", "Invite as guest")} disabled={!handle() || sh.guests.length >= 3} onPress={() => act('guests', { handle: handle(), on: true }, $t('app.screens.LiveRoom.guest_invited', 'Guest invited'))} />
      </View>
      <LiveHelpers mods={sh.mods} handle={handle()} act={act} />
      {sh.guests.length ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.LiveRoom.guests", "Guests (")}{sh.guests.length}/3)</Text> : null}
      {sh.guests.map(g => <Ev key={g} motionKey="glow.r72_glow_live_split_screen_guest_slide" kind="slide"><Row icon="user" title={`@${g.replace(/^@/, '')}`} right={<Chip label={$t("app.screens.LiveRoom.remove_guest", "Remove guest")} onPress={() => act('guests', { handle: g, on: false }, $t('app.screens.LiveRoom.guest_removed', 'Guest removed'))} />} /></Ev>)}
      {sh.removed.length ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.LiveRoom.removed", "Removed")}</Text> : null}
      {sh.removed.map(r => <Row key={r} icon="close" title={`@${r.replace(/^@/, '')}`} right={<Chip label={$t("app.screens.LiveRoom.let_back_in", "Let back in")} onPress={() => act('unremove', { handle: r }, $t('app.screens.LiveRoom.back_in_now', 'Can watch again'))} />} />)}
      {calmOn ? <View style={{ marginTop: 8 }}><SlideBar label={$t("app.screens.LiveRoom.slow_mode", "Slow mode")} value={sh.slow ?? 0} min={0} max={10} step={1} unit=" s" onChange={slow => setSh(x => (x ? { ...x, slow } : x))} onDone={slow => calm(slow, !!sh.clean)} />
        <Text style={T.small}>{sh.slow ? $t("app.screens.LiveRoom.slow_mode_sub", "Each viewer waits {n} s between two comments.").replace('{n}', String(sh.slow)) : $t("app.screens.LiveRoom.slow_mode_off", "Viewers can comment as fast as they like.")}</Text>
        <Row icon="shield" title={$t("app.screens.LiveRoom.hide_spam", "Hide spam")} sub={$t("app.screens.LiveRoom.hide_spam_sub", "Links, selling and the same words again are shown only to their writer.")} right={<Toggle value={!!sh.clean} onChange={v => calm(sh.slow ?? 0, v)} label={$t("app.screens.LiveRoom.hide_spam", "Hide spam")} />} /></View> : null}
      <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.LiveRoom.blocked_words_in_comments", "Blocked words in comments")}</Text>
      <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginVertical: 4 }}>{sh.words.map(x => <Chip key={x} label={x} icon="close" onPress={() => saveWords(sh.words.filter(y => y !== x))} />)}</View>
      <FieldRow><View style={{ flex: 1 }}><Field value={w} onChangeText={setW} placeholder={$t("app.screens.LiveRoom.add_a_word", "Add a word")} maxLength={30} /></View>
        <Btn small title={$t("app.screens.LiveRoom.add", "Add")} disabled={!w.trim()} onPress={() => saveWords([...sh.words, w.trim()])} /></FieldRow>
    </Card>
  );
}

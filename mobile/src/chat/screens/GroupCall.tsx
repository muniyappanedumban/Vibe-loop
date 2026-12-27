import { topEdge } from '../../lib/topEdge';
import { vfs, vsp } from '../../theme/tokens';
import { skylineOn } from '../../theme/skylineTheme';
import { loopWorn } from '../../theme/skyline';
import { GROUP_SHAPES, LOOP_CALL, roomShapes } from '../loopRoom';
import { LightStatusBar } from '../../components/LightStatusBar';
import { liveSheet } from '../../theme/liveSheet';
// Hush group calls (mesh WebRTC, up to limits.groupCallMax people). Signalling: call.group.* over /ws.
// Rules: the person who JOINS sends an offer to everyone already in the call (no offer glare); ICE that arrives before
// the remote description is queued. Route params: { convId, media, title } to start, or { callId, convId, media, title,
// ring: true } from an incoming ring (shows Join / Not now first).
import { CallSound, CallVideo, callVideoWorks } from '../CallMedia';
import { CallExtrasLayer, CallPress, CallRings, useCallExtras, useSayCaller } from '../../components/CallExtras';
import { GroupCallHelp } from '../../handy/live/Call';
import { useVaultForCounts } from '../vault';
import { hosted, usePart } from '../../lib/callParts';
import { enders } from '../../lib/callLines';
import { CallLook, CallNew, DragBox, MiniCall, ToHost } from '../CallParts';
import { AddToCall, CallPeople } from '../CallPeople';
import { chat, useChat } from '../useChat';
import { rtcConfig } from '../../lib/callIce';
import { JOIN_SLOW, askAgain, joinHelp } from '../../lib/callWait';
import { mediaWords } from '../callWords';
import { micNow, tuneCamera, tuneHeard, tuneMine } from '../../lib/callSound';
import { useSound } from '../../lib/soundPrefs';
import { useHeadset } from '../../lib/soundNative';
import { BoardOver, useBoardOn } from '../Board';
import { hasControls } from '../../components/SoundControls';
import { canShareScreen } from '../../lib/canShareScreen';
import { t as $t, useSwitch } from '../../lib/config';
import { RoomStage } from '../../components/engines/RoomStage';
import { RoundTable } from '../../components/engines/live27/roadChat';
import { HangFloor } from '../HangFloor';
import { cleanAt, loud, sender, standAt, type At } from '../hangRules';
import { audio } from '../../lib/sound';
import { Ev } from '../../lib/motionEvent';
import { holdCall } from '../../lib/guard';
import { closesMine, notHeard, onOffer, otherConnection, takeCall } from '../../lib/callRules';
import { useLowEdge } from '../../lib/lowEdge';
import React, { useEffect, useRef, useState } from 'react';
import { useWindowDimensions, KeyboardAvoidingView, View, Text, Pressable, Platform, StyleSheet, ScrollView, TextInput, LayoutAnimation } from 'react-native';
import { useMotion } from '../../lib/motion';
import { DUR } from '../../theme/motionTokens';
import { loudest, tableSpeaker } from '../speakerRule';
import { CAvatar } from '../ui';
import { ChatIcon } from '../ChatIcon';
import { call, useSession } from '../../lib/api';
import { onEvent, rtSend, useRealtime, connectRealtime } from '../../lib/realtime';
import { feature, useConfig } from '../../lib/config';
import { useSocial } from '../../store/useSocial';
import { callIsReal, callShown } from '../../lib/vaultState';
import { joinSfu, SfuHandle, SfuPeer } from '../sfuCall';

const RTC: any = Platform.OS === 'web'
  ? { RTCPeerConnection: (globalThis as any).RTCPeerConnection, RTCSessionDescription: (globalThis as any).RTCSessionDescription, RTCIceCandidate: (globalThis as any).RTCIceCandidate, mediaDevices: (globalThis as any).navigator?.mediaDevices }
  : (() => { try { return require('react-native-webrtc'); } catch { return null; } })();
type P = { id: string; name: string; hue?: number; avatar?: string | null; host?: boolean };
const shareWorks = canShareScreen(Platform.OS, Platform.Version);
type Peer = { pc: any; stream: any | null; ice: any[]; muted?: boolean; camOff?: boolean; hand?: boolean; at?: At; conn: string };

const JOIN = '#5B5BF0';
/** Outside the call page on purpose: made inside it, every redraw built a new button and the tap on it was lost. */
const Btn = ({ on, icon, label, onPress, bg, word }: { on?: boolean; icon: any; label: string; onPress: () => void; bg?: string; word?: string }) => { const words = React.useContext(CallNew);
  const look = !loopWorn() ? null : bg === JOIN ? ['#fff', '#1F5CFF'] : bg ? [LOOP_CALL.end, '#fff'] : on ? ['#fff', '#0A0F1E'] : [LOOP_CALL.ground, '#fff'];      // LoopVib look: white to join, red to leave, dark glass for the rest
  const b = <CallPress onPress={onPress} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: !!on }}
    style={[gs.btn, words && !loopWorn() && { width: 58, height: 58 }, { backgroundColor: look ? look[0] : bg ?? (on ? '#fff' : 'rgba(255,255,255,.18)') }]}><ChatIcon name={icon} size={26} color={look ? look[1] : on && !bg ? '#0B1F24' : '#fff'} /></CallPress>;
  return words && word ? <View style={{ alignItems: 'center', gap: 5 }}>{b}<Text importantForAccessibility="no" accessibilityElementsHidden style={{ color: '#fff', fontSize: vfs(13), fontWeight: '700' }}>{word}</Text></View> : b; };      // words below, as in a 1:1 call
export function GroupCall(p: any) { const [up] = useState(hosted); if (up) return <ToHost {...p} group />; return <><LightStatusBar /><GroupRoom key={p.route?.params?.callId ?? 'new'} {...p} /></>; }   // L1794: light clock and icons on the dark call   // another group's ring is another call
export function GroupRoom({ navigation, route, mini = false, line, onMini, onFull }: any) {
  useEffect(() => audio.holdMic(), []);   // sound elsewhere in the app must not switch the mic off during a call
  const prm = route?.params ?? {}; const media: 'audio' | 'video' = prm.media === 'video' ? 'video' : 'audio';
  const me = useSession.getState().activeId; const rt = useRealtime(s => s.status);
  const [phase, setPhase] = useState<'ring' | 'joining' | 'in' | 'ended'>(prm.ring ? 'ring' : 'joining');
  const [people, setPeople] = useState<P[]>([]); const [tick, setTick] = useState(0); const [err, setErr] = useState<string | null>(null);
  const [muted, setMuted] = useState(false); const [hand, setHand] = useState(false); const [chatOpen, setChatOpen] = useState(false); const [lines, setLines] = useState<{ who: string; text: string }[]>([]); const [say, setSay] = useState(''); const [camOff, setCamOff] = useState(false); const [secs, setSecs] = useState(0);
  const callId = useRef<string | null>(prm.callId ?? null); const local = useRef<any>(null); const ice = useRef<{ iceServers: any[]; policy?: string }>({ iceServers: [] });
  const peers = useRef<Map<string, Peer>>(new Map()); const phaseRef = useRef(phase); phaseRef.current = phase;
  const onCall = phase !== 'ended'; useEffect(() => (onCall ? holdCall() : undefined), [onCall]);   // even with another screen on top
  const joined = phase === 'joining' || phase === 'in'; useEffect(() => (joined ? takeCall(`group:${prm.callId ?? prm.convId}`) : undefined), [joined]);
  useEffect(() => { if (phase !== 'ring') return; const t = setTimeout(() => leave(false), 62_000); return () => clearTimeout(t); }, [phase]);   // nobody answered: it doesn't ring for ever
  const gone = useRef(false), closing = useRef<any>(null); const myState = useRef({ muted: false, camOff: false, hand: false }), early = useRef<Record<string, Partial<Peer>>>({}); const mutedRef = useRef(false), muteRef = useRef<() => void>(() => {});
  useEffect(() => { if (!line) return; enders.set(line, () => leave()); return () => { enders.delete(line); }; }, []);
  // callAddPeople (OFF): who is here, bring someone in, ring someone who is not here, mute all, lock; and a tap on a person makes them large
  const addOn = usePart('callAddPeople'); const [sheet, setSheet] = useState<'people' | 'add' | null>(null); const [big, setBig] = useState<string | null>(null); const [note, setNote] = useState(''); useEffect(() => { if (!note) return; const t = setTimeout(() => setNote(''), 4000); return () => clearTimeout(t); }, [note]); const since = useRef<Record<string, number>>({});
  const members = useChat(s => s.convs.find(c => c.id === prm.convId)?.members);
  const redraw = () => setTick(x => x + 1); const iStarted = useRef(!prm.callId); const [feel, setFeel] = useState<any>(undefined);   // how the call feels: the host's choice
  // #298 group-call rooms (features.groupCallRooms): lobby, host controls. Server enforces; the app reflects it.
  const rooms = feature('groupCallRooms');
  type Room = { host: boolean; lobby: boolean; locked?: boolean; myPerms: { mic: boolean; cam: boolean; screen: boolean }; waiting?: string[]; perms?: Record<string, { mic: boolean; cam: boolean; screen: boolean }> };
  const [room, setRoom] = useState<Room | null>(null); const [hostOpen, setHostOpen] = useState(false); const [waitingNames, setWaitingNames] = useState<Record<string, string>>({});
  // #298 above 6 people: everyone moves to the SFU (call.group.mode). Mesh peers are closed; LiveKit carries media.
  const sfu = useRef<SfuHandle | null>(null); const [sfuPeers, setSfuPeers] = useState<SfuPeer[]>([]); const [onSfu, setOnSfu] = useState(false);
  const goSfu = async () => {
    if (sfu.current || !callId.current || phaseRef.current === 'ended') return;
    peers.current.forEach((_, id) => drop(id)); try { local.current?.getTracks().forEach((t: any) => t.stop()); } catch {} local.current = null;
    setOnSfu(true);
    try {
      sfu.current = await joinSfu(callId.current, media, setSfuPeers, () => {
        sfu.current = null; setSfuPeers([]);
        if (phaseRef.current === 'in') setTimeout(goSfu, 1000);   // a permission change re-joins with the new token
      });
      setMuted(false); setCamOff(media !== 'video');
    } catch (e: any) { setErr(e?.message ?? "Couldn't join the bigger call"); }
  };
  const loadRoom = async () => { if (!rooms || !callId.current) return; try { const r = await call<Room & { mode?: string }>('GET', `/calls/group/${callId.current}/room`); setRoom(r); if (r.mode === 'sfu') goSfu(); } catch {} };
  // R164 stage (features.groupStage, OFF): the host picks speakers; everyone else listens (the server gives listeners nothing to send)
  const stageOn = feature('groupStage') && rooms; const [stage, setStage] = useState<{ on: boolean; speakers: string[] }>({ on: false, speakers: [] });
  const setStageTo = async (b: { on: boolean; speakers: string[] }) => { try { setStage(await call('PUT', `/calls/group/${callId.current}/stage`, b)); loadRoom(); } catch (e: any) { setErr(e?.message ?? $t('app.chat.screens.GroupCall.could_not_do_that', 'Could not do that')); } };
  useEffect(() => { const off = onEvent('call.group.stage', ev => { if (ev.callId === callId.current) { setStage({ on: ev.on, speakers: ev.speakers }); loadRoom(); } }); return () => { off(); }; }, []);
  const tableOn = useSwitch('roundTable') && media === 'audio', [table, setTable] = useState(false);      // the round table look (OFF)
  // Hangout (OFF): one floor, a voice is as loud as its person is near. walk = where I stand; null = never walked in this call, so nothing about it is told
  const hangOn = useSwitch('hangout') && media === 'audio', [hang, setHang] = useState(prm.hang === true), [walk, setWalk] = useState<At | null>(null), walkRef = useRef<At | null>(null), hung = useRef(false); if (hang) hung.current = true;
  const teller = useRef<ReturnType<typeof sender> | null>(null); teller.current ??= sender(a => tell({ at: a })); useEffect(() => () => teller.current?.stop(), []);
  const walkTo = (a: At) => { walkRef.current = a; setWalk(a); teller.current!.put(a); };
  const roomOn = useSwitch('audioRoomPlus') && media === 'audio';      // the audio room look (OFF)
  const [talkRoom, setTalkRoom] = useState(false), ringOn = talkRoom && media === 'audio';      // a group's standing talk room (voiceRooms, OFF): the server says so, whichever door was used
  useEffect(() => { if (stageOn && phase === 'in' && callId.current) call('GET', `/calls/group/${callId.current}/stage`).then((s: any) => setStage({ on: s.on === true, speakers: s.speakers ?? [] })).catch(() => {}); }, [stageOn, phase]);      // who comes later sees the stage too
  const hostDo = async (method: string, path: string, body?: any) => { try { setRoom(await call<Room>(method, `/calls/group/${callId.current}${path}`, body)); } catch (e: any) { setErr(e?.message ?? $t('app.chat.screens.GroupCall.could_not_do_that', 'Could not do that')); } };

  const left = useRef(0);   // left while the camera was still opening: it must not stay on
  const getMedia = async (since: number) => {
    if (local.current) return local.current;
    if (!RTC?.RTCPeerConnection) throw new Error("This version of LoopVib can't make calls. Please update it.");
    if (since !== left.current) throw new Error('The call has ended');
    const s = await RTC.mediaDevices.getUserMedia({ audio: micNow(), video: media === 'video' ? { facingMode: 'user', width: { ideal: 480 }, height: { ideal: 360 }, frameRate: { ideal: 15 } } : false });
    if (since !== left.current || gone.current || phaseRef.current === 'ended') { s.getTracks().forEach((t: any) => t.stop()); throw new Error('Call ended'); }
    local.current = s; redraw(); return s;
  };
  const peerFor = (id: string): Peer => {
    let p = peers.current.get(id); if (p) return p;
    const pc = new RTC.RTCPeerConnection(rtcConfig(ice.current));
    local.current?.getTracks().forEach((t: any) => pc.addTrack(t, local.current));
    p = { pc, stream: null, ice: [], conn: 'new', ...early.current[id] } as Peer; peers.current.set(id, p);
    pc.onicecandidate = (e: any) => e.candidate && rtSend({ type: 'call.group.signal', callId: callId.current, to: id, kind: 'ice', candidate: e.candidate.toJSON ? e.candidate.toJSON() : e.candidate });
    pc.ontrack = (e: any) => { p!.stream = e.streams?.[0] ?? null; redraw(); };
    pc.onconnectionstatechange = () => { p!.conn = pc.connectionState; redraw(); if (pc.connectionState === 'failed' && peers.current.get(id) === p) { drop(id); again(); } };   // a fresh connection to whoever is still listed; whoever really left disappears
    return p;
  };
  const offer = async (id: string) => {
    try { const p = peerFor(id); const o = await p.pc.createOffer({}); await p.pc.setLocalDescription(o);
      rtSend({ type: 'call.group.signal', callId: callId.current, to: id, kind: 'offer', sdp: { type: o.type, sdp: o.sdp } }); } catch { /* one person's connection must not end the call */ }
  };
  /** Who is in the call now? Asked after a lost connection: what happened meanwhile was never told. */
  const again = () => { if (phaseRef.current === 'in' && callId.current) rtSend({ type: 'call.group.join', callId: callId.current }); };
  const drop = (id: string) => { const p = peers.current.get(id); try { p?.pc.close(); } catch {} peers.current.delete(id); redraw(); };
  const flush = async (p: Peer) => { for (const c of p.ice.splice(0)) { try { await p.pc.addIceCandidate(new RTC.RTCIceCandidate(c)); } catch {} } };
  const cleanup = () => { left.current++; peers.current.forEach((_, id) => drop(id)); try { local.current?.getTracks().forEach((t: any) => t.stop()); } catch {} local.current = null; };
  const leave = (send = true, showMs = 700) => {
    if (phaseRef.current === 'ended') return;
    if (send && callId.current) rtSend({ type: 'call.group.leave', callId: callId.current });
    cleanup(); const h = sfu.current; sfu.current = null; h?.leave().catch(() => {}); setPhase('ended'); closing.current = setTimeout(() => navigation.canGoBack() && navigation.goBack(), showMs);
  };
  // "Joining…" never stands for ever: a slow or failed try offers Try again, and what waited for the line goes on by itself.
  const [asked, setAsked] = useState(0); const [lobby, setLobby] = useState(false); const [failed, setFailed] = useState(false); const [slow, setSlow] = useState(false);
  const going = useRef(false), waitsForLine = useRef(false), lobbyRef = useRef(false), askedRef = useRef(0); lobbyRef.current = lobby; askedRef.current = asked;
  useEffect(() => { if (phase !== 'joining' || !asked || lobby) return; const t = setTimeout(() => setSlow(true), JOIN_SLOW); return () => clearTimeout(t); }, [phase, asked, lobby]);
  const help = joinHelp({ phase, lobby, failed, slow });
  const noLine = () => { waitsForLine.current = true; connectRealtime(); return new Error($t('app.chat.screens.GroupCall.line_back', 'No connection right now. You join by yourself as soon as it is back.')); };
  const go = async () => {
    if (going.current) return; going.current = true; waitsForLine.current = false; setFailed(false); setSlow(false); setErr(null);
    try {
      if (useRealtime.getState().status !== 'live') throw noLine();
      const since = left.current; ice.current = await call<any>('GET', '/rtc/ice'); await getMedia(since); setPhase('joining');
      if (!rtSend(callId.current ? { type: 'call.group.join', callId: callId.current } : { type: 'call.group.start', convId: prm.convId, media })) throw noLine();
      setAsked(n => n + 1);
    } catch (e: any) { if (!gone.current && phaseRef.current !== 'ended') { setFailed(true); setErr(mediaWords(e, media) ?? e?.message ?? $t('app.chat.screens.GroupCall.could_not_join_the_call', 'Could not join the call')); } }
    finally { going.current = false; }
  };

  useEffect(() => {
    const mine = (ev: any) => !callId.current || ev.callId === callId.current;
    const offs = [
      onEvent('call.group.exists', ev => { callId.current = ev.callId; iStarted.current = false; rtSend({ type: 'call.group.join', callId: ev.callId }); }),
      onEvent('call.group.state', async ev => {
        if (callId.current && ev.callId !== callId.current) return;
        const first = !callId.current || phaseRef.current !== 'in'; callId.current = ev.callId; setPeople(ev.participants); setPhase('in'); setTalkRoom(ev.room === true); if (first) { setErr(null); setLobby(false); if (ev.room === true && !mutedRef.current) { local.current?.getAudioTracks().forEach((t: any) => (t.enabled = false)); myState.current.muted = mutedRef.current = true; setMuted(true); tell({ muted: true }); } } if (ev.feel) setFeel(ev.feel);      // a talk room is entered quietly: the microphone opens when its owner taps it
        const ids = (ev.participants as P[]).map(x => x.id); if (!first) [...peers.current].filter(([id, x]) => notHeard(ids.includes(id), x.pc.connectionState)).forEach(([id]) => drop(id));
        if (sfu.current) return;
        for (const id of ids) if (id !== me && !peers.current.has(id)) await offer(id);      // I joined (or came back): I offer to everyone already here
      }),
      onEvent('call.group.joined', ev => { if (mine(ev)) { setPeople(ps => ps.some(p => p.id === ev.user.id) ? ps : [...ps, { ...ev.user, host: ev.host === true }]); const m = myState.current; if (m.muted || m.camOff || m.hand || walkRef.current) tell(walkRef.current ? { ...m, at: walkRef.current } : m); } }),   // a raised hand or a closed microphone is told to who comes later too
      onEvent('call.group.left', ev => { if (!mine(ev) || ev.userId === me) return; delete early.current[ev.userId]; drop(ev.userId); setPeople(ps => ps.filter(p => p.id !== ev.userId)); }),
      onEvent('call.group.ended', ev => { if (closesMine(callId.current, ev.callId)) leave(false); }),
      onEvent('call.group.chat', ev => { if (mine(ev)) setLines(l => [...l, { who: ev.from?.name ?? '', text: ev.text }].slice(-50)); }),
      onEvent('call.group.status', ev => { if (!mine(ev)) return; const { at: spot, ...rest } = ev.state ?? {}, at = cleanAt(spot), st = at ? { ...rest, at } : rest; early.current[ev.by] = { ...early.current[ev.by], ...st }; const p = peers.current.get(ev.by); if (p) { Object.assign(p, st); redraw(); } }),
      onEvent('call.group.signal', async ev => {
        if (!mine(ev)) return;
        const was = peers.current.get(ev.from); const do_ = ev.kind === 'offer' && was ? onOffer(was.pc.signalingState, String(me) < ev.from) : 'take';
        if (do_ === 'mine') { const d = was!.pc.localDescription; if (d) rtSend({ type: 'call.group.signal', callId: callId.current, to: ev.from, kind: 'offer', sdp: { type: d.type, sdp: d.sdp } }); return; }
        if (do_ === 'fresh' || (ev.kind === 'offer' && do_ === 'take' && otherConnection(was?.pc.remoteDescription?.sdp, ev.sdp?.sdp ?? ev.sdp))) drop(ev.from);
        const p = peerFor(ev.from);
        try {
          if (ev.kind === 'offer') { await p.pc.setRemoteDescription(new RTC.RTCSessionDescription(ev.sdp)); await flush(p); const a = await p.pc.createAnswer(); await p.pc.setLocalDescription(a);
            rtSend({ type: 'call.group.signal', callId: callId.current, to: ev.from, kind: 'answer', sdp: { type: a.type, sdp: a.sdp } }); }
          else if (ev.kind === 'answer') { await p.pc.setRemoteDescription(new RTC.RTCSessionDescription(ev.sdp)); await flush(p); }
          else if (ev.kind === 'ice') { if (p.pc.remoteDescription) await p.pc.addIceCandidate(new RTC.RTCIceCandidate(ev.candidate)); else p.ice.push(ev.candidate); }
        } catch { /* a bad frame from one peer must not end the whole call */ }
      }),
      onEvent('call.group.lobby', ev => { if (mine(ev)) { callId.current = ev.callId; setLobby(true); setPhase('joining'); setErr($t('app.chat.screens.GroupCall.lobby', 'Waiting for the host to let you in…')); } }),
      onEvent('call.group.admitted', ev => { if (mine(ev)) { setErr(null); setLobby(false); setSlow(false); setAsked(n => n + 1); rtSend({ type: 'call.group.join', callId: ev.callId }); } }),
      onEvent('call.group.waiting', ev => { if (mine(ev)) { setWaitingNames(w => ({ ...w, [ev.user.id]: ev.user.name })); loadRoom(); } }),
      onEvent('call.group.mute', ev => { if (mine(ev) && !mutedRef.current) { muteRef.current(); setErr($t('app.chat.CallPeople.host_muted', 'The host muted everyone. Turn your microphone on when you want to speak.')); } }),
      onEvent('call.group.mode', ev => { if (mine(ev) && ev.mode === 'sfu') goSfu(); }),
      onEvent('call.group.removed', ev => { if (closesMine(callId.current, ev.callId)) { setErr($t('app.chat.screens.GroupCall.removed', 'The host removed you from this call')); leave(false, 3500); } }),
      onEvent('call.group.perms', ev => {
        if (!mine(ev)) return; const pr = ev.perms;
        if (!pr.mic) { local.current?.getAudioTracks().forEach((t: any) => (t.enabled = false)); setMuted(true); tell({ muted: true }); }
        if (!pr.cam) { local.current?.getVideoTracks().forEach((t: any) => (t.enabled = false)); setCamOff(true); tell({ camOff: true }); }
        setRoom(r => (r ? { ...r, myPerms: pr } : r));
      }),
      onEvent('error', ev => { if (String(ev.ref ?? '').startsWith('call.group.')) { setErr(ev.code === 'call_full' ? $t('app.chat.screens.GroupCall.full', 'This call is full') : ev.code === 'removed' ? $t('app.chat.screens.GroupCall.removed', 'The host removed you from this call') : ev.message); if (['call.group.start', 'call.group.join'].includes(ev.ref)) leave(false, 3500); } }),
    ];
    if (!prm.ring) go();
    return () => { gone.current = true; clearTimeout(closing.current); offs.forEach(f => f()); sfu.current?.leave().catch(() => {}); sfu.current = null; if (phaseRef.current !== 'ended' && callId.current) rtSend({ type: 'call.group.leave', callId: callId.current }); cleanup(); };
  }, []);
  const blocked = useSocial(s => s.blocked);
  const real = useRef(callIsReal(prm.convId)); if (phase === 'in') real.current = true; const counts = real.current;   // it rang, or it was joined: never covered by the vault pad
  useEffect(() => { if (!counts) return; callShown(prm.convId, true); return () => callShown(prm.convId, false); }, [counts, prm.convId]);
  useEffect(() => { if (rt !== 'live') return; again(); if (askAgain({ phase: phaseRef.current, lobby: lobbyRef.current, waitsForLine: waitsForLine.current, asked: askedRef.current > 0 })) go(); }, [rt]);
  useEffect(() => { if (phase === 'in') loadRoom(); }, [phase, people.length]);
  useEffect(() => { if (phase !== 'in') return; const t = setInterval(() => setSecs(x => x + 1), 1000); return () => clearInterval(t); }, [phase]);

  const raise = () => { tell({ hand: !hand }); setHand(!hand); };
  const NOT_SENT = $t("app.chat.screens.GroupCall.not_sent", "Not sent. The connection is coming back; try again in a moment.");
  const chatSend = () => { const t = say.trim(); if (!t || !callId.current) return; if (!rtSend({ type: 'call.group.chat', callId: callId.current, text: t })) { setErr(NOT_SENT); return; } setErr(e => (e === NOT_SENT ? null : e)); setLines(l => [...l, { who: $t('app.chat.CallPeople.you', 'You'), text: t }].slice(-50)); setSay(''); };
  const tell = (st: any) => callId.current && rtSend({ type: 'call.group.status', callId: callId.current, state: st });
  // Screen share (only when the host allows it): swap the camera track for the screen track on every peer, no renegotiation.
  const [sharing, setSharing] = useState(false); const screen = useRef<any>(null);
  const bgOn = useConfig(c => (c.cfg.features as any)?.callBackground === true); const [bgWorks, setBgWorks] = useState(false); const [blur, setBlur] = useState(false);   // decision 12 (OFF)
  useEffect(() => { if (bgOn) require('../sfuCall').backgroundWorks().then(setBgWorks); }, [bgOn]);
  const [backdrop, setBackdrop] = useState<string>('none');   // a picture behind me, drawn in this browser (chat/callBackdrops)
  const toggleBlur = () => { const on = !blur; sfu.current?.setBackground(on ? 'blur' : 'none').then(() => { setBlur(on); setBackdrop('none'); }).catch((e: any) => setErr(e.message)); };
  const nextPicture = () => { const B = require('../callBackdrops'); const to: string = B.nextBackdrop(backdrop); const image = to === 'none' ? null : B.backdropUrl(to);
    if (to !== 'none' && !image) { setErr($t('app.chat.screens.GroupCall.no_background', 'This browser cannot change the background')); return; }
    sfu.current?.setBackground(image ? { image } : 'none').then(() => { setBackdrop(to); setBlur(false); }).catch((e: any) => setErr(e.message)); };
  const swapVideo = (track: any) => peers.current.forEach(p => p.pc.getSenders?.().filter((x: any) => x.track?.kind === 'video' || (!x.track && track)).forEach((x: any) => x.replaceTrack?.(track)));
  const stopShare = () => { try { screen.current?.getTracks().forEach((t: any) => t.stop()); } catch {} screen.current = null; swapVideo(local.current?.getVideoTracks()[0] ?? null); setSharing(false); };
  const toggleShare = async () => {
    // Android 10 and newer only lets an app record the screen while its screen-sharing service runs. The app has none yet (Google Play must approve it first).
    if (!sharing && Platform.OS === 'android' && Number(Platform.Version) >= 29) { setErr($t("app.chat.screens.GroupCall.share_not_android", "Screen sharing isn't available on this phone yet")); return; }
    if (sfu.current) { const on = !sharing; return sfu.current.setScreen(on).then(() => setSharing(on)).catch((e: any) => setErr(e.message)); }
    if (sharing) return stopShare();
    if (!may.screen) { setErr($t('app.chat.screens.GroupCall.ask_share', 'Ask the host to allow screen share')); return; }
    try {
      const st = await RTC.mediaDevices.getDisplayMedia({ video: true }); const tr = st.getVideoTracks()[0];
      screen.current = st; tr.onended = stopShare; swapVideo(tr); setSharing(true);
    } catch (e: any) { setErr(e?.message ? `Couldn't share your screen: ${e.message}` : "Couldn't share your screen"); }
  };
  useEffect(() => { if (sharing && room && !room.myPerms.screen) { stopShare(); setErr($t('app.chat.screens.GroupCall.share_off', 'The host turned screen share off')); } }, [room?.myPerms.screen]);
  useEffect(() => () => { try { screen.current?.getTracks().forEach((t: any) => t.stop()); } catch {} }, []);
  const may = room?.myPerms ?? { mic: true, cam: true, screen: false };
  const toggleMute = () => { if (muted && !may.mic) { setErr($t('app.chat.screens.GroupCall.mic_off', 'The host turned your microphone off')); return; }
    if (sfu.current) { sfu.current.setMic(muted).then(() => { tell({ muted: !muted }); setMuted(!muted); }).catch((e: any) => setErr(e.message)); return; } local.current?.getAudioTracks().forEach((t: any) => (t.enabled = muted)); tell({ muted: !muted }); setMuted(!muted); };
  const toggleCam = () => { if (camOff && !may.cam) { setErr($t('app.chat.screens.GroupCall.cam_off', 'The host turned your camera off')); return; }
    if (sfu.current) { sfu.current.setCam(camOff).then(() => { tell({ camOff: !camOff }); setCamOff(!camOff); }).catch((e: any) => setErr(e.message)); return; } local.current?.getVideoTracks().forEach((t: any) => (t.enabled = camOff)); tell({ camOff: !camOff }); setCamOff(!camOff); };
  mutedRef.current = muted; myState.current = { muted, camOff, hand }; muteRef.current = toggleMute;
  const others = people.filter(p => p.id !== me); const blockedHere = others.filter(p => blocked.includes(p.id));
  const clock = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`;
  void tick;
  // when each person was first seen here: "On the call, 4:12"
  useEffect(() => { const t = Date.now(); people.forEach(p => { since.current[p.id] ??= t; }); Object.keys(since.current).forEach(id => { if (!people.some(p => p.id === id)) delete since.current[id]; }); if (big && !people.some(p => p.id === big)) setBig(null); }, [people]);
  const here = (id: string) => { const s = Math.max(0, Math.round((Date.now() - (since.current[id] ?? Date.now())) / 1000)); return `${$t('app.chat.CallPeople.on', 'On the call')}, ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const gp = (path: string, method = 'POST', body?: any) => call<any>(method, `/calls/group/${callId.current}${path}`, body);
  const seats = people.map(p => { const own = p.id === me, x = peers.current.get(p.id), sp = sfuPeers.find(q => q.id === p.id); return { id: p.id, name: own ? $t('app.chat.CallPeople.you', 'You') : p.name, hue: p.hue, note: here(p.id), muted: own ? muted : onSfu ? !!sp?.muted : !!x?.muted, video: media === 'video', camOff: own ? camOff : onSfu ? !sp?.video : !!x?.camOff }; });
  useEffect(() => { if (addOn && prm.convId && !members) chat.loadAll().catch(() => {}); }, [addOn, prm.convId]);      // the group this call made a moment ago
  const away = (members ?? []).filter((m: any) => m.id !== me && !people.some(p => p.id === m.id) && !(room?.waiting ?? []).includes(m.id)).slice(0, 60);
  const addOne = async (id: string) => { const r = await call<any>('POST', `/conv/${prm.convId}/members`, { ids: [id] }); await gp('/ring', 'POST', { id }).catch(() => {}); chat.loadAll().catch(() => {}); setSheet('people'); return r; };
  const name = (prm.title ?? '').replace(/^Call: /, '') || $t('app.chat.CallPeople.group_call', 'Group call'); const shown = big ? [...others].sort((a, b) => Number(b.id === big) - Number(a.id === big)) : others;
  const grow = (id: string) => (addOn ? { onPress: () => setBig(b => (b === id ? null : id)), accessibilityRole: 'button' as const, accessibilityHint: big === id ? $t('app.chat.CallPeople.smaller', 'Shows everyone the same size') : $t('app.chat.CallPeople.larger', 'Makes this person large') } : { disabled: true });
  const boardOn = useBoardOn(), [board, setBoard] = useState(false), shutBoard = React.useCallback(() => setBoard(false), []);
  const [sndCfg, snd] = useSound(); const [sndOpen, setSndOpen] = useState(false); const loudOut = useHeadset() === 'none' && media === 'video';   // clear sound (clearSound, OFF); a big call (onSfu) keeps its own picture rules
  const ids = people.map(x => x.id), hangNow = hangOn && hang && !onSfu && phase === 'in' && !!me, mineAt = walk ?? standAt(me ?? '', ids);
  useEffect(() => { tuneMine(local.current, sndCfg, snd); peers.current.forEach((p, id) => { tuneHeard(p.stream, sndCfg, snd, loudOut, hangNow ? loud(mineAt, p.at ?? standAt(id, ids)) : hung.current ? 1 : undefined); if (!sharing && p.conn === 'connected') tuneCamera(p.pc, sndCfg, snd); }); }, [tick, sndCfg, snd, sharing, loudOut, hangNow, walk, people]);
  // R72 (vibeloop4, both OFF): tiles move smoothly when someone joins or leaves; a thin outline follows who is speaking (direct calls: each peer's own audio level from WebRTC stats, nothing sent anywhere)
  const extras = useCallExtras(); const [tall, setTall] = useState(44); const layer = phase === 'in' && (extras.chat || !!extras.emoji); const hiddenIds = useVaultForCounts();
  useSayCaller(phase === 'ring', { name: prm.from?.name, media, group: prm.title || 'Group', hidden: !hiddenIds || hiddenIds.includes(prm.convId) });
  const [barH, setBarH] = useState(66); const low = useLowEdge(48), over = low + barH + 12;   // the buttons take one row or two: the chat, the host's panel and my picture stay above them
  const reflowOn = useMotion('hush.r72_hush_calls_tile_reflow'); const outlineOn = useMotion('hush.r72_hush_calls_active_speaker_outline'); const [speaking, setSpeaking] = useState<string | null>(null), [atTable, setAtTable] = useState<{ by: string | null; sure: boolean }>({ by: null, sure: false });
  useEffect(() => { if (reflowOn) LayoutAnimation.configureNext(LayoutAnimation.create(DUR.base, 'easeInEaseOut', 'opacity')); }, [others.length]);
  useEffect(() => { if (!(outlineOn || table) || onSfu) { setSpeaking(null); setAtTable({ by: null, sure: false }); return; } let live = true;
    const t = setInterval(async () => { const lv: [string, number][] = []; let own: number | null = null; for (const [pid, x] of peers.current) { try { const st = await x.pc.getStats(); st.forEach((r: any) => { if (r.type === 'inbound-rtp' && r.kind === 'audio' && typeof r.audioLevel === 'number') lv.push([pid, r.audioLevel]); if (r.type === 'media-source' && r.kind === 'audio' && typeof r.audioLevel === 'number') own = Math.max(own ?? 0, r.audioLevel); }); } catch {} }
      if (live) { setSpeaking(loudest(lv)); if (table && me) setAtTable(tableSpeaker(lv, me, own, mutedRef.current)); } }, 600); return () => { live = false; clearInterval(t); }; }, [outlineOn, table, onSfu, me]);
  const winH = useWindowDimensions().height; const loop = loopWorn(), Look: any = line || loop ? CallLook : React.Fragment;
  const helpNow = <GroupCallHelp key="help" hide={mini || hostOpen || chatOpen} over={phase === 'ended'} callId={callId.current} live={phase === 'in'} muted={muted} seats={seats} me={me ?? ''} peers={peers} direct={!onSfu} busy={sharing} secs={secs} leave={() => leave()} bottom={over + (layer ? tall + 10 : 0) + 8} />;      // Handy answers (OFF)
  if (mini) { const lead = others.find(x => x.id === speaking) ?? others[0], pic = lead && media === 'video' && callVideoWorks ? peers.current.get(lead.id) : null;
    return <>{helpNow}{onSfu ? null : others.map(x => <CallSound key={x.id} stream={peers.current.get(x.id)?.stream} />)}
      <MiniCall name={name} hue={lead?.hue} clock={phase === 'in' ? `${people.length} · ${clock}` : phase === 'ended' ? $t('app.chat.CallPeople.over', 'Call ended') : $t('app.chat.CallPeople.joining', 'Joining')} muted={muted} live={phase === 'in'} onMute={toggleMute} onEnd={() => leave()} onFull={onFull}
        picture={pic?.stream && !pic.camOff ? <CallVideo stream={pic.stream} style={StyleSheet.absoluteFill} fit="cover" /> : null} /></>; }
  return (<Look>
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1, backgroundColor: line || loop ? undefined : skylineOn() ? '#0C0E24' : '#0B1F24', paddingTop: vsp(56) }}>
      {onMini && phase !== 'ring' ? <View style={{ position: 'absolute', left: 14, top: topEdge(50), zIndex: 3 }}><Pressable accessibilityRole="button" accessibilityLabel={$t('app.chat.CallParts.make_small', 'Make the call small')} onPress={onMini} style={gs.top}><ChatIcon name="back" size={24} color="#fff" /></Pressable></View> : null}
      {addOn && phase === 'in' ? <View style={{ position: 'absolute', right: 14, top: topEdge(50), zIndex: 3 }}><Pressable accessibilityRole="button" accessibilityLabel={`${$t('app.chat.CallPeople.people', 'People on the call')}, ${people.length}${room?.host && room.waiting?.length ? `, ${room.waiting.length} ${$t('app.chat.CallPeople.waiting_n', 'waiting')}` : ''}`} onPress={() => setSheet(s => (s ? null : 'people'))} style={gs.top}><ChatIcon name="friends" size={24} color="#fff" />{room?.host && room.waiting?.length ? <View style={gs.dot} /> : null}</Pressable></View> : null}
      <Text style={[gs.title, (onMini || addOn) && { marginHorizontal: 56 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{name}</Text>
      <Ev motionKey="hush.incoming_call" kind="pop" when={phase === 'ring'}><Ev motionKey="hush.connected" kind="pop" when={phase === 'in'} trigger={phase}><Ev motionKey="hush.call_ended" kind="pop" when={phase === 'ended'} trigger={phase}><Text style={gs.sub} accessibilityLiveRegion="polite">
        {media === 'video' ? $t('app.chat.screens.GroupCall.kind_video', 'Group Face Call') : $t('app.chat.screens.GroupCall.kind_voice', 'Group Voice Call')} · {phase === 'ring' ? $t('app.chat.screens.GroupCall.is_calling', '{name} is calling').replace('{name}', prm.from?.name ?? $t('app.chat.screens.GroupCall.someone', 'Someone')) : phase === 'joining' ? $t('app.chat.CallPeople.joining', 'Joining') + '…' : phase === 'ended' ? $t('app.chat.CallPeople.over', 'Call ended') : `${$t('app.chat.screens.GroupCall.n_in_call', '{n} in call').replace('{n}', String(people.length))} · ${clock}`}
      </Text></Ev></Ev></Ev>
      {err ? <Text style={gs.err} accessibilityLiveRegion="polite">{err}</Text> : null}
      {help ? <View style={{ alignItems: 'center', gap: 10, marginTop: vsp(10), paddingHorizontal: vsp(24) }}>
        {help === 'slow' && !err ? <Text style={gs.sub} accessibilityLiveRegion="polite">{$t('app.chat.screens.GroupCall.slow', 'This takes longer than usual. Check your connection, or try again.')}</Text> : null}
        <CallPress onPress={go} accessibilityRole="button" accessibilityLabel={$t('app.components.UI.try_again', 'Try again')} style={gs.again}><Text style={gs.againT}>{$t('app.components.UI.try_again', 'Try again')}</Text></CallPress>
      </View> : null}
      {note ? <Text style={gs.sub} accessibilityLiveRegion="polite">{note}</Text> : null}
      {phase === 'in' && blockedHere.length ? <Text style={gs.err} accessibilityLiveRegion="polite">{$t('app.chat.screens.GroupCall.blocked_here', 'You blocked {names}. They can still see and hear you in this group call.').replace('{names}', blockedHere.map(p => p.name).join(', '))}</Text> : null}
      {phase === 'ring' && extras.effects && prm.from ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', paddingBottom: vsp(150) }}><CallRings on><CAvatar name={prm.from.name ?? $t('app.chat.screens.GroupCall.someone', 'Someone')} h={(prm.from as any).hue ?? 190} size={110} uri={(prm.from as any).avatar} /></CallRings></View> : <ScrollView keyboardShouldPersistTaps="handled" style={line ? { marginBottom: over + (layer ? tall + 10 : 0) } : undefined} contentContainerStyle={gs.grid}>
        {tableOn && !onSfu && phase === 'in' && me ? <CallPress onPress={() => { setHang(false); setTable(x => !x); }} accessibilityRole="button" accessibilityState={{ selected: table }} style={gs.again}><Text style={gs.againT}>{table ? $t('app.chat.screens.GroupCall.tiles', 'Show the tiles') : $t('app.chat.screens.GroupCall.table', 'Sit at a round table')}</Text></CallPress> : null}
        {hangOn && !onSfu && phase === 'in' && me ? <CallPress onPress={() => { setTable(false); setHang(x => !x); }} accessibilityRole="button" accessibilityState={{ selected: hang }} style={gs.again}><Text style={gs.againT}>{hang ? $t('app.chat.screens.GroupCall.tiles', 'Show the tiles') : $t('app.chat.screens.GroupCall.hangout', 'Hang out: walk near to hear')}</Text></CallPress> : null}
        {hangNow ? <HangFloor people={people.filter(x => x.id !== me).map(x => { const p = peers.current.get(x.id); return { ...x, at: p?.at ?? standAt(x.id, ids), muted: p?.muted, stream: p?.stream }; })} mine={people.find(x => x.id === me) ?? { name: $t('app.chat.HangFloor.you', 'You') }} at={mineAt} muted={muted} onWalk={walkTo} />
          : tableOn && table && !onSfu && phase === 'in' && me ? <RoundTable people={people} me={me} by={atTable.by} sure={atTable.sure} peers={peers} />
          : (roomOn || ringOn) && !onSfu && phase === 'in' && me ? <RoomStage ring={ringOn && !roomOn} people={people} me={me} peers={peers} muted={muted} hand={hand} stage={stage} host={!!room?.host} micAllowed={may.mic} onMine={toggleMute} onHand={raise} onMute={id => hostDo('PUT', `/perms/${id}`, { mic: room?.perms?.[id]?.mic === false })} onStage={(id, on) => setStageTo({ on: true, speakers: on ? [...stage.speakers, id] : stage.speakers.filter(i => i !== id) })} say={setNote} tick={tick} />
          : onSfu ? shown.map(x => { const sp = sfuPeers.find(p => p.id === x.id); const ms = sp?.screen ?? sp?.video;
          return <Pressable key={x.id} {...grow(x.id)} style={[gs.tile, big === x.id && gs.big]} accessible accessibilityLabel={`${x.name}${sp?.muted ? `, ${$t('app.components.engines.RoomStage.muted', 'muted')}` : ''}${sp?.screen ? `, ${$t('app.chat.screens.GroupCall.sharing_screen', 'sharing screen')}` : ''}`}>
            {ms && Platform.OS === 'web' ? React.createElement('video', { autoPlay: true, playsInline: true, muted: true, ref: (el: any) => { if (el && el.srcObject !== ms) el.srcObject = ms; }, style: { position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: sp?.screen ? 'contain' : 'cover' } })
              : <CAvatar name={x.name} h={x.hue ?? 190} size={72} uri={x.avatar} />}
            <Text style={gs.name} numberOfLines={1}>{x.name}{sp?.muted ? ` · ${$t('app.components.engines.RoomStage.muted', 'muted')}` : ''}{sp?.screen ? ` · ${$t('app.chat.GroupCall.w_share', 'Share')}` : ''}</Text>
            {!sp ? <Text style={gs.conn}>{$t("app.chat.screens.GroupCall.connecting", "connecting…")}</Text> : null}
          </Pressable>; }) : shown.map(x => { const p = peers.current.get(x.id); const video = media === 'video' && p?.stream && callVideoWorks && !p.camOff;
          return <Ev key={x.id} motionKey="hush.r72_hush_calls_active_speaker_outline" kind="rise" when={speaking === x.id} trigger={speaking === x.id} style={{ width: big === x.id ? '100%' : others.length === 1 ? '80%' : '46%' }}><Pressable {...grow(x.id)} style={[gs.tile, { width: '100%' }, big === x.id && gs.big, speaking === x.id ? { borderWidth: loop ? 3 : 2, borderColor: '#fff' } : null]} accessible accessibilityLabel={`${x.name}${speaking === x.id ? `, ${$t('app.components.engines.RoomStage.speaking', 'speaking')}` : ''}${p?.muted ? `, ${$t('app.components.engines.RoomStage.muted', 'muted')}` : ''}${p && p.conn !== 'connected' ? `, ${$t('app.chat.screens.GroupCall.connecting', 'connecting…')}` : ''}`}>
            <CallSound stream={p?.stream} />{video ? <CallVideo stream={p!.stream} style={StyleSheet.absoluteFill} /> : <CAvatar name={x.name} h={x.hue ?? 190} size={72} uri={x.avatar} />}
            <Text style={gs.name} numberOfLines={1}>{x.name}{p?.hand ? ` · ${$t('app.components.engines.RoomStage.hand_up', 'hand raised')}` : ''}{p?.muted ? ` · ${$t('app.components.engines.RoomStage.muted', 'muted')}` : ''}</Text>
            {p && p.conn !== 'connected' ? <Text style={gs.conn}>{p.conn === 'failed' ? $t('app.chat.screens.GroupCall.cannot_connect', 'No connection') : $t('app.chat.screens.GroupCall.connecting', 'connecting…')}</Text> : null}
          </Pressable></Ev>; })}
        {phase === 'in' && !others.length ? <Text style={[gs.sub, { marginTop: 40 }]}>{$t("app.chat.screens.GroupCall.waiting_for_others_to_join", "Waiting for others to join…")}</Text> : null}
      </ScrollView>}
      {media === 'video' && local.current && callVideoWorks && !camOff ? line
        ? <DragBox w={loop ? 110 : 96} h={loop ? 148 : 136} y={Math.max(120, winH - over - (layer ? tall + 10 : 0) - (loop ? 212 : 200))} label={$t('app.chat.CallParts.my_picture', 'Your picture. Drag it anywhere.')}><CallVideo stream={local.current} style={[{ width: 96, height: 136, borderRadius: 16, overflow: 'hidden' }, loop && LOOP_CALL.own]} mirror /></DragBox>
        : <CallVideo stream={local.current} style={[gs.self, { bottom: over + (layer ? tall + 10 : 0) }]} mirror /> : null}
      {onSfu ? <Text style={[gs.sub, { fontSize: vfs(12) }]}>{$t("app.chat.screens.GroupCall.big_call", "Big call")}</Text> : null}
      {chatOpen && phase === 'in' ? <View style={[gs.chat, { marginBottom: over }]}>
        <ScrollView>{lines.length ? lines.map((l, i) => <Text key={i} style={{ color: '#fff', marginBottom: 4 }}><Text style={{ fontWeight: '700', color: '#fff' }}>{l.who}: </Text>{l.text}</Text>) : <Text style={gs.sub}>{$t("app.chat.screens.GroupCall.messages_here_are_only_for_people_in_thi", "Messages here are only for people in this call and aren't saved.")}</Text>}</ScrollView>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}><TextInput value={say} onChangeText={setSay} onSubmitEditing={chatSend} placeholder={$t("app.chat.screens.GroupCall.say_something", "Say something")} placeholderTextColor="rgba(255,255,255,.5)" maxLength={300} style={gs.say} />
          <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={chatSend} accessibilityRole="button" style={gs.sendB}><Text style={gs.sendT}>{$t("app.chat.screens.GroupCall.send", "Send")}</Text></Pressable></View>
      </View> : null}
      {helpNow}
      {hostOpen ? null : <CallExtrasLayer group callId={callId.current} live={phase === 'in'} people={others} host={room ? room.host : iStarted.current} feel={feel} bottom={over} onTall={setTall} />}
      {hostOpen && room?.host && phase === 'in' ? <View style={[gs.panel, { bottom: over }]}>
        <ScrollView>
          <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} onPress={() => hostDo('PUT', '/lobby', { on: !room.lobby })} accessibilityRole="switch" accessibilityState={{ checked: room.lobby }} style={gs.row}>
            <Text style={gs.rowT}>{$t("app.chat.screens.GroupCall.waiting_room", "Waiting room")}</Text><Text style={gs.rowV}>{room.lobby ? $t('app.components.UI.on', 'On') : $t('app.components.UI.off', 'Off')}</Text></Pressable>
          {stageOn ? <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} onPress={() => setStageTo({ on: !stage.on, speakers: stage.speakers })} accessibilityRole="switch" accessibilityState={{ checked: stage.on }} style={gs.row}>
            <Text style={gs.rowT}>{$t("app.chat.screens.GroupCall.stage", "Stage: only speakers talk")}</Text><Text style={gs.rowV}>{stage.on ? $t('app.components.UI.on', 'On') : $t('app.components.UI.off', 'Off')}</Text></Pressable> : null}
          {stageOn && stage.on ? others.map(x => { const sp = stage.speakers.includes(x.id);
            return <View key={'st' + x.id} style={gs.row}><Text style={gs.rowT} numberOfLines={1}>{x.name}</Text>
              <Pressable hitSlop={{ top: 8, bottom: 8, left: 12, right: 12 }} onPress={() => setStageTo({ on: true, speakers: sp ? stage.speakers.filter(i => i !== x.id) : [...stage.speakers, x.id] })} accessibilityRole="button" style={gs.chip}>
                <Text style={gs.chipT}>{sp ? $t("app.chat.screens.GroupCall.to_listeners", "Move to listeners") : $t("app.chat.screens.GroupCall.to_speakers", "Invite to speak")}</Text></Pressable></View>; }) : null}
          {(room.waiting ?? []).map(id => <View key={id} style={gs.row}><Text style={gs.rowT}>{waitingNames[id] ?? $t('app.chat.screens.GroupCall.someone', 'Someone')} {$t("app.chat.screens.GroupCall.is_waiting", "is waiting")}</Text>
            <Pressable hitSlop={{ top: 8, bottom: 8, left: 12, right: 12 }} onPress={() => hostDo('POST', `/admit/${id}`)} accessibilityRole="button" style={gs.chip}><Text style={gs.chipT}>{$t("app.chat.screens.GroupCall.let_in", "Let in")}</Text></Pressable></View>)}
          {others.map(x => { const pr = room.perms?.[x.id] ?? { mic: true, cam: true, screen: false };
            return <View key={x.id} style={gs.row}><Text style={gs.rowT} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.name}</Text>
              <Pressable hitSlop={{ top: 8, bottom: 8, left: 12, right: 12 }} onPress={() => hostDo('PUT', `/perms/${x.id}`, { mic: !pr.mic })} accessibilityRole="button" accessibilityLabel={`${x.name}: ${pr.mic ? $t('app.chat.CallParts.c_mute', 'Mute') : $t('app.chat.screens.GroupCall.let_mic', 'Allow microphone')}`} style={gs.chip}><Text style={gs.chipT}>{pr.mic ? $t('app.chat.CallParts.c_mute', 'Mute') : $t('app.chat.screens.GroupCall.let_mic', 'Allow microphone')}</Text></Pressable>
              {media === 'video' ? <Pressable hitSlop={{ top: 8, bottom: 8, left: 12, right: 12 }} onPress={() => hostDo('PUT', `/perms/${x.id}`, { cam: !pr.cam })} accessibilityRole="button" accessibilityLabel={`${x.name}: ${pr.cam ? $t('app.chat.screens.GroupCall.camera_off', 'Camera off') : $t('app.chat.screens.GroupCall.let_camera', 'Allow camera')}`} style={gs.chip}><Text style={gs.chipT}>{pr.cam ? $t('app.chat.screens.GroupCall.camera_off', 'Camera off') : $t('app.chat.screens.GroupCall.let_camera', 'Allow camera')}</Text></Pressable> : null}
              <Pressable hitSlop={{ top: 8, bottom: 8, left: 12, right: 12 }} onPress={() => hostDo('PUT', `/perms/${x.id}`, { screen: !pr.screen })} accessibilityRole="button" accessibilityLabel={`${x.name}: ${pr.screen ? $t('app.chat.screens.GroupCall.stop_screen', 'Stop screen') : $t('app.chat.screens.GroupCall.let_screen', 'Allow screen')}`} style={gs.chip}><Text style={gs.chipT}>{pr.screen ? $t('app.chat.screens.GroupCall.stop_screen', 'Stop screen') : $t('app.chat.screens.GroupCall.let_screen', 'Allow screen')}</Text></Pressable>
              <Pressable hitSlop={{ top: 8, bottom: 8, left: 12, right: 12 }} onPress={() => hostDo('POST', `/remove/${x.id}`)} accessibilityRole="button" accessibilityLabel={`${x.name}: ${$t('app.chat.screens.GroupCall.remove', 'Remove')}`} style={[gs.chip, { backgroundColor: loop ? LOOP_CALL.end : '#E5484D' }]}><Text style={gs.chipT}>{$t("app.chat.screens.GroupCall.remove", "Remove")}</Text></Pressable></View>; })}
        </ScrollView>
      </View> : null}
      <View style={[gs.bar, { bottom: low }, line && { gap: 10, paddingHorizontal: vsp(8) }]} onLayout={e => setBarH(Math.round(e.nativeEvent.layout.height))}>
        {phase === 'ring' ? <>
          <Btn word={$t('app.chat.GroupCall.w_join', 'Join')} icon="phone" label={$t("app.chat.screens.GroupCall.join_call", "Join call")} onPress={go} bg={JOIN} />
          <Btn word={$t('app.chat.GroupCall.w_not_now', 'Not now')} icon="close" label={$t("app.chat.screens.GroupCall.not_now", "Not now")} onPress={() => navigation.goBack()} bg="#E5484D" />
        </> : <>
          <Ev motionKey="hush.mute_in_call" kind="pop" trigger={muted}><Btn word={$t('app.chat.GroupCall.w_mute', 'Mute')} on={muted} icon={muted ? 'micOff' : 'mic'} label={muted ? $t('app.chat.CallParts.unmute', 'Unmute') : $t('app.chat.CallParts.mute', 'Mute')} onPress={toggleMute} /></Ev>
          {!onSfu && hasControls(sndCfg, media === 'video') ? <Btn word={$t('app.chat.GroupCall.w_sound', 'Sound')} on={sndOpen} icon="tune" label={$t("app.components.SoundControls.title", "Sound")} onPress={() => setSndOpen(true)} /> : null}
          <Ev motionKey="hush.raise_hand" kind="wobble" when={hand} trigger={hand}><Btn word={$t('app.chat.GroupCall.w_hand', 'Hand')} on={hand} icon="wave" label={hand ? $t('app.chat.screens.GroupCall.hand_down', 'Lower hand') : $t('app.chat.screens.GroupCall.hand_up', 'Raise hand')} onPress={raise} /></Ev>
          {extras.chat ? null : <Btn word={$t('app.chat.GroupCall.w_chat', 'Chat')} on={chatOpen} icon="chats" label={$t("app.chat.screens.GroupCall.call_chat", "Call chat")} onPress={() => setChatOpen(!chatOpen)} />}
          {media === 'video' ? <Btn word={$t('app.chat.GroupCall.w_camera', 'Camera')} on={camOff} icon={camOff ? 'eye' : 'video'} label={camOff ? $t('app.chat.screens.Parity.cam_on', 'Turn camera on') : $t('app.chat.screens.Parity.cam_off', 'Turn camera off')} onPress={toggleCam} /> : null}
          {rooms && shareWorks && (onSfu || (media === 'video' && RTC?.mediaDevices?.getDisplayMedia)) && (may.screen || sharing) ? <Ev motionKey="hush.screen_share" kind="pop" trigger={sharing}><Btn word={$t('app.chat.GroupCall.w_share', 'Share')} on={sharing} icon="share" label={sharing ? $t('app.chat.screens.Parity.stop_share', 'Stop sharing screen') : $t('app.chat.screens.Parity.share_screen', 'Share screen')} onPress={toggleShare} /></Ev> : null}
          {bgOn && bgWorks && onSfu && media === 'video' && !camOff ? <Btn word={$t('app.chat.GroupCall.w_blur', 'Blur')} on={blur} icon="eye" label={blur ? $t('app.chat.screens.GroupCall.blur_off', 'Show my background') : $t('app.chat.screens.GroupCall.blur_on', 'Blur my background')} onPress={toggleBlur} /> : null}
          {bgOn && bgWorks && onSfu && media === 'video' && !camOff ? <Btn word={$t('app.chat.GroupCall.w_behind', 'Behind me')} on={backdrop !== 'none'} icon="image" label={backdrop === 'none' ? $t('app.chat.screens.GroupCall.behind_pick', 'Picture behind me') : $t('app.chat.screens.GroupCall.behind_now', 'Behind me:') + ' ' + (require('../callBackdrops').backdropName(backdrop) ?? '')} onPress={nextPicture} /> : null}
          {boardOn && prm.convId ? <Btn word={$t('app.chat.Board.word', 'Board')} on={board} icon="edit" label={$t('app.chat.Board.title', 'Shared board')} onPress={() => setBoard(true)} /> : null}
          {room?.host ? <Btn word={$t('app.chat.GroupCall.w_host', 'Host')} on={hostOpen} icon="gear" label={`${$t('app.chat.screens.GroupCall.host_controls', 'Host controls')}${room.waiting?.length ? `, ${room.waiting.length} ${$t('app.chat.CallPeople.waiting_n', 'waiting')}` : ''}`} onPress={() => setHostOpen(!hostOpen)} /> : null}
          <Btn word={$t('app.chat.GroupCall.w_leave', 'Leave')} icon="close" label={$t("app.chat.screens.GroupCall.leave_call", "Leave call")} onPress={() => leave()} bg="#E5484D" />
        </>}
      </View>
      {board && boardOn && phase === 'in' && prm.convId ? <BoardOver cid={prm.convId} onClose={shutBoard} /> : null}
      {sheet === 'add' && phase === 'in' ? <AddToCall not={[...people.map(p => p.id), ...(members ?? []).map((m: any) => m.id)]} onClose={() => setSheet('people')} onAdd={addOne} /> : null}
      {sheet === 'people' && phase === 'in' ? <CallPeople seats={seats} host={!!room?.host} rooms={rooms} locked={!!room?.locked} away={away} waiting={(room?.host ? room.waiting ?? [] : []).map(id => ({ id, name: waitingNames[id] ?? (members as any[])?.find(m => m.id === id)?.name ?? $t('app.chat.CallHost.someone', 'Someone') }))}
        onAdd={() => setSheet('add')} onClose={() => setSheet(null)} onLetIn={id => hostDo('POST', `/admit/${id}`)} onRing={id => gp('/ring', 'POST', { id })} onMuteAll={() => gp('/mute-all').then(() => setNote($t('app.chat.CallPeople.all_muted', 'Everyone else is muted'))).catch(e => setErr(e.message))} onLock={() => hostDo('PUT', '/lock', { on: !room?.locked })} /> : null}
    </KeyboardAvoidingView></Look>
  );
}
const gs = liveSheet(() => StyleSheet.create(roomShapes({
  title: { color: '#fff', fontSize: vfs(22), fontWeight: '700', textAlign: 'center', paddingHorizontal: vsp(20) },
  sub: { color: 'rgba(255,255,255,.75)', fontWeight: '600', textAlign: 'center', marginTop: 4 },
  err: { color: '#FFB4B4', fontWeight: '700', textAlign: 'center', marginTop: 8, paddingHorizontal: vsp(24) },
  top: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.18)' }, dot: { position: 'absolute', right: 8, top: 8, width: 12, height: 12, borderRadius: 6, backgroundColor: '#fff' }, big: { width: '100%', aspectRatio: 1 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 12, padding: vsp(16) },
  tile: { width: '46%', aspectRatio: 0.8, borderRadius: 20, overflow: 'hidden', backgroundColor: 'rgba(255,255,255,.08)', alignItems: 'center', justifyContent: 'center' },
  name: { position: 'absolute', bottom: 10, left: 10, right: 10, color: '#fff', fontWeight: '700', textAlign: 'center' },
  conn: { position: 'absolute', top: 10, color: '#FFD580', fontSize: vfs(12), fontWeight: '700' },
  self: { position: 'absolute', right: 16, bottom: 140, width: 96, height: 136, borderRadius: 14, overflow: 'hidden' },
  bar: { position: 'absolute', bottom: 48, left: 0, right: 0, flexDirection: 'row', justifyContent: 'center', flexWrap: 'wrap', gap: 14, paddingHorizontal: vsp(16) },
  panel: { position: 'absolute', left: 12, right: 12, bottom: 130, maxHeight: 320, backgroundColor: 'rgba(0,0,0,.8)', borderRadius: 14, padding: vsp(10) },
  row: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, paddingVertical: vsp(8) },
  rowT: { color: '#fff', fontWeight: '700', flex: 1, minWidth: 100 }, rowV: { color: '#B9B4FF', fontWeight: '700' },
  chip: { backgroundColor: 'rgba(255,255,255,.18)', borderRadius: 10, paddingHorizontal: vsp(10), paddingVertical: vsp(6) }, chipT: { color: '#fff', fontWeight: '700', fontSize: vfs(12) },
  again: { minHeight: 48, borderRadius: 24, paddingHorizontal: vsp(26), alignItems: 'center', justifyContent: 'center', backgroundColor: '#fff' }, againT: { color: '#0B1F24', fontWeight: '800', fontSize: vfs(16) },
  btn: { width: 66, height: 66, borderRadius: 33, alignItems: 'center', justifyContent: 'center' },
  chat: { backgroundColor: 'rgba(0,0,0,.55)', marginHorizontal: 12, borderRadius: 14, padding: vsp(10), maxHeight: 220 },
  say: { flex: 1, color: '#fff', borderWidth: 1, borderColor: 'rgba(255,255,255,.3)', borderRadius: 10, paddingHorizontal: vsp(10), height: 40, paddingVertical: 0 },
  sendB: { justifyContent: 'center', paddingHorizontal: vsp(12), backgroundColor: '#5B5BF0', borderRadius: 10 }, sendT: { color: '#fff', fontWeight: '700' },
}, loopWorn(), GROUP_SHAPES)));

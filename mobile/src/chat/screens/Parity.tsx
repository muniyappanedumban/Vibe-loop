import { sayWith } from '../../lib/sayWith';
import { many } from '../../lib/plural';
import { topEdge } from '../../lib/topEdge';
import { mediaWords } from '../callWords';
import { vfs, vsp, LOOK } from '../../theme/tokens';
import { CallAgenda, CallBoard } from '../NextParts';
import { PlayOnce } from '../PaperAndMore';
import { SeenList } from '../../screens/MoreParts';
import { StoryComments } from '../../components/StoryMore';
import { CallStat, newStat, noteJoin, noteRow, statBody } from '../callStats';
import { EmptyArt } from '../../components/EmptyArt';
import { useKeyboardLift } from '../../lib/useKeyboardLift';
import { LightStatusBar } from '../../components/LightStatusBar';
// v6 parity screens: 1:1 calls (WebRTC), live camera + snaps, snap viewer, call log, follow requests, story viewers & replies.
// Every screen is gated by an admin flag (calls, liveCamera, snaps, followRequests, storyViewers) through gate() in App.tsx.
import { useSkyline } from '../../theme/skylineHooks';
import { useStyles } from '../../theme/useStyles';
import { SwipeToAnswer } from '../../components/SwipeToAnswer';
import { ListSkeleton, useMotion } from '../../lib/motion';
import { SwipeReveal } from '../../components/SwipeReveal';
import { CALL_KINDS, CALLS_PAGE, callsPath, type CallKind, callWords, withGroups } from '../callList';
import { Ev, useLeave, Leaving } from '../../lib/motionEvent';
import { usePulled } from '../../lib/usePulled';
import { t as $t, useSwitch } from '../../lib/config';
import { audio } from '../../lib/sound';
import { holdCall } from '../../lib/guard';
import { mustHangUp, onAnswer, refused, takeCall } from '../../lib/callRules';
import { hosted, usePart } from '../../lib/callParts';
import { enders } from '../../lib/callLines';
import { loopWorn } from '../../theme/skyline'; import { LOOP_CALL, LOOP_ROW } from '../loopRoom'; import { Segmented } from '../../components/UI';
import { CallLook, CallNew, DragBox, MiniCall, ToHost, NoAnswer, WaitLine, QuickReply } from '../CallParts';
import { AddToCall } from '../CallPeople';
import { DUR } from '../../theme/motionTokens';
import { useLowEdge } from '../../lib/lowEdge';
import React, { useContext, useEffect, useRef, useState } from 'react';
import { HOLDS } from '../../lib/holds';
import { Mo } from '../../lib/motionKit';
import { Keyboard, Linking, View, Text, Pressable, Platform, StyleSheet, TextInput, ScrollView, useWindowDimensions, Animated, AccessibilityInfo } from 'react-native';
import { withVault } from '../../components/VaultGate';
import { useSimple } from '../../lib/simple';
import { CScreen, CTop, CIconBtn, CHeader, CCard, CBtn, CChip, CRow, CAvatar, CNotReady, useCToast, ct, when } from '../ui';
import { useVaultView } from '../vault';
import { shownCalls } from '../../lib/vaultRules';
import { CC } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { call, useSession, online } from '../../lib/api';
import { BlinkActions } from '../BlinkActions';
import { onEvent, rtSend, useRealtime, connectRealtime } from '../../lib/realtime';
import { useConfig, useFeature, useLooksOn, feature } from '../../lib/config';
import { chat, useChat } from '../useChat';
import { PartEnd } from '../PartEnd';
import { useSocial } from '../../store/useSocial';
import * as WebCam from '../webCamera';
import { webCameraAvailable } from '../webCamera';
import { snapOptions } from '../snapOptions';
import { HoldPeek } from '../../components/engines/HoldPeek';
import { useEngineValues } from '../../lib/socialEngines';
import { ZapTools } from '../ZapTools';
import { CallBack, CallsTop, PlannedCalls, useCallsHub, usePlans } from '../CallsTop';
import { ZOOMS, type Flash } from '../../lib/zapTools';
import { pickMedia } from '../../lib/media';
import { MagicPick } from '../../components/MagicPick';
import { CanvasText } from '../../components/CanvasText';
import { LinearGradient } from 'expo-linear-gradient';
import { snapLayers, snapLook, townOnly } from '../../lib/magicLooks';
import { MAX_BLINK, MAX_TEXT, type Layer } from '../../lib/layers';
import { VideoClip } from '../../components/VideoClip';
import { useHushPrefs } from '../hushPrefs';
import { LENSES, LensOverlay } from '../../components/Lens'; import { snapOn } from '../../lib/snapFirst';
import { LookPicker, SwipeLooks } from '../../components/LookPicker';
import { LookPic, useTrueLooks } from '../../components/TrueLook';
import { nowKey } from '../../lib/newLooks';
import { lexText } from '../../lib/lexicon';
import { BlinkReplyBar } from '../BlinkReplyBar';
import { dmWith, mayGoPlain } from '../sealGate';
import { uploadMedia } from '../../lib/uploads';
import { ViewerMark } from '../../components/ViewerMark';
import { holdUntilAnswered, rtcConfig } from '../../lib/callIce';
import { CallSound, CallVideo, callVideoWorks } from '../CallMedia';
import { applyHold } from '../../lib/callHold';
import { lineLate, mediaWhy, type MediaWhy } from '../../lib/callWait';
import { CallExtrasLayer, CallPress, CallRings, useSayCaller } from '../../components/CallExtras';
import { CallHelp } from '../../handy/live/Call';
import { useVaultForCounts } from '../vault';
import { micNow, tuneCamera, tuneHeard, tuneMine } from '../../lib/callSound';
import { useSound } from '../../lib/soundPrefs';
import { useHeadset } from '../../lib/soundNative';
import { BoardOver, useBoardOn } from '../Board';
import { hasControls, SoundSheet } from '../../components/SoundControls';
import { LiveShot, handOver, type LiveShotState } from '../../lib/liveShot';
import { RajiCallLayer } from '../../components/RajiCallLayer';
import { HandyRow } from '../../handy/Row';
import { useCallLooks } from '../../components/engines/live27/city';

// ---------- WebRTC (native: react-native-webrtc, web: browser APIs) ----------
const RTC: any = Platform.OS === 'web' ? { RTCPeerConnection: (globalThis as any).RTCPeerConnection, RTCSessionDescription: (globalThis as any).RTCSessionDescription, RTCIceCandidate: (globalThis as any).RTCIceCandidate, mediaDevices: (globalThis as any).navigator?.mediaDevices } : (() => { try { return require('react-native-webrtc'); } catch { return null; } })();
const newId = () => 'call_' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36);

async function capBitrate(sender: any, maxBitrate: number) {
  try { const prm = sender?.getParameters?.(); if (!prm) return; if (!prm.encodings?.length) prm.encodings = [{}]; prm.encodings.forEach((e: any) => { e.maxBitrate = maxBitrate; }); await sender.setParameters(prm); } catch { /* not supported on this platform */ }
}
type CallState = 'idle' | 'calling' | 'ringing' | 'incoming' | 'connected' | 'reconnecting' | 'ended';
type PeerState = { muted?: boolean; camOff?: boolean; reconnecting?: boolean; sharing?: boolean; held?: boolean; ask?: boolean; video?: boolean; /** Handy answers: still here, and how many minutes this person has */ here?: boolean; mins?: number };
const GIVE_UP_MS = 30_000;  // network gone this long → the call ends
/** Speaker vs earpiece (Android routes through expo-audio; iOS follows the system route). */
async function routeAudio(speaker: boolean) {
  if (Platform.OS === 'web') return;
  try { const { setAudioModeAsync } = require('expo-audio'); await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true, shouldRouteThroughEarpiece: !speaker }); } catch { /* older build */ }
}
/** Opened from "X is calling" on a phone that was asleep: it never got the ring, so it asks for it once the connection is there. */
function CallWaking({ navigation, route, hostedHere }: any) {
  const id = route?.params?.callId; const rt = useRealtime(s => s.status); const [gone, setGone] = useState(!id);
  useEffect(() => { connectRealtime(); const t = setTimeout(() => setGone(true), 20_000); return () => clearTimeout(t); }, []);
  useEffect(() => { if (gone || rt !== 'live') return; const ask = () => rtSend({ type: 'call.wake', callId: id }); ask(); const t = setInterval(ask, 4000); return () => clearInterval(t); }, [rt, gone]);
  useEffect(() => { const offs = [onEvent('error', ev => { if (ev.ref === 'call.wake') setGone(true); }), onEvent('call.end', ev => { if (ev.callId === id) setGone(true); })]; return () => offs.forEach(f => f()); }, []);
  if (hostedHere) return <CallLook><View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', gap: 16 }}><Text style={{ color: '#fff', fontSize: vfs(18), fontWeight: '700' }} accessibilityLiveRegion="polite">{gone ? $t("app.chat.screens.Parity.call_over", "Couldn’t connect the call.") : $t("app.chat.screens.Parity.call_waking", "Connecting the call…")}</Text>
    <Btn icon="close" label={$t("app.components.Gate.go_back", "Go back")} onPress={() => navigation.goBack()} /></View></CallLook>;
  return <CScreen><CHeader title={$t("app.chat.screens.Parity.call", "Call")} /><Text style={ct.small} accessibilityLiveRegion="polite">{gone ? $t("app.chat.screens.Parity.call_over", "Couldn’t connect the call.") : $t("app.chat.screens.Parity.call_waking", "Connecting the call…")}</Text>
    {gone ? <CBtn small kind="ghost" title={$t("app.components.Gate.go_back", "Go back")} onPress={() => (navigation.canGoBack() ? navigation.goBack() : navigation.navigate('ChatMain'))} /> : null}</CScreen>;
}
/** Outside the call page on purpose: made inside it, every redraw (the timer, a touch) built a new button and the tap on it was lost. */
const CAP: Record<string, () => string> = { mic: () => $t('app.chat.CallParts.c_mute', 'Mute'), micOff: () => $t('app.chat.CallParts.c_mute', 'Mute'), speaker: () => $t('app.chat.CallParts.c_speaker', 'Speaker'), video: () => $t('app.chat.CallParts.c_video', 'Video'), eye: () => $t('app.chat.CallParts.c_video', 'Video'), pause: () => $t('app.chat.CallParts.c_hold', 'Hold'), play: () => $t('app.chat.CallParts.c_resume', 'Resume'),
  switch: () => $t('app.chat.CallParts.c_flip', 'Flip'), share: () => $t('app.chat.CallParts.c_share', 'Share'), more: () => $t('app.chat.CallParts.c_more', 'More'), tune: () => $t('app.chat.CallParts.c_sound', 'Sound'), spark: () => $t('app.chat.CallParts.c_look', 'Effects'), close: () => $t('app.chat.CallParts.close', 'Close'), plus: () => $t('app.chat.CallParts.c_add', 'Add') };
const Btn = ({ on, icon, label: l, onPress }: { on?: boolean; icon: any; label: string; onPress: () => void }) => { const cs = useStyles(make_cs, 'chat.Parity.cs'); const words = useContext(CallNew);
  const lc = useFeature('lookCompact');      // 19 Dec compact look: 56 px keys, 24 px line icons (lookCompact OFF = today)
  const b = <CallPress accessibilityRole="button" onPress={onPress} style={[cs.btn, lc && { width: vsp(56), height: vsp(56), borderRadius: vsp(28) }, loopWorn() && LOOP_CALL.key, { backgroundColor: on ? '#fff' : loopWorn() ? LOOP_CALL.ground : 'rgba(255,255,255,.18)' }]} accessibilityLabel={l} accessibilityState={{ selected: !!on }}><ChatIcon name={icon} size={lc || loopWorn() ? LOOK.icon : 28} color={on ? (words ? '#1F5CFF' : '#0B1F24') : '#fff'} /></CallPress>;
  // owner 22 Dec, alignment: with words under the keys every key keeps the same height (a blank line where a key has no word), so mute, speaker and the rest sit on one line
  return words ? <View style={{ alignItems: 'center', gap: 5 }}>{b}<Text importantForAccessibility="no" accessibilityElementsHidden style={{ color: '#fff', fontSize: vfs(13), fontWeight: '700' }}>{CAP[icon] ? CAP[icon]() : ' '}</Text></View> : b;
};
/** A word under Answer, Decline and End, only in the new call page (the row stays level then). */
const Cap = ({ word, children }: { word: string; children: React.ReactNode }) => (useContext(CallNew) ? <View style={{ alignItems: 'center', gap: 5 }}>{children}<Text importantForAccessibility="no" accessibilityElementsHidden style={{ color: '#fff', fontSize: vfs(13), fontWeight: '700' }}>{word}</Text></View> : <>{children}</>);
/** One call as CallHost shows it. */
export function HostedCall(p: { navigation: any; route: any; mini: boolean; front: boolean; line: string; onMini?: () => void; onFull: () => void }) {
  return p.route.params.incoming || p.route.params.peer ? <CallRoom {...p} /> : <CallWaking {...p} hostedHere />;
}
export function CallScreen(p: any) { const r = p.route?.params ?? {}; const [up] = useState(hosted); if (up) return <ToHost {...p} />; return <><LightStatusBar />{r.incoming || r.peer ? <CallRoom key={r.incoming?.callId ?? 'out'} {...p} /> : <CallWaking {...p} />}</>; }   // L1794: calls are dark: light clock and icons
function CallRoom({ navigation, route, mini = false, front = true, line, onMini, onFull }: any) {
  const cs = useStyles(make_cs, 'chat.Parity.cs'); const low = useLowEdge(60);
  useEffect(() => { useHushPrefs.getState().load(); }, []);
  useEffect(() => audio.holdMic(), []);   // sound elsewhere in the app must not switch the mic off during a call
  const { peer, media: m0, incoming } = route?.params ?? {};
  // L673 (features.callVideoUpgrade, OFF): a voice call can turn into a video call, so what the call is lives in state
  const [media, setMedia] = useState<'audio' | 'video'>(incoming?.media ?? m0 ?? 'audio');
  const who = incoming?.from ?? peer; const rt = useRealtime(s => s.status); const isCaller = !incoming;
  const peerBlocked = useSocial(s => !!who?.id && s.blocked.includes(who.id)); useEffect(() => { if (peerBlocked) end(); }, [peerBlocked]);   // a confirmed block hangs up like the button
  const v2 = useFeature('callsV2'); const v2Ref = useRef(v2); v2Ref.current = v2;  // Calls v2: reconnect, speaker, in-call status (admin switch)
  const [state, setStateRaw] = useState<CallState>(incoming ? 'incoming' : 'idle'); const stateRef = useRef<CallState>(state);
  const setState = (x: CallState) => { stateRef.current = x; setStateRaw(x); };
  const [flips, setFlips] = useState(0);   // camera switched
  const onCall = state !== 'idle' && state !== 'ended'; useEffect(() => (onCall ? holdCall() : undefined), [onCall]);   // ringing until it ends, even with another screen on top
  useEffect(() => (onCall ? takeCall(callId.current) : undefined), [onCall]); const answering = useRef(false), gone = useRef(false), closing = useRef<any>(null);
  const [err, setErr] = useState<string | null>(null); const [muted, setMuted] = useState(false); const [camOff, setCamOff] = useState(false); const [secs, setSecs] = useState(0);
  const [speaker, setSpeaker] = useState(media === 'video'); const [peerSt, setPeerSt] = useState<PeerState>({}); const [held, setHeld] = useState(false); const heldRef = useRef(false); heldRef.current = held; const canHold = useConfig(c => (c.cfg.features as any).callHold === true) && v2;
  const [local, setLocal] = useState<any>(null); const [remote, setRemote] = useState<any>(null); const [remoteN, setRemoteN] = useState(0); const [localN, setLocalN] = useState(0);
  const pc = useRef<any>(null); const callId = useRef<string>(incoming?.callId ?? newId()); const pendingIce = useRef<any[]>([]); const myIce = useRef(holdUntilAnswered<any>(c => rtSend({ type: 'call.ice', callId: callId.current, candidate: c }), !isCaller)); const stream = useRef<any>(null);
  const restarting = useRef(false); const dropTimer = useRef<any>(null); const giveUp = useRef<any>(null);
  const clearTimers = () => { clearTimeout(dropTimer.current); clearTimeout(giveUp.current); dropTimer.current = giveUp.current = null; };
  const tries = useRef(0);   // left while the camera was still opening: it must not stay on
  const keepOn = useRef<null | (() => void)>(null);   // from before the microphone question: Android counts that as leaving the app, and the live connection must stay
  const screen = useRef<any>(null); const [sharing, setSharing] = useState(false);
  const cleanup = () => { keepOn.current?.(); keepOn.current = null; tries.current++; clearTimers(); try { screen.current?.getTracks().forEach((t: any) => t.stop()); } catch {} screen.current = null; try { stream.current?.getTracks().forEach((t: any) => t.stop()); } catch {} try { pc.current?.close(); } catch {} pc.current = null; };
  // callStats (OFF): join time and dropped frames, sent once when the call ends; the server keeps daily totals only.
  const stat = useRef<CallStat>(newStat()); const statsOn = useConfig(x => (x.cfg.features as any).callStats === true); const statsOnRef = useRef(statsOn); statsOnRef.current = statsOn;
  const reportStats = () => { const b = statsOnRef.current ? statBody(stat.current, media, Platform.OS) : null; if (!b || !callId.current) return; stat.current.sent = true; call('POST', `/calls/${callId.current}/stats`, b).catch(() => {}); };
  const end = (send = true, showMs = 900) => { if (stateRef.current === 'ended') return; reportStats(); if (send) rtSend({ type: stateRef.current === 'incoming' ? 'call.reject' : 'call.end', callId: callId.current }); cleanup(); setState('ended'); if (!askNow.current) closing.current = setTimeout(close, showMs); };
  const close = () => (navigation.canGoBack() ? navigation.goBack() : navigation.navigate('ChatMain'));   // a call answered from a notification has no page behind it
  // callNoAnswer (screens 8 and 29): nobody picked up, so the caller's page stays with what they can do next. callWaiting: they are in another call; never who.
  const noAnsOn = usePart('callNoAnswer'); const noAnsRef = useRef(noAnsOn); noAnsRef.current = noAnsOn; const askNow = useRef(false); const [ask, setAsk] = useState(false); const [busyThere, setBusyThere] = useState(false);
  const unanswered = (send: boolean) => { if (isCaller && noAnsRef.current && !miniRef.current && !['connected', 'reconnecting', 'ended'].includes(stateRef.current)) { askNow.current = true; setAsk(true); } end(send); };
  const miniRef = useRef(mini); miniRef.current = mini;      // a small call that nobody answers just goes: it never covers the page the person is on
  const canGroup = useFeature('groupCalls'), addOn = usePart('callAddPeople') && canGroup; const [adding, setAdding] = useState(false);
  const quickOn = usePart('callQuickReply'); const [quick, setQuick] = useState(false);
  useEffect(() => { if (!line) return; enders.set(line, () => end()); return () => { enders.delete(line); }; }, []);
  const tell = (st: PeerState) => rtSend({ type: 'call.state', callId: callId.current, state: st });
  /** ICE restart: the caller re-offers with iceRestart; the callee asks the caller to (avoids offer glare). */
  const restart = async () => {
    if (!pc.current || !v2Ref.current || stateRef.current === 'ended') return;
    if (!isCaller) { tell({ reconnecting: true }); return; }
    if (restarting.current) return; restarting.current = true;
    try { const o = await pc.current.createOffer({ iceRestart: true }); await pc.current.setLocalDescription(o); rtSend({ type: 'call.reoffer', callId: callId.current, sdp: { type: o.type, sdp: o.sdp } }); }
    catch { /* retried on the next state change / realtime reconnect */ } finally { setTimeout(() => { restarting.current = false; }, 4000); }
  };
  const dropped = (hard: boolean) => {
    if (stateRef.current === 'ended') return;
    if (!v2Ref.current) { if (hard) { setErr($t('app.chat.screens.Parity.other_network', 'Could not connect. Try another network, such as mobile data.')); if (!giveUp.current) giveUp.current = setTimeout(() => end(), GIVE_UP_MS); } return; }
    if (stateRef.current !== 'reconnecting') { setState('reconnecting'); tell({ reconnecting: true }); }
    clearTimeout(dropTimer.current); dropTimer.current = setTimeout(restart, hard ? 0 : 2500);
    if (!giveUp.current) giveUp.current = setTimeout(() => { setErr($t('app.chat.screens.Parity.lost_network', 'The call ended because the connection was lost')); end(true, 2500); }, GIVE_UP_MS);
  };
  const setup = async () => {
    if (!RTC?.RTCPeerConnection) throw new Error("This version of LoopVib can't make calls. Please update it.");
    keepOn.current ??= holdCall(); const mine = tries.current; const ice = await call<any>('GET', '/rtc/ice'); if (mine !== tries.current) throw new Error('The call has ended');
    const p = new RTC.RTCPeerConnection(rtcConfig(ice)); pc.current = p;
    const saver = useHushPrefs.getState().prefs.callDataSaver;  // Hush: Call data saver → 320x240@15fps video, capped bitrates
    const video = media === 'video' ? (saver ? { facingMode: 'user', width: { ideal: 320 }, height: { ideal: 240 }, frameRate: { ideal: 15, max: 15 } } : { facingMode: 'user' }) : false;
    const s = await RTC.mediaDevices.getUserMedia({ audio: micNow(), video });
    if (mine !== tries.current || gone.current || stateRef.current === 'ended') { s.getTracks().forEach((t: any) => t.stop()); p.close(); throw new Error('Call ended'); }   // hung up while the phone asked for the microphone
    stream.current = s; setLocal(s);
    s.getTracks().forEach((t: any) => { const sender = p.addTrack(t, s); if (saver) capBitrate(sender, t.kind === 'video' ? 150_000 : 24_000); });
    if (v2Ref.current) routeAudio(media === 'video');
    p.onicecandidate = (e: any) => e.candidate && myIce.current.add(e.candidate.toJSON ? e.candidate.toJSON() : e.candidate);
    p.ontrack = (e: any) => { setRemote(e.streams?.[0] ?? null); setRemoteN(n => n + 1); };   // a camera added later arrives here too
    p.onconnectionstatechange = () => {
      const cs = p.connectionState;
      if (cs === 'connected') { noteJoin(stat.current, Date.now()); const was = stateRef.current === 'reconnecting'; clearTimers(); setErr(null); setState('connected'); if (was) tell({ reconnecting: false }); }
      else if (cs === 'disconnected') dropped(false);
      else if (cs === 'failed') dropped(true);
    };
    return p;
  };
  const flushIce = async () => { for (const c of pendingIce.current.splice(0)) { try { await pc.current.addIceCandidate(new RTC.RTCIceCandidate(c)); } catch {} } };
  // The line to the server can be a moment away (the app was just opened): the call waits for it and starts by itself. Whatever else stops it, Try again is there.
  const lineSince = useRef(0); const lineT = useRef<any>(null); const going = useRef(false); const [why, setWhy] = useState<MediaWhy>(null);
  const start = async () => {
    if (going.current || gone.current || stateRef.current !== 'idle') return; going.current = true; setErr(null); setWhy(null); clearTimeout(lineT.current);
    try {
      if (useRealtime.getState().status !== 'live') { lineSince.current ||= Date.now(); connectRealtime();
        lineT.current = setTimeout(() => { if (lineSince.current && !gone.current && stateRef.current === 'idle') setErr($t('app.chat.screens.Parity.line_back', 'No connection right now. The call starts by itself as soon as it is back.')); }, 2500); return; }
      lineSince.current = 0; const p = await setup(); const offer = await p.createOffer({}); await p.setLocalDescription(offer);
      rtSend({ type: 'call.invite', callId: callId.current, to: who.id, media, sdp: { type: offer.type, sdp: offer.sdp } }); setState('calling');
    } catch (e: any) { if (gone.current || (stateRef.current as string) === 'ended') return; setWhy(mediaWhy(e)); setErr(mediaWords(e, media) ?? e?.message ?? $t('app.chat.screens.Parity.could_not_start_the_call', 'Could not start the call')); cleanup(); }
    finally { going.current = false; }
  };
  useEffect(() => { if (state !== 'idle') return; const t = setInterval(() => { if (lineSince.current && !lineLate(lineSince.current, Date.now())) connectRealtime(); }, 3000); return () => clearInterval(t); }, [state]);      // somebody is waiting to call: ask every 3 seconds, not after the usual pause of up to 30
  useEffect(() => { if (rt !== 'live' || !lineSince.current) return; const late = lineLate(lineSince.current, Date.now()); lineSince.current = 0; clearTimeout(lineT.current);      // after two minutes nobody expects a call to begin by itself
    if (late) setErr($t('app.chat.screens.Parity.line_late', 'The connection is back. Tap Try again to call.')); else start(); }, [rt]);
  const answer = async () => {
    if (answering.current) return; answering.current = true;
    try { const p = await setup(); await p.setRemoteDescription(new RTC.RTCSessionDescription(incoming.sdp)); await flushIce();
      stat.current.t0 = Date.now(); const a = await p.createAnswer(); await p.setLocalDescription(a); rtSend({ type: 'call.answer', callId: callId.current, sdp: { type: a.type, sdp: a.sdp } }); setState('connected');
    } catch (e: any) { setWhy(mediaWhy(e)); setErr(mediaWords(e, media) ?? e?.message ?? $t('app.chat.screens.Parity.could_not_answer', 'Could not answer')); end(true, 6000); }      // long enough to read why
  };
  useEffect(() => {
    const mine = (ev: any) => ev.callId === callId.current;
    const offs = [
      onEvent('call.ringing', ev => mine(ev) && setState('ringing')),
      onEvent('call.wake', ev => { const d = pc.current?.localDescription; if (mine(ev) && isCaller && d && stateRef.current !== 'connected') rtSend({ type: 'call.again', callId: callId.current, sdp: { type: d.type, sdp: d.sdp } }); }),   // their phone just woke up
      onEvent('call.answer', async ev => { if (!mine(ev)) return;
        const a = onAnswer(isCaller, stateRef.current, answering.current); if (a === 'elsewhere') { setErr($t("app.chat.screens.Parity.answered_elsewhere", "Answered on another device")); end(false, 2500); }
        if (a !== 'connect' || !pc.current) return;   // both people get it: the one who answered has nothing to do with it
        stat.current.t0 = Date.now(); await pc.current.setRemoteDescription(new RTC.RTCSessionDescription(ev.sdp)); await flushIce(); myIce.current.answered(); setState('connected'); }),
      onEvent('call.ice', async ev => { if (!mine(ev)) return; if (pc.current?.remoteDescription) { try { await pc.current.addIceCandidate(new RTC.RTCIceCandidate(ev.candidate)); } catch {} } else pendingIce.current.push(ev.candidate); }),
      onEvent('call.reoffer', async ev => { if (!mine(ev) || !pc.current) return;  // callee side of an ICE restart
        try { await pc.current.setRemoteDescription(new RTC.RTCSessionDescription(ev.sdp)); const a = await pc.current.createAnswer(); await pc.current.setLocalDescription(a); rtSend({ type: 'call.reanswer', callId: callId.current, sdp: { type: a.type, sdp: a.sdp } }); } catch {} }),
      onEvent('call.reanswer', async ev => { if (!mine(ev) || !pc.current) return; try { await pc.current.setRemoteDescription(new RTC.RTCSessionDescription(ev.sdp)); } catch {} }),
      onEvent('call.state', ev => { if (!mine(ev)) return; setPeerSt(p => ({ ...p, ...ev.state })); if (ev.state?.ask) tell({ held: heldRef.current }); if (ev.state?.reconnecting && isCaller) restart(); }),
      onEvent('call.grow', ev => { if (ev.from !== callId.current) return; setAdding(false); end(false); clearTimeout(closing.current);      // a third person came in: both of us go on in a group call
        navigation.replace('GroupCall', { callId: ev.callId, convId: ev.convId, title: ev.title, media: ev.media }); }),
      onEvent('call.waiting', ev => { if (mine(ev) && isCaller) setBusyThere(true); }),
      onEvent('call.reject', ev => { if (mine(ev)) { setErr($t('app.chat.screens.Parity.declined', 'Declined')); unanswered(false); } }),
      onEvent('call.end', ev => { if (mine(ev)) { if (ev.status === 'missed') unanswered(false); else end(false); } }),
      onEvent('error', ev => { if (!String(ev.ref ?? '').startsWith('call.') || ev.ref === 'call.state' || ev.ref === 'call.again' || stateRef.current === 'ended') return;
        const no = refused(ev.ref, ev.code); if (no === 'theirs') { end(false); clearTimeout(closing.current); navigation.replace('Call', { callId: ev.callId }); return; }
        if (no === 'over') end(false, 3500);
        setErr(ev.code === 'call_not_allowed' ? $t('app.chat.screens.Parity.not_allowed', 'You can call friends, and people who allow messages from everyone.') : ev.message); }),
    ];
    if (!incoming) start(); else if (route?.params?.auto) answer();      // "hold and answer" was already pressed
    return () => { gone.current = true; clearTimeout(closing.current); clearTimeout(lineT.current); offs.forEach(f => f()); if (mustHangUp(stateRef.current)) rtSend({ type: 'call.end', callId: callId.current }); cleanup(); if (v2Ref.current) routeAudio(true); };
  }, []);
  // Nobody answers, or the end of the call never reached this phone: it doesn't ring for ever (the server counts a call as missed after 60 seconds).
  const rings = state === 'calling' || state === 'ringing' || state === 'incoming';
  useEffect(() => { if (!rings) return; const t = setTimeout(() => { if (isCaller) { setErr($t("app.chat.screens.Parity.no_answer", "No answer")); unanswered(true); } else end(false); }, 62_000); return () => clearTimeout(t); }, [rings]);
  // Signalling came back after a drop → renegotiate right away instead of waiting for the ICE timers.
  useEffect(() => { if (rt === 'live' && stateRef.current === 'reconnecting') restart(); }, [rt]);
  const live = state === 'connected' || state === 'reconnecting';
  useEffect(() => { if (!live) return; const t = setInterval(() => setSecs(x => x + 1), 1000); return () => clearInterval(t); }, [live]);
  // EM-12-047 network quality from WebRTC stats: round-trip time + packet loss over the last few seconds.
  const [quality, setQuality] = useState<'good' | 'fair' | 'poor' | null>(null); const lastLoss = useRef<{ lost: number; got: number } | null>(null);
  useEffect(() => {
    if (!live) { setQuality(null); return; }
    const t = setInterval(async () => {
      try {
        const st = await pc.current?.getStats?.(); if (!st) return; let rtt: number | null = null; let lost = 0, got = 0;
        st.forEach((r: any) => {
          noteRow(stat.current, r);
          if (r.type === 'candidate-pair' && (r.nominated || r.state === 'succeeded') && typeof r.currentRoundTripTime === 'number') rtt = r.currentRoundTripTime;
          if (r.type === 'inbound-rtp' && !r.isRemote) { lost += r.packetsLost ?? 0; got += r.packetsReceived ?? 0; }
        });
        const prev = lastLoss.current; lastLoss.current = { lost, got };
        const dl = prev ? Math.max(0, lost - prev.lost) : 0, dg = prev ? Math.max(0, got - prev.got) : 0; const loss = dl + dg ? dl / (dl + dg) : 0;
        setQuality((rtt ?? 0) > 0.6 || loss > 0.08 ? 'poor' : (rtt ?? 0) > 0.3 || loss > 0.03 ? 'fair' : 'good');
      } catch { /* stats unavailable on this platform */ }
    }, 3000);
    return () => clearInterval(t);
  }, [live]);
  const onHold = held || !!peerSt.held; const everHeld = useRef(false); if (onHold) everHeld.current = true;   // also after a reconnect: a new remote stream is held again
  useEffect(() => { const of = (s: any, k: 'getAudioTracks' | 'getVideoTracks') => s?.[k]?.() ?? [];
    if (onHold) stopShare(); applyHold({ held: onHold, muted, camOff }, { mic: of(local, 'getAudioTracks'), cam: of(local, 'getVideoTracks') }, [...of(remote, 'getAudioTracks'), ...of(remote, 'getVideoTracks')]); }, [onHold, muted, camOff, local, remote]);
  useEffect(() => { if (rt === 'live' && live && (canHold || everHeld.current)) { tell({ held }); tell({ ask: true }); } }, [rt]);   // a hold or its end, on either side, may have been lost with the connection
  const boardOn = useBoardOn(), [board, setBoard] = useState(false), shutBoard = React.useCallback(() => setBoard(false), []); const boardCid = useChat(s => s.convs.find(c => !c.group && c.members[0]?.id === who?.id)?.id);
  const [sndCfg, snd] = useSound(); const [sndOpen, setSndOpen] = useState(false); const loudOut = useHeadset() === 'none' && speaker;   // clear sound (clearSound, OFF): the person's choices act on the call that is on
  useEffect(() => { tuneHeard(remote, sndCfg, snd, loudOut); }, [remote, remoteN, state, sndCfg, snd, loudOut]);
  useEffect(() => { tuneMine(local, sndCfg, snd); if (state === 'connected' && !sharing && !useHushPrefs.getState().prefs.callDataSaver) tuneCamera(pc.current, sndCfg, snd); }, [local, localN, state, sharing, sndCfg, snd]);
  const toggleHold = () => { setHeld(!held); tell({ held: !held }); };
  // callWaiting: a second call came to the front, so this one is on hold until that one ends. A hold the person chose themselves stays.
  const pushed = useRef(false); useEffect(() => { if (!live) return; if (!front && !heldRef.current) { pushed.current = true; setHeld(true); tell({ held: true }); }
    else if (front && pushed.current) { pushed.current = false; setHeld(false); tell({ held: false }); if (v2) routeAudio(speaker); } }, [front, live]);
  const toggleMute = () => { setMuted(!muted); if (v2) tell({ muted: !muted }); };
  const toggleCam = () => { setCamOff(!camOff); if (v2 && !screen.current) tell({ camOff: !camOff }); };
  // L673: add the camera to the live call and renegotiate through the same reoffer path as a network restart; the other side is told
  // (call.state video) and shows the video view too. Their own camera stays off until they choose "Switch to video" as well.
  const upOn = useConfig(s => (s.cfg.features as any).callVideoUpgrade === true) && v2;
  const camAdded = useRef(false);
  const upgrade = async () => {
    if (camAdded.current || !pc.current) return; camAdded.current = true;
    try {
      const s = await RTC.mediaDevices.getUserMedia({ video: { facingMode: 'user' } }); const t = s.getVideoTracks()[0];
      if (!pc.current || stateRef.current === 'ended') { t.stop(); return; }
      const into = stream.current ?? s; if (into !== s) into.addTrack?.(t);
      pc.current.addTrack(t, into); setLocal(into); setLocalN(n => n + 1);
      const o = await pc.current.createOffer({}); await pc.current.setLocalDescription(o);
      rtSend({ type: 'call.reoffer', callId: callId.current, sdp: { type: o.type, sdp: o.sdp } });
      setMedia('video'); tell({ video: true }); if (v2) { routeAudio(true); setSpeaker(true); }
    } catch { camAdded.current = false; setErr($t("app.chat.screens.Parity.camera_failed", "Couldn't turn on the camera")); }
  };
  useEffect(() => { if (peerSt.video && media !== 'video') { setMedia('video'); if (v2) { routeAudio(true); setSpeaker(true); } } }, [peerSt.video]);
  // H19 (features.callScreenShare, strict OFF): the screen takes the camera's place in the call. In a browser only: a phone needs a permission the app doesn't ask for.
  const mayShare = useConfig(s => (s.cfg.features as any).callScreenShare === true) && v2 && Platform.OS === 'web' && !!RTC?.mediaDevices?.getDisplayMedia;
  const sendVideo = (t: any) => Promise.all((pc.current?.getSenders?.() ?? []).filter((x: any) => x.track?.kind === 'video').map((x: any) => x.replaceTrack(t)));
  const stopShare = () => { const s = screen.current; if (!s) return; screen.current = null; s.getTracks().forEach((t: any) => t.stop()); setSharing(false);
    const cam = stream.current?.getVideoTracks()[0]; if (pc.current && cam) sendVideo(cam).catch(() => {}); tell({ sharing: false, camOff: !!cam && !cam.enabled }); };
  const toggleShare = async () => {
    if (screen.current) return stopShare();
    let s: any = null;
    try { s = await RTC.mediaDevices.getDisplayMedia({ video: true }); const t = s.getVideoTracks()[0];
      if (!pc.current || screen.current) { s.getTracks().forEach((x: any) => x.stop()); return; }   // the call ended while choosing
      screen.current = s; t.onended = stopShare; await sendVideo(t); setSharing(true); setErr(null); tell({ sharing: true, camOff: false });
    } catch (e: any) { if (s) { s.getTracks().forEach((x: any) => x.stop()); screen.current = null; } if (e?.name !== 'NotAllowedError') setErr("Couldn't share your screen"); }
  };
  // 1:1 call effects (features.callBackground1to1 / callBeauty, OFF; vibeloop7): background blur or a beauty look, changed in this browser before sending.
  const fxBlur = useConfig(x => (x.cfg.features as any).callBackground1to1 === true), fxBeauty = useConfig(x => (x.cfg.features as any).callBeauty === true); const fxFilters = useConfig(x => (x.cfg.features as any).callFilters === true); const fxCfg = { blur: fxBlur, beauty: fxBeauty, filters: fxFilters };
  const [fxList, setFxList] = useState<{ key: any; name: string }[]>([]); const [fx, setFxNow] = useState<any>('none'); const fxRun = useRef<any>(null);
  useEffect(() => { if (!fxCfg.blur && !fxCfg.beauty && !fxCfg.filters) { setFxList([]); return; } let live = true; require('../callFx').fxEnv().then((env: any) => live && setFxList(require('../callFxCore').fxChoices(fxCfg, env))).catch(() => {}); return () => { live = false; }; }, [fxCfg.blur, fxCfg.beauty, fxCfg.filters]);
  useEffect(() => () => fxRun.current?.stop(), []);
  const cycleFx = async () => {
    const cam = stream.current?.getVideoTracks()[0]; if (!pc.current || !cam || screen.current) return;
    const next = require('../callFxCore').nextFx(fx, fxList);
    try { fxRun.current ??= require('../callFx').callFx(pc.current, cam, stream.current); const shown = await fxRun.current.set(next); setLocal(shown); setLocalN(n => n + 1); setFxNow(next); setErr(null); }
    catch { setErr("Couldn't change your camera look"); }
  };
  const toggleSpeaker = () => { routeAudio(!speaker); setSpeaker(!speaker); };
  const clock = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`;
  const cam = media === 'video';
  const label = { idle: $t('app.chat.screens.Parity.st_starting', 'Starting…'), calling: $t('app.chat.screens.Parity.st_calling', 'Calling…'), ringing: $t('app.chat.screens.Parity.st_ringing', 'Ringing…'),
    incoming: incoming?.silent === true ? (cam ? $t('app.chat.screens.Parity.st_silenced_video', 'Silenced video call · not your friend') : $t('app.chat.screens.Parity.st_silenced_voice', 'Silenced voice call · not your friend')) : cam ? $t('app.chat.screens.Parity.st_in_video', 'Incoming video call') : $t('app.chat.screens.Parity.st_in_voice', 'Incoming voice call'),
    connected: clock, reconnecting: `${$t('app.chat.screens.Parity.st_again', 'Connecting again…')} · ${clock}`, ended: $t('app.chat.screens.Parity.st_ended', 'Call ended') }[state];
  const first = (who?.name ?? $t('app.chat.screens.Parity.friend', 'Friend')).split(' ')[0];
  const notes = live && v2 ? [peerSt.reconnecting && $t('app.chat.screens.Parity.n_again', '{name} lost the connection. Connecting again…').replace('{name}', first), held && $t("app.chat.screens.Parity.you_hold", "On hold. Neither of you can hear the other."), peerSt.held && $t('app.chat.screens.Parity.n_held', '{name} put the call on hold').replace('{name}', first), peerSt.muted && $t('app.chat.screens.Parity.n_muted', '{name} is muted').replace('{name}', first), peerSt.sharing && $t('app.chat.screens.Parity.n_sharing', '{name} is sharing their screen').replace('{name}', first), sharing && $t('app.chat.screens.Parity.n_me_sharing', 'You are sharing your screen'), cam && peerSt.camOff && $t('app.chat.screens.Parity.n_cam_off', '{name} turned their camera off').replace('{name}', first)].filter(Boolean) as string[] : [];
  // callSimpleBar (OFF): Mute, Camera, Speaker, More and End stay; hold, switch to video, camera look, share screen and switch camera open under More.
  // A call on hold or sharing its screen keeps those buttons shown, so nobody is left unable to resume or stop sharing.
  const simpleBar = useConfig(x => (x.cfg.features as any).callSimpleBar === true); const [more, setMore] = useState(false); const xtra = !simpleBar || more || held || sharing;
  const autoHideOn = useConfig(x => (x.cfg.features as any).callControlsAutoHide === true); const swipeAnswerOn = useConfig(x => (x.cfg.features as any).callSwipeAnswer === true);   // R72 (OFF)
  const [idle, setIdle] = useState(false); const idleT = useRef<any>(null); const [reader, setReader] = useState(false);
  const wake = () => { setIdle(false); if (idleT.current) clearTimeout(idleT.current); idleT.current = setTimeout(() => setIdle(true), 4000); };
  useEffect(() => { AccessibilityInfo.isScreenReaderEnabled().then(setReader).catch(() => {}); const sub = AccessibilityInfo.addEventListener('screenReaderChanged', setReader); wake(); return () => { sub?.remove?.(); if (idleT.current) clearTimeout(idleT.current); }; }, []);
  const seen = media === 'video' && !!remote && callVideoWorks && !peerSt.camOff;
  const looks = useCallLooks({ callId: callId.current, live: live && state === 'connected' && !onHold, seen: seen && !peerSt.sharing, name: first, hue: who?.hue });      // live engines, 26 Dec (OFF)
  const hiddenIds = useVaultForCounts(); const convs = useChat(x => x.convs); const [barH, setBarH] = useState(72); const [nameEnd, setNameEnd] = useState(0); const [extra, setExtra] = useState(false);   // a chat in the vault, or a vault not read yet: the name is never said aloud
  useSayCaller(state === 'incoming' && !route?.params?.auto, { name: who?.name, media, silent: incoming?.silent === true, hidden: !who?.id || !hiddenIds || convs.some(c => !c.group && c.members?.some(m => m.id === who.id) && hiddenIds.includes(c.id)) });
  const hideCtl = !extra && autoHideOn && Platform.OS !== 'web' && seen && live && !onHold && !reader && idle;   // web: a mouse sends no touches, so never hidden there (vibeloop5 FIX 1)   // R72 (OFF): a watched video call hides its buttons after 4 s; a tap shows them
  const name = who?.name ?? $t('app.chat.screens.Parity.friend', 'Friend');
  const sound = <CallSound key="sound" stream={remote} />;      // first in every look of the call, so making it small never cuts the sound
  const help = <CallHelp key="help" hide={mini || hideCtl} over={state === 'ended'} callId={callId.current} pc={pc} live={live && state === 'connected' && !onHold} muted={muted} theirMuted={!!peerSt.muted} busy={!!peerSt.sharing || sharing} video={media === 'video'} camOff={camOff} name={first} secs={secs} toVoice={() => { if (!camOff) toggleCam(); }} end={() => end()} tell={st => { if (v2) tell(st); }} bottom={60 + barH + 72} />;      // Handy answers (OFF)
  if (mini) return <>{sound}{help}<MiniCall name={name} hue={who?.hue} clock={label} muted={muted} live={live} onMute={toggleMute} onEnd={() => end()} onFull={onFull}
    picture={seen && !onHold ? <CallVideo key={`m${remoteN}`} stream={remote} style={StyleSheet.absoluteFill} fit="cover" /> : null} /></>;
  if (ask && state === 'ended') return <CallLook><NoAnswer who={who} callId={callId.current} why={err ?? $t("app.chat.screens.Parity.no_answer", "No answer")} onClose={close}
    onAgain={() => navigation.replace('Call', { peer: who, media })} onChat={p => { close(); navigation.navigate('ChatRoom', p); }} /></CallLook>;
  const bigFace = seen ? null : <CallRings on={state === 'incoming' || state === 'ringing'}><Mo motionKey="hush.r72_hush_calls_call_avatar_breath"><CAvatar name={who?.name ?? $t('app.chat.screens.Parity.friend', 'Friend')} h={who?.hue ?? 190} size={loopWorn() ? 148 : 110} /></Mo></CallRings>;      // LoopVib look: name and time on top, the face under them
  return (
    <>{sound}<CallLook onTouchStart={wake}>
      {seen && !onHold ? <View style={[StyleSheet.absoluteFill, looks.cam]}><CallVideo key={`r${remoteN}`} stream={remote} style={StyleSheet.absoluteFill} fit={peerSt.sharing ? 'contain' : 'cover'} /></View> : null}{looks.veil}
      {media === 'video' && local && callVideoWorks && !camOff && !onHold ? onMini
        ? <DragBox w={110} h={loopWorn() ? 148 : 160} label={$t("app.chat.CallParts.my_picture", "Your picture. Drag it anywhere.")}><CallVideo key={`l${localN}`} stream={local} style={[{ width: 110, height: 160, borderRadius: 16, overflow: 'hidden' }, loopWorn() && LOOP_CALL.own]} mirror /></DragBox>
        : <CallVideo key={`l${localN}`} stream={local} style={[{ position: 'absolute', right: 16, top: 70, width: 110, height: 160, borderRadius: 16, overflow: 'hidden' }, loopWorn() && LOOP_CALL.own]} mirror /> : null}
      {onMini && live ? <View style={{ position: 'absolute', left: 14, top: topEdge(54), zIndex: 3 }}><Pressable accessibilityRole="button" accessibilityLabel={$t("app.chat.CallParts.make_small", "Make the call small")} onPress={onMini} style={{ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.18)' }}><ChatIcon name="back" size={24} color="#fff" /></Pressable></View> : null}
      <View onLayout={e => setNameEnd(Math.round(e.nativeEvent.layout.y + e.nativeEvent.layout.height))} style={seen ? { alignItems: 'flex-start', marginTop: 56, marginLeft: onMini ? 74 : 18, marginRight: 140, gap: 4 } : { alignItems: 'center', marginTop: loopWorn() ? topEdge(72) : 120, gap: loopWorn() ? 8 : 12 }}>{/* a picture is on: the name sits at the top, off the face */}
        {loopWorn() ? null : bigFace}
        <Ev motionKey="hush.ringing_out" kind="pop" when={state === 'ringing'} trigger={state}><Text numberOfLines={1} style={{ color: '#fff', fontSize: seen ? (loopWorn() ? 24 : 18) : loopWorn() ? 28 : 26, fontWeight: '700', ...(seen ? { textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 4 } : null) }}>{who?.name ?? $t('app.chat.screens.Parity.friend', 'Friend')}</Text></Ev>
        <Mo motionKey="hush.r72_hush_calls_reconnecting_dots" trigger={state === 'reconnecting'}><Text style={{ color: state === 'reconnecting' ? '#FFD580' : 'rgba(255,255,255,.75)', fontWeight: '700' }} accessibilityLiveRegion="polite">{cam ? $t('app.chat.screens.Parity.face_call', 'Face Call') : $t('app.chat.screens.Parity.voice_call', 'Voice Call')} · {label}</Text></Mo>
        {loopWorn() && bigFace ? <View style={{ marginVertical: 14 }}>{bigFace}</View> : null}
        {quality && state === 'connected' ? <Ev motionKey="hush.call_quality" kind="pop" trigger={quality}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><QualityBars n={quality === 'good' ? 3 : quality === 'fair' ? 2 : 1} color={quality === 'good' ? '#CFE0FF' : quality === 'fair' ? '#FFD580' : '#FFB4B4'} /><Text accessibilityLiveRegion="polite" style={{ flexShrink: 1, color: quality === 'good' ? '#CFE0FF' : quality === 'fair' ? '#FFD580' : '#FFB4B4', fontSize: vfs(13), fontWeight: '700' }}>{quality === 'good' ? $t('app.chat.screens.Parity.q_good', 'Good connection') : quality === 'fair' ? $t('app.chat.screens.Parity.q_fair', 'Fair connection') : cam ? $t('app.chat.screens.Parity.q_weak_video', 'Weak connection, video may freeze') : $t('app.chat.screens.Parity.q_weak', 'Weak connection')}</Text></View></Ev> : null}
        {notes.map(n => <Ev key={n} motionKey="hush.call_hold" kind="shimmer" when={onHold}><Text style={{ color: 'rgba(255,255,255,.85)', fontSize: vfs(13), fontWeight: '600', backgroundColor: 'rgba(255,255,255,.12)', paddingHorizontal: vsp(12), paddingVertical: vsp(5), borderRadius: 12, overflow: 'hidden' }}>{n}</Text></Ev>)}
        {busyThere && (state === 'calling' || state === 'ringing') ? <WaitLine callId={callId.current} first={first} offer={noAnsOn} onChat={p => { end(); clearTimeout(closing.current); close(); navigation.navigate('ChatRoom', p); }} who={who} /> : null}
        {err ? <Text accessibilityLiveRegion="polite" style={{ color: '#FFB4B4', fontWeight: '700', textAlign: 'center', paddingHorizontal: vsp(30) }}>{err}</Text> : null}
        {err && (state === 'idle' || (state === 'ended' && why === 'not_allowed')) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 10, paddingHorizontal: vsp(24) }}>
          {state === 'idle' ? <CallPress accessibilityRole="button" accessibilityLabel={$t('app.components.UI.try_again', 'Try again')} onPress={() => { lineSince.current = 0; start(); }} style={cs.again}><Text style={cs.againT}>{$t('app.components.UI.try_again', 'Try again')}</Text></CallPress> : null}
          {why === 'not_allowed' && Platform.OS !== 'web' ? <CallPress accessibilityRole="button" accessibilityLabel={$t('app.chat.screens.Parity.open_settings', 'Open phone settings')} onPress={() => { Linking.openSettings().catch(() => {}); }} style={cs.again}><Text style={cs.againT}>{$t('app.chat.screens.Parity.open_settings', 'Open phone settings')}</Text></CallPress> : null}</View> : null}
        {state === 'incoming' && incoming?.shield ? <Text accessibilityLabel={$t("app.chat.screens.Parity.raji_shield", "RAJI Shield")} style={{ color: incoming.shield.verdict === 'trusted' ? '#CFE0FF' : incoming.shield.verdict === 'caution' ? '#FFD6A5' : '#E8E8FF', fontSize: vfs(13), fontWeight: '600', backgroundColor: 'rgba(255,255,255,.12)', paddingHorizontal: vsp(12), paddingVertical: vsp(5), borderRadius: 12, overflow: 'hidden', textAlign: 'center', marginTop: 6, marginHorizontal: 24 }}>
          {`RAJI Shield · ${incoming.shield.verdict === 'trusted' ? 'friend' : incoming.shield.verdict}${incoming.shield.why?.length ? ' · ' + incoming.shield.why.slice(0, 2).join(' · ') : ''}`}</Text> : null}{/* R192: the server's caller summary, only when the person's Shield is on */}
      </View>
      <Ev motionKey="hush.r72_hush_calls_call_controls_auto_hide" kind="rise" when={!hideCtl} trigger={hideCtl} style={{ position: 'absolute', bottom: low, left: 0, right: 0, opacity: hideCtl ? 0 : 1 }}><View pointerEvents={hideCtl ? 'none' : 'auto'} accessibilityElementsHidden={hideCtl} importantForAccessibility={hideCtl ? 'no-hide-descendants' : 'auto'} onLayout={e => setBarH(Math.round(e.nativeEvent.layout.height))} style={{ flexDirection: 'row', justifyContent: 'center', flexWrap: 'wrap', gap: loopWorn() ? 14 : 18, paddingHorizontal: vsp(16), alignItems: loopWorn() ? 'center' : undefined }}>
        {state === 'incoming' && quickOn ? <View style={{ width: '100%', alignItems: 'center', marginBottom: 4 }}><QuickReply who={who} callId={callId.current} open={quick} setOpen={setQuick} onDone={() => end()} onChat={p => { end(); clearTimeout(closing.current); close(); navigation.navigate('ChatRoom', p); }} /></View> : null}
        {['calling', 'ringing', 'connected'].includes(state) ? <CallAgenda callId={callId.current} caller={isCaller} /> : null}
        {state === 'connected' ? <View style={{ alignItems: 'center', marginBottom: 4 }}><CallBoard callId={callId.current} /></View> : null}
        {state === 'incoming' && swipeAnswerOn ? <SwipeToAnswer label={$t("app.chat.screens.Parity.slide_to_answer", "Slide to answer")} onAnswer={answer} /> : null}
        {state === 'incoming' && !swipeAnswerOn ? <Cap word={$t("app.chat.screens.Parity.answer", "Answer")}><Pressable accessibilityRole="button" onPress={answer} style={[cs.btn, { backgroundColor: '#fff' }]} accessibilityLabel={$t("app.chat.screens.Parity.answer", "Answer")}><ChatIcon name={media === 'video' ? 'video' : 'phone'} size={30} color="#1F5CFF" /></Pressable></Cap> : null}
        {live ? <Btn on={muted} icon={muted ? 'micOff' : 'mic'} label={muted ? $t('app.chat.CallParts.unmute', 'Unmute') : $t('app.chat.CallParts.mute', 'Mute')} onPress={toggleMute} /> : null}
        {live && xtra && hasControls(sndCfg, media === 'video') ? <Btn on={sndOpen} icon="tune" label={$t("app.components.SoundControls.title", "Sound")} onPress={() => setSndOpen(true)} /> : null}
        {live && xtra && (canHold || held) ? <Btn on={held} icon={held ? 'play' : 'pause'} label={held ? $t("app.chat.screens.Parity.resume", "Resume call") : $t("app.chat.screens.Parity.hold", "Hold call")} onPress={toggleHold} /> : null}
        {live && v2 && Platform.OS !== 'web' ? <Mo motionKey="hush.r72_hush_calls_speaker_toggle_wave" trigger={speaker}><Btn on={speaker} icon="speaker" label={speaker ? $t('app.chat.screens.Parity.use_earpiece', 'Use earpiece') : $t('app.chat.screens.Parity.use_speaker', 'Use speaker')} onPress={toggleSpeaker} /></Mo> : null}
        {live && media === 'video' ? <Ev motionKey="hush.voice_video_switch" kind="fan"><Btn on={camOff} icon={camOff ? 'eye' : 'video'} label={camOff ? $t('app.chat.screens.Parity.cam_on', 'Turn camera on') : $t('app.chat.screens.Parity.cam_off', 'Turn camera off')} onPress={toggleCam} /></Ev> : null}
        {live && xtra && media === 'audio' && upOn ? <Btn icon="video" label={$t("app.chat.screens.Parity.switch_to_video", "Switch to video")} onPress={upgrade} /> : null}
        {live && xtra && media === 'video' && fxList.length && !sharing ? <Btn on={fx !== 'none'} icon="spark" label={fxList.find(c => c.key === fx)?.name ?? $t('app.chat.screens.Parity.camera_look', 'Camera look')} onPress={cycleFx} /> : null}
        {live && xtra && media === 'video' && mayShare ? <Btn on={sharing} icon="share" label={sharing ? $t('app.chat.screens.Parity.stop_share', 'Stop sharing screen') : $t('app.chat.screens.Parity.share_screen', 'Share screen')} onPress={toggleShare} /> : null}
        {live && xtra && media === 'video' && Platform.OS !== 'web' ? <Ev motionKey="hush.camera_flip" kind="pop" trigger={flips}><Btn icon="switch" label={$t("app.chat.screens.Parity.switch_camera", "Switch camera")} onPress={() => { stream.current?.getVideoTracks().forEach((t: any) => t._switchCamera?.()); setFlips(n => n + 1); }} /></Ev> : null}
        {live && xtra && boardOn && boardCid ? <Btn icon="edit" label={$t('app.chat.Board.title', 'Shared board')} onPress={() => setBoard(true)} /> : null}
        {xtra && looks.window ? <Btn icon="edit" label={$t('app.components.engines.live27.city.win_btn', 'One window')} onPress={looks.window} /> : null}
        {xtra && looks.film ? <Btn on={looks.filming} icon="spark" label={$t('app.components.engines.live27.city.film_title', 'Call as a film')} onPress={looks.film} /> : null}
        {live && addOn && !onHold ? <Ev motionKey="hush.add_to_call" kind="fan"><Btn icon="plus" label={$t('app.chat.CallPeople.add', 'Add a person')} onPress={() => setAdding(true)} /></Ev> : null}
        {live && simpleBar ? <Btn on={more} icon="more" label={more ? $t('app.chat.screens.Parity.less', 'Fewer buttons') : $t('app.chat.screens.Parity.more', 'More')} onPress={() => setMore(v => !v)} /> : null}
        {state !== 'ended' ? <Cap word={state === 'incoming' ? $t('app.chat.CallHost.decline', 'Decline') : $t('app.chat.CallParts.c_end', 'End')}><Pressable accessibilityRole="button" onPress={() => end()} style={[cs.btn, { backgroundColor: loopWorn() ? LOOP_CALL.end : '#E5484D' }]} accessibilityLabel={state === 'incoming' ? $t('app.chat.CallHost.decline', 'Decline') : $t('app.chat.screens.Parity.end_call', 'End call')}><ChatIcon name="close" size={30} color="#fff" /></Pressable></Cap> : null}
      </View></Ev>
      <RajiCallLayer callId={callId.current} live={live && state === 'connected' && !onHold} muted={muted} name={first} right={media === 'video' && local && callVideoWorks && !camOff ? 138 : 12} top={(nameEnd || (seen ? 116 : 342)) + 8} />{/* always under the name, line quality and notes ("You are sharing your screen"), never over them */}
      {help}
      {hideCtl ? null : <CallExtrasLayer callId={callId.current} live={live && state === 'connected' && !onHold} people={who?.id ? [{ id: who.id, name: who.name }] : []} host bottom={60 + barH + 14} onOpen={setExtra} />}
      {sndCfg ? <SoundSheet open={sndOpen && live} onClose={() => setSndOpen(false)} c={sndCfg} p={snd} speaker={loudOut} live video={media === 'video'} /> : null}
      {board && boardOn && live && boardCid ? <BoardOver cid={boardCid} onClose={shutBoard} /> : null}
      {looks.layer}
      {adding && live ? <AddToCall not={[who?.id]} onClose={() => setAdding(false)} onAdd={id => call('POST', `/calls/${callId.current}/add`, { id })} /> : null}
    </CallLook></>
  );
}
const make_cs = () => StyleSheet.create({ btn: { width: 72, height: 72, borderRadius: 36, alignItems: 'center', justifyContent: 'center' }, again: { minHeight: 48, borderRadius: 24, paddingHorizontal: vsp(26), alignItems: 'center', justifyContent: 'center', backgroundColor: '#fff' }, againT: { color: '#0B1F24', fontWeight: '800', fontSize: vfs(16) } });

/** Call log (GET /calls). Filters and older calls: features.callFilters (row 670, OFF). */
export function CallLog({ navigation }: any) {
  const vault = useVaultView(); const convs = useChat(s => s.convs); useEffect(() => { chat.ensure(); }, []);
  const simple = useSimple(); const missedOn = useConfig(s => (s.cfg.features as any).callMissedLabel === true) || simple; const swipeOn = useConfig(s => (s.cfg.features as any).callLogSwipe === true) || simple; const [fresh, setFresh] = useState(false); const friends = useChat(s => s.friends); const swipeMo = useMotion('hush.r72_hush_calls_call_back_slide');   // R72 (OFF)
  const sumOn = useConfig(s => (s.cfg.features as any).callSummaryShare === true); const more = useConfig(s => (s.cfg.features as any).callFilters === true); const [kind, setKind] = useState<CallKind>('all'); const [end, setEnd] = useState(true); const [busy, setBusy] = useState(false);
  const [all, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const turn = useRef(0);
  const load = (k: CallKind, last?: string) => {
    if (!online()) { setErr('Offline'); return; }
    const n = ++turn.current; if (!last) setRows(null); setErr(null); setBusy(true);      // an answer that comes after another choice is ignored
    call<any[]>('GET', callsPath(k, last)).then(r => { if (n === turn.current) { setRows(o => last ? [...(o ?? []), ...r] : r); setEnd(r.length < CALLS_PAGE); } })
      .catch(e => { if (n === turn.current) setErr(e.message); }).finally(() => { if (n === turn.current) setBusy(false); });
  };
  useEffect(() => { load(more ? kind : 'all'); return () => { turn.current++; }; }, [kind, more]);
  const hub = useCallsHub(), plans = usePlans() && hub; const [planned, setPlanned] = useState(false); const soonOnly = plans && planned;      // the Calls page of 15 Dec (callsHub, OFF)
  const groupsOn = useConfig(s => (s.cfg.features as any).groupCallLog === true); const [groups, setGroups] = useState<any[] | null>(null);      // group calls between them (OFF); null = not here yet
  useEffect(() => { let here = true; if (groupsOn && online()) call<{ calls: any[] }>('GET', '/calls/group/mine').then(r => { if (here) setGroups(r.calls); }).catch(() => { if (here) setGroups([]); }); else setGroups([]); return () => { here = false; }; }, [groupsOn]);
  const rows = all && groups && shownCalls(vault, groupsOn ? withGroups(all, groups, more ? kind : 'all', end || !more) : all, convs);
  const plus = <CIconBtn size={44} name="plus" label={$t("app.chat.screens.Parity.new_call", "New call")} onPress={() => setFresh(!fresh)} />;
  const names: Record<CallKind, string> = { all: $t("app.chat.screens.Parity.calls_all", "All"), missed: $t("app.chat.screens.Parity.calls_missed", "Missed"), in: $t("app.chat.screens.Parity.calls_in", "Incoming"), out: $t("app.chat.screens.Parity.calls_out", "Outgoing") };
  return (
    <CScreen>{simple && navigation.getState?.()?.type === 'tab' ? <CTop title={$t("app.chat.screens.Parity.calls", "Calls")} right={plus} />
      : simple ? <CHeader title={$t("app.chat.screens.Parity.calls", "Calls")} right={plus} />
      : <CHeader title={$t("app.chat.screens.Parity.ring_log", "Ring Log")} sub={$t("app.chat.screens.Parity.voice_face_calls", "Voice & Face Calls")} />}
      {simple && fresh ? <CCard style={{ marginBottom: 12 }}>{friends.length ? friends.map(f => <CRow key={f.id} lead={<CAvatar name={f.name} h={f.hue ?? 180} size={40} uri={f.avatar} />} title={f.name} sub={f.handle} right={<View style={{ flexDirection: 'row', gap: 8 }}>
        <CIconBtn size={44} name="phone" label={`${$t("app.chat.screens.Parity.voice_call_to", "Voice call")}: ${f.name}`} onPress={() => navigation.navigate('Call', { peer: f, media: 'audio' })} />
        <CIconBtn size={44} name="video" label={`${$t("app.chat.screens.Parity.video_call_to", "Video call")}: ${f.name}`} onPress={() => navigation.navigate('Call', { peer: f, media: 'video' })} /></View>} />)
        : <PartEnd part="friends" none={<><Text style={[ct.small, { marginBottom: 8 }]}>{$t("app.chat.screens.Parity.call_add_first", "Add people first, then you can call them.")}</Text><CBtn small title={$t("app.chat.screens.Parity.find_people", "Find people")} onPress={() => navigation.navigate('HushFriendsPage')} /></>} />}</CCard> : null}
      <CallsTop navigation={navigation} />
      {sumOn ? <CCard style={{ marginBottom: 12 }}><CRow icon="board" title={$t("app.chat.CallSummary.title", "Call summaries")} onPress={() => navigation.navigate('CallSummary')} /></CCard> : null}
      {loopWorn() && more && !plans ? <Segmented options={CALL_KINDS.map(k => ({ key: k, label: names[k] }))} value={kind} onChange={setKind} style={{ width: '100%', marginBottom: 12 }} />
        : more || plans ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>{(more ? CALL_KINDS : CALL_KINDS.slice(0, 1)).map(k => <CChip key={k} label={names[k]} active={k === kind && !soonOnly} onPress={() => { setPlanned(false); setKind(k); }} />)}
        {plans ? <CChip label={$t('app.chat.CallsTop.planned', 'Planned')} active={soonOnly} onPress={() => setPlanned(true)} /> : null}</View> : null}
      {soonOnly ? <PlannedCalls navigation={navigation} /> : null}
      {err ? <CNotReady what={$t('app.chat.screens.Parity.log_failed', 'Your calls could not be loaded')} why={err} /> : null}
      {err ? <CBtn small kind="ghost" title={$t("app.chat.screens.Parity.calls_again", "Try again")} onPress={() => load(kind, all?.length ? all[all.length - 1].id : undefined)} /> : null}
      {!soonOnly && !rows && !err ? <ListSkeleton hush rows={4} label={$t('app.chat.screens.Parity.calls_loading', 'Loading calls')} /> : null}
      {!soonOnly && rows?.length ? <Ev motionKey="hush.call_log" kind="rise">{rows.map(r => { const back = () => r.group ? navigation.navigate('GroupCall', { convId: r.convId, media: r.media, title: r.title }) : navigation.navigate('Call', { peer: r.peer, media: r.media }); const missed = missedOn && r.status === 'missed' && r.direction !== 'out';
        const tint = missed ? <Ev motionKey="hush.r72_hush_calls_missed_call_tint" kind="rise"><Text style={{ color: CC.ink, backgroundColor: CC.coralSoft, borderColor: CC.coral, borderWidth: 1, borderRadius: 8, paddingHorizontal: vsp(6), paddingVertical: vsp(2), overflow: 'hidden', fontWeight: '800', fontSize: vfs(11) }}>{$t("app.chat.screens.Parity.missed", "MISSED")}</Text></Ev> : null;   // one renderer for the missed tint, with or without the call-back button
        const kindIcon = r.media === 'video' ? 'video' : 'phone', face = loopWorn() && !!(r.peer || r.group), who = r.group ? r.title : r.peer?.name;      // LoopVib look: the person's face leads, as in the chat list
        const row = <CRow icon={face ? undefined : kindIcon} lead={face ? <View style={{ height: LOOP_ROW.minHeight - 16, justifyContent: 'center' }}><CAvatar name={who ?? '?'} h={r.peer?.hue ?? 180} size={LOOP_ROW.face} uri={r.peer?.avatar} /></View> : undefined} title={who ?? $t('app.chat.screens.Parity.unknown', 'Unknown')} sub={`${r.group ? `${$t('app.chat.screens.Parity.group_call', 'Group call')} · ` : ''}${callWords(r, $t)} · ${when(r.startedAt)}`} onPress={back} right={hub && who ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>{tint}<CallBack name={who} media={r.media} onPress={back} /></View> : face ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>{tint}<ChatIcon name={kindIcon} size={20} color={CC.inkSoft} /></View> : tint ?? undefined} />;
        return swipeOn && who ? <SwipeReveal key={r.id} animate={swipeMo} label={$t("app.chat.screens.Parity.call_back", "Call back")} color={CC.teal} onAction={back}>{row}</SwipeReveal> : <React.Fragment key={r.id}>{row}</React.Fragment>; })}</Ev> : null}
      {!soonOnly && rows && !rows.length && (end || !more) ? <EmptyArt k="both.r132_screen_calls_empty_art" icon="clock" /> : null}
      {!soonOnly && rows && !rows.length && (end || !more) ? <Text style={ct.small}>{kind === 'all' ? simple ? $t("app.chat.screens.Parity.calls_none_simple", "No calls yet. Tap + to call someone.") : $t("app.chat.screens.Parity.no_calls_yet_start_one_from_any_1_1_chat", "No calls yet. Start one from any 1:1 chat.") : $t("app.chat.screens.Parity.calls_none", "No calls of this kind.")}</Text> : null}
      {more && all && !end && !err && !soonOnly ? <CBtn small kind="ghost" disabled={busy} title={$t("app.chat.screens.Parity.calls_older", "Show older calls")} style={{ marginTop: 12 }} onPress={() => load(kind, all[all.length - 1]?.id)} /> : null}
      <HandyRow sec="call" ids={['everybody-free', 'data-for-this-call', 'best-corner', 'battery-to-the-end']} navigation={navigation} />
    </CScreen>
  );
}

// ---------- Live camera + lenses → Snap (Hush) or Drop (Glow) ----------
function LiveCameraScreen({ navigation, route }: any) {
  const lc = useStyles(make_lc, 'chat.Parity.lc'); const low = useLowEdge(36);
  const convId = route?.params?.convId as string | undefined; const { toast, show } = useCToast();
  // One camera for everything (features.snapFirst, OFF): without a chat to send to, Lensbox is the same full-screen camera as +
  const one = useConfig(x => snapOn(x.cfg.features)) && !convId && online(); useEffect(() => { if (one) navigation.replace('NewPost', { mode: 'story' }); }, [one]);   // eslint-disable-line react-hooks/exhaustive-deps
  const Cam = Platform.OS === 'web' ? (webCameraAvailable() ? WebCam : null) : (() => { try { return require('expo-camera'); } catch { return null; } })();  // web: browser camera (getUserMedia)
  const [perm, ask] = Cam ? Cam.useCameraPermissions() : [null, async () => null];
  const [facing, setFacing] = useState<'front' | 'back'>('front'); const [lens, setLens] = useState<string>(LENSES[0].key); const trueOn = useTrueLooks(); const ref = useRef<any>(null);
  const [cam, setCam] = useState<LiveShotState>(() => new LiveShot().state); const ls = useRef<LiveShot | null>(null); if (!ls.current) ls.current = new LiveShot(setCam); const live = ls.current;
  const shot = cam.shot?.uri ?? null; const magicUrl = cam.shot?.magicUrl ?? null; const magicBusy = cam.magic; const busy = cam.sending;
  // Every hook stays ABOVE the returns below: granting the camera must not change how many hooks run (React throws).
  const [timer, setTimer] = useState<0 | 3 | 10>(0); const [count, setCount] = useState(0);
  const tick = useRef<ReturnType<typeof setInterval> | null>(null);
  useEffect(() => () => { if (tick.current) clearInterval(tick.current); }, []);
  // Magic filters (#329): shown only when the server offers them; the look is baked into a new unpublished photo server-side (open by its exact URL until it is sent)
  const [magic, setMagic] = useState<{ id: string; label: string }[]>([]);
  useEffect(() => { if (online()) call<any[]>('GET', '/media/magic/filters').then(setMagic).catch(() => setMagic([])); }, []);
  const applyMagic = async (f: string) => {
    const t = live.startMagic(f); if (!t) return;
    try {
      const up = await uploadMedia(t.uri, 'image/jpeg', `moment-${Date.now()}.jpg`); if (!live.isCurrent(t)) return;
      const r = await call<any>('POST', '/media/magic', { url: up.url, filter: f }, 60000); live.endMagic(t, r.url);
    } catch (e: any) { if (live.endMagic(t, null)) show(e?.message ?? $t('app.chat.screens.Parity.filter_failed', 'Filter failed'), true); }
  };
  const mc = useMomentsConfig(); const [showSec, setShowSec] = useState<number | null>(null); const [replay, setReplay] = useState<'once' | 'one' | 'many'>('once');
  // R150: the look, words and town go with the Zap (features.snapLooks) and are drawn when it is opened
  const looks = useLooksOn(); const lookOn = useConfig(s => (s.cfg.features as any).snapLooks === true) && looks && !!convId && feature('snaps'); const [picked, setPicked] = useState<Layer[]>([]); const before = useRef<Layer[]>([]); const [words, setWords] = useState(''); const [typing, setTyping] = useState(false);
  useEffect(() => { const k = Keyboard.addListener('keyboardDidHide', () => Keyboard.dismiss()); return () => k.remove(); }, []);   // Android's Back key closes the keyboard but leaves the field focused: the rows would stay hidden
  const [town, setTown] = useState('');
  const tools = useConfig(c => (c.cfg.features as any).zapTools === true); const [zoom, setZoom] = useState(0); const [flash, setFlash] = useState<Flash>('off');
  // R72 slice 3, each OFF until the admin turns it on: lensTapFocus (tap the picture to focus again there; the camera refocuses, a square
  // shows where) and lensGrid (thirds lines to line up a shot). Off: the camera as before.
  const focusOn = useConfig(c => (c.cfg.features as any).lensTapFocus === true) && Platform.OS !== 'web'; const gridOn = useConfig(c => (c.cfg.features as any).lensGrid === true);
  const [af, setAf] = useState<'on' | 'off'>('on'); const [focusAt, setFocusAt] = useState<{ x: number; y: number; n: number } | null>(null); const [grid, setGrid] = useState(false); const [gridN, setGridN] = useState(0);
  const afT = useRef<ReturnType<typeof setTimeout> | null>(null); useEffect(() => () => { if (afT.current) clearTimeout(afT.current); }, []);
  const refocus = (x: number, y: number) => { setAf('off'); if (afT.current) clearTimeout(afT.current); afT.current = setTimeout(() => setAf('on'), 60); setFocusAt(f => ({ x, y, n: (f?.n ?? 0) + 1 })); };
  const onIt = lookOn ? snapLayers(picked, words, town) : []; const look = lookOn ? snapLook(lens, onIt) : {};
  if (one) return <View style={{ flex: 1, backgroundColor: '#0E0B14' }} />;
  if (!Cam) return <CScreen><CHeader title={$t("app.chat.screens.Parity.live_lens", "Lensbox")} /><CNotReady what="Camera works in the mobile app" why="This browser has no camera access. Open LoopVib on Android or iOS, or use a browser that allows the camera (https)." /></CScreen>;
  if (!perm?.granted) return <CScreen><CHeader title={$t("app.chat.screens.Parity.live_lens", "Lensbox")} /><CCard style={{ alignItems: 'center', gap: 12, paddingVertical: vsp(30) }}><ChatIcon name="camera" size={48} color={CC.teal} /><Text style={ct.h3}>{$t("app.chat.screens.Parity.allow_the_camera", "Allow the camera")}</Text>{perm?.canAskAgain === false && Platform.OS !== 'web' ? <Text style={[ct.small, { textAlign: 'center' }]}>{$t("app.chat.screens.Parity.camera_in_settings", "The camera was refused for LoopVib. You can allow it in the phone's settings.")}</Text> : null}<CBtn title={perm?.canAskAgain === false && Platform.OS !== 'web' ? $t("app.chat.screens.Parity.open_settings_camera", "Open phone settings") : $t("app.chat.screens.Parity.allow_camera", "Allow camera")} onPress={() => { if (perm?.canAskAgain === false && Platform.OS !== 'web') void Linking.openSettings(); else ask(); }} /></CCard></CScreen>;
  // EM-13-036 countdown timer: off / 3 s / 10 s before the photo is taken (hands-free shots)
  const shoot = () => { if (tick.current) return; if (!timer) return snap(); let n: number = timer; setCount(n); tick.current = setInterval(() => { n -= 1; setCount(n); if (n <= 0) { if (tick.current) clearInterval(tick.current); tick.current = null; snap(); } }, 1000); };
  const snap = async () => { if (!live.startCapture()) return; try { const p = await ref.current?.takePictureAsync({ quality: 0.8 }); live.captured(p?.uri); } catch (e: any) { live.captured(null); show(e?.message ?? $t('app.chat.screens.Parity.could_not_take_photo', 'Could not take photo'), true); } };
  const gallery = async () => {
    if (!live.startCapture()) return;
    try { live.captured((await pickMedia('gallery', 'images'))?.uri); } catch (e: any) { live.captured(null); show(e?.message ?? $t('app.chat.screens.Parity.could_not_open_that_photo', 'Could not open that photo'), true); }
  };
  // Closed meanwhile: don't go back a second time. Opened directly (nothing behind it): the send lock must not trap the person here.
  const leave = () => { if (!navigation.isFocused()) return; if (navigation.canGoBack()) navigation.goBack(); else navigation.navigate('ChatMain'); };
  const send = async () => {
    const on = live.startSend(cam.shot); if (!on) return;
    try {
      if (convId && on.magicUrl) { await chat.send(convId, { text: mc.labelHush, kind: feature('snaps') ? 'snap' : 'file', attachment: { url: on.magicUrl }, ...snapOptions(feature('snaps'), showSec, replay), ...look } as any); show(`${mc.labelHush.replace(/s$/, '')} sent`); setTimeout(leave, 600); }
      else if (convId) { await chat.send(convId, { text: mc.labelHush, kind: feature('snaps') ? 'snap' : 'file', ...snapOptions(feature('snaps'), showSec, replay), ...look } as any, { uri: on.uri, name: `snap-${Date.now()}.jpg`, mime: 'image/jpeg', size: 0 }); show(`${mc.labelHush.replace(/s$/, '')} sent`); setTimeout(leave, 600); }
      else { handOver({ uri: on.uri, magicUrl: on.magicUrl, lens }); navigation.navigate('NewPost', { mode: 'post', fromLens: Date.now() }); live.endSend(); }
    } catch (e: any) { live.endSend(); show(e?.message ?? $t('app.chat.screens.Parity.failed', 'Failed'), true); }
  };
  return (
    <View style={{ flex: 1, backgroundColor: '#000' }}>
      {shot ? null : <Cam.CameraView ref={ref} style={StyleSheet.absoluteFill} facing={facing} {...(tools && Platform.OS !== 'web' ? { zoom: ZOOMS[zoom], flash } : {})} {...(focusOn ? { autofocus: af } : {})} />}
      {/* a place of its own after the camera: whatever the phone still keeps of the camera's picture lies under the photo, not over it (owner's black photo, 27 Dec) */}
      {shot ? <ShotPic lens={lens} uri={magicUrl ? (magicUrl.startsWith('/') ? useSession.getState().apiUrl + magicUrl : magicUrl) : shot} /> : null}
      {focusOn && !shot ? <Pressable style={StyleSheet.absoluteFill} onPress={(e: any) => refocus(e.nativeEvent.locationX, e.nativeEvent.locationY)} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Parity.tap_to_focus", "Tap to focus")} /> : null}
      {focusOn && !shot && focusAt ? <View pointerEvents="none" style={{ position: 'absolute', left: focusAt.x - 35, top: focusAt.y - 35 }}><Mo motionKey="glow.r72_create_make_focus_square_tap" now trigger={focusAt.n} key={focusAt.n}><View style={{ width: 70, height: 70, borderWidth: 2, borderColor: '#FFD27A', borderRadius: 6 }} /></Mo></View> : null}
      {gridOn && grid && !shot ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><Mo motionKey="glow.r72_create_make_grid_toggle_lines" now trigger={gridN} style={StyleSheet.absoluteFill}>
        {['33.3%', '66.6%'].map(p => <React.Fragment key={p}><View style={{ position: 'absolute', left: p as any, top: 0, bottom: 0, width: 1, backgroundColor: 'rgba(255,255,255,0.5)' }} /><View style={{ position: 'absolute', top: p as any, left: 0, right: 0, height: 1, backgroundColor: 'rgba(255,255,255,0.5)' }} /></React.Fragment>)}</Mo></View> : null}
      {shot ? <LensOverlay lens={lens} live={false} /> : <View style={StyleSheet.absoluteFill} pointerEvents="none"><LensOverlay lens={lens} /></View>}{shot ? <View style={StyleSheet.absoluteFill} pointerEvents="none"><CanvasText stickers={onIt} /></View> : null}
      {trueOn && !typing ? <View style={StyleSheet.absoluteFill}><SwipeLooks value={lens} onPick={k => setLens(k)} peek={shot ? k => <><LookPic lens={k} source={{ uri: shot }} resizeMethod="resize" resizeMode="cover" style={StyleSheet.absoluteFill} /><LensOverlay lens={k} live={false} /></> : undefined}><View style={{ width: '100%', height: '100%' }} /></SwipeLooks></View> : null}
      {shot ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><ShutterFlash key={shot} /></View> : null}
      <View style={{ position: 'absolute', top: topEdge(50), left: 16, right: 16, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <View style={{ flex: 1, flexDirection: 'row' }}><Pressable accessibilityRole="button" onPress={() => navigation.goBack()} accessibilityLabel={$t("app.chat.screens.Parity.close", "Close")} style={lc.round}><ChatIcon name="close" size={22} color="#fff" /></Pressable></View>
        <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ flexShrink: 1, color: '#fff', fontWeight: '700', fontSize: vfs(16), textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 4 }}>{convId ? `${mc.labelHush.replace(/s$/, "")} to ${route?.params?.title ?? "chat"}` : 'Lensbox'}</Text>
        <View style={{ flex: 1, flexDirection: 'row', justifyContent: 'flex-end' }}>{gridOn && !shot ? <Pressable accessibilityRole="button" accessibilityState={{ checked: grid }} onPress={() => { setGrid(g => !g); setGridN(n => n + 1); }} accessibilityLabel={$t("app.chat.screens.Parity.grid", "Grid lines")} style={[lc.round, grid && { backgroundColor: 'rgba(255,255,255,.3)' }]}><Text style={{ color: '#fff', fontWeight: '800' }}>#</Text></Pressable> : null}</View>
      </View>
      {lookOn && shot ? <View style={{ position: 'absolute', top: 104, left: 16, right: 16, flexDirection: 'row', gap: 8 }}>
        <TextInput onFocus={() => setTyping(true)} onBlur={() => setTyping(false)} value={words} onChangeText={setWords} maxLength={MAX_TEXT} editable={!busy} placeholder={$t("app.chat.screens.Parity.words_on_it", "Words on the photo")} accessibilityLabel={$t("app.chat.screens.Parity.words_on_it", "Words on the photo")} placeholderTextColor="rgba(255,255,255,.8)" style={[lc.field, { flex: 3 }]} />
        <TextInput onFocus={() => setTyping(true)} onBlur={() => setTyping(false)} value={town} onChangeText={v => setTown(townOnly(v))} maxLength={MAX_TEXT} editable={!busy} placeholder={$t("app.chat.screens.Parity.town", "Town")} accessibilityLabel={$t("app.chat.screens.Parity.town", "Town")} placeholderTextColor="rgba(255,255,255,.8)" style={[lc.field, { flex: 2 }]} />
      </View> : null}
      <View style={{ position: 'absolute', bottom: low, left: 0, right: 0, display: typing && shot ? 'none' : 'flex' }}>{/* the keyboard would push these rows over the words */}
        <LinearGradient pointerEvents="none" colors={['rgba(0,0,0,0)', 'rgba(0,0,0,.6)']} style={{ position: 'absolute', left: 0, right: 0, top: -48, bottom: -low }} />
        {lookOn && shot ? <View style={{ paddingHorizontal: vsp(16) }}><MagicPick dark mode="hush" list={picked} onChange={setPicked} before={before} max={MAX_BLINK - 2} teenPublic={false} place="" onLens={k => setLens(trueOn ? nowKey(k) : k)} onError={m => show(m, true)} /></View> : null}
        {trueOn ? <View style={{ marginBottom: 14 }}><LookPicker dark uri={shot} value={lens} onPick={k => setLens(k)} art={shot && !busy ? { uri: shot, onMade: f => { live.swap(shot, f.uri); } } : null} /></View> : <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingHorizontal: vsp(16), marginBottom: 18 }}>
          {LENSES.map(l => <React.Fragment key={l.key}><Ev motionKey="hush.magic_filter_swipe" kind="pop" when={lens === l.key} trigger={lens}><Pressable hitSlop={{ top: 6, bottom: 6, left: 12, right: 12 }} accessibilityRole="button" accessibilityState={{ selected: lens === l.key }} onPress={() => setLens(l.key)} style={[lc.lens, lens === l.key && { borderColor: '#fff', backgroundColor: 'rgba(255,255,255,.25)' }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{(l as any).name ?? l.key}</Text></Pressable></Ev></React.Fragment>)}
        </ScrollView>}
        {shot && magic.length && !trueOn ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingHorizontal: vsp(16), marginBottom: 10 }}>
          <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} accessibilityRole="button" accessibilityState={{ selected: !magicUrl }} onPress={() => live.original()} style={[lc.lens, !magicUrl && { borderColor: '#fff', backgroundColor: 'rgba(255,255,255,.25)' }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{$t("app.chat.screens.Parity.original", "Original")}</Text></Pressable>
          {magic.map(m => <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} accessibilityRole="button" key={m.id} disabled={!!magicBusy || busy} onPress={() => applyMagic(m.id)} style={lc.lens} accessibilityLabel={`Magic filter ${m.label}`}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{magicBusy === m.id ? '…' : m.label}</Text></Pressable>)}
        </ScrollView> : null}
        {shot && convId ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingHorizontal: vsp(16), marginBottom: 12 }}>
          {[1, 5, 10, 30, 60, 300, 3600].filter(n => n <= mc.maxShowSec).map(n => <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={n} accessibilityRole="button" accessibilityState={{ selected: (showSec ?? mc.defaultShowSec) === n }} onPress={() => setShowSec(n)} style={[lc.lens, (showSec ?? mc.defaultShowSec) === n && { borderColor: '#fff', backgroundColor: 'rgba(255,255,255,.25)' }]} accessibilityLabel={`Show for ${n} seconds`}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{n < 60 ? `${n}s` : n < 3600 ? `${n / 60} min` : '1 h'}</Text></Pressable>)}
          {(['once', 'one', 'many'] as const).filter(k => mc.replays.includes(k)).map(k => <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={k} accessibilityRole="button" accessibilityState={{ selected: replay === k }} onPress={() => setReplay(k)} style={[lc.lens, replay === k && { borderColor: '#fff', backgroundColor: 'rgba(255,255,255,.25)' }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{k === 'once' ? 'View once' : k === 'one' ? '1 replay' : `${mc.manyMax - 1} replays`}</Text></Pressable>)}
        </ScrollView> : null}
        {count > 0 ? <Mo motionKey="glow.r72_create_make_timer_count_ring" now trigger={count}><Text style={{ color: '#fff', fontSize: vfs(72), fontWeight: '900', textAlign: 'center', marginBottom: 12 }} accessibilityLiveRegion="polite">{count}</Text></Mo> : null}
        {tools && !shot && (convId || Platform.OS !== 'web') ? <ZapTools lens={Platform.OS !== 'web'} zoom={zoom} onZoom={setZoom} flash={flash} onFlash={setFlash} onGallery={convId ? gallery : undefined} busy={count > 0 || cam.capturing} /> : null}
        {shot ? <View style={{ flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 12, paddingHorizontal: vsp(16) }}>
          <Pressable accessibilityRole="button" accessibilityState={{ disabled: busy }} disabled={busy} onPress={() => { live.retake(); }} style={[lc.again, busy && { opacity: 0.5 }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(15) }}>{$t("app.chat.screens.Parity.retake", "Retake")}</Text></Pressable>
          <CBtn title={busy ? 'Sending…' : convId ? `Send ${mc.labelHush.replace(/s$/, '')}` : 'Use for a post'} disabled={busy || !!magicBusy} onPress={send} />
        </View> : <View style={{ flexDirection: 'row', alignItems: 'center' }}>{/* the same room at both sides: the shutter stands in the middle */}
          <View style={{ flex: 1, alignItems: 'center' }}><Pressable onPress={() => setTimer(t => (t === 0 ? 3 : t === 3 ? 10 : 0))} accessibilityRole="button" accessibilityLabel={`Timer ${timer ? timer + ' seconds' : 'off'}`} style={lc.round}>{timer ? <Text style={{ color: '#fff', fontWeight: '800' }}>{`${timer}s`}</Text> : <ChatIcon name="clock" size={22} color="#fff" />}</Pressable></View>
          <Pressable onPress={shoot} disabled={count > 0 || cam.capturing} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Parity.take_photo", "Take photo")} style={({ pressed }) => [lc.shutter, pressed && { transform: [{ scale: 0.94 }] }]}><View style={lc.shutterIn} /></Pressable>
          <View style={{ flex: 1, alignItems: 'center' }}><Pressable accessibilityRole="button" onPress={() => { setZoom(0); setFacing(f => (f === 'front' ? 'back' : 'front')); }} accessibilityLabel={$t("app.chat.screens.Parity.flip_camera", "Flip camera")} style={lc.round}><ChatIcon name="switch" size={22} color="#fff" /></Pressable></View>
        </View>}
      </View>
      {toast}
    </View>
  );
}
export const LiveCamera = withVault('LiveCamera', LiveCameraScreen);
const make_lc = () => StyleSheet.create({ field: { minWidth: 0, minHeight: 44, paddingVertical: 0, borderRadius: 12, paddingHorizontal: vsp(12), color: '#fff', backgroundColor: 'rgba(0,0,0,.6)' }, round: { width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(0,0,0,.35)', alignItems: 'center', justifyContent: 'center' }, lens: { paddingHorizontal: vsp(14), paddingVertical: vsp(8), borderRadius: 999, borderWidth: 1.5, borderColor: 'rgba(255,255,255,.5)' }, shutter: { width: 76, height: 76, borderRadius: 38, borderWidth: 4, borderColor: '#fff', alignItems: 'center', justifyContent: 'center' }, shutterIn: { width: 60, height: 60, borderRadius: 30, backgroundColor: '#fff' }, again: { minHeight: 50, borderRadius: 999, paddingHorizontal: vsp(22), alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.18)', borderWidth: 1, borderColor: 'rgba(255,255,255,.6)' } });

/** The photo just taken, full screen. It is read at the size of the screen, as the small ones in the row are: a camera's full-size file can be too much for a phone.
 *  If that fails it is tried once at half the size, and then the page says so: never a black screen without a word. */
function ShotPic({ uri, lens }: { uri: string; lens: string }) {
  const [bad, setBad] = useState<{ uri: string; n: number }>({ uri, n: 0 }); const n = bad.uri === uri ? bad.n : 0;
  if (n > 1) return <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(32) }]}><Text accessibilityRole="alert" style={{ color: '#fff', fontWeight: '700', fontSize: vfs(16), textAlign: 'center' }}>{$t('app.chat.screens.Parity.photo_not_shown', 'This photo can’t be shown. Tap Retake and try again.')}</Text></View>;
  return <View key={`${uri}|${n}`} style={[StyleSheet.absoluteFill, { overflow: 'hidden' }]}><LookPic lens={lens} source={{ uri }} resizeMethod="resize" resizeMode="cover" {...(n ? { resizeMultiplier: 0.5 } : {})} style={StyleSheet.absoluteFill} onError={() => setBad({ uri, n: n + 1 })} /></View>;
}
/** The picture is taken: the screen flashes white once (OFF, or Reduce Motion: nothing). */
function ShutterFlash() { const on = useMotion('hush.capture'); const v = useRef(new Animated.Value(on ? 0.8 : 0)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 0, duration: DUR.base, useNativeDriver: true }).start(); }, [on]);
  return on ? <Animated.View style={[StyleSheet.absoluteFill, { backgroundColor: '#fff', opacity: v }]} /> : null; }
/** Opens a snap once: the signed URL lives 60 s, then the server stops serving it. */
function SnapOnce({ navigation, route }: any) {
  // Moments (#335): show for the sender's chosen time (1–60 s); say how many replays are left
  const winH = useWindowDimensions().height;
  const { url, kind, msgId, showSec, replaysLeft, look } = route?.params ?? {}; const base = useSession(s => s.apiUrl); const [left, setLeft] = useState<number>(Math.max(1, Math.min(3600, Number(showSec) || 10)));
  // The countdown starts when the photo or the video's first frame is on screen. The server already spent this view when it gave us the link, so a failed load
  // must not close the page: the same link works for at least 60 s, so offer a retry (it spends nothing).
  const [ready, setReady] = useState(false); const [failed, setFailed] = useState(false); const [go, setGo] = useState(0);
  const moClose = useMotion('hush.r72_hush_media_private_view_once_closed_fade'); const fade = useRef(new Animated.Value(1)).current; const closing = useRef(false);
  const close = () => { if (closing.current) return; closing.current = true; if (moClose) Animated.timing(fade, { toValue: 0, duration: DUR.quick, useNativeDriver: true }).start(() => navigation.goBack()); else navigation.goBack(); };   // the view is over: it fades instead of cutting
  useEffect(() => { if (!ready) return; const t = setInterval(() => setLeft(x => { if (x <= 1) { clearInterval(t); close(); } return x - 1; }), 1000); return () => clearInterval(t); }, [ready]);
  const full = url?.startsWith('/') ? base + url : url;
  const trueOn = useTrueLooks(); const audio = kind === 'audio'; const me = useSession(s => s.accounts.find(a => a.id === s.activeId)?.handle); const mark = useConfig(s => (s.cfg.features as any).viewOnceMark === true);
  if (audio && full) return <PlayOnce uri={full} sec={route?.params?.sec} onClose={() => navigation.goBack()} />;
  return (
    <Animated.View style={{ flex: 1, opacity: fade }}><Pressable {...HOLDS} onAccessibilityEscape={close} style={{ flex: 1, backgroundColor: '#000' }} onPress={close} onLongPress={() => msgId && call('POST', `/messages/${msgId}/screenshot`).catch(() => {})}>
      {!full ? <Text style={{ color: '#fff', margin: 60 }}>{lexText('This Quick Look is no longer available')}</Text>
        : <Ev motionKey="hush.zap_open" kind="pop" when={ready} trigger={ready} style={StyleSheet.absoluteFill}>{kind === 'video' ? <View style={StyleSheet.absoluteFill}>{failed ? null : <VideoClip key={go} uri={full} lens={trueOn ? look?.lens : undefined} h={winH} once sound fit="contain" onReady={() => setReady(true)} onError={() => setFailed(true)} />}</View>
        : <LookPic key={go} lens={look?.lens} source={{ uri: full }} style={StyleSheet.absoluteFill} resizeMode="contain" onLoad={() => { setFailed(false); setReady(true); }} onError={() => { if (!ready) setFailed(true); }} />}</Ev>}
      {ready && look ? <View pointerEvents="none" style={StyleSheet.absoluteFill}>{kind === 'video' && trueOn ? null : <LensOverlay lens={look.lens} />}<CanvasText stickers={look.layers} /></View> : null}
      {failed ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, padding: vsp(30) }}><Text style={{ color: '#fff', textAlign: 'center' }}>{$t("app.chat.screens.Parity.couldn_t_load_it_try_again_soon_the_link", "Couldn't load it. Try again soon: the link closes after about a minute.")}</Text><CBtn title={$t("app.chat.screens.Parity.try_again", "Try again")} onPress={() => { setFailed(false); setGo(x => x + 1); }} /></View> : null}
      <Ev motionKey="hush.expiry" kind="pop" when={ready && left <= 5} trigger={left} style={{ position: 'absolute', top: topEdge(56), ...(kind === 'video' ? { left: 20 } : { right: 20 }) /* the speaker button is top right */ }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18) }} accessibilityLabel={`${left} seconds left`}>{left}</Text></Ev>
      {mark && ready && me ? <ViewerMark name={me} /> : null}
      {typeof replaysLeft === 'number' ? <Text style={{ position: 'absolute', bottom: 40, alignSelf: 'center', color: 'rgba(255,255,255,.8)', fontSize: vfs(13) }}>{replaysLeft ? many(replaysLeft, $t('app.chat.screens.Parity.n_replays_1', '{n} replay left'), $t('app.chat.screens.Parity.n_replays', '{n} replays left')) : $t('app.chat.screens.Parity.no_replays', 'No replays left')}</Text> : null}
    </Pressable></Animated.View>
  );
}
/** peekHold: the same photo or video, shown only while the finger holds. */
function SnapHeld({ navigation, msgId, convId, kind }: any) {
  const winH = useWindowDimensions().height; const base = useSession(s => s.apiUrl); const own = useEngineValues('peekHold'); const trueOn = useTrueLooks(); const me = useSession(s => s.accounts.find(a => a.id === s.activeId)?.handle); const mark = useConfig(s => (s.cfg.features as any).viewOnceMark === true);
  return <HoldPeek cover={own.peekCover} seed={String(msgId)} onClose={() => navigation.goBack()} open={async () => { const r = await chat.openSnap(convId, msgId); return { url: r.mediaUrl?.startsWith('/') ? base + r.mediaUrl : r.mediaUrl, showSec: Math.max(1, Math.min(3600, Number(r.showSec) || 10)), left: r.replaysLeft ?? 0, look: r.look }; }}
    draw={(o, on) => <>{kind === 'video' ? <VideoClip uri={o.url} active={on.play} lens={trueOn ? o.look?.lens : undefined} h={winH} sound fit="contain" onReady={on.ready} onError={on.bad} /> : <LookPic lens={o.look?.lens} source={{ uri: o.url }} style={StyleSheet.absoluteFill} resizeMode="contain" onLoad={on.ready} onError={on.bad} />}
      {o.look ? <View pointerEvents="none" style={StyleSheet.absoluteFill}>{kind === 'video' && trueOn ? null : <LensOverlay lens={o.look.lens} />}<CanvasText stickers={o.look.layers} /></View> : null}{mark && me ? <ViewerMark name={me} /> : null}</>} />;
}
function SnapViewScreen({ navigation, route }: any) {
  const { peek, msgId, convId, kind } = route?.params ?? {};
  return peek ? <SnapHeld navigation={navigation} msgId={msgId} convId={convId} kind={kind} /> : <SnapOnce navigation={navigation} route={route} />;
}
export const SnapView = withVault('SnapView', SnapViewScreen);

/** Follow requests for private Glow profiles. */
export function FollowRequests() {
  const sky = useSkyline('glow');   // Skyline ON: sentence-case section labels
  const [d, setD] = useState<{ incoming: any[]; outgoing: any[] } | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = () => call<any>('GET', '/follow/requests').then(r => { setD(r); setErr(null); }).catch(e => setErr(e.message));
  usePulled(load);
  useEffect(() => { online() ? load() : setErr('Offline'); }, []);
  const yes = useLeave('glow.r72_profile_creator_knock_accept_slide'); const no = useLeave('glow.r72_profile_creator_knock_decline_slide');   // the one fade-out piece (useLeave)
  const act = (id: string, a: 'accept' | 'decline') => (a === 'accept' ? yes : no).leave(id, () => (a === 'accept' ? call('POST', `/follow/requests/${id}/accept`) : call('POST', `/follow/requests/${id}/decline`)).then(() => { show(a === 'accept' ? 'Accepted' : 'Declined'); return load(); }).catch(e => show(e.message, true)));      // the row stays faded until the list is read again; it comes back if that fails
  return (
    <CScreen><CHeader title={$t("app.chat.screens.Parity.follow_knocks", "Follow Knocks")} sub={$t("app.chat.screens.Parity.requests_to_follow_your_private_profile", "Requests to follow your private profile")} />
      {err ? <CNotReady what="Unavailable" why={err} /> : null}
      <Text style={ct.tiny}>{sky ? $t("app.chat.screens.Parity.incoming_sky", "Incoming") : $t("app.chat.screens.Parity.incoming", "INCOMING")}</Text>
      {d?.incoming.map(r => <Leaving key={r.id} going={yes.going.has(r.id) || no.going.has(r.id)}><CRow icon="user" title={r.user?.name} sub={`${r.user?.handle ?? ''} · ${when(r.at)}`} right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', maxWidth: '48%', gap: 6 }}><CChip label={$t("app.chat.screens.Parity.accept", "Accept")} active onPress={() => act(r.id, 'accept')} /><CChip label={$t("app.chat.screens.Parity.decline", "Decline")} onPress={() => act(r.id, 'decline')} /></View>} /></Leaving>)}
      {d && !d.incoming.length ? <Text style={[ct.small, { marginVertical: 8 }]}>{$t("app.chat.screens.Parity.no_pending_requests_turn_on_a_private_pr", "No pending requests. Turn on a private profile in Glow settings to approve followers.")}</Text> : null}
      <Text style={[ct.tiny, { marginTop: 14 }]}>{sky ? $t("app.chat.screens.Parity.sent_sky", "Sent") : $t("app.chat.screens.Parity.sent", "SENT")}</Text>
      {d?.outgoing.map(r => <CRow key={r.id} icon="clock" title={r.user?.name} sub={$t("app.chat.screens.Parity.waiting_for_approval", "Waiting for approval")} />)}
      {d && !d.outgoing.length ? <Text style={[ct.small, { marginVertical: 8 }]}>{$t("app.chat.screens.Parity.none_sent", "You have no requests waiting.")}</Text> : null}
      {toast}
    </CScreen>
  );
}

/** Story (Spark) extras: records a view; owners see who viewed; others can reply privately to Hush. */
export function SparkExtras({ id, to, mine, bottom, glow, tight, onHeight, onSent, onTyping }: { id: string; to: string; mine: boolean; bottom: number; /** no room for the two newest comments under the Story's own poll */ tight?: boolean; /** how high these rows are, so the Story's poll stays above them */ onHeight?: (h: number) => void; /** a new chat started by this reply belongs to Glow */ glow?: boolean; onSent?: (m: string) => void; onTyping?: (on: boolean) => void }) {
  const asking = useRef(false);   // the story waits while a question about the reply is open, and while it is sent
  const lift = useKeyboardLift();   // the keyboard covered the reply box
  const rich = useFeature('blinkRichReplies');  // vlq #372
  const finder = useSwitch('storyFinder'); const on = useFeature('storyViewers'); const [viewers, setViewers] = useState<any[] | null>(null); const [noViewers, setNoViewers] = useState<string | null>(null), [again, setAgain] = useState(0); const [open, setOpen] = useState(false); const [txt, setTxt] = useState('');
  useEffect(() => { let live = true; setViewers(null); setNoViewers(null); if (on && online() && !mine) call('POST', `/sparks/${id}/view`).catch(() => {}); if (on && mine && online()) call<any[]>('GET', `/sparks/${id}/viewers`).then(r => { if (live) setViewers(r); }).catch(e => { if (live) setNoViewers(e?.message ?? ''); }); return () => { live = false; }; }, [id, again]);
  useEffect(() => () => { setOpen(false); onTyping?.(false); }, [id]);   // the list belongs to one story: the next one starts closed and moving
  const size = (e: { nativeEvent: { layout: { height: number } } }) => onHeight?.(Math.round(e.nativeEvent.layout.height));
  if (!on || !online()) return <View onLayout={size} style={{ position: 'absolute', left: 16, right: 16, bottom, gap: 8 }}><StoryComments id={id} tight={tight} onBusy={onTyping} /><BlinkActions id={id} mine={mine} /></View>;   // Save / Repost don't need viewers on
  if (mine) return (
    <View onLayout={size} style={{ position: 'absolute', left: 16, right: 16, bottom, gap: 8 }}>
      {open && finder ? null : <><StoryComments id={id} tight={tight} onBusy={onTyping} />
      <BlinkActions id={id} mine /></>}
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} accessibilityRole="button" onPress={() => { if (!open && noViewers !== null) setAgain(n => n + 1); setOpen(!open); onTyping?.(!open); }} accessibilityLabel={sayWith($t('app.chat.screens.Parity.seen_by', "Seen by {x}"), viewers ? viewers.length : '')} style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><ChatIcon name="eye" size={18} color="#fff" /><Text style={{ color: '#fff', fontWeight: '700', flexShrink: 1 }}>{sayWith($t('app.chat.screens.Parity.seen_by', "Seen by {x}"), viewers ? viewers.length : '')}</Text></Pressable>
      {open && finder && viewers?.length ? <View style={{ backgroundColor: 'rgba(0,0,0,.8)', borderRadius: 16, padding: vsp(12), maxHeight: 340 }}><SeenList id={id} list={viewers} dark show={m => onSent?.(m)} /></View> : open ? <View style={{ backgroundColor: 'rgba(0,0,0,.7)', borderRadius: 16, padding: vsp(12), maxHeight: 260 }}>{(viewers ?? []).map(v => <Ev key={v.user?.id} motionKey="glow.viewers_list" kind="rise"><Text style={{ color: '#fff', fontWeight: '700', paddingVertical: vsp(4) }}>{v.user?.name} · {when(v.viewedAt)}</Text></Ev>)}{!viewers?.length ? <Text style={{ color: '#fff' }}>{viewers ? $t("app.chat.screens.Parity.no_views_yet", "No views yet") : noViewers !== null ? noViewers || $t("app.ux6.load_failed", "Couldn't load this. Try again.") : $t("app.components.UI.loading", "Loading")}</Text> : null}</View> : null}
    </View>);
  return (
    <View onLayout={size} style={{ position: 'absolute', left: 16, right: 16, bottom: lift ? lift + 10 : bottom, gap: 8 }}>
      <StoryComments id={id} tight={tight} onBusy={onTyping} />
      <BlinkActions id={id} mine={false} />
      {rich ? <BlinkReplyBar id={id} to={to} glow={glow} text={txt} onBusy={b => onTyping?.(b)} onSent={m => { setTxt(''); onSent?.(m); }} /> : null}
      <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
      <TextInput onFocus={() => onTyping?.(true)} onBlur={() => { if (!asking.current) onTyping?.(false); }} value={txt} onChangeText={setTxt} placeholder={$t("app.chat.screens.Parity.reply_privately", "Reply privately…")} placeholderTextColor="rgba(255,255,255,.7)" style={{ flex: 1, height: 44, paddingVertical: 0, borderRadius: 22, borderWidth: 1.5, borderColor: 'rgba(255,255,255,.7)', color: '#fff', paddingHorizontal: vsp(16), fontWeight: '700' }} accessibilityLabel={$t("app.chat.screens.Parity.reply_to_story", "Reply to Blink")} />
      {txt.trim() ? <Ev motionKey="glow.reply_bar" kind="pop"><Pressable accessibilityRole="button" onPress={() => { if (asking.current) return; asking.current = true; onTyping?.(true); mayGoPlain(dmWith(useChat.getState().convs, to), 'share').then(() => call<any>('POST', `/sparks/${id}/reply`, { text: txt.trim(), ...(glow ? { module: 'glow' } : {}) })).then(r => { setTxt(''); onSent?.(glow && r?.conv?.module === 'glow' ? $t("app.chat.screens.Parity.reply_sent", "Reply sent") : 'Reply sent to Hush'); }).catch(e => onSent?.(e.message)).finally(() => { asking.current = false; onTyping?.(false); }); }} accessibilityLabel={$t("app.chat.screens.Parity.send_reply", "Send reply")} style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="send" size={20} color="#0B1F24" /></Pressable></Ev> : null}
      </View>
    </View>);
}

/** App-wide: incoming calls open the call screen; keys + push register after sign-in. */
/** Admin-set names and limits for Moments (GET /moments/config); safe defaults offline or on older servers. */
const MC_DEFAULT = { labelHush: 'Quick Looks', labelGlow: 'Sparks', maxShowSec: 60, defaultShowSec: 10, replays: ['once', 'one', 'many'], manyMax: 5 };
let mcCache: typeof MC_DEFAULT | null = null;
export function useMomentsConfig() {
  const [c, setC] = useState(mcCache ?? MC_DEFAULT);
  useEffect(() => { if (!mcCache && online()) call<typeof MC_DEFAULT>('GET', '/moments/config').then(r => { mcCache = { ...MC_DEFAULT, ...r }; setC(mcCache); }).catch(() => {}); }, []);
  return c;
}

/** Redesign 19 Dec: signal bars drawn as shapes (the old text marks were missing from the phone's font). */
function QualityBars({ n, color }: { n: number; color: string }) {
  return <View accessible={false} style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 2 }}>{[0, 1, 2].map(i => <View key={i} style={{ width: 4, height: 6 + i * 4, borderRadius: 1, backgroundColor: i < n ? color : 'rgba(255,255,255,0.3)' }} />)}</View>;
}

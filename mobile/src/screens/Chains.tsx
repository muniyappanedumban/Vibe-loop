import { tapBack } from '../lib/rtl';
import { sayWith } from '../lib/sayWith';
import { useOneSound } from '../lib/oneSound';
import { vfs } from '../theme/tokens';
import { AllAnswers } from '../components/StoryMore';
import { StoryLine } from '../components/StoryLine';
import { ChainRing } from '../engines/ChainRing';
import { useSwitch } from '../lib/config';
import { t as $t } from '../lib/config'; import { reactionName } from '../lib/vibemoji';
import { liveSheet } from '../theme/liveSheet';
import { clipSource } from '../lib/showUrl';
import { FixedFooter, FooterHost } from '../components/UI';
import { OffNote } from '../components/OffNote';
// Signature screens: Blink Chain player, Watch-party, Personas editor.
import { lensOf } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { withVault } from '../components/VaultGate';
import { withParams } from '../components/RouteGuard';
import { AccessibilityInfo, Platform, View, Text, Pressable, StyleSheet } from 'react-native';
import { usePlayerCfg, usePlaying } from '../lib/playingNow';
import { videosFor } from '../lib/playing';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { C, S, T, R } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Row, Toggle, IconBtn, useToast, LoadState } from '../components/UI';
import { TourSpot } from '../components/Tour';
import { Icon } from '../components/Icon';
import { Media } from '../components/Lens';
import { VideoClip } from '../components/VideoClip';
import { KeptSpeaker, SpeakerBtn } from '../components/SpeakerBtn';
import { useFlickMuted } from '../lib/sound';
import { CanvasText } from '../components/CanvasText';
import { VibeMoji } from '../components/VibeMoji';
import { MoodAvatar } from '../components/Signature';
import { isVideoUrl } from '../lib/uploads';
import { mediaUri } from '../lib/mediaUri';
import { call, online } from '../lib/api';
import { useFeature } from '../lib/config';
import { useChat } from '../chat/useChat';
import { openRoute } from '../lib/guard';
import { useSession } from '../lib/api';
import { useLines } from '../lib/callLines';
import { clock, partyPos, partyTouch } from '../lib/partyClock';
import { DOUBLE_TAP_MS, isDoubleTap } from '../lib/doubleTap';
import { closePartyWindow, mayShrink, openPartyWindow } from '../lib/partyWindow';
import { PartyFaces, PartyHow, PartyPanel, PartyRaji, PartyTalk, usePartyWords, type PartyPerson } from './PartyParts';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { rtSend, onEvent, useRealtime } from '../lib/realtime';
import { ago } from '../lib/util';
import { Mo } from '../lib/motionKit';

// ---------- Blink Chain: frames from friends play back-to-back as one group story ----------
export const BlinkChain = withParams(BlinkChainScreen, ['id'], 'Story chain');
function BlinkChainScreen({ navigation, route }: any) {
  const ins = useSafeAreaInsets(); const [chain, setChain] = useState<{ rootId: string; open: boolean; frames: any[] } | null>(null); const [err, setErr] = useState('');
  const [i, setI] = useState(0); const [ran, setRan] = useState(false); const [pressed, setHeld] = useState(false); const allOn = useSwitch('storyAddYours'); const [grid, setGrid] = useState(true); const ring = useSwitch('chainFilm'), [paused, setPaused] = useState(false), held = pressed || (ring && paused);      // chainFilm (OFF): the chain as one film with a ring
  const read = () => { setErr(''); call<any>('GET', `/chains/${route?.params?.id}`).then(setChain).catch(e => setErr(e.message)); };
  useEffect(read, [route?.params?.id]);
  useEffect(() => { setRan(false); }, [i]);
  if (err || !chain) return <Screen><Header title={$t("app.screens.Chains.blink_chain", "Blink Chain")} /><LoadState loading={!err} err={err || null} onRetry={read} /></Screen>;
  if (allOn && grid) return <AllAnswers chain={chain} onPlay={n => { setI(n); setGrid(false); }} onAdd={() => navigation.navigate('NewPost', { mode: 'story', chainOf: chain.rootId })} />;
  const f = chain.frames[i]; const last = i === chain.frames.length - 1 && ran;
  return (
    <View style={{ flex: 1, backgroundColor: '#000' }}>
      <View style={StyleSheet.absoluteFill}>{isVideoUrl(f.mediaUrl) ? <VideoClip key={f.id} uri={mediaUri(f.mediaUrl)!} lens={lensOf(f)} city={f.place} h={2000} sound ownSpeaker={false} active={!held} /> : <Media uri={mediaUri(f.mediaUrl)} hue={f.hue} lens={lensOf(f)} city={f.place} h={2000} />}<CanvasText stickers={f.layers} base={30} play={!held} /></View>
      <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.next_blink", "Next Blink")} accessibilityActions={[{ name: 'previous', label: $t("app.screens.Social.previous_blink", "Previous Blink") }]} onAccessibilityAction={() => setI(Math.max(0, i - 1))} style={StyleSheet.absoluteFill} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} onLongPress={() => {}} delayLongPress={250}
        onPress={e => { tapBack((e.nativeEvent as any).locationX) ? setI(Math.max(0, i - 1)) : i < chain.frames.length - 1 ? setI(i + 1) : navigation.goBack(); }} />
      <View style={{ position: 'absolute', top: ins.top + 8, left: 12, right: 12 }} pointerEvents="box-none">
        <View style={{ flexDirection: 'row', gap: 3 }}>{chain.frames.map((_, j) => <View key={j} style={st.progBg}>{j === i ? <StoryLine id={i} runs={!held} part={() => 0.02} onEnd={() => (i < chain.frames.length - 1 ? setI(i + 1) : setRan(true))} full={last} style={st.progFg} /> : j < i ? <View style={[st.progFg, { width: '100%' }]} /> : null}</View>)}</View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 12 }}>
          <MoodAvatar userId={f.user?.id} name={f.user?.name ?? 'You'} hue={f.user?.hue} size={36} uri={f.user?.avatar} />
          <View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700' }} numberOfLines={1}>{f.by === 'me' ? 'You' : f.user?.name}</Text>
            <Text style={{ color: 'rgba(255,255,255,.7)', fontSize: vfs(12), fontWeight: '700' }}>{$t("app.screens.Chains.blink_chain_frame", "Blink Chain · frame")} {sayWith($t('app.screens.Chains.of', "{y} of {x}"), chain.frames.length, i + 1)} · {ago(f.at)}</Text></View>
          <IconBtn dark name="close" label={$t("app.screens.Chains.close", "Close")} size={38} onPress={() => navigation.goBack()} />
        </View>
      </View>
      {isVideoUrl(f.mediaUrl) ? <KeptSpeaker style={{ position: 'absolute', right: 9, top: ins.top + 72 }} /> : null}
      <View style={st.center} pointerEvents="none"><Text style={st.text}>{f.text}</Text></View>
      {chain.open || ring ? <View style={[st.bottom, { bottom: ins.bottom + 24 }, ring ? { gap: S.md } : null]}>
        {ring ? <ChainRing frames={chain.frames} at={i} playing={!paused} ended={last} onPlay={() => { if (last) { setPaused(false); if (i) setI(0); else setRan(false); } else setPaused(x => !x); }} onJump={n => { setPaused(false); setRan(false); setI(n); }} /> : null}
        {chain.open ? <Btn title={last ? 'Add your frame to the chain' : 'Add your frame'} icon="plus" onPress={() => navigation.navigate('NewPost', { mode: 'story', chainOf: chain.rootId })} /> : null}
      </View> : null}
    </View>
  );
}

// ---------- Watch-party: a Flick played in sync for everyone in a Hush chat ----------
const PARTY_MOJI = [7, 42, 118, 203, 311];
export const WatchParty = withVault('WatchParty', withParams(WatchPartyScreen, ['convId'], 'Watch party'));
function WatchPartyScreen({ navigation, route }: any) {
  const convId: string = route?.params?.convId; const startPost: string | undefined = route?.params?.postId;
  const party = offered(PARTY_MOJI.map(id => ({ id })), useHiddenMoji()).map(m => m.id); const on = useFeature('watchParty'); const hostTools = useFeature('partyHost'); const joinOn = useFeature('partyJoin'), inviteOn = useFeature('partyInvite'), rajiOn = useFeature('partyRaji'); const [panel, setPanel] = useState(false); const talkOn = useFeature('partyTalk'); const me = useSession(x => x.activeId); const rajiA = useFeature('raji01'), rajiB = useFeature('rji'); const [sugg, setSugg] = useState<{ postId: string; title: string; why: string }[] | null>(null); const [how, setHow] = useState(false); const [raji, setRaji] = useState(false); const says = usePartyWords(convId, on && talkOn); const [people, setPeople] = useState<PartyPerson[]>([]); const groupOn = useFeature('groupCalls'); const pv = useFeature('partyVoice'); const callsOk = useFeature('calls'); const voiceOn = pv && callsOk; const conv = useChat(x => x.convs.find(v => v.id === convId)); const [state, setState] = useState<any>(null); const [bursts, setBursts] = useState<{ k: number; moji: number }[]>([]); const { toast, show } = useToast();
  const playerRef = useRef<any>(null); const ins = useSafeAreaInsets(); const [refused, setRefused] = useState(false); const [read, setRead] = useState<true | string | null>(null), again = useRef(() => {}), had = useRef(false);      // read: the server answered (true) or why not
  useEffect(() => {
    if (!on) return;
    const ended = () => { show($t('app.screens.Chains.host_ended', 'The host ended the watch-party')); setTimeout(() => navigation.goBack(), 900); };
    const ask = () => { setRead(null); call<any>('GET', `/conv/${convId}/party`).then(s => { setRead(true); if (s) { had.current = true; setState(s); } else if (had.current) ended(); else if (startPost) rtSend({ type: 'party.start', convId, postId: startPost }); }).catch(e => setRead(e.message)); }; ask(); again.current = ask;
    const offs = [
      onEvent('party.state', e => e.convId === convId && setState(e.state)), onEvent('party.start', e => e.convId === convId && setState(e.state)),
      onEvent('party.sync', e => { if (e.convId !== convId) return; setState(e.state); playerRef.current?.apply?.(e.state); }),
      onEvent('party.react', e => e.convId === convId && burst(e.moji)), onEvent('party.end', e => { if (e.convId === convId) ended(); }),
      onEvent('error', e => { if (!String(e.ref ?? '').startsWith('party.')) return; if (e.ref === 'party.start') setRefused(true); show(e.message, 'err'); }),
      onEvent('party.waiting', e => e.convId === convId && show($t('app.screens.Chains.someone_waiting', 'Someone is asking to join'))), onEvent('party.admitted', e => e.convId === convId && setState(e.state)),
      onEvent('party.removed', e => { if (e.convId === convId) navigation.goBack(); }),
    ];
    return () => offs.forEach(f => f());
  }, [convId, on]);
  // The connection came back (the phone was away or the line dropped): ask the party's state again, so an ended party says so instead of waiting for the next tap.
  const live = useRealtime(s => s.status === 'live'), wasLive = useRef(false);
  useEffect(() => { if (!on || !live) return; if (wasLive.current) again.current(); wasLive.current = true; }, [live, on]);
  useEffect(() => { if (!on || !state?.host) return; let live = true; call<any>('GET', `/conv/${convId}/party/people`).then(r => { if (live) setPeople(r.people ?? []); }).catch(() => {}); return () => { live = false; }; }, [convId, on, state?.host, (state?.guests ?? []).join(), (state?.muted ?? []).join()]);
  const host = !!me && state?.host === me; const guest = !!me && (state?.guests ?? []).includes(me); const steer = !hostTools || host || !!state?.open; const faces = joinOn || inviteOn || talkOn;
  const talk = (media: 'audio' | 'video') => { setHow(false); if (!conv) return; conv.group ? navigation.navigate('GroupCall', { convId, media, title: conv.title }) : navigation.navigate('Call', { peer: conv.members[0], media }); };
  const canTalk = voiceOn && !!conv && (conv.group ? groupOn : !!conv.members?.[0]);
  const windowOn = useFeature('partyWindow'); const [away, setAway] = useState(false); const shrinks = mayShrink({ on: windowOn, locked: conv ? !!conv.locked : !guest, video: state?.mediaUrl });
  useEffect(() => { const back = () => { closePartyWindow(); setAway(false); }; back(); return navigation.addListener('focus', back); }, [navigation]);      // here again: the video is on this page, not in the small window
  const shrink = () => { if (!shrinks) return; setAway(true); openPartyWindow(convId, me ?? '', state, stamp.current); };
  const react = (m: number) => { burst(m); rtSend({ type: 'party.react', convId, moji: m }); };
  const burst = (moji: number) => { const k = Date.now() + Math.random(); setBursts(b => [...b.slice(-6), { k, moji }]); setTimeout(() => setBursts(b => b.filter(x => x.k !== k)), 1600); };
  const stamp = useRef(Date.now()); useEffect(() => { stamp.current = Date.now(); }, [state]);
  const sync = (playing: boolean, pos: number) => { setState((s: any) => (s ? { ...s, playing, pos } : s)); rtSend({ type: 'party.sync', convId, playing, pos }); };
  if (!on) return <Screen><Header title={$t("app.screens.Chains.watch_party", "Watch-party")} /><OffNote text={$t("app.screens.Chains.watch_party_is_switched_off", "Watch-party is switched off.")} of={['watchParty']} /></Screen>;
  return (
    <><Screen bottom={40}>
      <TourSpot id="party.watch"><Header title={$t('app.screens.PartyJoin.title', 'Party')} sub={state?.title ?? (startPost && !refused ? $t('app.screens.Chains.starting', 'Starting…') : $t('app.screens.PartyJoin.sub', 'Watch together at the same moment'))}
        right={state && guest ? <Btn small kind="danger" title={$t('app.screens.PartyParts.leave', 'Leave')} onPress={() => call('POST', `/conv/${convId}/party/leave`).then(() => navigation.goBack()).catch((e: any) => show(e.message, 'err'))} /> : state && (host || !hostTools) ? <Btn small kind="danger" title={$t("app.screens.Chains.end", "End")} onPress={() => rtSend({ type: 'party.end', convId })} /> : undefined} /></TourSpot>
      {conv ? <Text style={[T.small, { marginBottom: S.sm }]} numberOfLines={2}>{$t('app.screens.Chains.with_who', 'With {name}').replace('{name}', conv.title)}{state?.guests?.length ? ` + ${state.guests.length}` : ''}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>
        {state && (joinOn || inviteOn) ? <Btn small kind={panel ? 'prism' : 'ghost'} icon="users" title={$t('app.screens.Chains.people', 'People')} onPress={() => setPanel(!panel)} /> : null}
        {canTalk ? <Btn small kind={how ? 'prism' : 'ghost'} icon="mic" title={$t('app.screens.Chains.talk', 'Talk')} onPress={() => setHow(!how)} /> : null}
        {conv ? <Btn small kind="ghost" icon="comment" title={$t('app.screens.Chains.chat', 'Chat')} onPress={() => { shrink(); navigation.navigate('ChatRoom', { id: convId }); }} /> : null}
        {shrinks ? <Btn small kind="ghost" icon="layers" title={$t('app.screens.Chains.small_window', 'Small window')} onPress={() => { shrink(); if (navigation.canGoBack()) navigation.goBack(); else openRoute('Main'); }} /> : null}
        {rajiOn ? <Btn small kind="ghost" icon="spark" title={$t('app.screens.Chains.raji', 'RAJI')} onPress={() => setRaji(!raji)} /> : null}
        {hostTools && host && state?.next?.length ? <Btn small kind="ghost" icon="play" title={$t('app.screens.Chains.up_next', 'Play next')} onPress={() => rtSend({ type: 'party.start', convId, postId: state.next[0] })} /> : null}
        {hostTools && host && rajiA && rajiB ? <Btn small kind="ghost" icon="spark" title={$t('app.screens.Chains.raji_next', 'RAJI: what next?')} onPress={() => call<any>('GET', `/raji/party/${convId}/suggest`).then(r => { setSugg(r.items); if (!r.items.length) show(r.say); }).catch((e: any) => show(e?.message ?? 'Not now', 'err'))} /> : null}
      </View>
      {raji && rajiOn ? <PartyRaji state={state} since={stamp} people={people} says={says} me={me} talk={talkOn} go={r => navigation.navigate(r)} /> : null}
      {how ? <PartyHow pick={talk} close={() => setHow(false)} /> : null}
      {sugg?.length ? <Card style={{ marginBottom: S.md }}>{sugg.map(x => <Row key={x.postId} icon="play" title={x.title} sub={x.why} right={<Btn small kind="ghost" title={$t('app.screens.Chains.add_next', 'Add')} onPress={() => { if (!rtSend({ type: 'party.next', convId, postId: x.postId })) return show($t('app.CallExtras.not_sent', 'Not sent. Try again in a moment.'), 'err'); setSugg(v => (v ?? []).filter(y => y.postId !== x.postId)); show($t('app.screens.Chains.raji_added', 'Added to Up next')); }} />} />)}</Card> : null}
      {panel && state ? <PartyPanel convId={convId} state={state} me={me} hostTools={hostTools} people={people} join={joinOn} invite={inviteOn} show={show} /> : null}
      {state?.mediaUrl ? <View>{away ? null : <SyncedVideo key={state.mediaUrl} ref={playerRef} uri={mediaUri(state.mediaUrl)!} initial={{ ...state, pos: partyPos({ pos: state.pos ?? 0, playing: !!state.playing, at: stamp.current }, Date.now()) }} onUser={sync} steer={steer} compact={talkOn} onHeart={() => party[0] && react(party[0])} />}
        <View pointerEvents="none" style={StyleSheet.absoluteFill}>{bursts.map((b, n) => <View key={b.k} style={{ position: 'absolute', right: 24 + (n % 3) * 26, bottom: 90 + n * 40 }}><VibeMoji id={b.moji} size={44} /></View>)}</View></View>
        : !state && (read !== true || (!!startPost && !refused)) ? <LoadState loading={read === null || read === true} err={typeof read === 'string' ? read : null} onRetry={() => again.current()} />
        : <Card><Text style={T.h3}>{$t('app.screens.Chains.no_video', 'No video yet')}</Text><Text style={[T.small, { marginVertical: S.sm }]}>{$t('app.screens.Chains.no_video_note', 'Open Videos, find one you like and tap Party on it.')}</Text>
          <Btn icon="play" title={$t('app.screens.Chains.choose_video', 'Choose a video')} onPress={() => openRoute('Motion')} /></Card>}
      {state ? <View style={{ flexDirection: 'row', justifyContent: 'space-around', marginTop: S.md }}>
        {party.map(m => <Pressable accessibilityRole="button" key={m} onPress={() => react(m)} accessibilityLabel={`${$t('app.chat.SendFx.react', 'React')} ${reactionName(m)}`}><VibeMoji id={m} size={40} /></Pressable>)}
      </View> : null}
      {state && faces ? <PartyFaces people={people} onPress={() => setPanel(true)} /> : null}
      {state && talkOn ? <PartyTalk convId={convId} me={me} muted={!!me && (state.muted ?? []).includes(me)} says={says} /> : null}
    </Screen>{toast}</>
  );
}

/** Video whose play/pause/seek are mirrored to the party. The server sends the position as it is now; between messages this phone checks itself every 2 seconds. */
export const SyncedVideo = React.forwardRef(function SyncedVideo({ uri, initial, onUser, steer, compact, onHeart, small, muted }: { small?: boolean; muted?: boolean; uri: string; initial: any; onUser: (playing: boolean, pos: number) => void; steer: boolean; compact: boolean; onHeart: () => void }, ref) {
  const { useVideoPlayer, VideoView } = require('expo-video');
  const base = useRef({ pos: initial?.pos ?? 0, playing: !!initial?.playing, at: Date.now() }); const [look, setLook] = useState({ playing: !!initial?.playing, pos: initial?.pos ?? 0, ok: true });
  const player = useVideoPlayer(clipSource(uri), (p: any) => { p.loop = false; p.currentTime = initial?.pos ?? 0; if (initial?.playing) p.play(); }); useOneSound(player);   // one sound app-wide, stops behind other screens
  const talking = useLines(s => s.lines.length > 0); const tap = useRef(0);
  useEffect(() => { try { player.volume = talking ? 0.35 : 1; } catch {} }, [talking, player]);      // the video goes quieter while people talk
  const [kept, setKept] = useFlickMuted(); const quiet = small ? !!muted : kept; useEffect(() => { try { player.muted = quiet; } catch {} }, [quiet, player]);      // the same choice on the page and in the small window
  const follow = () => {
    const want = partyPos(base.current, Date.now(), player.duration); const drift = Math.abs((player.currentTime ?? 0) - want);
    if (drift > 1.2) player.currentTime = want;  // only jump when we're noticeably out of sync
    const over = !!player.duration && want >= player.duration - 0.3;
    if (base.current.playing && !player.playing && !over) player.play(); if (!base.current.playing && player.playing) player.pause();
    setLook({ playing: base.current.playing, pos: want, ok: drift <= 1.2 });
  };
  React.useImperativeHandle(ref, () => ({ apply: (s: any) => { base.current = { pos: s.pos ?? 0, playing: !!s.playing, at: Date.now() }; follow(); } }), [player]);
  useEffect(() => { const i = setInterval(() => { try { follow(); } catch {} }, 2000); return () => clearInterval(i); }, [player]);
  const mine = (playing: boolean, pos: number) => { base.current = { pos, playing, at: Date.now() }; player.currentTime = pos; playing ? player.play() : player.pause(); setLook({ playing, pos, ok: true }); onUser(playing, pos); };
  const toggle = () => mine(!base.current.playing, player.currentTime ?? 0);
  const jump = (d: number) => mine(base.current.playing, Math.max(0, (player.currentTime ?? 0) + d));
  // The same touches as on the Videos page, under the same switches (owner, 17 Dec): the details go by themselves, one tap brings them back, two taps pause, one tap plays again.
  // Who may not steer the party never pauses it: for them two taps still send a heart.
  const own = videosFor(usePlayerCfg(), usePlaying(x => x.prefs)); const [reader, setReader] = useState(false); const hides = own.clean && !reader && !small; const [bars, setBars] = useState(true); const wait = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (wait.current) clearTimeout(wait.current); }, []);
  useEffect(() => {
    if (Platform.OS === 'web') { const key = () => setBars(true); window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key); }      // as in Videos: any key shows the buttons
    AccessibilityInfo.isScreenReaderEnabled().then(setReader).catch(() => {}); const sub = AccessibilityInfo.addEventListener('screenReaderChanged', setReader); return () => sub?.remove?.(); }, []);
  useEffect(() => { if (!hides || !bars || !look.playing) return; const h = setTimeout(() => setBars(false), own.ms); return () => clearTimeout(h); }, [hides, bars, look.playing, look.ok, own.ms]);
  useEffect(() => { if (!look.playing) setBars(true); }, [look.playing]);
  const shown = !hides || bars || !look.playing;
  const touch = () => {
    const n = Date.now(); if (wait.current) { clearTimeout(wait.current); wait.current = null; }
    const what = partyTouch({ twice: isDoubleTap(n, tap.current), playing: base.current.playing, steer, hides, tapPause: own.tapPause }); tap.current = isDoubleTap(n, tap.current) ? 0 : n;
    const run = () => { if (what === 'flip') { toggle(); setBars(true); } else if (what === 'heart') onHeart(); else if (what === 'bars') setBars(b => !b); };
    if (tap.current) wait.current = setTimeout(run, DOUBLE_TAP_MS); else run();
  };
  if (small) return <VideoView player={player} pointerEvents="none" style={{ flex: 1 }} contentFit="cover" nativeControls={false} />;
  return (
    <View>
      <Pressable accessibilityRole="button" onPress={touch} accessibilityLabel={own.tapPause && steer ? $t('app.screens.Chains.double_tap_pause', 'Double tap the video to pause it for everyone') : $t('app.screens.Chains.double_tap', 'Double tap the video to react')} style={{ backgroundColor: '#000', borderRadius: R.lg, overflow: 'hidden' }}><VideoView player={player} pointerEvents="none" style={{ width: '100%', height: compact ? 300 : 400 }} contentFit="contain" nativeControls={false} />
        {shown ? <View pointerEvents="none" style={{ position: 'absolute', left: S.sm, top: S.sm, backgroundColor: 'rgba(0,0,0,.6)', borderRadius: R.sm, paddingHorizontal: S.sm, paddingVertical: S.xs }}><Text style={{ color: '#fff', fontSize: vfs(12), fontWeight: '700' }}>{`${look.ok ? $t('app.screens.Chains.in_step', 'In step') : $t('app.screens.Chains.catching_up', 'Catching up')} · ${clock(look.pos)}`}</Text></View> : null}</Pressable><SpeakerBtn muted={quiet} onPress={() => setKept(!quiet)} style={{ position: 'absolute', right: 4, top: 4 }} />
      {steer ? hides && !shown ? null : <View style={hides ? { position: 'absolute', left: 0, right: 0, bottom: 14, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 18 } : { flexDirection: 'row', justifyContent: 'center', gap: 18, marginTop: 12 }} pointerEvents="box-none">
        <IconBtn dark={hides} name="undo" label={$t("app.screens.Chains.back_10_seconds", "Back 10 seconds")} onPress={() => { setBars(true); jump(-10); }} />
        <IconBtn dark={hides} name={look.playing ? 'pause' : 'play'} label={$t("app.screens.Chains.play_or_pause_for_everyone", "Play or pause for everyone")} size={56} onPress={toggle} />
        <IconBtn dark={hides} name="redo" label={$t("app.screens.Chains.forward_10_seconds", "Forward 10 seconds")} onPress={() => { setBars(true); jump(10); }} />
      </View> : <Text style={[T.small, { textAlign: 'center', marginTop: S.sm }]}>{$t('app.screens.Chains.host_steers', 'The host plays and pauses the video')}</Text>}
    </View>
  );
});

// ---------- Personas: one account, three faces ----------
export function Personas({ navigation }: any) {
  const on = useFeature('personas'); const [d, setD] = useState<any>(null); const { toast, show } = useToast();
  const [no, setNo] = useState<string | null>(null); const [closeOn, setCloseOn] = useState(false); const [workOn, setWorkOn] = useState(false);
  const load = () => { setNo(null); if (on && online()) call<any>('GET', '/me/personas').then(r => { setD(r); setCloseOn(!!r.close); setWorkOn(!!r.work); }).catch(e => setNo(e?.message || 'Could not load')); }; useEffect(load, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.Chains.personas", "Personas")} /><OffNote text={$t("app.screens.Chains.personas_are_switched_off", "Personas are switched off.")} of={['personas']} /></Screen>;
  if (!d) return <Screen><Header title={$t("app.screens.Chains.personas", "Personas")} />{no ? <LoadState err={no} onRetry={load} /> : <Text style={T.small}>{online() ? 'Loading…' : 'Go online to edit your Personas.'}</Text>}</Screen>;
  const face = (k: 'close' | 'work') => d[k] ?? { name: '', bio: '' };
  const set = (k: 'close' | 'work', patch: any) => setD({ ...d, [k]: { ...face(k), ...patch } });
  const save = () => call<any>('PUT', '/me/personas', { close: closeOn && face('close').name.trim() ? face('close') : null, work: workOn && face('work').name.trim() ? face('work') : null, workIds: d.workIds })
    .then(r => { setD(r); show($t('app.screens.Chains.personas_saved', 'Personas saved')); }).catch(e => show(e.message, 'err'));
  return (
    <FooterHost><Screen>
      <Header title={$t("app.screens.Chains.personas", "Personas")} sub={$t("app.screens.Chains.one_account_the_right_face_for_each_audi", "One account · the right face for each audience")} />
      <Card style={{ marginBottom: S.md }}><Row icon="globe" title={$t("app.screens.Chains.public_face", "Public face")} sub={`${d.public.name} · everyone else sees this (edit it in Edit profile)`} /></Card>
      {(['close', 'work'] as const).map(k => (
        <Card key={k} style={{ marginBottom: S.md }}>
          <Row icon={k === 'close' ? 'heart' : 'shop'} tint={k === 'close' ? C.pink : C.violet} title={k === 'close' ? 'Inner Circle face' : 'Work face'}
            sub={k === 'close' ? 'Only your Inner Circle sees this name and bio' : `People on your work list (${d.workIds.length}) see this`}
            right={<Toggle value={k === 'close' ? closeOn : workOn} onChange={v => (k === 'close' ? setCloseOn(v) : setWorkOn(v))} label={`${k} face`} />} />
          {(k === 'close' ? closeOn : workOn) ? <Mo motionKey="glow.r72_glow_extras_persona_card_swap" now><Field label={$t("app.screens.Chains.name", "Name")} value={face(k).name} onChangeText={v => set(k, { name: v })} maxLength={60} placeholder={k === 'close' ? 'e.g. Riyu' : 'e.g. Riya K. · Creator'} />
            <Field label={$t("app.screens.Chains.bio", "Bio")} value={face(k).bio} onChangeText={v => set(k, { bio: v })} maxLength={300} multiline /></Mo> : null}
        </Card>))}
      <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.Chains.add_people_to_your_work_list_from_their_", "Add people to your work list from their profile (“Show my work face”).")}</Text>
    </Screen><FixedFooter><Btn style={{ flex: 1 }} title={$t("app.screens.Chains.save_personas", "Save Personas")} icon="check" onPress={save} /></FixedFooter>{toast}</FooterHost>
  );
}

const st = liveSheet(() => StyleSheet.create({
  progBg: { flex: 1, height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.35)', overflow: 'hidden' }, progFg: { height: 3, backgroundColor: '#fff' },
  center: { position: 'absolute', top: '32%', left: 24, right: 24, alignItems: 'center' }, text: { color: '#fff', fontSize: vfs(28), fontWeight: '700', textAlign: 'center', letterSpacing: -0.8 },
  bottom: { position: 'absolute', left: 20, right: 20 },
}));

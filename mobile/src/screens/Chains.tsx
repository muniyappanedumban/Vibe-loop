import { AllAnswers } from '../components/StoryMore';
import { useSwitch } from '../lib/config';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { clipSource } from '../lib/showUrl';
import { FixedFooter, FooterHost } from '../components/UI';
// Signature screens: Blink Chain player, Watch-party, Personas editor.
import { lensOf } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { withVault } from '../components/VaultGate';
import { withParams } from '../components/RouteGuard';
import { View, Text, Pressable, Share, StyleSheet } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { C, S, T, R } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Row, Toggle, IconBtn, useToast, LoadState } from '../components/UI';
import { Icon } from '../components/Icon';
import { Media } from '../components/Lens';
import { VideoClip } from '../components/VideoClip';
import { CanvasText } from '../components/CanvasText';
import { VibeMoji } from '../components/VibeMoji';
import { MoodAvatar } from '../components/Signature';
import { isVideoUrl } from '../lib/uploads';
import { mediaUri } from './Studio';
import { call, online } from '../lib/api';
import { useFeature } from '../lib/config';
import { useChat } from '../chat/useChat';
import { openRoute } from '../lib/guard';
import { PhoneField, storedPhone } from '../components/PhoneField';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { rtSend, onEvent } from '../lib/realtime';
import { ago } from '../lib/util';
import { Mo } from '../lib/motionKit';

// ---------- Blink Chain: frames from friends play back-to-back as one group story ----------
export const BlinkChain = withParams(BlinkChainScreen, ['id'], 'Story chain');
function BlinkChainScreen({ navigation, route }: any) {
  const ins = useSafeAreaInsets(); const [chain, setChain] = useState<{ rootId: string; open: boolean; frames: any[] } | null>(null); const [err, setErr] = useState('');
  const [i, setI] = useState(0); const [prog, setProg] = useState(0); const [held, setHeld] = useState(false); const allOn = useSwitch('storyAddYours'); const [grid, setGrid] = useState(true);
  useEffect(() => { call<any>('GET', `/chains/${route?.params?.id}`).then(setChain).catch(e => setErr(e.message)); }, [route?.params?.id]);
  useEffect(() => { setProg(0); }, [i]);
  useEffect(() => { if (!chain || held || (allOn && grid)) return; const t = setInterval(() => setProg(p => p + 0.02), 100); return () => clearInterval(t); }, [chain, i, held]);
  useEffect(() => { if (prog >= 1 && chain) (i < chain.frames.length - 1 ? setI(i + 1) : setProg(1)); }, [prog]);
  if (err || !chain) return <Screen><Header title={$t("app.screens.Chains.blink_chain", "Blink Chain")} /><Text style={T.small}>{err || 'Loading…'}</Text></Screen>;
  if (allOn && grid) return <AllAnswers chain={chain} onPlay={n => { setI(n); setGrid(false); }} onAdd={() => navigation.navigate('NewPost', { mode: 'story', chainOf: chain.rootId })} />;
  const f = chain.frames[i]; const last = i === chain.frames.length - 1 && prog >= 1;
  return (
    <View style={{ flex: 1, backgroundColor: '#000' }}>
      <View style={StyleSheet.absoluteFill}>{isVideoUrl(f.mediaUrl) ? <VideoClip key={f.id} uri={mediaUri(f.mediaUrl)!} lens={lensOf(f)} city={f.place} h={2000} /> : <Media uri={mediaUri(f.mediaUrl)} hue={f.hue} lens={lensOf(f)} city={f.place} h={2000} />}<CanvasText stickers={f.layers} base={30} play={!held} /></View>
      <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Social.next_blink", "Next Blink")} accessibilityActions={[{ name: 'previous', label: $t("app.screens.Social.previous_blink", "Previous Blink") }]} onAccessibilityAction={() => setI(Math.max(0, i - 1))} style={StyleSheet.absoluteFill} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} onLongPress={() => {}} delayLongPress={250}
        onPress={e => { const x = (e.nativeEvent as any).locationX ?? 300; x < 120 ? setI(Math.max(0, i - 1)) : i < chain.frames.length - 1 ? setI(i + 1) : navigation.goBack(); }} />
      <View style={{ position: 'absolute', top: ins.top + 8, left: 12, right: 12 }} pointerEvents="box-none">
        <View style={{ flexDirection: 'row', gap: 3 }}>{chain.frames.map((_, j) => <View key={j} style={st.progBg}><View style={[st.progFg, { width: `${j < i ? 100 : j === i ? Math.min(100, prog * 100) : 0}%` }]} /></View>)}</View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 12 }}>
          <MoodAvatar userId={f.user?.id} name={f.user?.name ?? 'You'} hue={f.user?.hue} size={36} uri={f.user?.avatar} />
          <View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700' }} numberOfLines={1}>{f.by === 'me' ? 'You' : f.user?.name}</Text>
            <Text style={{ color: 'rgba(255,255,255,.7)', fontSize: 12, fontWeight: '700' }}>{$t("app.screens.Chains.blink_chain_frame", "Blink Chain · frame")} {i + 1} {$t("app.screens.Chains.of", "of")} {chain.frames.length} · {ago(f.at)}</Text></View>
          <IconBtn dark name="close" label={$t("app.screens.Chains.close", "Close")} size={38} onPress={() => navigation.goBack()} />
        </View>
      </View>
      <View style={st.center} pointerEvents="none"><Text style={st.text}>{f.text}</Text></View>
      {chain.open ? <View style={[st.bottom, { bottom: ins.bottom + 24 }]}>
        <Btn title={last ? 'Add your frame to the chain' : 'Add your frame'} icon="plus" onPress={() => navigation.navigate('NewPost', { mode: 'story', chainOf: chain.rootId })} />
      </View> : null}
    </View>
  );
}

// ---------- Watch-party: a Flick played in sync for everyone in a Hush chat ----------
const PARTY_MOJI = [7, 42, 118, 203, 311];
export const WatchParty = withVault('WatchParty', withParams(WatchPartyScreen, ['convId'], 'Watch party'));
function WatchPartyScreen({ navigation, route }: any) {
  const convId: string = route?.params?.convId; const startPost: string | undefined = route?.params?.postId;
  const party = offered(PARTY_MOJI.map(id => ({ id })), useHiddenMoji()).map(m => m.id); const on = useFeature('watchParty'); const hostTools = useFeature('partyHost'); const joinOn = useFeature('partyJoin'), inviteOn = useFeature('partyInvite'), rajiOn = useFeature('partyRaji'); const [panel, setPanel] = useState(false); const rajiA = useFeature('raji01'), rajiB = useFeature('rji'); const [sugg, setSugg] = useState<{ postId: string; title: string; why: string }[] | null>(null); const pv = useFeature('partyVoice'); const callsOk = useFeature('calls'); const voiceOn = pv && callsOk; const conv = useChat(x => x.convs.find(v => v.id === convId)); const [state, setState] = useState<any>(null); const [bursts, setBursts] = useState<{ k: number; moji: number }[]>([]); const { toast, show } = useToast();
  const playerRef = useRef<any>(null); const ins = useSafeAreaInsets();
  useEffect(() => {
    if (!on) return;
    call<any>('GET', `/conv/${convId}/party`).then(s => { if (s) setState(s); else if (startPost) rtSend({ type: 'party.start', convId, postId: startPost }); }).catch(e => show(e.message, 'err'));
    const offs = [
      onEvent('party.state', e => e.convId === convId && setState(e.state)), onEvent('party.start', e => e.convId === convId && setState(e.state)),
      onEvent('party.sync', e => { if (e.convId !== convId) return; setState(e.state); playerRef.current?.apply?.(e.state); }),
      onEvent('party.react', e => e.convId === convId && burst(e.moji)), onEvent('party.end', e => { if (e.convId === convId) { show('The host ended the watch-party'); setTimeout(() => navigation.goBack(), 900); } }),
      onEvent('error', e => String(e.ref ?? '').startsWith('party.') && show(e.message, 'err')),
      onEvent('party.waiting', e => e.convId === convId && show($t('app.screens.Chains.someone_waiting', 'Someone is asking to join'))), onEvent('party.admitted', e => e.convId === convId && setState(e.state)),
      onEvent('party.removed', e => { if (e.convId === convId) navigation.goBack(); }),
    ];
    return () => offs.forEach(f => f());
  }, [convId, on]);
  const burst = (moji: number) => { const k = Date.now() + Math.random(); setBursts(b => [...b.slice(-6), { k, moji }]); setTimeout(() => setBursts(b => b.filter(x => x.k !== k)), 1600); };
  const sync = (playing: boolean, pos: number) => rtSend({ type: 'party.sync', convId, playing, pos });
  if (!on) return <Screen><Header title={$t("app.screens.Chains.watch_party", "Watch-party")} /><Text style={T.small}>{$t("app.screens.Chains.watch_party_is_switched_off", "Watch-party is switched off.")}</Text></Screen>;
  return (
    <><Screen bottom={40}>
      <Header title={$t('app.screens.PartyJoin.title', 'Party')} sub={state?.title ?? (startPost ? $t('app.screens.Chains.starting', 'Starting…') : $t('app.screens.PartyJoin.sub', 'Watch together at the same moment'))}
        right={state ? <Btn small kind="danger" title={$t("app.screens.Chains.end", "End")} onPress={() => rtSend({ type: 'party.end', convId })} /> : undefined} />
      {conv ? <Text style={[T.small, { marginBottom: S.sm }]} numberOfLines={2}>{$t('app.screens.Chains.with_who', 'With {name}').replace('{name}', conv.title)}{state?.guests?.length ? ` + ${state.guests.length}` : ''}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>
        {state && (joinOn || inviteOn) ? <Btn small kind={panel ? 'prism' : 'ghost'} icon="users" title={$t('app.screens.Chains.people', 'People')} onPress={() => setPanel(!panel)} /> : null}
        {voiceOn && conv && !conv.group && conv.members?.[0] ? <Btn small kind="ghost" icon="mic" title={$t('app.screens.Chains.talk', 'Talk')} onPress={() => navigation.navigate('Call', { peer: conv.members[0], media: 'audio' })} /> : null}
        {conv ? <Btn small kind="ghost" icon="comment" title={$t('app.screens.Chains.chat', 'Chat')} onPress={() => navigation.navigate('ChatRoom', { id: convId })} /> : null}
        {rajiOn ? <Btn small kind="ghost" icon="spark" title={$t('app.screens.Chains.raji', 'RAJI')} onPress={() => navigation.navigate('RajiAsk')} /> : null}
        {hostTools && state?.next?.length ? <Btn small kind="ghost" icon="play" title={$t('app.screens.Chains.up_next', 'Play next')} onPress={() => rtSend({ type: 'party.start', convId, postId: state.next[0] })} /> : null}
        {hostTools && rajiA && rajiB && state ? <Btn small kind="ghost" icon="spark" title={$t('app.screens.Chains.raji_next', 'RAJI: what next?')} onPress={() => call<any>('GET', `/raji/party/${convId}/suggest`).then(r => { setSugg(r.items); if (!r.items.length) show(r.say); }).catch((e: any) => show(e?.message ?? 'Not now'))} /> : null}
      </View>
      {sugg && sugg.length ? <View style={{ marginBottom: S.sm, gap: 6 }}>{sugg.map(x => <Pressable key={x.postId} accessibilityRole="button" onPress={() => { rtSend({ type: 'party.next', convId, postId: x.postId }); setSugg(v => (v ?? []).filter(y => y.postId !== x.postId)); show($t('app.screens.Chains.raji_added', 'Added to Up next')); }} style={{ backgroundColor: 'rgba(124,92,255,.85)', borderRadius: 14, padding: 10 }}><Text style={{ color: '#fff', fontWeight: '700' }} numberOfLines={1}>{x.title}</Text><Text style={{ color: 'rgba(255,255,255,.8)', fontSize: 12 }}>{x.why}</Text></Pressable>)}</View> : null}
      {panel && state ? <PartyPanel convId={convId} host={state.host} locked={!!state.locked} join={joinOn} invite={inviteOn} show={show} /> : null}
      {state?.mediaUrl ? <View><SyncedVideo key={state.mediaUrl} ref={playerRef} uri={mediaUri(state.mediaUrl)!} initial={state} onUser={sync} />
        <View pointerEvents="none" style={StyleSheet.absoluteFill}>{bursts.map((b, n) => <View key={b.k} style={{ position: 'absolute', right: 24 + (n % 3) * 26, bottom: 90 + n * 40 }}><VibeMoji id={b.moji} size={44} /></View>)}</View></View>
        : <Card><Text style={T.h3}>{$t('app.screens.Chains.no_video', 'No video yet')}</Text><Text style={[T.small, { marginVertical: S.sm }]}>{$t('app.screens.Chains.no_video_note', 'Open Videos, find one you like and tap Party on it.')}</Text>
          <Btn icon="play" title={$t('app.screens.Chains.choose_video', 'Choose a video')} onPress={() => openRoute('Motion')} /></Card>}
      {state ? <View style={{ flexDirection: 'row', justifyContent: 'space-around', marginTop: S.md }}>
        {party.map(m => <Pressable accessibilityRole="button" key={m} onPress={() => { burst(m); rtSend({ type: 'party.react', convId, moji: m }); }} accessibilityLabel={`React ${m}`}><VibeMoji id={m} size={40} /></Pressable>)}
      </View> : null}
    </Screen>{toast}</>
  );
}

/** Video whose play/pause/seek are mirrored to the party. Remote updates call ref.apply(state). */
const SyncedVideo = React.forwardRef(function SyncedVideo({ uri, initial, onUser }: { uri: string; initial: any; onUser: (playing: boolean, pos: number) => void }, ref) {
  const { useVideoPlayer, VideoView } = require('expo-video');
  const player = useVideoPlayer(clipSource(uri), (p: any) => { p.loop = false; p.currentTime = initial?.pos ?? 0; if (initial?.playing) p.play(); });
  const applying = useRef(false);
  React.useImperativeHandle(ref, () => ({ apply: (s: any) => {
    applying.current = true;
    const drift = Math.abs((player.currentTime ?? 0) - s.pos);
    if (drift > 1.2) player.currentTime = s.pos;  // only jump when we're noticeably out of sync
    if (s.playing && !player.playing) player.play(); if (!s.playing && player.playing) player.pause();
    setTimeout(() => { applying.current = false; }, 300);
  } }), [player]);
  const toggle = () => { const playing = !player.playing; playing ? player.play() : player.pause(); if (!applying.current) onUser(playing, player.currentTime ?? 0); };
  const jump = (d: number) => { player.currentTime = Math.max(0, (player.currentTime ?? 0) + d); onUser(player.playing, player.currentTime); };
  return (
    <View>
      <View style={{ backgroundColor: '#000', borderRadius: R.lg, overflow: 'hidden' }}><VideoView player={player} style={{ width: '100%', height: 400 }} contentFit="contain" nativeControls={false} /></View>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 18, marginTop: 12 }}>
        <IconBtn name="undo" label={$t("app.screens.Chains.back_10_seconds", "Back 10 seconds")} onPress={() => jump(-10)} />
        <IconBtn name="play" label={$t("app.screens.Chains.play_or_pause_for_everyone", "Play or pause for everyone")} size={56} onPress={toggle} />
        <IconBtn name="redo" label={$t("app.screens.Chains.forward_10_seconds", "Forward 10 seconds")} onPress={() => jump(10)} />
      </View>
    </View>
  );
});

// ---------- Personas: one account, three faces ----------
export function Personas({ navigation }: any) {
  const on = useFeature('personas'); const [d, setD] = useState<any>(null); const { toast, show } = useToast();
  const [no, setNo] = useState<string | null>(null); const [closeOn, setCloseOn] = useState(false); const [workOn, setWorkOn] = useState(false);
  const load = () => { setNo(null); if (on && online()) call<any>('GET', '/me/personas').then(r => { setD(r); setCloseOn(!!r.close); setWorkOn(!!r.work); }).catch(e => setNo(e?.message || 'Could not load')); }; useEffect(load, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.Chains.personas", "Personas")} /><Text style={T.small}>{$t("app.screens.Chains.personas_are_switched_off", "Personas are switched off.")}</Text></Screen>;
  if (!d) return <Screen><Header title={$t("app.screens.Chains.personas", "Personas")} />{no ? <LoadState err={no} onRetry={load} /> : <Text style={T.small}>{online() ? 'Loading…' : 'Go online to edit your Personas.'}</Text>}</Screen>;
  const face = (k: 'close' | 'work') => d[k] ?? { name: '', bio: '' };
  const set = (k: 'close' | 'work', patch: any) => setD({ ...d, [k]: { ...face(k), ...patch } });
  const save = () => call<any>('PUT', '/me/personas', { close: closeOn && face('close').name.trim() ? face('close') : null, work: workOn && face('work').name.trim() ? face('work') : null, workIds: d.workIds })
    .then(r => { setD(r); show('Personas saved'); }).catch(e => show(e.message, 'err'));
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
  center: { position: 'absolute', top: '32%', left: 24, right: 24, alignItems: 'center' }, text: { color: '#fff', fontSize: 28, fontWeight: '700', textAlign: 'center', letterSpacing: -0.8 },
  bottom: { position: 'absolute', left: 20, right: 20 },
}));

/** Party people (partyJoin / partyInvite, OFF): the code to share, who is waiting, lock; invite by mobile number. */
const linkOf = (code: string) => `loopvib://open/PartyJoin?code=${code}`;
function PartyPanel({ convId, host, locked, join, invite, show }: { convId: string; host: string; locked: boolean; join: boolean; invite: boolean; show: (m: string, k?: any) => void }) {
  const [code, setCode] = useState(''); const [wait, setWait] = useState<any[]>([]); const [phone, setPhone] = useState(''); const [amHost, setAmHost] = useState(false);
  const load = () => { if (join) call<any>('GET', `/conv/${convId}/party/waiting`).then(r => { setAmHost(true); setWait(r.waiting ?? []); }).catch(() => setAmHost(false)); };
  useEffect(() => { const off = onEvent('party.waiting', e => { if (e.convId === convId) load(); }); return () => { off(); }; }, [convId]);
  useEffect(() => { load(); if (join) call<any>('POST', `/conv/${convId}/party/code`).then(r => setCode(r.code)).catch(() => {}); }, [convId, host]);
  const admit = (userId: string, yes: boolean) => call('POST', `/conv/${convId}/party/admit`, { userId, yes }).then(load).catch((e: any) => show(e.message, 'err'));
  const send = () => call('POST', `/conv/${convId}/party/invite`, { phone: storedPhone(phone) }).then(() => { setPhone(''); show($t('app.screens.Chains.invite_sent', 'Invite sent. If this number is on LoopVib and allows invites, they will see it.')); }).catch((e: any) => show(e.message, 'err'));
  return <Card style={{ marginBottom: S.md }}>
    {join && amHost && code ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
      <View style={{ backgroundColor: '#fff', padding: S.sm, borderRadius: R.sm }}><QRCode value={linkOf(code)} size={92} /></View>
      <View style={{ flex: 1, gap: S.xs }}><Text style={T.small}>{$t('app.screens.Chains.party_code', 'Party code')}</Text><Text selectable style={[T.h3, { letterSpacing: 3, fontSize: 22 }]}>{code}</Text>
        <Btn small kind="ghost" icon="send" title={$t('app.screens.Chains.share_party', 'Share')} onPress={() => { Share.share({ message: $t('app.screens.Chains.share_text', 'Watch with me on LoopVib. Party code: {code}').replace('{code}', code) + '\n' + linkOf(code) }).catch(() => {}); }} /></View></View> : null}
    {join && amHost ? wait.map(w => <View key={w.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.xs }}><Text style={[T.body, { flex: 1 }]}>{w.name}</Text>
      <Btn small title={$t('app.screens.Chains.let_in', 'Let in')} onPress={() => admit(w.id, true)} /><Btn small kind="ghost" title={$t('app.screens.Chains.no', 'No')} onPress={() => admit(w.id, false)} /></View>) : null}
    {join && amHost ? <Btn small kind="ghost" style={{ marginTop: S.sm }} title={locked ? $t('app.screens.Chains.unlock', 'Unlock the party') : $t('app.screens.Chains.lock', 'Lock the party')} onPress={() => call('POST', `/conv/${convId}/party/lock`, { on: !locked }).catch((e: any) => show(e.message, 'err'))} /> : null}
    {invite ? <View style={{ marginTop: S.sm }}><PhoneField label={$t('app.screens.Chains.invite_number', 'Invite by mobile number')} value={phone} onChange={setPhone} />
      <Btn small title={$t('app.screens.Chains.send_invite', 'Send invite')} disabled={phone.replace(/\D/g, '').length < 10} onPress={send} style={{ marginTop: S.xs }} /></View> : null}
  </Card>;
}

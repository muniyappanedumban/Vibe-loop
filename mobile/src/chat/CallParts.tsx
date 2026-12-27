// What the calls of 15 Dec add to a 1:1 call page (preview screens 2, 4, 8, 28-30). Each part has its own switch, OFF (lib/callParts).
import { sayWith } from '../lib/sayWith';
import { Aurora, nightInk, useNight } from './night/NightKit';
import { loopWorn } from '../theme/skyline';
import { vfs, vsp } from '../theme/tokens';
import { useReduceMotion } from '../lib/motion';
import { liveSheet } from '../theme/liveSheet';
import React, { createContext, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Animated, PanResponder, Pressable, StyleSheet, Text, TextInput, View, ViewProps, useWindowDimensions } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { usePart } from '../lib/callParts';
import { inside, opened, setLines } from '../lib/callLines';
import { inOneCall } from '../lib/callRules';
import { flash } from '../lib/flash';
import { CAvatar } from './ui';
import { ChatIcon, type ChatIconName } from './ChatIcon';
import { chatWith, sayTo } from './sayTo';

type Who = { id: string; name?: string; hue?: number } | undefined;
type ToChat = (p: { id: string; leave?: 'voice' | 'video' }) => void;
const said = (e: any) => flash(e?.message ?? $t('app.chat.CallParts.failed', 'That didn’t work. Please try again.'), 'err');

/** True inside the new call page: its round buttons then carry a word below them (Parity's Btn). */
export const CallNew = createContext(false);
/** The page behind a call: the approved blue when a new part is on, else as it was. */
export function CallLook({ children, ...p }: ViewProps) {
  const on = [usePart('callMini'), usePart('callWaiting'), usePart('callQuickReply'), usePart('callNoAnswer'), usePart('callAddPeople')].some(Boolean); const night = useNight();
  // approved look (owner 19 Dec): the call sits on the violet sky; hushNight off keeps the old ground
  return <View {...p} style={{ flex: 1, backgroundColor: night ? nightInk().deep : '#0B1F24' }}>{loopWorn() ? <LinearGradient colors={['#143A9E', '#04071A']} style={StyleSheet.absoluteFill} pointerEvents="none" /> : night ? <Aurora height={2000} /> : on ? <LinearGradient colors={['#2A62F5', '#122A83']} locations={[0, 0.75]} style={StyleSheet.absoluteFill} pointerEvents="none" /> : null}<CallNew.Provider value={on}>{children}</CallNew.Provider></View>;
}
const Big = ({ icon, title, onPress, kind = 'soft', busy }: { icon: ChatIconName; title: string; onPress: () => void; kind?: 'main' | 'soft' | 'red'; busy?: boolean }) => (
  <Pressable accessibilityRole="button" accessibilityState={{ busy: !!busy, disabled: !!busy }} disabled={busy} onPress={onPress}
    style={({ pressed }) => [st.big, { backgroundColor: kind === 'main' ? '#fff' : kind === 'red' ? '#D91F3A' : 'rgba(255,255,255,.2)', opacity: pressed ? 0.8 : 1 }]}>
    {busy ? <ActivityIndicator color={kind === 'main' ? '#1F5CFF' : '#fff'} /> : <ChatIcon name={icon} size={22} color={kind === 'main' ? '#1F5CFF' : '#fff'} />}
    <Text style={[st.bigT, { color: kind === 'main' ? '#1F5CFF' : '#fff' }]}>{title}</Text></Pressable>);

/** Open the chat with this person, ready to record: the chat's own rules (encrypted, voice notes off, limits) then apply as always. */
const useLeave = (who: Who, onChat: ToChat) => { const [busy, setBusy] = useState<string | null>(null);
  return { busy, leave: (what: 'voice' | 'video') => { if (!who || busy) return; setBusy(what); chatWith(who.id).then(c => onChat({ id: c.id, leave: what })).catch(e => { setBusy(null); said(e); }); } }; };
function TellFree({ callId, after }: { callId: string; after?: () => void }) {
  const [st0, setSt] = useState<'' | 'busy' | 'on'>('');
  const go = () => { if (st0) return; setSt('busy'); call('POST', `/calls/${callId}/tell-free`).then(() => { setSt('on'); after?.(); }).catch(e => { setSt(''); said(e); }); };
  return <Big icon="bell" busy={st0 === 'busy'} title={st0 === 'on' ? $t('app.chat.CallParts.will_tell', 'We will tell you when they are free') : $t('app.chat.CallParts.tell_free', 'Tell me when free')} onPress={go} />;
}

/** Screen 8: nobody picked up. */
export function NoAnswer({ who, callId, why, onAgain, onClose, onChat }: { who: Who; callId: string; why: string; onAgain: () => void; onClose: () => void; onChat: ToChat }) {
  const { busy, leave } = useLeave(who, onChat);
  return <View style={{ flex: 1, padding: vsp(20), paddingTop: vsp(90) }}>
    <View style={{ flex: 1, alignItems: 'center', gap: 12 }}><CAvatar name={who?.name ?? '?'} h={who?.hue ?? 190} size={110} /><Text style={st.name}>{who?.name}</Text><Text style={st.sub} accessibilityLiveRegion="polite">{why}</Text></View>
    <View style={{ gap: 9, paddingBottom: vsp(24) }}>
      <Big kind="main" icon="mic" busy={busy === 'voice'} title={$t('app.chat.CallParts.leave_voice', 'Leave a voice message')} onPress={() => leave('voice')} />
      <Big icon="video" busy={busy === 'video'} title={$t('app.chat.CallParts.leave_video', 'Leave a video message')} onPress={() => leave('video')} />
      <TellFree callId={callId} />
      <Big icon="phone" title={$t('app.chat.CallParts.call_again', 'Call again')} onPress={onAgain} />
      <Big icon="close" title={$t('app.chat.CallParts.close', 'Close')} onPress={onClose} />
    </View></View>;
}

/** Screen 29: they speak to someone else and I wait. Who it is never reaches this phone. */
export function WaitLine({ who, first, callId, offer, onChat }: { who: Who; first: string; callId: string; offer: boolean; onChat: ToChat }) {
  const [s, setS] = useState(0); useEffect(() => { const t = setInterval(() => setS(x => x + 1), 1000); return () => clearInterval(t); }, []);
  const { busy, leave } = useLeave(who, onChat);
  return <View style={{ alignItems: 'center', gap: 10, alignSelf: 'stretch', paddingHorizontal: vsp(20) }}>
    <Text style={[st.sub, { textAlign: 'center' }]} accessibilityLiveRegion="polite">{`${first} ${$t('app.chat.CallParts.speaking', 'is speaking to someone else')}`}</Text>
    <Text style={[st.sub, { fontWeight: '800', color: '#fff' }]}>{`${$t('app.chat.CallParts.waiting', 'You are waiting')}, ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`}</Text>
    {offer ? <View style={{ alignSelf: 'stretch', gap: 9, marginTop: 8 }}><Big kind="main" icon="mic" busy={busy === 'voice'} title={$t('app.chat.CallParts.leave_voice', 'Leave a voice message')} onPress={() => leave('voice')} /><TellFree callId={callId} /></View> : null}
  </View>;
}

const quickWords = () => [$t('app.chat.CallParts.q_soon', 'I will call you soon'), $t('app.chat.CallParts.q_busy', 'I am busy now. Is it urgent?'), $t('app.chat.CallParts.q_text', 'Please send me a message')];
/** Say no with a message. The call is declined first, so the other person is not left ringing while the words travel. */
export function QuickWords({ who, words = quickWords(), onDone, onChat }: { who: Who; words?: string[]; onDone: () => void; onChat?: ToChat }) {
  const [own, setOwn] = useState(''); const say = (m: string) => { if (!who || !m.trim()) return; onDone(); sayTo(who.id, m.trim()).then(() => flash($t('app.chat.CallParts.sent', 'Message sent'))).catch(said); };
  return <View style={{ gap: 8, alignSelf: 'stretch' }}>{words.map(w => <Pressable key={w} accessibilityRole="button" onPress={() => say(w)} style={st.word}><Text style={st.wordT}>{w}</Text></Pressable>)}
    <View style={{ flexDirection: 'row', gap: 8 }}><TextInput value={own} onChangeText={setOwn} maxLength={300} placeholder={$t('app.chat.CallParts.own', 'Your own words')} placeholderTextColor="rgba(255,255,255,.7)" accessibilityLabel={$t('app.chat.CallParts.own', 'Your own words')} onSubmitEditing={() => say(own)} style={[st.word, { flex: 1, color: '#fff', fontSize: vfs(15) }]} />
      <Pressable accessibilityRole="button" accessibilityLabel={$t('app.chat.CallParts.send', 'Send')} onPress={() => say(own)} style={[st.word, { width: 52, alignItems: 'center' }]}><ChatIcon name="send" size={20} color="#fff" /></Pressable></View></View>;
}
/** Screen 2: Message and Remind me, above Answer and Decline. */
export function QuickReply({ who, callId, open, setOpen, onDone, onChat }: { who: Who; callId: string; open: any; setOpen: (v: any) => void; onDone: () => void; onChat: ToChat }) {
  const chip = (icon: ChatIconName, label: string, k: string) => <Pressable accessibilityRole="button" accessibilityState={{ expanded: open === k }} onPress={() => setOpen(open === k ? false : k)} style={[st.chip, open === k && { backgroundColor: '#fff' }]}><ChatIcon name={icon} size={18} color={open === k ? '#1F5CFF' : '#fff'} /><Text style={{ flexShrink: 1, color: open === k ? '#1F5CFF' : '#fff', fontWeight: '700' }}>{label}</Text></Pressable>;
  const later = (min: 10 | 30 | 60) => { call('POST', `/calls/${callId}/remind`, { min }).then(() => flash(sayWith($t('app.chat.CallParts.reminder_set', 'We will remind you in {x}'), `${min} min`))).catch(said).finally(onDone); };
  return <View style={{ alignSelf: 'stretch', gap: 12, paddingHorizontal: vsp(8) }}>
    {open === 'say' ? <QuickWords who={who} onDone={onDone} onChat={onChat} /> : null}
    {open === 'remind' ? <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 8 }}>{([10, 30, 60] as const).map(m => <Pressable key={m} accessibilityRole="button" onPress={() => later(m)} style={st.chip}><Text style={{ color: '#fff', fontWeight: '700' }}>{m === 60 ? $t('app.chat.CallParts.hour', '1 hour') : `${m} min`}</Text></Pressable>)}</View> : null}
    <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 8, flexWrap: 'wrap' }}>{chip('reply', $t('app.chat.CallParts.message', 'Message'), 'say')}{chip('bell', $t('app.chat.CallParts.remind', 'Remind me'), 'remind')}</View></View>;
}

let lastDrag = 0;      // letting go after a drag is not a tap (a browser sends a click then too)
/** Something small that can be put anywhere on the screen by hand (screens 4 and 30). A tap still reaches what is inside. */
export function DragBox({ w, h, label, children, onTap, y = 70 }: { w: number; h: number; label: string; children: React.ReactNode; onTap?: () => void; y?: number }) {
  const { width, height } = useWindowDimensions(); const at = useRef(inside(width, y, w, h, width, height)); const pos = useRef(new Animated.ValueXY(at.current)).current;
  const rm = useReduceMotion(); const win = useRef({ width, height }); win.current = { width, height }; const tap = useRef(onTap); tap.current = onTap;
  const rest = (x: number, y: number) => { at.current = inside(x, y, w, h, win.current.width, win.current.height); if (rm) pos.setValue(at.current); else Animated.spring(pos, { toValue: at.current, useNativeDriver: false, bounciness: 4 }).start(); };   // Reduce Motion: it moves without the spring
  useEffect(() => { rest(at.current.x, at.current.y); }, [width, height]);      // the phone was turned
  const pan = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6, onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_, g) => pos.setValue({ x: at.current.x + g.dx, y: at.current.y + g.dy }), onPanResponderRelease: (_, g) => { lastDrag = Date.now(); rest(at.current.x + g.dx, at.current.y + g.dy); }, onPanResponderTerminate: () => rest(at.current.x, at.current.y) }), []);
  // a hand is not the only way: a screen reader moves it to the other corners
  const go = (a: string) => { const left = at.current.x < win.current.width / 2 - w / 2; if (a === 'activate') tap.current?.(); else if (a === 'side') rest(left ? win.current.width : 0, at.current.y); else rest(at.current.x, at.current.y < win.current.height / 2 ? win.current.height : 0); };
  return <Animated.View {...pan.panHandlers} accessibilityLabel={label} accessibilityActions={[...(onTap ? [{ name: 'activate' }] : []), { name: 'side', label: $t('app.chat.CallParts.other_side', 'Move to the other side') }, { name: 'updown', label: $t('app.chat.CallParts.up_down', 'Move up or down') }]} onAccessibilityAction={e => go(e.nativeEvent.actionName)}
    style={{ position: 'absolute', zIndex: 4, left: pos.x, top: pos.y, width: w, height: h }}>{children}</Animated.View>;
}

export const MINI_W = 168, MINI_H = 124;
/** Screen 30: the call in a small window over any page. */
export function MiniCall({ name, hue, clock, muted, live, picture, onMute, onEnd, onFull }: { name: string; hue?: number; clock: string; muted: boolean; live: boolean; picture: React.ReactNode; onMute: () => void; onEnd: () => void; onFull: () => void }) {
  return <DragBox w={MINI_W} h={MINI_H} y={116} onTap={onFull} label={sayWith($t('app.chat.CallParts.call_with', 'Call with {x}'), name)}>
    <View style={st.mini}>{picture}
      <Pressable accessibilityRole="button" accessibilityLabel={sayWith($t('app.chat.CallParts.open_call', 'Open the call with {x}'), name)} onPress={() => { if (Date.now() - lastDrag > 300) onFull(); }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', gap: 2 }}>
        {picture ? null : <CAvatar name={name} h={hue ?? 190} size={34} />}<Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={st.miniT}>{name}</Text><Text style={st.miniS}>{clock}</Text></Pressable>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 14, paddingBottom: vsp(8) }}>
        {live ? <Pressable accessibilityRole="button" accessibilityLabel={muted ? $t('app.chat.CallParts.unmute', 'Unmute') : $t('app.chat.CallParts.mute', 'Mute')} accessibilityState={{ selected: muted }} hitSlop={6} onPress={onMute} style={[st.miniB, muted && { backgroundColor: '#fff' }]}><ChatIcon name={muted ? 'micOff' : 'mic'} size={18} color={muted ? '#122A83' : '#fff'} /></Pressable> : null}
        <Pressable accessibilityRole="button" accessibilityLabel={$t('app.chat.CallParts.end', 'End call')} hitSlop={6} onPress={onEnd} style={[st.miniB, { backgroundColor: '#D91F3A' }]}><ChatIcon name="close" size={18} color="#fff" /></Pressable></View></View></DragBox>;
}

const st = liveSheet(() => StyleSheet.create({
  big: { minHeight: 52, borderRadius: 18, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10, paddingHorizontal: vsp(16) }, bigT: { fontSize: vfs(16), fontWeight: '800', flexShrink: 1 },
  name: { color: '#fff', fontSize: vfs(26), fontWeight: '800' }, sub: { color: 'rgba(255,255,255,.88)', fontSize: vfs(16), fontWeight: '600' },
  chip: { minHeight: 44, flexDirection: 'row', gap: 7, alignItems: 'center', paddingHorizontal: vsp(16), borderRadius: 22, backgroundColor: 'rgba(255,255,255,.2)' },
  word: { minHeight: 48, justifyContent: 'center', paddingVertical: 0, paddingHorizontal: vsp(16), borderRadius: 16, backgroundColor: 'rgba(255,255,255,.2)' }, wordT: { color: '#fff', fontSize: vfs(15), fontWeight: '600' },
  mini: { flex: 1, borderRadius: 22, overflow: 'hidden', backgroundColor: '#1B3DAE', borderWidth: 1, borderColor: 'rgba(255,255,255,.35)' }, miniT: { color: '#fff', fontWeight: '800', maxWidth: MINI_W - 24, textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 3 },
  miniS: { color: '#fff', fontSize: vfs(12), fontWeight: '600', textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 3 }, miniB: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.25)' },
}));

/** The route: with the small window or a second caller on, the call moves to CallHost above all pages and this page goes away again. */
export function ToHost({ navigation, route, group }: any) {
  useEffect(() => { setLines(s => opened(s, { ...route?.params, ...(group ? { group: true } : {}) }, inOneCall())); if (navigation.canGoBack()) navigation.goBack(); else navigation.navigate('ChatMain'); }, []);
  return <View style={{ flex: 1, backgroundColor: '#122A83' }} />;
}

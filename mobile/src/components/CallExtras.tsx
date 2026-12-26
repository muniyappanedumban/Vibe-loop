// During a call, for one person and for groups (owner, 15 Dec; backend call_extras.py, all OFF): messages to everyone or one person with small text
// over the call, emoji that fit the call, the caller's name said aloud, and moving rings and buttons. The one place for these: both call pages use it.
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Keyboard, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { useHushPrefs } from '../chat/hushPrefs';
import { useReduceMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { onEvent, rtSend } from '../lib/realtime';
import { ChatIcon } from '../chat/ChatIcon';
import { FEELS, addLine, callerWords, captions, extrasNow, mayReact, type Feel, type Line } from '../lib/callExtras';

export function useCallExtras() {
  const c = useConfig(s => (s.cfg as any).callExtras ?? null); const p = useHushPrefs(s => s.prefs) as any; const still = useReduceMotion();
  useEffect(() => { if (c) useHushPrefs.getState().load(); }, [!!c]);
  const x = extrasNow(c, p); return { ...x, effects: x.effects && !still };
}

/** Says who is calling while the phone rings: at once, and once more after five seconds. Stops when answered, declined or left. */
export function useSayCaller(ringing: boolean, a: Parameters<typeof callerWords>[0]) {
  const on = useCallExtras().sayName; const words = ringing && on ? callerWords(a) : null;
  useEffect(() => {
    if (!words) return; const Speech = require('expo-speech'); const say = () => { try { Speech.speak(words, { rate: 0.95 }); } catch { /* no voice on this phone */ } };
    say(); const t = setTimeout(say, 5000); return () => { clearTimeout(t); try { Speech.stop(); } catch { /* already quiet */ } };
  }, [words]);
}

/** A call button that answers a finger or a mouse: it grows a little under the mouse and shrinks while pressed. Without the switch it is a plain button. */
export function CallPress({ children, style, ...rest }: React.ComponentProps<typeof Pressable> & { children: React.ReactNode }) {
  const fx = useCallExtras().effects; const v = useRef(new Animated.Value(1)).current;
  const to = (n: number) => { if (fx) Animated.spring(v, { toValue: n, speed: 40, bounciness: 9, useNativeDriver: Platform.OS !== 'web' }).start(); };
  useEffect(() => { if (!fx) v.setValue(1); }, [fx]);
  if (!fx) return <Pressable style={style} {...rest}>{children}</Pressable>;
  return <Animated.View style={{ transform: [{ scale: v }] }}><Pressable {...rest} style={style} onHoverIn={() => to(1.1)} onHoverOut={() => to(1)} onPressIn={() => to(0.9)} onPressOut={() => to(1)}>{children}</Pressable></Animated.View>;
}

/** Three soft rings going out from the picture while it rings. Nothing without the switch or with Reduce Motion. */
export function CallRings({ on, size = 110, children }: { on: boolean; size?: number; children: React.ReactNode }) {
  const fx = useCallExtras().effects && on; const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (!fx) return; v.setValue(0); const a = Animated.loop(Animated.timing(v, { toValue: 1, duration: DUR.breath, easing: Easing.linear, useNativeDriver: Platform.OS !== 'web' })); a.start(); return () => a.stop(); }, [fx]);
  return <View style={{ alignItems: 'center', justifyContent: 'center' }}>
    {fx ? [0, 1, 2].map(i => { const at = (n: number) => [(i / 3), Math.min(1, i / 3 + 0.66)][n];
      return <Animated.View key={i} pointerEvents="none" style={{ position: 'absolute', width: size, height: size, borderRadius: size / 2, borderWidth: 3, borderColor: '#A196FF',
        opacity: v.interpolate({ inputRange: [0, at(0) + 0.001, at(1)].sort((a, b) => a - b), outputRange: [0, 0.7, 0], extrapolate: 'clamp' }),
        transform: [{ scale: v.interpolate({ inputRange: [at(0), at(1)], outputRange: [1, 1.75], extrapolate: 'clamp' }) }] }} />; }) : null}
    {children}</View>;
}

function Fly({ emoji, left, still, done }: { emoji: string; left: number; still: boolean; done: () => void }) {
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (still) { const t = setTimeout(done, 1500); return () => clearTimeout(t); } const a = Animated.timing(v, { toValue: 1, duration: DUR.breath, easing: Easing.out(Easing.quad), useNativeDriver: Platform.OS !== 'web' }); a.start(({ finished }) => { if (finished) done(); }); return () => a.stop(); }, []);
  return <Animated.Text style={{ position: 'absolute', bottom: 210, left: `${left}%`, fontSize: vfs(38), opacity: v.interpolate({ inputRange: [0, 0.7, 1], outputRange: [1, 1, 0] }), transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, -300] }) }] }}>{emoji}</Animated.Text>;
}

type P = { id: string; name: string };
/** The layer over a live call. `group`: the group page keeps its own message box for everyone; here the same box gets "to one person". */
export function CallExtrasLayer({ callId, live, group, people, host, feel: feel0, bottom, onOpen, onTall }: { callId: string | null; live: boolean; group?: boolean; people: P[]; host?: boolean; feel?: Feel; bottom: number; onOpen?: (open: boolean) => void; onTall?: (h: number) => void }) {
  const x = useCallExtras(); const still = useReduceMotion(); const T = group ? 'call.group.' : 'call.';
  const [open, setOpen] = useState<'chat' | 'emoji' | null>(null); const [feel, setFeel] = useState<Feel>(feel0 ?? 'friends'); const [to, setTo] = useState<string | null>(null);
  const [say, setSay] = useState(''); const [lines, setLines] = useState<(Line & { at: number })[]>([]); const [fly, setFly] = useState<{ id: number; e: string; left: number }[]>([]); const [note, setNote] = useState<string | null>(null);
  const [now, setNow] = useState(0); const n = useRef(0); const times = useRef<number[]>([]); const [up, setUp] = useState(0);
  const any = live && (x.chat || !!x.emoji);
  useEffect(() => { if (feel0) setFeel(feel0); }, [feel0]);
  useEffect(() => { if (!any) return; const a = Keyboard.addListener('keyboardDidShow', e => setUp(group ? 0 : Math.max(0, e.endCoordinates.height - 60))), b = Keyboard.addListener('keyboardDidHide', () => setUp(0)); return () => { a.remove(); b.remove(); }; }, [any, group]);
  const put = (l: Omit<Line, 'id'>) => { const at = Date.now(); setNow(at); setLines(o => addLine(o, { ...l, id: ++n.current, at } as any) as any); };
  const float = (e: string) => setFly(f => [...f, { id: ++n.current, e, left: 12 + ((n.current * 37) % 70) }].slice(-12));
  useEffect(() => { if (!any || !callId) return; const mine = (ev: any) => ev.callId === callId;
    const off = [onEvent(T + 'chat', (ev: any) => { if (mine(ev) && x.chat) put({ who: ev.from?.name ?? '', text: ev.text, to: ev.to }); }),
      onEvent(T + 'react', (ev: any) => { if (mine(ev) && x.emoji) float(ev.emoji); }), onEvent(T + 'feel', (ev: any) => { if (mine(ev)) setFeel(ev.feel); }),
      onEvent('error', (ev: any) => { if (ev.code === 'not_taking') setNote(ev.message ?? null); })];
    return () => off.forEach(f => f()); }, [any, callId, T, x.chat, !!x.emoji]);
  const caps = open === 'chat' ? [] : captions(lines, Math.max(now, 0)) as Line[];
  useEffect(() => { if (!caps.length) return; const t = setTimeout(() => setNow(Date.now()), 1000); return () => clearTimeout(t); }, [caps.length, now]);
  useEffect(() => { if (to && !people.some(p => p.id === to)) setTo(null); }, [people, to]);
  if (!any) return null;
  const show = (k: 'chat' | 'emoji') => { const v = open === k ? null : k; setOpen(v); setNote(null); onOpen?.(!!v); };
  const send = () => { const t = say.trim(); if (!t || !callId) return;
    if (!rtSend({ type: T + 'chat', callId, text: t, ...(group && to ? { to } : {}) })) { setNote($t('app.CallExtras.not_sent', 'Not sent. Try again in a moment.')); return; }
    setNote(null); put({ who: $t('app.CallExtras.you', 'You'), text: t, to: to ?? undefined, mine: true }); setSay(''); };
  const react = (e: string) => { const t = mayReact(times.current, Date.now()); if (!t || !callId) return; times.current = t; if (rtSend({ type: T + 'react', callId, emoji: e, ...(group ? {} : { feel }) })) float(e); };
  const pick = (f: Feel) => { if (callId && rtSend({ type: T + 'feel', callId, feel: f })) setFeel(f); };
  const nameOf = (id?: string) => people.find(p => p.id === id)?.name ?? $t('app.CallExtras.you_small', 'you'); const set = x.emoji?.[feel] ?? [];
  const whom = (l: Line) => !group ? l.who : l.to ? sayWith($t('app.CallExtras.to', '{y} to {x}'), nameOf(l.to), l.who) : `${l.who} ${$t('app.CallExtras.to_everyone', 'to everyone')}`;
  return <View pointerEvents="box-none" style={StyleSheet.absoluteFill}>
    <View pointerEvents="none" style={StyleSheet.absoluteFill}>{fly.map(f => <Fly key={f.id} emoji={f.e} left={f.left} still={still} done={() => setFly(a => a.filter(z => z.id !== f.id))} />)}</View>
    <View pointerEvents="box-none" onLayout={e => onTall?.(Math.round(e.nativeEvent.layout.height))} style={{ position: 'absolute', left: 12, right: 12, bottom: bottom + up, gap: 8 }}>
      {caps.map(l => <View key={l.id} style={s.cap} accessibilityLiveRegion="polite"><Text style={s.small}>{whom(l)}</Text><Text style={s.text}>{l.text}</Text></View>)}
      {open === 'chat' ? <View style={s.sheet}>
        <ScrollView style={{ maxHeight: 150 }} keyboardShouldPersistTaps="handled">{lines.length ? lines.map(l => <View key={l.id} style={{ marginBottom: 6 }}><Text style={s.small}>{whom(l)}</Text><Text style={s.text}>{l.text}</Text></View>) : <Text style={s.small}>{$t('app.CallExtras.not_kept', 'Messages here are only for people in this call and are not kept.')}</Text>}</ScrollView>
        {group && people.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }} keyboardShouldPersistTaps="handled">{[{ id: null as string | null, name: $t('app.CallExtras.everyone', 'Everyone') }, ...people].map(p => <Pressable key={p.id ?? 'all'} onPress={() => setTo(p.id)} accessibilityRole="button" accessibilityState={{ selected: to === p.id }} style={[s.chip, to === p.id && s.on]}><Text style={[s.chipT, to === p.id && s.onT]}>{p.name}</Text></Pressable>)}</ScrollView> : null}
        <View style={{ flexDirection: 'row', gap: 8 }}><TextInput value={say} onChangeText={setSay} onSubmitEditing={send} maxLength={300} placeholder={to ? `${$t('app.CallExtras.message', 'Message')} ${nameOf(to)}` : $t('app.CallExtras.say', 'Write a message')} accessibilityLabel={$t('app.CallExtras.message_in_call', 'Message in this call')} placeholderTextColor="#5A5F8C" style={s.input} />
          <CallPress onPress={send} accessibilityRole="button" accessibilityLabel={$t('app.CallExtras.send', 'Send')} style={s.send}><ChatIcon name="send" size={20} color="#2A2080" /></CallPress></View></View> : null}
      {open === 'emoji' ? <View style={s.sheet}>
        {!group || host ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{FEELS.map(([k, l]) => <Pressable key={k} onPress={() => pick(k)} accessibilityRole="button" accessibilityState={{ selected: feel === k }} style={[s.chip, feel === k && s.on]}><Text style={[s.chipT, feel === k && s.onT]}>{$t('app.CallExtras.feel_' + k, l)}</Text></Pressable>)}</View> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-around' }}>{set.map(e => <CallPress key={e} onPress={() => react(e)} accessibilityRole="button" accessibilityLabel={`${$t('app.CallExtras.send', 'Send')} ${e}`} style={s.emo}><Text style={{ fontSize: vfs(28), color: '#fff' }}>{e}</Text></CallPress>)}</View></View> : null}
      {note ? <Text style={[s.text, { textAlign: 'center' }]} accessibilityLiveRegion="polite">{note}</Text> : null}
      <View pointerEvents="box-none" style={{ flexDirection: 'row', justifyContent: 'center', gap: 10 }}>
        {x.chat ? <CallPress onPress={() => show('chat')} accessibilityRole="button" accessibilityState={{ expanded: open === 'chat' }} accessibilityLabel={$t('app.CallExtras.open_chat', 'Messages in this call')} style={[s.pill, open === 'chat' && s.on]}><ChatIcon name="chats" size={18} color={open === 'chat' ? '#2A2080' : '#fff'} /><Text style={[s.chipT, open === 'chat' && s.onT]}>{$t('app.CallExtras.chat', 'Chat')}</Text></CallPress> : null}
        {x.emoji ? <CallPress onPress={() => show('emoji')} accessibilityRole="button" accessibilityState={{ expanded: open === 'emoji' }} accessibilityLabel={$t('app.CallExtras.open_emoji', 'Emoji in this call')} style={[s.pill, open === 'emoji' && s.on]}><Text style={{ fontSize: vfs(16), color: '#fff' }}>{set[0]}</Text><Text style={[s.chipT, open === 'emoji' && s.onT]}>{$t('app.CallExtras.emoji', 'Emoji')}</Text></CallPress> : null}
      </View></View></View>;
}
const s = liveSheet(() => StyleSheet.create({
  cap: { alignSelf: 'flex-start', maxWidth: '86%', backgroundColor: 'rgba(12,14,36,.82)', borderRadius: 14, paddingHorizontal: vsp(12), paddingVertical: vsp(8) }, small: { color: '#C9C6F5', fontSize: vfs(13), fontWeight: '600' }, text: { color: '#fff', fontSize: vfs(15), fontWeight: '600' },
  sheet: { backgroundColor: 'rgba(23,19,59,.95)', borderRadius: 20, padding: vsp(12), gap: 10 }, chip: { backgroundColor: 'rgba(255,255,255,.18)', borderRadius: 99, paddingHorizontal: vsp(14), minHeight: 40, justifyContent: 'center' }, chipT: { color: '#fff', fontWeight: '700', fontSize: vfs(14) }, on: { backgroundColor: '#fff' }, onT: { color: '#2A2080' },
  input: { flex: 1, minWidth: 0, height: 46, borderRadius: 23, backgroundColor: '#fff', color: '#0D1A40', paddingHorizontal: vsp(16), fontSize: vfs(16) }, send: { width: 46, height: 46, borderRadius: 23, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' },
  emo: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' }, pill: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, borderRadius: 22, paddingHorizontal: vsp(16), backgroundColor: 'rgba(255,255,255,.18)' },
}));

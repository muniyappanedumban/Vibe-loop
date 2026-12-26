// Touch messages and bouncing stickers in a chat (features.touchMessages, features.stickerBounce, both OFF; owner yes 26 Dec 2026).
// A touch is seen by everybody and felt only by the person who taps it, only on a phone whose vibration they have on (lib/comfort). Stickers fall and bounce by the rules of core.ts.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Platform, Pressable, Text, Vibration, View } from 'react-native';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { useComfort } from '../lib/comfort';
import { buzzOffered } from '../lib/comfortRule';
import { openRoute } from '../lib/guard';
import { useReduceMotion } from '../lib/motion';
import { CChip } from '../chat/ui';
import { CC } from '../chat/theme';
import { wrap } from '../ideas/kit';
import { S, T, vfs } from '../theme/tokens';
import { BOUNCE, bounceToken, dropIn, gentle, pulses, simulate, throwUp, TOUCHES, touchToken, type Body, type BounceKind, type EngineCard, type Touch } from './core';
import { BeatCard } from './Beat';
import { GameChatCard } from './Games';
import { DeckChatCard } from './Decks';
import { KolamCard } from './Kolam';
import { SwaraCard } from './Swara';
import { LineCard, RelayCard } from '../components/engines/live27/beatCards';

const K = 'app.engines.Touch.';
const touchName = (k: Touch) => ({ heart: $t(K + 'heart', 'Heartbeat'), knock: $t(K + 'knock', 'Knock knock'), hug: $t(K + 'hug', 'Hug'), rain: $t(K + 'rain', 'Rain'), wave: $t(K + 'wave', 'Wave') })[k];
const bounceName = (k: BounceKind) => ({ ball: $t(K + 'ball', 'Balls'), heart: $t(K + 'hearts', 'Hearts'), star: $t(K + 'stars', 'Stars'), drop: $t(K + 'drops', 'Drops'), leaf: $t(K + 'leaves', 'Leaves') })[k];
const HEART = 'M50 86C20 65 10 48 10 32c0-12 9-22 21-22 8 0 15 4 19 11 4-7 11-11 19-11 12 0 21 10 21 22 0 16-10 33-40 54z';
/** Our own drawing for each touch: the part that stays and the part that moves with the beat. */
const ART: Record<Touch, { ground: string; still?: React.ReactNode; moves: React.ReactNode }> = {
  heart: { ground: '#FFE1E8', moves: <><Path d={HEART} fill="#E8375F" /><Path d="M24 31c1-6 5-9 10-9" stroke="#FFB3C4" strokeWidth={5} strokeLinecap="round" fill="none" /></> },
  knock: { ground: '#FFE9D2', still: <><Rect x={22} y={8} width={56} height={84} rx={6} fill="#B5622B" /><Rect x={30} y={16} width={40} height={30} rx={4} fill="#9C4F1E" /><Rect x={30} y={54} width={40} height={30} rx={4} fill="#9C4F1E" /></>, moves: <><Circle cx={50} cy={46} r={5} fill="#FFD36B" /><Circle cx={50} cy={57} r={11} stroke="#FFD36B" strokeWidth={5} fill="none" /></> },
  hug: { ground: '#EDE8FF', still: <Circle cx={50} cy={46} r={17} fill="#FFB21E" />, moves: <><Path d="M20 20c-14 26-6 56 26 66" stroke="#6A4DFF" strokeWidth={13} strokeLinecap="round" fill="none" /><Path d="M80 20c14 26 6 56-26 66" stroke="#8F7BFF" strokeWidth={13} strokeLinecap="round" fill="none" /></> },
  rain: { ground: '#DDEBFF', still: <Path d="M28 50a16 16 0 0 1 2-32 21 21 0 0 1 40 2 15 15 0 0 1 2 30z" fill="#5C86E8" />, moves: <Path d="M32 60l-5 14M50 62l-5 16M68 60l-5 14M42 78l-4 12M60 80l-4 12" stroke="#2F6BFF" strokeWidth={6} strokeLinecap="round" fill="none" /> },
  wave: { ground: '#DDF3F4', still: <Path d="M6 78c11-8 21-8 32 0s21 8 32 0 16-7 24-3v17H6z" fill="#1286A8" />, moves: <><Path d="M6 58c11-8 21-8 32 0s21 8 32 0 16-7 24-3" stroke="#1FA6C4" strokeWidth={8} strokeLinecap="round" fill="none" /><Path d="M6 38c11-8 21-8 32 0s21 8 32 0 16-7 24-3" stroke="#7FD0DE" strokeWidth={8} strokeLinecap="round" fill="none" /></> },
};
const LAYER = { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 } as const;
/** How the moving part moves while a beat (v from 0 to 1) is on. */
const move = (k: Touch, v: Animated.Value) => ({ heart: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.86, 1.08] }) }], knock: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, -5] }) }, { rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '-9deg'] }) }],
  hug: [{ scaleX: v.interpolate({ inputRange: [0, 1], outputRange: [1.06, 0.84] }) }], rain: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [-3, 6] }) }], wave: [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [-4, 5] }) }] } as Record<Touch, any[]>)[k];
export function TouchArt({ k, size, play = 0 }: { k: Touch; size: number; play?: number }) {
  const v = useRef(new Animated.Value(0)).current, rm = useReduceMotion(), a = ART[k];
  useEffect(() => {
    if (!play || rm) return; let at = 0; const steps: Animated.CompositeAnimation[] = []; const go = (toValue: number, duration: number) => Animated.timing(v, { toValue, duration, easing: Easing.out(Easing.quad), useNativeDriver: true });
    for (const b of pulses(TOUCHES[k])) { if (b.at > at) { const back = Math.min(170, b.at - at); steps.push(go(0, back)); if (b.at - at > back) steps.push(Animated.delay(b.at - at - back)); } const up = Math.min(80, b.ms); steps.push(go(1, up)); if (b.ms > up) steps.push(Animated.delay(b.ms - up)); at = b.at + b.ms; }
    const all = Animated.sequence([...steps, go(0, 220)]); v.setValue(0); all.start(); return () => { all.stop(); v.setValue(0); };
  }, [play, rm, k, v]);
  const svg = { width: size, height: size, viewBox: '-14 -14 128 128' };
  return <View style={{ width: size, height: size, borderRadius: size / 2, overflow: 'hidden', backgroundColor: a.ground }}>{a.still ? <View style={LAYER}><Svg {...svg}>{a.still}</Svg></View> : null}<Animated.View style={[LAYER, { transform: move(k, v) }]}><Svg {...svg}>{a.moves}</Svg></Animated.View></View>;
}
/** The one place where an engine shakes the phone. The phone's own vibration setting still decides. */
export function shakeNow(p: readonly number[]): void { try { Vibration.vibrate([...p]); } catch { /* a phone that refuses still shows it */ } }
/** Shakes the phone in the rhythm of the touch. Only after a tap, and only the way the person set vibration for this app. */
function shake(k: Touch): void { const mine = useComfort.getState().buzz; if (mine === 'off' || !buzzOffered(useConfig.getState().cfg.features, Platform.OS)) return; shakeNow(mine === 'light' ? gentle(TOUCHES[k]) : TOUCHES[k]); }
export function TouchCard({ k, me, fresh }: { k: Touch; me: boolean; fresh?: boolean }) {
  const [play, setPlay] = useState(fresh ? 1 : 0), offered = useConfig(s => buzzOffered(s.cfg.features, Platform.OS)), mine = useComfort(s => s.buzz), ink = me ? '#fff' : CC.ink, name = touchName(k), feel = offered && mine !== 'off';
  useEffect(() => () => { if (Platform.OS === 'android') try { Vibration.cancel(); } catch { /* nothing to stop */ } }, []);
  return <View><Pressable accessibilityRole="button" accessibilityLabel={name} accessibilityHint={feel ? $t(K + 'feel', 'Tap to feel it') : $t(K + 'see', 'Tap to see it again')} onPress={() => { setPlay(x => x + 1); shake(k); }} style={{ minWidth: 200, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
      <TouchArt k={k} size={84} play={play} /><View style={{ flex: 1, minWidth: 0 }}><Text style={{ fontSize: vfs(17), fontWeight: '800', color: ink }}>{name}</Text><Text style={[T.small, { color: ink }]}>{feel ? $t(K + 'feel', 'Tap to feel it') : $t(K + 'see', 'Tap to see it again')}</Text></View></Pressable>
    {offered && mine === 'off' ? <Pressable accessibilityRole="button" onPress={() => openRoute('Trust')} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ fontSize: vfs(13), fontWeight: '700', color: me ? '#fff' : CC.teal, textDecorationLine: 'underline' }}>{$t(K + 'buzz_on', 'Vibration is off. Turn it on')}</Text></Pressable> : null}</View>;
}

// ---------------------------------------------------------------- bouncing stickers
const PAINT: Record<BounceKind, string[]> = { ball: ['#6A4DFF', '#E8472B', '#F7A21B', '#2F6BFF'], heart: ['#E8375F', '#FF6F91', '#C2185B'], star: ['#F7A21B', '#FFC24D', '#E8862B'], drop: ['#2F6BFF', '#5FA0FF', '#1286A8'], leaf: ['#C25A00', '#D98A00', '#8A3B22'] };
const SHAPE: Record<BounceKind, (c: string) => React.ReactNode> = {
  ball: c => <><Circle cx={50} cy={50} r={48} fill={c} /><Path d="M6 38c28 14 60 14 88 0" stroke="#fff" strokeOpacity={0.55} strokeWidth={7} fill="none" /><Path d="M6 64c28-14 60-14 88 0" stroke="#fff" strokeOpacity={0.55} strokeWidth={7} fill="none" /><Circle cx={34} cy={28} r={8} fill="#fff" fillOpacity={0.6} /></>,
  heart: c => <Path d={HEART} fill={c} />, star: c => <Path d="M50 4l13.500 29.500 32.200 3.700-23.900 21.900 6.500 31.900L50 75l-28.300 16 6.500-31.900L4.300 37.200l32.200-3.700z" fill={c} />,
  drop: c => <><Path d="M50 4c18 24 32 38 32 58a32 32 0 0 1-64 0c0-20 14-34 32-58z" fill={c} /><Path d="M34 62c0 9 5 15 12 17" stroke="#fff" strokeOpacity={0.7} strokeWidth={6} strokeLinecap="round" fill="none" /></>,
  leaf: c => <><Path d="M8 92C2 42 36 6 94 6c2 54-32 90-86 86z" fill={c} /><Path d="M8 92C30 60 52 40 80 20" stroke="#fff" strokeOpacity={0.6} strokeWidth={5} fill="none" /></>,
};
const BOX = { w: 216, h: 148 }, STEP = 1000 / 30;
let Motion: any = null; try { Motion = Platform.OS === 'web' ? null : require('expo-sensors').DeviceMotion; } catch { /* not in this build */ }
/** How the phone is held at this moment: a pull to the left or right for the stickers. Asked once for each tap, never followed. */
const lean = (): Promise<number> => new Promise(ok => { if (!Motion) return ok(0); let sub: any, over = false; const end = (x: number) => { if (over) return; over = true; try { sub?.remove(); } catch { /* gone */ } ok(x); };
  const t = setTimeout(() => end(0), 140); try { Motion.setUpdateInterval(40); sub = Motion.addListener((d: any) => { clearTimeout(t); const x = Number(d?.accelerationIncludingGravity?.x) || 0; end(Math.abs(x) < 1.2 ? 0 : Math.max(-0.35, Math.min(0.35, x * 0.045))); }); if (over) sub.remove(); } catch { clearTimeout(t); end(0); } });
/** One film of the fall, worked out before it starts, then played by the phone's animation thread: it stays smooth while the chat is busy. */
export function BounceCard({ kind, n, me, fresh }: { kind: BounceKind; n: number; me: boolean; fresh?: boolean }) {
  const rm = useReduceMotion(); const first = useMemo(() => simulate(dropIn(n, BOX.w), BOX.w, BOX.h), [n]); const [film, setFilm] = useState<Body[][]>(first), t = useRef(new Animated.Value(fresh && !rm ? 0 : first.length - 1)).current, began = useRef(fresh && !rm ? Date.now() : 0), busy = useRef(false), here = useRef(true);
  useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  useEffect(() => { const end = film.length - 1; if (!began.current || rm) { t.setValue(end); return; } t.setValue(0); const a = Animated.timing(t, { toValue: end, duration: end * STEP, easing: Easing.linear, useNativeDriver: true }); a.start(); return () => a.stop(); }, [film, rm, t]);
  const jump = async () => { if (busy.current || rm) return; busy.current = true; const side = await lean(); busy.current = false; if (!here.current) return;
    const at = began.current ? Math.min(film.length - 1, Math.floor((Date.now() - began.current) / STEP)) : film.length - 1; began.current = Date.now(); setFilm(simulate(throwUp(film[at]), BOX.w, BOX.h, side)); };
  const paint = PAINT[kind], many = film[0].length, frames = useMemo(() => film.map((_, i) => i), [film]); const at = (f: (b: Body) => number | string, i: number) => (film.length > 1 ? t.interpolate({ inputRange: frames, outputRange: film.map(p => f(p[i])) as any }) : f(film[0][i]));
  return <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'bounce', 'Bouncing stickers')}: ${bounceName(kind)}`} accessibilityHint={rm ? undefined : $t(K + 'bounce_h', 'Tap to throw them up')} onPress={jump} style={{ width: BOX.w }}>
    <View style={{ width: BOX.w, height: BOX.h, borderRadius: 16, overflow: 'hidden', backgroundColor: me ? 'rgba(255,255,255,.16)' : CC.tealSoft }}>
      {Array.from({ length: many }, (_, i) => { const r = film[0][i].r; return <Animated.View key={i} style={{ position: 'absolute', left: -r, top: -r, width: 2 * r, height: 2 * r, transform: [{ translateX: at(b => b.x, i) as any }, { translateY: at(b => b.y, i) as any }, { rotate: at(b => `${((b.x - film[0][i].x) / r).toFixed(3)}rad`, i) as any }] }}><Svg width={2 * r} height={2 * r} viewBox="0 0 100 100">{SHAPE[kind](paint[i % paint.length])}</Svg></Animated.View>; })}</View>
    <Text style={[T.small, { marginTop: S.xs, color: me ? '#fff' : CC.ink }]}>{rm ? bounceName(kind) : $t(K + 'bounce_h', 'Tap to throw them up')}</Text></Pressable>;
}

// ---------------------------------------------------------------- one card in a chat, and the row in the attach sheet
const SWITCH = { touch: 'touchMessages', bounce: 'stickerBounce', beat: 'beatMaker', kolam: 'kolamMaker', game: 'gameMaker', deck: 'deckShare', swara: 'swaraTutor', relay: 'beatRelay', line: 'duetLine' } as const;
/** Switched off for this person: the words of what came, never its code. */
export function EngineCardView({ tk, me, fresh, convId }: { tk: EngineCard; me: boolean; fresh?: boolean; convId?: string }) {
  const on = useSwitch(SWITCH[tk.t]);
  if (!on) return <Text style={{ color: me ? '#fff' : CC.ink, fontWeight: '700' }}>{tk.t === 'touch' ? touchName(tk.k) : tk.t === 'bounce' ? $t(K + 'bounce', 'Bouncing stickers') : tk.t === 'beat' ? $t(K + 'a_beat', 'A beat') : tk.t === 'game' ? $t(K + 'a_game', 'A game') : tk.t === 'deck' ? $t(K + 'a_deck', 'Study cards') : tk.t === 'swara' ? $t(K + 'a_swara', 'A singing lesson') : tk.t === 'relay' ? $t(K + 'a_relay', 'A beat to pass on') : tk.t === 'line' ? $t(K + 'a_line', 'A line to sing along') : $t(K + 'a_kolam', 'A kolam')}</Text>;
  return tk.t === 'touch' ? <TouchCard k={tk.k} me={me} fresh={fresh} /> : tk.t === 'bounce' ? <BounceCard kind={tk.k} n={tk.n} me={me} fresh={fresh} /> : tk.t === 'beat' ? <BeatCard beat={tk.beat} me={me} convId={convId} /> : tk.t === 'game' ? <GameChatCard id={tk.id} me={me} /> : tk.t === 'deck' ? <DeckChatCard id={tk.id} me={me} /> : tk.t === 'swara' ? <SwaraCard at={tk.at} me={me} convId={convId} /> : tk.t === 'relay' ? <RelayCard beat={tk.beat} done={tk.done} me={me} convId={convId} /> : tk.t === 'line' ? <LineCard line={tk.line} me={me} convId={convId} /> : <KolamCard spec={tk} me={me} fresh={fresh} convId={convId} />;
}
const TILE = { width: 84, minHeight: 104, alignItems: 'center', justifyContent: 'center', gap: 4, borderRadius: 16, padding: 6, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line } as const;
/** In the attach sheet: a touch and a handful of stickers go with one tap, a beat and a kolam open their own page. */
export function EngineTray({ convId, onSend, onOpen }: { convId: string; onSend: (words: string) => void; onOpen: (route: string, p: { convId: string; kind?: string }) => void }) {
  const touch = useSwitch('touchMessages'), bounce = useSwitch('stickerBounce'), beat = useSwitch('beatMaker'), kolam = useSwitch('kolamMaker'), game = useSwitch('gameMaker'), swara = useSwitch('swaraTutor'), deck = useSwitch('deckShare'), hand = useSwitch('handWrite'), relay = useSwitch('beatRelay'), duet = useSwitch('duetLine'), choir = useSwitch('crowdChoir'); const [open, setOpen] = useState<'' | 'touch' | 'bounce'>(''), [n, setN] = useState(8);
  if (!touch && !bounce && !beat && !kolam && !game && !swara && !deck && !hand && !relay && !duet && !choir) return null; const flip = (x: 'touch' | 'bounce') => setOpen(o => (o === x ? '' : x)); const how: [number, string][] = [[5, $t(K + 'few', 'A few')], [8, $t(K + 'some', 'Some')], [14, $t(K + 'many', 'Many')]];
  return <View style={{ width: '100%', gap: S.sm }}>
    <View style={wrap}>{touch ? <CChip icon="heart" label={$t(K + 'touch', 'Touch message')} active={open === 'touch'} onPress={() => flip('touch')} /> : null}{bounce ? <CChip icon="spark" label={$t(K + 'bounce', 'Bouncing stickers')} active={open === 'bounce'} onPress={() => flip('bounce')} /> : null}
      {beat ? <CChip icon="play" label={$t(K + 'make_beat', 'Make a beat')} onPress={() => onOpen('BeatMaker', { convId })} /> : null}{kolam ? <CChip icon="star" label={$t(K + 'make_kolam', 'Make a kolam')} onPress={() => onOpen('KolamMaker', { convId })} /> : null}{game ? <CChip icon="spark" label={$t(K + 'make_game', 'Make a game')} onPress={() => onOpen('GameMaker', { convId })} /> : null}{swara ? <CChip icon="mic" label={$t(K + 'make_swara', 'Singing lesson')} onPress={() => onOpen('SwaraTutor', { convId })} /> : null}{deck ? <CChip icon="star" label={$t(K + 'make_deck', 'Study cards')} onPress={() => onOpen('StudyDecks', { convId })} /> : null}{hand ? <CChip icon="edit" label={$t(K + 'make_hand', 'Write by hand')} onPress={() => onOpen('HandWrite', { convId })} /> : null}
      {relay ? <CChip icon="play" label={$t(K + 'make_relay', 'Beat relay')} onPress={() => onOpen('Engines', { convId, kind: 'beatRelay' })} /> : null}{duet ? <CChip icon="mic" label={$t(K + 'make_duet', 'Duet line')} onPress={() => onOpen('Engines', { convId, kind: 'duetLine' })} /> : null}{choir ? <CChip icon="user" label={$t(K + 'make_choir', 'Crowd choir')} onPress={() => onOpen('Engines', { convId, kind: 'crowdChoir' })} /> : null}</View>
    {touch && open === 'touch' ? <View style={wrap}>{(Object.keys(TOUCHES) as Touch[]).map(k => <Pressable key={k} accessibilityRole="button" accessibilityLabel={`${$t(K + 'send', 'Send')}: ${touchName(k)}`} onPress={() => onSend(touchToken(k))} style={TILE}><TouchArt k={k} size={56} /><Text style={{ fontSize: vfs(12), fontWeight: '700', textAlign: 'center', color: CC.ink }}>{touchName(k)}</Text></Pressable>)}</View> : null}
    {bounce && open === 'bounce' ? <><View style={wrap}>{how.map(([v, l]) => <CChip key={v} label={l} active={n === v} onPress={() => setN(v)} />)}</View><View style={wrap}>{BOUNCE.map(k => <Pressable key={k} accessibilityRole="button" accessibilityLabel={`${$t(K + 'send', 'Send')}: ${bounceName(k)}`} onPress={() => onSend(bounceToken(k, n))} style={TILE}><Svg width={48} height={48} viewBox="0 0 100 100">{SHAPE[k](PAINT[k][0])}</Svg><Text style={{ fontSize: vfs(12), fontWeight: '700', textAlign: 'center', color: CC.ink }}>{bounceName(k)}</Text></Pressable>)}</View></> : null}</View>;
}

// Game maker (features.gameMaker with chatGames, OFF; owner yes 26 Dec 2026): a person makes a small game without code and shares it. Rules: play.ts, pictures: figures.tsx, server: backend/app/made_games.py.
// The game runs on the phone alone; nothing is won with points. The movement is the game, so it also runs for people who asked for less motion; the decorations around it don't.
import { inkOn } from '../lib/contrast';
import { usePageWindow } from '../lib/pageWidth';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, AppState, Easing, Pressable, Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { call, online, useSession } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t, useSwitch } from '../lib/config';
import { openRoute } from '../lib/guard';
import { pickMedia } from '../lib/media';
import { useReduceMotion } from '../lib/motion';
import { speakUp } from '../lib/speakUp';
import { uploadMedia } from '../lib/uploads';
import { CC } from '../chat/theme';
import { chat } from '../chat/useChat';
import { GameSound } from '../components/GameSound';
import { Icon } from '../components/Icon';
import { Btn, Card, Chip, Field, LoadState, Segmented, Tag, ToggleRow } from '../components/UI';
import { Head, line, Note, Page, Person, Sure, useDo, useRead, wrap, type Who } from '../ideas/kit';
import { withVault } from '../components/VaultGate';
import { DUR } from '../theme/motionTokens';
import { C, R, S, T, vfs } from '../theme/tokens';
import { gameToken } from './core';
import { Figure, FIGURES, figureName, inkOver, lookName, LOOKS, Scene } from './figures';
import { cleanAsks, EACH_ASK, H, HERO, jump, lacks, LIVES, MOST, newWorld, quizPoints, rivalAt, runTo, step, tapAt, THING, W, type Ask, type Cue, type Game, type Kind, type World } from './play';
import { SendTo } from './SendTo';

const K = 'app.engines.Games.';
type Made = Game & { at: number; plays: number; kindName: string; by: Who; mine: boolean; state: string; note: string | null; table?: Line[] };
type Line = { who: Who; best: number; me: boolean };
const kindName = (k: Kind): string => ({ catch: $t(K + 'k_catch', 'Catch'), jump: $t(K + 'k_jump', 'Jump'), tap: $t(K + 'k_tap', 'Tap fast'), quiz: $t(K + 'k_quiz', 'Quiz race') })[k];
const kindWords = (k: Kind): string => ({ catch: $t(K + 'w_catch', 'Slide your finger and catch what falls'), jump: $t(K + 'w_jump', 'Tap to jump over what comes'), tap: $t(K + 'w_tap', 'Tap the good ones before they go'), quiz: $t(K + 'w_quiz', 'Answer fast and win the race') })[k];

/** One step for each drawn picture while `run`; it stands still when the page or the app is put away. */
function useFrames(run: boolean, f: (ms: number) => void) {
  const now = useRef(f); now.current = f; const here = useIsFocused(); const [awake, setAwake] = useState(true);
  useEffect(() => { const a = AppState.addEventListener('change', s => setAwake(s === 'active')); return () => a.remove(); }, []);
  useEffect(() => { if (!run || !here || !awake) return; let id = 0, was = 0; const go = (t: number) => { if (was) now.current(Math.min(50, t - was)); was = t; id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); return () => cancelAnimationFrame(id); }, [run, here, awake]);
}
const seconds = (n: number) => $t(K + 'sec', '{n} s').replace('{n}', String(n));

// ---------------------------------------------------------------- the field
/** The game itself. What moves is moved without drawing the page again: ten places wait for the things, and only their position changes sixty times a second. */
export function GameField({ game, width, onOver }: { game: Game; width: number; onOver?: (points: number) => void }) {
  if (game.kind === 'quiz') return <QuizRace game={game} width={width} onOver={onOver} />;
  return <Arcade game={game} width={width} onOver={onOver} />;
}
function Arcade({ game, width, onOver }: { game: Game; width: number; onOver?: (points: number) => void }) {
  const k = width / W, height = H * k, rm = useReduceMotion(); const w = useRef<World>(newWorld(game)), to = useRef(W / 2); const [on, setOn] = useState(false), [see, setSee] = useState({ points: 0, lives: LIVES, left: game.secs, over: false });
  const spots = useRef(Array.from({ length: MOST }, () => new Animated.ValueXY({ x: -999, y: -999 }))).current, hero = useRef(new Animated.ValueXY({ x: 0, y: 0 })).current, pop = useRef(new Animated.Value(0)).current;
  const [faces, setFaces] = useState<string>('.'.repeat(MOST)), was = useRef(faces); const [cues, setCues] = useState({ point: 0, hit: 0, move: 0, win: 0 }); const id = useMemo(() => 'sc' + Math.random().toString(36).slice(2), []);
  const place = () => { const v = w.current; hero.setValue({ x: (v.x - HERO / 2) * k, y: (v.y - HERO / 2) * k }); const f = Array<string>(MOST).fill('.'); for (const o of v.things) { f[o.slot] = o.bad ? 'b' : 'g'; spots[o.slot].setValue({ x: (o.x - THING / 2) * k, y: (o.y - THING / 2) * k }); } const s = f.join(''); if (s !== was.current) { was.current = s; setFaces(s); } };
  const fresh = JSON.stringify([game.kind, game.speed, game.secs]); useEffect(() => { w.current = newWorld(game); setOn(false); setSee({ points: 0, lives: LIVES, left: game.secs, over: false }); place(); }, [fresh, width]);
  const hop = (n: number) => { pop.setValue(n); Animated.timing(pop, { toValue: 0, duration: DUR.quick, easing: Easing.out(Easing.quad), useNativeDriver: true }).start(); };
  const tell = (cs: Cue[]) => { const v = w.current; if (cs.length) setCues(c => ({ point: c.point + (cs.includes('good') ? 1 : 0), hit: c.hit + (cs.includes('bad') ? 1 : 0), move: c.move + (cs.includes('jump') ? 1 : 0), win: c.win + (cs.includes('over') ? 1 : 0) }));
    if (cs.includes('good')) hop(1); if (cs.includes('bad') || (cs.includes('over') && v.lives <= 0)) { hop(-1); buzz(); }
    const left = Math.max(0, Math.ceil(v.secs - v.t)); setSee(s => (s.points === v.points && s.lives === v.lives && s.left === left && s.over === v.over ? s : { points: v.points, lives: v.lives, left, over: v.over })); if (v.over && cs.includes('over')) { setOn(false); onOver?.(v.points); } };
  useFrames(on, ms => { const v = w.current; if (v.kind === 'catch') runTo(v, to.current, ms / 1000); const cs = step(v, ms); place(); tell(cs); });
  const start = () => { w.current = newWorld(game); to.current = W / 2; place(); setSee({ points: 0, lives: LIVES, left: game.secs, over: false }); setOn(true); };
  const at = (e: any): [number, number] => [e.nativeEvent.locationX / k, e.nativeEvent.locationY / k];
  const touch = (e: any, first: boolean) => { if (!on) return; const [x, y] = at(e); if (game.kind === 'catch') to.current = x; else if (first && game.kind === 'jump') { if (jump(w.current)) tell(['jump']); } else if (first) { const c = tapAt(w.current, x, y); if (c) { place(); tell([c]); } } };
  const ink = inkOver(game.look), face = (c: string) => (c === 'b' ? game.bad : game.thing), big = game.kind === 'tap' ? THING * 1.15 : THING;
  return <View style={{ alignSelf: 'center', width, height, borderRadius: 22, overflow: 'hidden', backgroundColor: C.night }}>
    <Scene look={game.look} width={width} height={height} id={id} />
    <View accessible accessibilityRole="button" accessibilityLabel={`${game.title || kindName(game.kind)}. ${kindWords(game.kind)}`} onStartShouldSetResponder={() => on} onMoveShouldSetResponder={() => on} onResponderTerminationRequest={() => false} onResponderGrant={e => touch(e, true)} onResponderMove={e => touch(e, false)} onAccessibilityTap={() => { if (on && game.kind === 'jump' && jump(w.current)) tell(['jump']); }} style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0 }}>
      <View pointerEvents="none" style={{ flex: 1 }}>
        {[...faces].map((c, i) => <Animated.View key={i} style={{ position: 'absolute', left: 0, top: 0, opacity: c === '.' ? 0 : 1, transform: spots[i].getTranslateTransform() }}>{c === '.' ? null : <Figure f={face(c)} size={big * k} />}</Animated.View>)}
        {game.kind === 'tap' ? null : <Animated.View style={{ position: 'absolute', left: 0, top: 0, transform: hero.getTranslateTransform() }}><Animated.View style={{ transform: [{ scale: pop.interpolate({ inputRange: [-1, 0, 1], outputRange: [0.8, 1, 1.2] }) }, { rotate: pop.interpolate({ inputRange: [-1, 0, 1], outputRange: ['-18deg', '0deg', '0deg'] }) }] }}><Figure f={game.hero} size={HERO * k} /></Animated.View></Animated.View>}
      </View></View>
    <View pointerEvents="none" style={{ position: 'absolute', left: S.md, right: S.md, top: S.sm, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
      <Text allowFontScaling={false} style={{ fontSize: 26, fontWeight: '800', color: ink, fontVariant: ['tabular-nums'] }}>{see.points}</Text>
      <View accessible accessibilityLabel={$t(K + 'lives', '{n} lives').replace('{n}', String(see.lives))} style={{ flexDirection: 'row', gap: 3 }}>{Array.from({ length: LIVES }, (_, i) => <View key={i} style={{ opacity: i < see.lives ? 1 : 0.25 }}><Figure f="heart" size={18} /></View>)}</View>
      <Text allowFontScaling={false} style={{ fontSize: 16, fontWeight: '700', color: ink, fontVariant: ['tabular-nums'] }}>{seconds(see.left)}</Text></View>
    {on ? null : <Curtain title={see.over ? (see.lives > 0 ? $t(K + 'time_up', 'Time is up') : $t(K + 'over', 'Game over')) : game.title || kindName(game.kind)} points={see.over ? see.points : null} words={see.over ? undefined : kindWords(game.kind)} go={see.over ? $t(K + 'again', 'Play again') : $t(K + 'play', 'Play')} onGo={start} hero={game.hero} still={rm} />}
    <GameSound cues={[['point', cues.point], ['move', cues.move], ['hit', cues.hit], ['win', cues.win]]} />
  </View>;
}
/** Before and after a round: the hero, the points and one button. */
function Curtain({ title, points, words, go, onGo, hero, still }: { title: string; points: number | null; words?: string; go: string; onGo: () => void; hero: string; still: boolean }) {
  const bob = useRef(new Animated.Value(0)).current; useEffect(() => { if (still) return; const a = Animated.loop(Animated.sequence([Animated.timing(bob, { toValue: 1, duration: DUR.gentle, easing: Easing.inOut(Easing.quad), useNativeDriver: true }), Animated.timing(bob, { toValue: 0, duration: DUR.gentle, easing: Easing.inOut(Easing.quad), useNativeDriver: true })])); a.start(); return () => a.stop(); }, [still]);
  return <View style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0, backgroundColor: 'rgba(11,16,34,.58)', alignItems: 'center', justifyContent: 'center', padding: S.lg, gap: S.sm }}>
    <Animated.View style={{ transform: [{ translateY: bob.interpolate({ inputRange: [0, 1], outputRange: [0, -8] }) }] }}><Figure f={hero} size={72} /></Animated.View>
    <Text accessibilityLiveRegion="polite" style={{ fontSize: vfs(20), fontWeight: '800', color: '#fff', textAlign: 'center' }}>{title}</Text>
    {points !== null ? <Text accessibilityLabel={$t(K + 'points', '{n} points').replace('{n}', String(points))} style={{ fontSize: 44, lineHeight: 50, fontWeight: '800', color: '#FFC53D' }}>{points}</Text> : null}
    {words ? <Text style={{ fontSize: vfs(14), color: 'rgba(255,255,255,.9)', textAlign: 'center' }}>{words}</Text> : null}
    <Btn icon="play" title={go} onPress={onGo} style={{ minWidth: 150 }} /></View>;
}

/** Questions while two run: the person's hero moves with each right answer, the other one with the clock. */
function QuizRace({ game, width, onOver }: { game: Game; width: number; onOver?: (points: number) => void }) {
  const rm = useReduceMotion(), asks = game.asks, n = asks.length; const [on, setOn] = useState(false), [i, setI] = useState(0), [points, setPoints] = useState(0), [right, setRight] = useState(0), [chose, setChose] = useState<number | null>(null), [over, setOver] = useState<'' | 'won' | 'lost'>(''), [cues, setCues] = useState({ point: 0, hit: 0, win: 0 });
  const me = useRef(new Animated.Value(0)).current, other = useRef(new Animated.Value(0)).current, shown = useRef(0), began = useRef(0), late = useRef<any>(null); const id = useMemo(() => 'qz' + Math.random().toString(36).slice(2), []); const track = width - 2 * S.md - 44;
  useEffect(() => () => clearTimeout(late.current), []);
  const start = () => { clearTimeout(late.current); setI(0); setPoints(0); setRight(0); setChose(null); setOver(''); setOn(true); me.setValue(0); other.setValue(0); shown.current = began.current = Date.now(); Animated.timing(other, { toValue: 1, duration: EACH_ASK * Math.max(1, n), easing: Easing.linear, useNativeDriver: true }).start(); };
  const answer = (o: number) => { if (chose !== null || !on) return; const ok = o === asks[i].right, got = quizPoints(ok, Date.now() - shown.current), p = points + got, r = right + (ok ? 1 : 0); setChose(o); setPoints(p); setRight(r); setCues(c => ({ ...c, point: c.point + (ok ? 1 : 0), hit: c.hit + (ok ? 0 : 1) })); if (!ok) buzz();
    Animated.timing(me, { toValue: r / Math.max(1, n), duration: rm ? 0 : DUR.wobble, easing: Easing.out(Easing.back(1.4)), useNativeDriver: true }).start();
    late.current = setTimeout(() => { if (i + 1 < n) { setI(i + 1); setChose(null); shown.current = Date.now(); } else { other.stopAnimation(); setOn(false); setOver(r > 0 && r / n >= rivalAt(Date.now() - began.current, n) ? 'won' : 'lost'); setCues(c => ({ ...c, win: c.win + 1 })); onOver?.(p); } }, ok ? 750 : 1500); };
  const q = asks[Math.min(i, n - 1)]; const lane = (v: Animated.Value, f: string, y: number, label: string) => <View accessible accessibilityLabel={label} style={{ position: 'absolute', left: S.md, right: S.md, top: y, height: 40, borderRadius: 20, backgroundColor: 'rgba(255,255,255,.35)' }}><Animated.View style={{ transform: [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [0, track] }) }] }}><Figure f={f} size={40} /></Animated.View></View>;
  return <View style={{ alignSelf: 'center', width, borderRadius: 22, overflow: 'hidden', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
    <View style={{ height: 116, overflow: 'hidden' }}><View style={{ position: 'absolute', bottom: 0 }}><Scene look={game.look} width={width} height={width * 1.4} id={id} /></View>{lane(me, game.hero, 14, $t(K + 'you_at', 'You: {n} right').replace('{n}', String(right)))}{lane(other, game.hero === 'cloud' ? 'kite' : 'cloud', 62, $t(K + 'rival', 'The other one runs with the clock'))}</View>
    <View style={{ padding: S.md, gap: S.sm, minHeight: 230, justifyContent: 'center' }}>
      {on && q ? <><Text style={T.small}>{$t(K + 'q_of', 'Question {a} of {b}').replace('{a}', String(i + 1)).replace('{b}', String(n))}</Text><Text accessibilityRole="header" accessibilityLiveRegion="polite" style={T.h3}>{q.q}</Text>
        {q.options.map((o, j) => { const good = chose !== null && j === q.right, bad = chose === j && j !== q.right; return <Pressable key={j} accessibilityRole="button" accessibilityState={{ disabled: chose !== null, selected: chose === j }} onPress={() => answer(j)} style={{ minHeight: 48, borderRadius: R.md, borderWidth: 2, borderColor: good ? C.violet : bad ? C.danger : C.line, backgroundColor: good ? C.violetSoft : bad ? C.dangerSoft : C.surface, paddingHorizontal: S.md, flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{o}</Text>{good ? <Icon name="check" size={18} color={C.violet} /> : bad ? <Icon name="close" size={18} color={C.danger} /> : null}</Pressable>; })}</>
        : <View style={{ alignItems: 'center', gap: S.sm }}><Figure f={game.hero} size={64} /><Text accessibilityLiveRegion="polite" style={[T.h2, { textAlign: 'center' }]}>{over === 'won' ? $t(K + 'you_won', 'You won the race') : over ? $t(K + 'other_won', 'The other one was faster') : game.title || kindName('quiz')}</Text>
          {over ? <Text style={T.body}>{$t(K + 'q_end', '{r} of {n} right, {p} points').replace('{r}', String(right)).replace('{n}', String(n)).replace('{p}', String(points))}</Text> : <Text style={T.small}>{kindWords('quiz')}</Text>}<Btn icon="play" title={over ? $t(K + 'again', 'Play again') : $t(K + 'play', 'Play')} disabled={!n} onPress={start} /></View>}
    </View><GameSound cues={[['point', cues.point], ['hit', cues.hit], ['win', cues.win]]} /></View>;
}

// ---------------------------------------------------------------- small pictures of a game: in a list, under a post, in a chat
export function GameThumb({ g, width, height }: { g: Pick<Game, 'hero' | 'thing' | 'look'>; width: number; height: number }) {
  const id = useMemo(() => 'th' + Math.random().toString(36).slice(2), []); const h = Math.min(height * 0.58, width * 0.4);
  return <View style={{ width, height, borderRadius: 14, overflow: 'hidden' }}><View style={{ position: 'absolute', bottom: 0 }}><Scene look={g.look} width={width} height={Math.max(height, width * 1.4)} id={id} /></View>
    <View style={{ position: 'absolute', left: width * 0.14, bottom: height * 0.1 }}><Figure f={g.hero} size={h} /></View><View style={{ position: 'absolute', right: width * 0.14, top: height * 0.14 }}><Figure f={g.thing} size={h * 0.62} /></View>
    <View style={{ position: 'absolute', right: 8, bottom: 8, width: 34, height: 34, borderRadius: 17, backgroundColor: 'rgba(11,16,34,.72)', alignItems: 'center', justifyContent: 'center' }}><Icon name="play" size={16} color="#fff" /></View></View>;
}
/** Under a post in Glow (canvas.madeGame). */
export function MadeGameCard({ post, dark }: { post: any; dark?: boolean }) {
  const on = useSwitch('gameMaker'), games = useSwitch('chatGames'); const g = on && games ? post?.canvas?.madeGame : null; if (!g || typeof g.id !== 'string') return null; const ink = dark ? '#fff' : C.ink;
  return <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'play', 'Play')}: ${g.title}`} onPress={() => openRoute('GameMaker', { id: g.id })} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginVertical: S.sm, marginHorizontal: dark ? 0 : S.md, padding: S.sm, borderRadius: 18, borderWidth: 1, borderColor: dark ? 'rgba(255,255,255,.4)' : C.line, backgroundColor: dark ? 'rgba(0,0,0,.45)' : C.surface }}>
    <GameThumb g={g} width={112} height={84} /><View style={{ flex: 1, minWidth: 0, gap: 2 }}><Text numberOfLines={2} style={{ fontWeight: '800', fontSize: vfs(16), color: ink }}>{g.title}</Text><Text style={{ fontSize: vfs(13), color: dark ? 'rgba(255,255,255,.85)' : C.inkSoft }}>{kindName(g.kind)}</Text><Text style={{ fontWeight: '700', fontSize: vfs(14), color: dark ? '#fff' : C.violet }}>{$t(K + 'play_now', 'Play now')}</Text></View></Pressable>;
}
const known = new Map<string, Promise<Made>>();
/** Asked once for each game, also when the chat shows it again; a game that could not be read is asked again next time. */
const gameOf = (id: string, me: string): Promise<Made> => { const k = `${me}|${id}`; let p = known.get(k); if (!p) { p = call<Made>('GET', `/games/made/${encodeURIComponent(id)}`); p.catch(() => known.delete(k)); if (known.size > 60) known.delete(known.keys().next().value!); known.set(k, p); } return p; };
/** A game in a chat: the token holds only its number, the picture comes from the maker's own choice. */
export function GameChatCard({ id, me }: { id: string; me: boolean }) {
  const who = useSession(s => s.activeId) ?? ''; const [g, setG] = useState<Made | null | 'gone'>(null); useEffect(() => { let live = true; if (online()) gameOf(id, who).then(x => { if (live) setG(x); }).catch(() => { if (live) setG('gone'); }); return () => { live = false; }; }, [id, who]); const ink = me ? '#fff' : CC.ink;
  if (g === 'gone') return <Text style={{ color: ink, fontWeight: '700' }}>{$t(K + 'gone', 'This game is not here any more')}</Text>;
  return <Pressable accessibilityRole="button" accessibilityLabel={g ? `${$t(K + 'play', 'Play')}: ${g.title}` : $t(K + 'a_game', 'A game')} onPress={() => openRoute('GameMaker', { id })} style={{ width: 216, gap: S.xs }}>
    {g ? <GameThumb g={g} width={216} height={132} /> : <View style={{ width: 216, height: 132, borderRadius: 14, backgroundColor: me ? 'rgba(255,255,255,.16)' : CC.tealSoft }} />}
    <Text numberOfLines={2} style={{ fontWeight: '800', fontSize: vfs(15), color: ink }}>{g ? g.title : $t(K + 'a_game', 'A game')}</Text><Text style={{ fontWeight: '700', fontSize: vfs(14), color: me ? ink : CC.teal, textDecorationLine: 'underline' }}>{$t(K + 'play_now', 'Play now')}</Text></Pressable>;
}

// ---------------------------------------------------------------- the pages
type Mine = { kinds: { id: Kind; name: string }[]; figures: string[]; looks: string[]; review: boolean; items: Made[] };
export const GameMaker = withVault('GameMaker', GameMakerScreen);
function GameMakerScreen({ route, navigation }: any) {
  const id: string | undefined = route?.params?.id; return id ? <OneGame key={id} id={id} navigation={navigation} convId={route?.params?.convId} /> : route?.params?.make ? <Maker navigation={navigation} convId={route?.params?.convId} /> : <MyGames navigation={navigation} convId={route?.params?.convId} />;
}
function MyGames({ navigation, convId }: any) {
  const read = useRead<Mine>('/games/made'), d = read.d; useEffect(() => navigation.addListener?.('focus', read.load), [navigation, read.load]);
  return <Page title={$t(K + 'title', 'Game maker')} sub={$t(K + 'sub', 'Your own small game in one minute, without code')} read={read}>{d ? <>
    <Btn icon="plus" title={$t(K + 'make', 'Make a game')} onPress={() => navigation.push('GameMaker', { make: true, convId })} />
    {d.items.length ? d.items.map(g => <Card key={g.id} onPress={() => navigation.push('GameMaker', { id: g.id, convId })}><View style={[line, { gap: S.md }]}><GameThumb g={g} width={104} height={78} /><View style={{ flex: 1, minWidth: 0, gap: 3 }}><Text style={T.h3}>{g.title}</Text><Text style={T.small}>{`${kindName(g.kind)} · ${$t(K + 'played', 'played {n} times').replace('{n}', String(g.plays))}`}</Text>{g.state === 'wait' ? <Tag label={$t(K + 'waits', 'Our staff look at it')} /> : g.state === 'off' ? <Tag label={$t(K + 'no', 'Only for you')} color={C.danger} bg={C.dangerSoft} /> : null}</View></View></Card>)
      : <LoadState empty={$t(K + 'none', 'No games yet. Make your first one: an elephant that catches mangoes, or a quiz about your class.')} />}</> : null}</Page>;
}

function OneGame({ id, navigation, convId }: { id: string; navigation: any; convId?: string }) {
  const p = `/games/made/${encodeURIComponent(id)}`, read = useRead<Made>(p), g = read.d, me = useSession(s => s.activeId); const { run, busy, toast, show } = useDo(); const { width } = usePageWindow(), size = Math.min(width - 2 * S.lg, 420); const [ask, setAsk] = useState<'' | 'send' | 'post' | 'gone'>(''), [best, setBest] = useState<number | null>(null);
  const over = (points: number) => run(() => call<{ best: number; new: boolean; table: Line[] }>('POST', `${p}/score`, { points: Math.min(9999, points) }), undefined, r => { if (g) read.setD({ ...g, table: r.table, plays: g.plays + 1 }); if (r.new) setBest(r.best); });
  const post = (audience: 'circle' | 'public') => run(() => call<{ id: string | null; waits: boolean }>('POST', `${p}/post`, { audience }), undefined, r => { setAsk(''); if (r.waits) { show($t(K + 'post_waits', 'Our staff look at it first. We tell you when everybody can play it.')); void read.load(); } else if (r.id) navigation.push('PostDetail', { id: r.id }); });
  const toChat = () => run(() => chat.sendWords(convId!, gameToken(id)), undefined, () => navigation.pop(2));
  return <Page title={g?.title ?? $t(K + 'a_game', 'A game')} sub={g && !g.mine && g.by ? $t(K + 'by', 'Made by {name}').replace('{name}', g.by.name) : undefined} read={read} toast={toast}>{g ? <>
    <GameField game={g} width={size} onOver={over} />
    {best !== null ? <Text accessibilityLiveRegion="polite" style={[T.h3, { textAlign: 'center', color: C.violet }]}>{$t(K + 'new_best', 'Your new best: {n}').replace('{n}', String(best))}</Text> : null}
    {g.mine && g.state === 'off' ? <Card><Note>{$t(K + 'no_long', 'This game was not allowed for others.')} {g.note}</Note></Card> : null}
    <View style={wrap}>{convId ? <Btn small icon="send" title={$t(K + 'send_here', 'Send in this chat')} disabled={busy} onPress={toChat} /> : <Btn small icon="send" title={$t(K + 'send', 'Send in a chat')} onPress={() => setAsk(ask === 'send' ? '' : 'send')} />}
      {g.mine ? <><Btn small kind="ghost" icon="globe" title={$t(K + 'post', 'Post on Glow')} onPress={() => setAsk(ask === 'post' ? '' : 'post')} /><Btn small kind="ghost" icon="trash" title={$t(K + 'remove', 'Remove')} onPress={() => setAsk('gone')} /></> : <Btn small kind="ghost" icon="flag" title={$t(K + 'report', 'Report')} disabled={busy} onPress={() => run(() => speakUp(call, me, { category: 'violation', targetType: 'madegame', targetId: id, details: g.title }), $t(K + 'reported', 'Reported. Our team looks at it.'))} />}</View>
    {ask === 'send' ? <Card><SendTo words={gameToken(id)} onDone={x => { setAsk(''); show(x); }} /></Card> : null}
    {ask === 'post' ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'post_who', 'Who can play it?')}</Head><View style={wrap}><Btn small title={$t(K + 'my_circle', 'My circle')} disabled={busy} onPress={() => post('circle')} /><Btn small kind="ghost" title={$t(K + 'everybody', 'Everybody')} disabled={busy} onPress={() => post('public')} /></View></Card> : null}
    {ask === 'gone' ? <Sure words={$t(K + 'remove_q', 'Remove this game? Nobody can play it any more.')} yes={$t(K + 'remove', 'Remove')} busy={busy} onNo={() => setAsk('')} onYes={() => run(() => call('DELETE', p), undefined, () => { known.clear(); navigation.goBack(); })} /> : null}
    {g.table?.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'table', 'Best of your friends')}</Head>{g.table.map((x, i) => <Person key={x.who?.id ?? i} who={x.who ? { ...x.who, name: `${i + 1}. ${x.me ? $t(K + 'you', 'You') : x.who.name}` } : null} right={<Text style={[T.h3, { fontVariant: ['tabular-nums'] }]}>{x.best}</Text>} />)}<Note>{$t(K + 'fun', 'Only for fun: nothing is won with points.')}</Note></Card> : null}
    <Btn small kind="ghost" icon="wand" title={$t(K + 'make_mine', 'Make my own game')} onPress={() => navigation.push('GameMaker', { make: true, convId })} style={{ alignSelf: 'flex-start' }} /></> : null}</Page>;
}

type Slot = 'hero' | 'thing' | 'bad'; const isPhoto = (f: string) => !(FIGURES as readonly string[]).includes(f); const blank = (): Ask => ({ q: '', options: ['', ''], right: 0 });
const FIRST: Record<Kind, Pick<Game, 'hero' | 'thing' | 'bad' | 'look'>> = { catch: { hero: 'elephant', thing: 'mango', bad: 'stone', look: 'field' }, jump: { hero: 'auto', thing: 'star', bad: 'cactus', look: 'city' }, tap: { hero: 'cat', thing: 'fish', bad: 'ghost', look: 'night' }, quiz: { hero: 'peacock', thing: 'star', bad: 'cloud', look: 'dawn' } };
/** Making a game: the game itself stays on top and changes with every tap, so a person sees what it becomes. */
function Maker({ navigation, convId }: any) {
  const read = useRead<Mine>('/games/made'), d = read.d; const { run, busy, toast, show } = useDo(); const { width } = usePageWindow(), size = Math.min(width - 2 * S.lg, 300);
  const [g, setG] = useState<Game>({ id: '', title: '', kind: 'catch', ...FIRST.catch, speed: 2, secs: 30, asks: [] }), [tab, setTab] = useState<'game' | 'pics' | 'look'>('game'), [slot, setSlot] = useState<Slot>('hero'), [yes, setYes] = useState(false); const put = (x: Partial<Game>) => setG(v => ({ ...v, ...x })), quiz = g.kind === 'quiz', shown = quiz ? { ...g, asks: cleanAsks(g.asks) } : g;
  const photos = [g.hero, g.thing, g.bad].some(isPhoto), no = lacks(g); const LACK = { title: $t(K + 'l_title', 'Give it a name'), asks: $t(K + 'l_asks', 'Write three questions or more'), answers: $t(K + 'l_answers', 'Each question needs two different answers, and one of them right'), '': '' }[no];
  const slots: [Slot, string][] = quiz ? [['hero', $t(K + 's_hero', 'Who plays')]] : g.kind === 'tap' ? [['thing', $t(K + 's_tap', 'Tap this')], ['bad', $t(K + 's_leave', 'Leave this')]] : [['hero', $t(K + 's_hero', 'Who plays')], ['thing', $t(K + 's_good', 'Good')], ['bad', $t(K + 's_bad', 'Watch out')]]; const now: Slot = slots.some(x => x[0] === slot) ? slot : slots[0][0];
  const photo = () => run(async () => { const f = await pickMedia('gallery', 'images'); return f ? (await uploadMedia(f.uri, f.mime, f.name)).url : null; }, undefined, u => { if (u) put({ [now]: u }); });
  const save = () => { if (no) return show(LACK, 'err'); if (photos && !yes) return show($t(K + 'l_yes', 'Say first that the people in the photo agree'), 'err'); void run(() => call<Made>('POST', '/games/made', { title: g.title.trim(), kind: g.kind, hero: g.hero, thing: g.thing, bad: g.bad, look: g.look, speed: g.speed, secs: g.secs, asks: quiz ? cleanAsks(g.asks) : [], peopleSaidYes: yes }), undefined, x => navigation.replace('GameMaker', { id: x.id, convId })); };
  const ask = (i: number, x: Partial<Ask>) => put({ asks: g.asks.map((a, j) => (j === i ? { ...a, ...x } : a)) });
  return <Page title={$t(K + 'make', 'Make a game')} read={read} toast={toast}>{d ? <>
    {quiz && shown.asks.length < 1 ? <GameThumb g={g} width={size} height={size * 0.6} /> : <GameField game={shown} width={size} />}
    <Segmented options={[{ key: 'game', label: $t(K + 't_game', 'Game') }, { key: 'pics', label: $t(K + 't_pics', 'Figures') }, { key: 'look', label: $t(K + 't_look', 'Place') }]} value={tab} onChange={setTab} />
    {tab === 'game' ? <><Field label={$t(K + 'name', 'Name of the game')} placeholder={$t(K + 'name_p', 'Catch the mangoes')} value={g.title} onChangeText={title => put({ title })} maxLength={40} />
      <View style={wrap}>{d.kinds.map(k => <Pressable key={k.id} accessibilityRole="button" accessibilityState={{ selected: g.kind === k.id }} onPress={() => put({ kind: k.id, ...FIRST[k.id], ...(k.id === 'quiz' && !g.asks.length ? { asks: [blank(), blank(), blank()] } : {}) })} style={{ width: '47%', flexGrow: 1, borderRadius: 16, borderWidth: 2, borderColor: g.kind === k.id ? C.violet : C.line, backgroundColor: g.kind === k.id ? C.violetSoft : C.surface, padding: S.sm, gap: 4 }}><View style={line}><Figure f={FIRST[k.id].hero} size={34} /><Figure f={FIRST[k.id].thing} size={24} /></View><Text style={T.h3}>{kindName(k.id)}</Text><Text style={T.small}>{kindWords(k.id)}</Text></Pressable>)}</View>
      {quiz ? <>{g.asks.map((a, i) => <Card key={i} style={{ gap: S.sm }}><Field label={$t(K + 'q_n', 'Question {n}').replace('{n}', String(i + 1))} value={a.q} onChangeText={q => ask(i, { q })} maxLength={140} />
          {a.options.map((o, j) => <View key={j} style={line}><Pressable accessibilityRole="radio" accessibilityState={{ checked: a.right === j }} accessibilityLabel={$t(K + 'is_right', 'Answer {n} is right').replace('{n}', String(j + 1))} onPress={() => ask(i, { right: j })} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: a.right === j ? C.violet : C.inkSoft, backgroundColor: a.right === j ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{a.right === j ? <Icon name="check" size={14} color={inkOn(C.violet)} /> : null}</View></Pressable><View style={{ flex: 1 }}><Field placeholder={$t(K + 'answer_n', 'Answer {n}').replace('{n}', String(j + 1))} accessibilityLabel={$t(K + 'answer_n', 'Answer {n}').replace('{n}', String(j + 1))} value={o} onChangeText={x => ask(i, { options: a.options.map((y, m) => (m === j ? x : y)) })} maxLength={60} /></View></View>)}
          <View style={wrap}>{a.options.length < 4 ? <Btn small kind="ghost" icon="plus" title={$t(K + 'more_answers', 'One more answer')} onPress={() => ask(i, { options: [...a.options, ''] })} /> : null}{g.asks.length > 3 ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => put({ asks: g.asks.filter((_, j) => j !== i) })} /> : null}</View></Card>)}
          {g.asks.length < 10 ? <Btn small kind="ghost" icon="plus" title={$t(K + 'more_asks', 'One more question')} onPress={() => put({ asks: [...g.asks, blank()] })} style={{ alignSelf: 'flex-start' }} /> : null}</>
        : <><Head>{$t(K + 'speed', 'How fast?')}</Head><View style={wrap}>{([[1, $t(K + 'slow', 'Slow')], [2, $t(K + 'normal', 'Normal')], [3, $t(K + 'fast', 'Fast')]] as [number, string][]).map(([v, l]) => <Chip key={v} label={l} active={g.speed === v} onPress={() => put({ speed: v })} />)}</View><Head>{$t(K + 'long', 'How long?')}</Head><View style={wrap}>{[20, 30, 45, 60].map(v => <Chip key={v} label={seconds(v)} active={g.secs === v} onPress={() => put({ secs: v })} />)}</View></>}</>
      : tab === 'pics' ? <><View style={line}>{slots.map(([s, l]) => <Pressable key={s} accessibilityRole="tab" accessibilityState={{ selected: now === s }} accessibilityLabel={`${l}: ${figureName(g[s])}`} onPress={() => setSlot(s)} style={{ flex: 1, alignItems: 'center', gap: 4, padding: S.sm, borderRadius: 16, borderWidth: 2, borderColor: now === s ? C.violet : C.line, backgroundColor: now === s ? C.violetSoft : C.surface }}><Figure f={g[s]} size={52} /><Text style={[T.small, { fontWeight: '700', color: C.ink, textAlign: 'center' }]}>{l}</Text></Pressable>)}</View>
          <View style={wrap}><Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'my_photo', 'A photo of mine')} disabled={busy} onPress={photo} style={{ width: 60, height: 60, borderRadius: 16, borderWidth: 1.5, borderStyle: 'dashed', borderColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Icon name="camera" size={24} color={C.violet} /></Pressable>
            {FIGURES.map(f => <Pressable key={f} accessibilityRole="button" accessibilityLabel={figureName(f)} accessibilityState={{ selected: g[now] === f }} onPress={() => put({ [now]: f })} style={{ width: 60, height: 60, borderRadius: 16, borderWidth: 2, borderColor: g[now] === f ? C.violet : C.line, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' }}><Figure f={f} size={44} /></Pressable>)}</View>
          {photos ? <ToggleRow label={$t(K + 'people_yes', 'Every person in the photo said yes')} value={yes} onChange={setYes} /> : null}</>
      : <View style={wrap}>{LOOKS.map(l => <Pressable key={l} accessibilityRole="button" accessibilityLabel={lookName(l)} accessibilityState={{ selected: g.look === l }} onPress={() => put({ look: l })} style={{ width: '30%', flexGrow: 1, borderRadius: 16, borderWidth: 3, borderColor: g.look === l ? C.violet : 'transparent', overflow: 'hidden' }}><Scene look={l} width={120} height={96} id={`mk${l}`} /><Text style={[T.small, { textAlign: 'center', fontWeight: '700', color: C.ink, paddingVertical: 4 }]}>{lookName(l)}</Text></Pressable>)}</View>}
    {no ? <Note>{LACK}</Note> : null}<Btn icon="check" title={$t(K + 'keep', 'Keep this game')} disabled={busy || !!no} onPress={save} /></> : null}</Page>;
}

import { OffNote } from '../components/OffNote';
// R44 #8 in-chat mini-games console (OFF by default: features.chatGames must be exactly true).
// Original games, plain RN Views only. Each game has a web route (?s=<route>) and testIDs `game-<id>` (root) and `game-<id>-board`.
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { Icon, type IconName } from '../components/Icon';
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Card, Btn } from '../components/UI';
import { C, T } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { GAMES, gamesOn, gridPlay, gridWinner, hunch, memoryDeck, isPair, QUIZ, quizStep } from '../lib/games';
import { Mo } from '../lib/motionKit';
import nacl from 'tweetnacl';
import '../lib/installRandom';
import { count } from '../lib/plural';

const useOn = () => useConfig(x => gamesOn(x.cfg.features));
const Off = () => <Screen><Header title={$t("app.screens.Games.games", "Games")} /><OffNote text={$t("app.screens.Games.games_are_turned_off", "Games are turned off.")} of={['chatGames']} /></Screen>;
const cell = { width: 84, height: 84, borderRadius: 14, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, alignItems: 'center' as const, justifyContent: 'center' as const };

// 1-100 with no bias (bytes of 200 and over are drawn again); tweetnacl, as a phone's engine has no globalThis.crypto
const roll100 = () => { let n = 255; while (n >= 200) n = nacl.randomBytes(1)[0]; return 1 + (n % 100); };

export function GameConsole({ navigation }: any) {
  const on = useOn(); if (!on) return <Off />;
  return <Screen><View testID="game-console"><Header title={$t("app.screens.Games.games", "Games")} sub={$t("app.screens.Games.played_on_this_phone_nothing_is_sent_to_", "Played on this phone; nothing is sent to the chat.")} />
    <Card onPress={() => navigation.navigate('GamesHub')} style={{ marginBottom: 10 }}><Text style={{ fontWeight: '800', fontSize: 16, color: C.ink }}>{$t("app.screens.Games.all_games", "All games")}</Text><Text style={T.small}>{$t("app.screens.Games.the_full_games_section_rules_and_which_g", "The full Games section: rules, and which games you want to see")}</Text></Card>
    {GAMES.map(g => <Pressable key={g.id} testID={`game-tile-${g.id}`} accessibilityRole="button" accessibilityLabel={`${g.name}, ${g.players}`} onPress={() => navigation.navigate(g.route)} style={{ marginBottom: 10 }}><Ev motionKey="glow.r72_glow_extras_game_tile_flip_in" kind="pop"><Card>
      <Text style={{ fontWeight: '800', fontSize: 16, color: C.ink }}>{g.name}</Text><Text style={T.small}>{g.players}</Text></Card></Ev></Pressable>)}
  </View></Screen>;
}

export function GameGrid() {
  const on = useOn(); const [b, setB] = useState<string[]>(Array(9).fill(''));
  if (!on) return <Off />;
  const w = gridWinner(b); const turn = b.filter(Boolean).length % 2 === 0 ? 'X' : 'O';
  return <Screen><View testID="game-tictactoe"><Header title={$t("app.screens.Games.three_in_a_row", "Three in a Row")} sub={w ? (w === 'draw' ? 'A draw' : `${w} wins`) : `${turn} to play · pass the phone`} />
    <View testID="game-tictactoe-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, width: 268, alignSelf: 'center', marginVertical: 16 }}>
      {b.map((v, i) => <Pressable key={i} testID={`game-tictactoe-cell-${i}`} accessibilityRole="button" accessibilityLabel={`Square ${i + 1}${v ? `, ${v}` : ''}`} onPress={() => setB(gridPlay(b, i))} style={cell}>
        <Text style={{ fontSize: 36, fontWeight: '800', color: v === 'X' ? C.violet : C.ink }}>{v}</Text></Pressable>)}
    </View><Btn title={$t("app.screens.Games.new_game", "New game")} kind="ghost" onPress={() => setB(Array(9).fill(''))} /></View></Screen>;
}

export function GameGuess() {
  const on = useOn(); const [secret, setSecret] = useState(() => roll100()); const [lo, setLo] = useState(1); const [hi, setHi] = useState(100); const [tries, setTries] = useState(0); const [done, setDone] = useState(false);
  const picks = useMemo(() => { const n = 5, step = Math.max(1, Math.floor((hi - lo) / (n - 1))); return Array.from({ length: n }, (_, k) => Math.min(hi, lo + k * step)).filter((x, i, a) => a.indexOf(x) === i); }, [lo, hi]);
  if (!on) return <Off />;
  const guess = (g: number) => { const r = hunch(secret, g); setTries(t => t + 1); if (r === 'right') setDone(true); else if (r === 'higher') setLo(g + 1); else setHi(g - 1); };
  return <Screen><View testID="game-guess"><Header title={$t("app.screens.Games.number_hunch", "Number Hunch")} sub={done ? `Got it in ${tries}!` : `It's between ${lo} and ${hi}`} />
    <Mo motionKey="glow.r72_glow_extras_guess_letter_slot" trigger={tries}><View testID="game-guess-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 16 }}>
      {done ? null : picks.map(x => <Pressable key={x} testID={`game-guess-pick-${x}`} accessibilityRole="button" onPress={() => guess(x)} style={[cell, { width: 64, height: 64 }]}><Text style={{ fontSize: 22, fontWeight: '800', color: C.ink }}>{x}</Text></Pressable>)}
    </View></Mo><Btn title={$t("app.screens.Games.new_number", "New number")} kind="ghost" onPress={() => { setSecret(roll100()); setLo(1); setHi(100); setTries(0); setDone(false); }} /></View></Screen>;
}

const CARD: Record<string, string> = { music: '#5B6CFF', camera: '#0E7490', star: '#E0A100', heart: '#E5484D', bolt: '#C2410C', gift: noGreen('#30A46C'), book: '#8E4EC6', globe: '#2B8CFF' };   // a shape and a colour each
export function GameMemory() {
  const on = useOn(); const [seed, setSeed] = useState(() => Date.now() % 100000); const deck = useMemo(() => memoryDeck(seed), [seed]);
  const [open, setOpen] = useState<number[]>([]); const [found, setFound] = useState<number[]>([]); const [moves, setMoves] = useState(0);
  const flip = useRef<ReturnType<typeof setTimeout> | null>(null); const stop = () => { if (flip.current) clearTimeout(flip.current); flip.current = null; };
  useEffect(() => stop, []);   // no state change after leaving the screen
  if (!on) return <Off />;
  const tap = (i: number) => {
    if (found.includes(i) || open.includes(i) || open.length === 2) return;
    const o = [...open, i]; setOpen(o);
    if (o.length === 2) { setMoves(m => m + 1); if (isPair(deck, o[0], o[1])) { setFound(f => [...f, ...o]); setOpen([]); } else { stop(); flip.current = setTimeout(() => { flip.current = null; setOpen([]); }, 700); } }
  };
  const won = found.length === deck.length;
  return <Screen><View testID="game-memory"><Header title={$t("app.screens.Games.pair_up", "Pair Up")} sub={won ? `All pairs in ${count(moves, $t("app.screens.Games.move_one", "move"), $t("app.screens.Games.move_other", "moves"))}` : `${found.length / 2} of ${deck.length / 2} pairs · ${count(moves, $t("app.screens.Games.move_one", "move"), $t("app.screens.Games.move_other", "moves"))}`} />
    <View testID="game-memory-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, width: 296, alignSelf: 'center', marginVertical: 16 }}>
      {deck.map((f, i) => { const shown = open.includes(i) || found.includes(i); return <Pressable key={i} testID={`game-memory-card-${i}`} accessibilityRole="button" accessibilityLabel={shown ? f : 'Hidden card'} onPress={() => tap(i)} style={[cell, { width: 66, height: 66, backgroundColor: shown ? C.surface : C.violet }]}>
        <Ev motionKey="glow.r72_glow_extras_memory_card_flip" kind="pop" when={shown} trigger={shown}><Ev motionKey="glow.r72_glow_extras_memory_pair_match" kind="pop" when={found.includes(i)} trigger={found.includes(i)}>{shown ? <Icon name={f as IconName} size={30} color={CARD[f]} /> : null}</Ev></Ev></Pressable>; })}
    </View><Btn title={$t("app.screens.Games.new_board", "New board")} kind="ghost" onPress={() => { stop(); setSeed(s => s + 1); setOpen([]); setFound([]); setMoves(0); }} /></View></Screen>;
}

/** features.quizTimer (OFF): each question has QUIZ_SECS; when the bar runs out the answer counts as wrong and the other team plays. */
export const QUIZ_SECS = 20;
function QuizTimer({ i, onEnd }: { i: number; onEnd: () => void }) {
  const [left, setLeft] = useState(QUIZ_SECS); const end = useRef(onEnd); end.current = onEnd;
  useEffect(() => { setLeft(QUIZ_SECS); const t = setInterval(() => setLeft(x => { if (x <= 1) { clearInterval(t); setTimeout(() => end.current(), 0); return 0; } return x - 1; }), 1000); return () => clearInterval(t); }, [i]);
  return <Mo motionKey="glow.r72_glow_extras_quiz_timer_bar" trigger={i} now><View accessibilityRole="progressbar" accessibilityLabel={`${left} seconds left`} style={{ height: 4, borderRadius: 2, backgroundColor: C.track, overflow: 'hidden', marginBottom: 8 }}><View style={{ width: `${(100 * left) / QUIZ_SECS}%`, height: 4, backgroundColor: left <= 5 ? C.danger : C.violet }} /></View></Mo>;
}
export function GameQuiz() {
  const on = useOn(); const [st, setSt] = useState<{ i: number; score: [number, number]; done: boolean; right?: boolean }>({ i: 0, score: [0, 0], done: false });
  const timed = useConfig(c => (c.cfg.features as any).quizTimer === true);
  if (!on) return <Off />;
  const q = QUIZ[st.i];
  return <Screen><View testID="game-quiz"><Header title={$t("app.screens.Games.team_quiz", "Team Quiz")} sub={`Team A ${st.score[0]} · Team B ${st.score[1]}`} />
    <View testID="game-quiz-board" style={{ marginVertical: 16 }}>
      {st.done || !q ? <Mo motionKey="glow.r72_glow_extras_quiz_score_count" now><Text style={{ fontSize: 20, fontWeight: '800', color: C.ink }}>{st.score[0] === st.score[1] ? 'A tie!' : st.score[0] > st.score[1] ? 'Team A wins' : 'Team B wins'}</Text></Mo> : <>
        <Text style={T.small}>{st.i % 2 === 0 ? 'Team A' : 'Team B'} {$t("app.screens.Games.answers", "answers")}{st.right === undefined ? '' : st.right ? ' · last one was right' : ' · last one was wrong'}</Text>
        {timed ? <QuizTimer i={st.i} onEnd={() => setSt(s => s.done ? s : quizStep(s, -1))} /> : null}
        <Text style={{ fontSize: 18, fontWeight: '800', color: C.ink, marginVertical: 10 }}>{q.q}</Text>
        {q.a.map((a, k) => <View key={a} testID={`game-quiz-answer-${k}`}><Btn kind="ghost" title={a} onPress={() => setSt(quizStep(st, k))} style={{ marginBottom: 8 }} /></View>)}</>}
    </View><Btn title={$t("app.screens.Games.play_again", "Play again")} kind="ghost" onPress={() => setSt({ i: 0, score: [0, 0], done: false })} /></View></Screen>;
}

export const SCREENS = { GameConsole, GameGrid, GameGuess, GameMemory, GameQuiz };

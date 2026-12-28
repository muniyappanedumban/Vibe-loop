import { skylineOn, skyTint } from '../theme/skylineTheme';
import { OffNote } from '../components/OffNote';
// R51 batch 2: Pallanguzhi, This or That, Emoji Mystery, Riddle Battle, Quick Quiz Duel — plain Views, pass-the-phone/solo,
// each OFF unless the admin turned it on (chatGames AND game_<id> exactly true). Our own questions only.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Btn, Field, Card } from '../components/UI';
import { C, T, S, INK_ON_LIGHT } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { gamesOn } from '../lib/games';
import { pzNew, pzMove, pzMine } from '../lib/games5/pallanguzhi';
import { THIS_OR_THAT, EMOJI, RIDDLES, DUEL, isRight, duelPoints } from '../lib/games5/content';

const useAllowed = (id: string) => useConfig(x => gamesOn(x.cfg.features) && x.cfg.features[`game_${id}`] === true);
/** Three tap choices: the answer and two other answers from the same set, in an order fixed by the question number (no network, no random). */
export function pickChoices(items: { a: string }[], i: number): string[] {
  const others = items.map(x => x.a).filter(a => a !== items[i].a); const two = [others[(i * 7 + 3) % others.length], others[(i * 11 + 5) % others.length]].filter((v, k, a) => v && a.indexOf(v) === k);
  const all = [items[i].a, ...two]; const k = i % all.length; return [...all.slice(k), ...all.slice(0, k)];
}
const Off = ({ title, id }: { title: string; id: string }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.Games5b.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', `game_${id}`]} /></Screen>;
const pit = { width: 40, height: 40, borderRadius: 20, alignItems: 'center' as const, justifyContent: 'center' as const, borderWidth: 1, borderColor: C.line };

export function GamePallanguzhi() {
  const on = useAllowed('pallanguzhi'); const [s, setS] = useState(pzNew);
  if (!on) return <Off title={$t("app.screens.Games5b.pallanguzhi", "Pallanguzhi")} id="pallanguzhi" />;
  const row = (idx: number[]) => <View style={{ flexDirection: 'row', gap: 6, justifyContent: 'center' }}>{idx.map(i => <Pressable key={i} accessibilityRole="button" accessibilityLabel={`Pit ${i + 1}, ${s.pits[i]} seeds`} disabled={!pzMine(s, i) || !s.pits[i]} onPress={() => setS(pzMove(s, i))}
    style={[pit, { backgroundColor: pzMine(s, i) && s.pits[i] ? skyTint('#FFF4D6') : C.surface }]}><Text style={{ fontWeight: '800', color: C.ink }}>{s.pits[i]}</Text></Pressable>)}</View>;
  return <Screen><View testID="game-pallanguzhi"><Header title={$t("app.screens.Games5b.pallanguzhi", "Pallanguzhi")} sub={s.over ? `Done · ${s.store[0]} – ${s.store[1]}` : `Player ${s.turn + 1} · stores ${s.store[0]} – ${s.store[1]}`} />
    {!s.over ? <Btn small kind="ghost" title={$t("app.screens.Games5b.play_for_me_first_open_pit", "Play for me (first open pit)")} onPress={() => { const k = Array.from({ length: 14 }, (_, i) => i).find(i => pzMine(s, i) && s.pits[i] > 0); if (k !== undefined) setS(pzMove(s, k)); }} style={{ marginTop: S.sm }} /> : null}
    <View testID="game-pallanguzhi-board" style={{ gap: S.md, marginVertical: S.lg, padding: S.md, borderRadius: 20, backgroundColor: '#8B5A2B22' }}>
      {row([13, 12, 11, 10, 9, 8, 7])}{row([0, 1, 2, 3, 4, 5, 6])}</View>
    <Text style={T.small}>{$t("app.screens.Games5b.tap_one_of_your_pits_bottom_row_for_play", "Tap one of your pits (bottom row for player 1, top for player 2). Seeds are sown one by one; a pit that reaches 4 is yours.")}</Text>
    <Btn kind="ghost" title={$t("app.screens.Games5b.new_game", "New game")} onPress={() => setS(pzNew())} style={{ marginTop: S.sm }} /></View></Screen>;
}

export function GameThisOrThat() {
  const on = useAllowed('thisorthat'); const [i, setI] = useState(0); const [picks, setPicks] = useState<number[]>([]);
  if (!on) return <Off title={$t("app.screens.Games5b.this_or_that", "This or That")} id="thisorthat" />;
  const q = THIS_OR_THAT[i];
  return <Screen><View testID="game-thisorthat"><Header title={$t("app.screens.Games5b.this_or_that", "This or That")} sub={q ? `${i + 1} of ${THIS_OR_THAT.length} · no right or wrong` : 'Your picks'} />
    <View testID="game-thisorthat-board" style={{ gap: S.md, marginVertical: S.lg }}>
      {q ? q.map((o, k) => <Pressable key={o} accessibilityRole="button" onPress={() => { setPicks(p => [...p, k]); setI(i + 1); }} style={{ padding: S.lg, borderRadius: 18, ...(skylineOn() ? { backgroundColor: k ? C.violetSoft : C.surface, borderWidth: 1, borderColor: C.line } : { backgroundColor: k ? '#EEF2FF' : '#FFF4D6' }), alignItems: 'center' }}><Text style={{ fontSize: 20, fontWeight: '800', color: C.ink }}>{o}</Text></Pressable>)
        : THIS_OR_THAT.map((p, k) => <Text key={k} style={T.small}>{p[picks[k]]}</Text>)}
    </View>{!q ? <Btn kind="ghost" title={$t("app.screens.Games5b.play_again", "Play again")} onPress={() => { setI(0); setPicks([]); }} /> : null}</View></Screen>;
}

function Guessing({ id, title, items }: { id: string; title: string; items: { q: string; a: string; alt?: string[] }[] }) {
  const on = useAllowed(id); const [i, setI] = useState(0); const [g, setG] = useState(''); const [score, setScore] = useState(0); const [last, setLast] = useState<string | null>(null);
  if (!on) return <Off title={title} id={id} />;
  const it = items[i]; const choices = it ? pickChoices(items, i) : [];
  const answer = (v: string) => { const ok = isRight(v, it.a, it.alt); setLast(ok ? 'Right!' : `It was: ${it.a}`); if (ok) setScore(x => x + 1); setG(''); setI(i + 1); };
  const check = () => { const ok = isRight(g, it.a, it.alt); setLast(ok ? 'Right!' : `It was: ${it.a}`); if (ok) setScore(x => x + 1); setG(''); setI(i + 1); };
  return <Screen><View testID={`game-${id}`}><Header title={title} sub={it ? `${i + 1} of ${items.length} · score ${score}` : `Done · ${score} of ${items.length}`} />
    <View testID={`game-${id}-board`} style={{ marginVertical: S.lg }}>
      {last ? <Text style={[T.small, { marginBottom: S.sm }]}>{last}</Text> : null}
      {it ? <><Text style={{ fontSize: 28, textAlign: 'center', marginBottom: S.md, color: C.ink }}>{it.q}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'center', marginBottom: S.md }}>{choices.map(c => <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} key={c} accessibilityRole="button" accessibilityLabel={`Answer ${c}`} onPress={() => answer(c)} style={{ paddingVertical: S.sm, paddingHorizontal: S.md, borderRadius: 14, backgroundColor: skylineOn() ? C.violetSoft : '#EEF2FF' }}><Text style={{ fontWeight: '700', color: skylineOn() ? C.ink : INK_ON_LIGHT }}>{c}</Text></Pressable>)}</View>
        <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Games5b.tap_an_answer_or_type_your_own", "Tap an answer, or type your own")}</Text><Field value={g} onChangeText={setG} placeholder={$t("app.screens.Games5b.your_answer", "Your answer")} maxLength={40} /><Btn title={$t("app.screens.Games5b.answer", "Answer")} disabled={!g.trim()} onPress={check} /></> : null}
    </View>{!it ? <Btn kind="ghost" title={$t("app.screens.Games5b.play_again", "Play again")} onPress={() => { setI(0); setScore(0); setLast(null); }} /> : null}</View></Screen>;
}
export const GameEmoji = () => <Guessing id="emojimystery" title={$t("app.screens.Games5b.emoji_mystery", "Emoji Mystery")} items={EMOJI.map(e => ({ q: e.clue, a: e.answer, alt: e.alt }))} />;
export const GameRiddles = () => <Guessing id="riddles" title={$t("app.screens.Games5b.riddle_battle", "Riddle Battle")} items={RIDDLES.map(r => ({ q: r.q, a: r.a, alt: r.alt }))} />;

export function GameDuel() {
  const on = useAllowed('quizduel'); const [i, setI] = useState(0); const [pl, setPl] = useState(0); const [sc, setSc] = useState([0, 0]); const t0 = useRef(Date.now());
  useEffect(() => { t0.current = Date.now(); }, [i, pl]);
  if (!on) return <Off title={$t("app.screens.Games5b.quick_quiz_duel", "Quick Quiz Duel")} id="quizduel" />;
  const q = DUEL[i];
  const pick = (k: number) => { const pts = duelPoints(k === q.ok, Date.now() - t0.current); setSc(s => s.map((v, j) => (j === pl ? v + pts : v))); if (pl === 0) setPl(1); else { setPl(0); setI(i + 1); } };
  return <Screen><View testID="game-quizduel"><Header title={$t("app.screens.Games5b.quick_quiz_duel", "Quick Quiz Duel")} sub={q ? `Q${i + 1} · Player ${pl + 1} · ${sc[0]} – ${sc[1]}` : sc[0] === sc[1] ? 'A tie!' : `Player ${sc[0] > sc[1] ? 1 : 2} wins · ${sc[0]} – ${sc[1]}`} />
    <View testID="game-quizduel-board" style={{ marginVertical: S.lg }}>
      {q ? <><Text style={{ fontSize: 18, fontWeight: '800', color: C.ink, marginBottom: S.md }}>{q.q}</Text>{q.a.map((a, k) => <Btn key={a} kind="ghost" title={a} onPress={() => pick(k)} style={{ marginBottom: S.sm }} />)}
        <Text style={T.small}>{$t("app.screens.Games5b.pass_the_phone_after_each_answer_faster_", "Pass the phone after each answer. Faster right answers score more.")}</Text></> : null}
    </View>{!q ? <Btn kind="ghost" title={$t("app.screens.Games5b.play_again", "Play again")} onPress={() => { setI(0); setPl(0); setSc([0, 0]); }} /> : null}</View></Screen>;
}

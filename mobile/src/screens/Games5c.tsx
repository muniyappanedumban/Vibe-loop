import { sayWith } from '../lib/sayWith';
import { readOn } from '../lib/contrast';
import { skyTint } from '../theme/skylineTheme';
import { OffNote } from '../components/OffNote';
// R51 batch 3 (16 games): skill games on one timing meter, the two race boards, three team games, Antakshari, Draw & Guess.
// Plain RN Views only; each OFF unless the admin turned it on (chatGames AND game_<id> exactly true); pass-the-phone where 2+.
import { SkyGlyph } from '../components/SkyGlyph';
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions } from 'react-native';
import { Screen, Header, Btn, Field, Card } from '../components/UI';
import { C, T, S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { gamesOn } from '../lib/games';
import { useReduceMotion } from '../lib/motion';
import { SKILL, accuracy, points, skNew, skTap, meterAt, type SkillId } from '../lib/games5/skill';
import { pickCoin, type Shot } from '../lib/games5/skillScene';
import { openCowries } from '../lib/games5/raceBoard';
import { SkillScene } from '../components/SkillScene';
import { Cowries, PawnMark, RaceBoard } from '../components/RaceBoard';
import { RACE, raceNew, raceMove, throwValue, type RaceId } from '../lib/games5/race';
import { kabaddiRaid, khoTag, lagoriKnock, lagoriRebuilt, addScore, type TeamScore } from '../lib/games5/team';
import { chains, lastLetter, CHAIN_WORDS, wordsFor } from '../lib/games5/words';
import { WORDS, pixNew, pixToggle, pixClear } from '../lib/games5/pixel';
import { isRight } from '../lib/games5/content';

const useAllowed = (id: string) => useConfig(x => gamesOn(x.cfg.features) && x.cfg.features[`game_${id}`] === true);
const Off = ({ title, id }: { title: string; id: string }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.Games5c.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', `game_${id}`]} /></Screen>;
const PC = ['#3E63DD', '#E5484D', '#30A46C', '#F5A524'];

function SkillGame({ id }: { id: SkillId }) {
  const on = useAllowed(id); const def = SKILL[id]; const [players, setPlayers] = useState(1); const [s, setS] = useState(() => skNew(id, 1));
  const [pos, setPos] = useState(0); const t0 = useRef(Date.now()); const rm = useReduceMotion(); const { width } = useWindowDimensions();
  const [shot, setShot] = useState<Shot | null>(null); const won = useRef<number[][]>([]);      // the picture only: which stones, squares, marbles or coins each player already took
  useEffect(() => { if (!on || s.over) return; const h = setInterval(() => setPos(meterAt(Date.now() - t0.current, rm ? 3200 : 1600)), 50); return () => clearInterval(h); }, [on, s.over, rm]);
  if (!on) return <Off title={def.name} id={id} />;
  const [a, b] = def.target; const good = !!shot && points(id, shot.acc) > 0;
  const start = (n: number) => { setS(skNew(id, n)); setShot(null); won.current = []; };
  const tap = () => { const acc = accuracy(id, pos), pts = points(id, acc), mine = won.current[s.turn] ?? (won.current[s.turn] = []), pick = id === 'pocketcarrom' ? pickCoin(mine, pts) : mine.length;
    setShot({ k: (shot?.k ?? 0) + 1, acc, had: id === 'paperboat' ? s.score[s.turn] : mine.length, gone: [...mine], pick }); if (pts > 0) mine.push(pick); setS(skTap(s, pos)); };
  const said = shot ? (good ? $t('app.screens.Games5c.good', 'Well done.') : $t('app.screens.Games5c.missed', 'Missed this time.')) : '';
  return <Screen><View testID={`game-${id}`}><Header title={def.name} sub={s.over ? `Done · ${s.score.map((x, i) => `P${i + 1} ${x}`).join(' · ')}` : `Round ${s.round + 1} of ${s.rounds}${players > 1 ? ` · Player ${s.turn + 1}` : ''} · ${s.score.join(' – ')}`} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{[1, 2, 3, 4].map(n => <Btn key={n} small kind={players === n ? 'prism' : 'ghost'} title={n === 1 ? 'Solo' : `${n} players`} onPress={() => { setPlayers(n); start(n); }} />)}</View>
    <SkillScene id={id} shot={shot} width={Math.min(width - 32, 420)} still={rm} label={`${def.name}. ${said}`} />
    <Text accessibilityLiveRegion="polite" style={[T.small, { textAlign: 'center', marginTop: S.sm, minHeight: 20 }]}>{said}</Text>
    <View testID={`game-${id}-board`} style={{ height: 56, borderRadius: 14, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, marginVertical: S.sm, overflow: 'hidden' }}>
      <View style={{ position: 'absolute', left: `${a}%`, width: `${b - a}%`, top: 0, bottom: 0, backgroundColor: noGreen('#30A46C') + '44' }} />
      <View style={{ position: 'absolute', left: `${pos}%`, width: 6, marginLeft: -3, top: 0, bottom: 0, backgroundColor: C.ink }} />
    </View>
    <Text style={T.small}>{$t("app.screens.Games5c.tap_when_the_line_is_inside_the_green_ba", "Tap when the line is inside the coloured band. The closer to its centre, the better.")}</Text>
    {!s.over ? <Btn title={def.verb} onPress={tap} style={{ marginTop: S.md }} /> : <Btn kind="ghost" title={$t("app.screens.Games5c.play_again", "Play again")} onPress={() => { start(players); t0.current = Date.now(); }} style={{ marginTop: S.md }} />}
    {s.log.map((l, i) => <Text key={i} style={T.small}>{l}</Text>)}
  </View></Screen>;
}
export const GameGilli = () => <SkillGame id="gillidanda" />; export const GameLattu = () => <SkillGame id="lattu" />; export const GamePlane = () => <SkillGame id="paperplane" />;
export const GameFiveStones = () => <SkillGame id="fivestones" />; export const GameNondi = () => <SkillGame id="nondi" />; export const GameKancha = () => <SkillGame id="kancha" />;
export const GameCarromTarget = () => <SkillGame id="carromtarget" />; export const GamePocketCarrom = () => <SkillGame id="pocketcarrom" />; export const GameBoat = () => <SkillGame id="paperboat" />;

function RaceGame({ id }: { id: RaceId }) {
  const on = useAllowed(id); const [r, setR] = useState(() => raceNew(id, 2)); const [thr, setThr] = useState<number | null>(null); const rm = useReduceMotion(); const { width } = useWindowDimensions();
  if (!on) return <Off title={RACE[id].name} id={id} />;
  const len = RACE[id].len; const move = (k: number) => { if (thr == null || r.winner != null) return; setR(raceMove(r, k, thr)); setThr(null); };
  return <Screen><View testID={`game-${id}`}><Header title={RACE[id].name} sub={r.winner != null ? `Player ${r.winner + 1} wins` : `Player ${r.turn + 1}${thr != null ? ` threw ${thr}` : ' to throw'}`} />
    <RaceBoard r={r} colors={PC} width={Math.min(width - 32, 420)} still={rm} canMove={thr != null && r.winner == null} onPawn={move} label={RACE[id].name} />
    {thr != null ? <View style={{ marginTop: S.sm }}><Cowries open={openCowries(thr)} /></View> : null}
    <View testID={`game-${id}-board`} style={{ gap: S.sm, marginVertical: S.md }}>
      {r.pawns.map((ps, p) => <View key={p} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={{ width: 24, fontWeight: '800', color: readOn(PC[p], C.bg) }}>P{p + 1}</Text>
        {ps.map((st, k) => <Pressable key={k} accessibilityRole="button" accessibilityLabel={`Pawn ${k + 1} of player ${p + 1}, ${st < 0 ? 'waiting outside' : st >= len ? 'finished' : `step ${st} of ${len}`}`} disabled={p !== r.turn || thr == null || r.winner != null}
          onPress={() => move(k)} style={{ flex: 1, minHeight: 48, flexDirection: 'row', gap: 4, borderRadius: 10, borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center', backgroundColor: p === r.turn && thr != null ? skyTint('#FFF4D6') : C.surface }}>
          <PawnMark c={PC[p]} size={24} id={`${id}m${p}${k}`} />{st < 0 ? null : <Text style={{ fontWeight: '700', color: C.ink }}>{st >= len ? <SkyGlyph name="check" off="✓" size={16} /> : st}</Text>}</Pressable>)}</View>)}
    </View>
    <Text style={T.small}>{sayWith($t('app.screens.Games5c.throw_the_4_cowries_a_4_or_an_8_none_fac_x', "Throw the 4 cowries. A 4 or an 8 (none face up) lets a pawn in and gives another throw. Land exactly on {x} to finish."), len)}</Text>
    {r.winner == null && thr == null ? <Btn title={$t("app.screens.Games5c.throw_cowries", "Throw cowries")} onPress={() => setThr(throwValue([0, 1, 2, 3].filter(() => Math.random() < 0.5).length))} style={{ marginTop: S.md }} /> : null}
    {thr != null && r.winner == null ? <Btn kind="ghost" title={$t("app.screens.Games5c.no_move_pass", "No move — pass")} onPress={() => { setR({ ...r, turn: (r.turn + 1) % r.players }); setThr(null); }} style={{ marginTop: S.sm }} /> : null}
    {r.winner != null ? <Btn kind="ghost" title={$t("app.screens.Games5c.new_game", "New game")} onPress={() => setR(raceNew(id, 2))} /> : null}
  </View></Screen>;
}
export const GameAshta = () => <RaceGame id="ashtachamma" />; export const GameChowka = () => <RaceGame id="chowkabara" />;

function TeamRound({ id, title, a, b, play, how }: { id: string; title: string; a: [string, number[]]; b: [string, number[]]; play: (x: number, y: number, side: 0 | 1) => [number, number]; how: string }) {
  const on = useAllowed(id); const [sc, setSc] = useState<TeamScore>([0, 0]); const [rnd, setRnd] = useState(0); const [x, setX] = useState<number | null>(null); const [msg, setMsg] = useState('');
  if (!on) return <Off title={title} id={id} />;
  const side = (rnd % 2) as 0 | 1; const over = rnd >= 10;
  return <Screen><View testID={`game-${id}`}><Header title={title} sub={over ? `Done · Team A ${sc[0]} – Team B ${sc[1]}` : `Round ${rnd + 1} of 10 · Team ${side ? 'B' : 'A'} attacks · ${sc[0]} – ${sc[1]}`} />
    <View testID={`game-${id}-board`} style={{ marginVertical: S.md, gap: S.sm }}>
      {!over ? <><Text style={T.h3}>{x == null ? a[0] : b[0]}</Text><View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
        {(x == null ? a[1] : b[1]).map(v => <Btn key={v} small kind="ghost" title={String(v)} onPress={() => { if (x == null) { setX(v); return; } const [att, def] = play(x, v, side); let s2 = addScore(sc, side, att); s2 = addScore(s2, side ? 0 : 1, def); setSc(s2); setMsg(`+${att} attack · +${def} defence`); setX(null); setRnd(rnd + 1); }} />)}
      </View>{x != null ? <Text style={T.small}>{$t("app.screens.Games5c.pass_the_phone_the_other_team_chooses_wi", "Pass the phone — the other team chooses without looking.")}</Text> : null}</> : <Btn kind="ghost" title={$t("app.screens.Games5c.play_again", "Play again")} onPress={() => { setSc([0, 0]); setRnd(0); setMsg(''); }} />}
      {msg ? <Text style={T.small}>{msg}</Text> : null}
    </View><Text style={T.small}>{how}</Text></View></Screen>;
}
export const GameKabaddi = () => <TeamRound id="kabaddi" title={$t("app.screens.Games5c.mini_kabaddi", "Mini Kabaddi")} a={['Raider: how many to tag?', [1, 2, 3]]} b={['Defence: how many hold back?', [0, 1, 2, 3]]}
  play={(t, h) => { const r = kabaddiRaid(t, h); return [r.raider, r.defence]; }} how="The raider scores each tag the defence didn't hold back for; if the defence holds back enough, they tackle and score." />;
export const GameKhoKho = () => <TeamRound id="khokho" title={$t("app.screens.Games5c.kho_kho_chase", "Kho Kho Chase")} a={['Runner: pick a lane', [1, 2, 3, 4]]} b={['Chaser: pick a lane', [1, 2, 3, 4]]}
  play={(run, ch) => (khoTag(ch, run) ? [0, 1] : [1, 0])} how="The runner scores by escaping; the chasers score a tag when they pick the same lane." />;
export const GameLagori = () => <TeamRound id="lagori" title={$t("app.screens.Games5c.lagori", "Lagori")} a={['Thrower: aim (1 = wide … 5 = centre)', [1, 2, 3, 4, 5]]} b={['Taggers: seconds they hold the ball', [2, 4, 6, 8, 10]]}
  play={(aim, hold) => { const down = lagoriKnock(aim / 5); return lagoriRebuilt(down, 14 - hold) ? [1, 0] : [0, 1]; }} how="Knock the seven stones, then rebuild them before the taggers get you. A better aim knocks more stones but takes longer to rebuild." />;

export function GameAntakshari() {
  const on = useAllowed('antakshari'); const [lines, setLines] = useState<{ t: string; by: 0 | 1; pass?: boolean }[]>([]); const [txt, setTxt] = useState(''); const [err, setErr] = useState('');
  if (!on) return <Off title={$t("app.screens.Games5c.antakshari", "Antakshari")} id="antakshari" />;
  const team = (lines.length % 2) as 0 | 1; const prev = [...lines].reverse().find(l => !l.pass)?.t ?? ''; const need = prev ? lastLetter(prev).toUpperCase() : '';
  return <Screen><View testID="game-antakshari"><Header title={$t("app.screens.Games5c.antakshari", "Antakshari")} sub={`Team ${team ? 'B' : 'A'} · ${lines.filter(l => l.by === 0 && !l.pass).length} – ${lines.filter(l => l.by === 1 && !l.pass).length}`} />
    <Text style={T.small}>{$t("app.screens.Games5c.sing_a_line_that_starts_with_the_last_le", "Sing a line that starts with the last letter of the other team’s line, then type the first words here. The app checks the letter only; songs are never played or stored. Sing songs you wrote or that you may sing.")}</Text>
    <View testID="game-antakshari-board" style={{ marginVertical: S.md, alignItems: 'center' }}>
      <View style={{ width: 96, height: 96, borderRadius: 48, backgroundColor: skyTint(team ? '#E0F2F1' : '#FFF4D6'), alignItems: 'center', justifyContent: 'center', marginBottom: S.sm }}><Text style={{ fontSize: 44, fontWeight: '800', color: C.ink }} accessibilityLabel={need ? `Next letter ${need}` : 'Any letter'}>{need || <SkyGlyph name="star" off="★" size={44} />}</Text></View>
      <Text style={T.small}>{need ? `Team ${team ? 'B' : 'A'}: start with “${need}”` : `Team ${team ? 'B' : 'A'} starts: any line`}</Text>
      {lines.slice(-6).map((l, i) => <Text key={i} style={[T.small, { alignSelf: 'stretch' }]}>{l.by ? 'B' : 'A'}: {l.pass ? 'passed' : l.t}</Text>)}</View>
    <Field value={txt} onChangeText={t => { setTxt(t); setErr(''); }} placeholder={$t("app.screens.Games5c.first_words_of_your_line", "First words of your line")} maxLength={80} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <Btn small kind="ghost" title={`Pass to Team ${team ? 'A' : 'B'}`} onPress={() => { setLines([...lines, { t: '', by: team, pass: true }]); setTxt(''); setErr(''); }} style={{ marginBottom: S.sm }} />
    <Btn title={$t("app.screens.Games5c.done_singing", "Done singing")} disabled={!txt.trim()} onPress={() => { if (!chains(prev, txt)) return setErr('That doesn’t start with the right letter'); setLines([...lines, { t: txt.trim(), by: team }]); setTxt(''); }} />
  </View></Screen>;
}

export function GameDraw() {
  const on = useAllowed('drawguess'); const [p, setP] = useState(() => pixNew(16)); const [word, setWord] = useState(() => WORDS[Math.floor(Math.random() * WORDS.length)]); const [show, setShow] = useState(true); const [g, setG] = useState(''); const [msg, setMsg] = useState('');
  if (!on) return <Off title={$t("app.screens.Games5c.draw_guess", "Draw & Guess")} id="drawguess" />;
  const cell = 20;
  return <Screen><View testID="game-drawguess"><Header title={$t("app.screens.Games5c.draw_guess", "Draw & Guess")} sub={show ? `Drawer: draw “${word}” — then hide it` : 'Guessers: what is it?'} />
    <View testID="game-drawguess-board" style={{ flexDirection: 'row', flexWrap: 'wrap', width: cell * 16 + 2/* the border: without it a row held 15 cells and drawings shifted */, alignSelf: 'center', marginVertical: S.md, borderWidth: 1, borderColor: C.line }}>
      {p.on.map((v, i) => <Pressable accessibilityRole="button" key={i} accessibilityLabel={`Cell ${i + 1}`} disabled={!show} onPress={() => setP(pixToggle(p, i))} style={{ width: cell, height: cell, backgroundColor: v ? C.ink : C.surface }} />)}
    </View>
    {show ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={$t("app.screens.Games5c.clear", "Clear")} onPress={() => setP(pixClear(p))} /><Btn small title={$t("app.screens.Games5c.hide_the_word_and_pass", "Hide the word and pass")} onPress={() => setShow(false)} /></View>
      : <><Field value={g} onChangeText={setG} placeholder={$t("app.screens.Games5c.your_guess", "Your guess")} maxLength={30} /><Btn title={$t("app.screens.Games5c.guess", "Guess")} disabled={!g.trim()} onPress={() => { setMsg(isRight(g, word) ? `Right! It was ${word}` : 'Not yet — try again'); setG(''); }} />
        <Btn small kind="ghost" title={$t("app.screens.Games5c.new_word", "New word")} onPress={() => { setWord(WORDS[Math.floor(Math.random() * WORDS.length)]); setP(pixNew(16)); setShow(true); setMsg(''); }} style={{ marginTop: S.sm }} /></>}
    {msg ? <Text style={T.small}>{msg}</Text> : null}
  </View></Screen>;
}

/** Word Chain on one phone (R51; the in-chat version stays in ChatGames). Tap a word or type your own; each word starts with the last letter of the one before. */
export function GameWordChain() {
  const on = useAllowed('wordchain'); const [used, setUsed] = useState<string[]>([]); const [txt, setTxt] = useState(''); const [err, setErr] = useState('');
  if (!on) return <Off title={$t("app.screens.Games5c.word_chain", "Word Chain")} id="wordchain" />;
  const prev = used[used.length - 1] ?? ''; const need = prev ? lastLetter(prev).toUpperCase() : ''; const offer = wordsFor(prev, used);
  const play = (w: string) => { const v = w.trim().toLowerCase(); if (!chains(prev, v)) return setErr(`Start with “${need}”`); if (used.includes(v)) return setErr('Already used'); setUsed([...used, v]); setTxt(''); setErr(''); };
  return <Screen><View testID="game-wordchain"><Header title={$t("app.screens.Games5c.word_chain", "Word Chain")} sub={`${used.length} words · Player ${(used.length % 2) + 1}`} />
    <View testID="game-wordchain-board" style={{ alignItems: 'center', marginVertical: S.md }}>
      <View style={{ width: 96, height: 96, borderRadius: 24, backgroundColor: skyTint('#EEF2FF'), alignItems: 'center', justifyContent: 'center', transform: [{ rotate: '-4deg' }] }}><Text style={{ fontSize: 44, fontWeight: '800', color: C.ink }}>{need || <SkyGlyph name="star" off="★" size={44} />}</Text></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: 'center', marginTop: S.md }}>{used.slice(-8).map((w, i) => <Text key={i} style={{ paddingHorizontal: S.sm, paddingVertical: 4, borderRadius: 10, backgroundColor: skyTint(i % 2 ? '#E0F2F1' : '#FFF4D6'), color: C.ink, fontWeight: '700' }}>{w}</Text>)}</View>
    </View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'center', marginBottom: S.sm }}>{offer.map(w => <Btn key={w} small kind="ghost" title={w} onPress={() => play(w)} />)}</View>
    <Field value={txt} onChangeText={t => { setTxt(t); setErr(''); }} placeholder={need ? `A word starting with ${need}` : 'Any word to start'} maxLength={30} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <Btn title={$t("app.screens.Games5c.play_word", "Play word")} disabled={!txt.trim()} onPress={() => play(txt)} />
    {used.length ? <Btn kind="ghost" title={$t("app.screens.Games5c.new_game", "New game")} onPress={() => { setUsed([]); setErr(''); }} style={{ marginTop: S.sm }} /> : null}
  </View></Screen>;
}

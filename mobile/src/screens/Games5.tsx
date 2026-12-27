import { OffNote } from '../components/OffNote';
// R51 batch 1: Dots & Boxes, Snakes & Ladders, Reaction Race, Colour Sequence, Maze Escape — plain RN Views (no canvas),
// pass-the-phone or solo, each OFF unless the admin turned it on (chatGames AND game_<id> exactly true).
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Btn, Card } from '../components/UI';
import { C, T, S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { gamesOn } from '../lib/games';
import { dbNew, dbPlay, dbOver, dbScores } from '../lib/games5/dotsBoxes';
import { rrNew, rrStart, rrTap, rrDone, rrAverage } from '../lib/games5/reaction';
import { csNew, csPress, COLOURS } from '../lib/games5/colorSequence';
import { mzNew, mzMove, mzOut } from '../lib/games5/maze';

const useAllowed = (id: string) => useConfig(x => gamesOn(x.cfg.features) && x.cfg.features[`game_${id}`] === true);
const Off = ({ title, id }: { title: string; id: string }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.Games5.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', `game_${id}`]} /></Screen>;
const P = ['#3E63DD', '#E5484D', '#30A46C', '#F5A524'];

export function GameDots() {
  const on = useAllowed('dotsboxes'); const [s, setS] = useState(() => dbNew(3, 2));
  if (!on) return <Off title={$t("app.screens.Games5.dots_boxes", "Dots & Boxes")} id="dotsboxes" />;
  const sc = dbScores(s); const cell = 64, dot = 10, n = s.n;
  const line = (k: string, st: any) => <Pressable key={k} accessibilityRole="button" accessibilityLabel={`Line ${k}`} onPress={() => setS(dbPlay(s, k))} style={[{ position: 'absolute', borderRadius: 4, backgroundColor: k in s.lines ? P[s.lines[k]] : C.line }, st]} />;
  const els: React.ReactNode[] = [];
  for (let r = 0; r <= n; r++) for (let c = 0; c < n; c++) els.push(line(`h ${r} ${c}`, { left: c * cell + dot, top: r * cell, width: cell - dot, height: dot }));
  for (let r = 0; r < n; r++) for (let c = 0; c <= n; c++) els.push(line(`v ${r} ${c}`, { left: c * cell, top: r * cell + dot, width: dot, height: cell - dot }));
  s.boxes.forEach((b, i) => b != null && els.push(<View key={`b${i}`} style={{ position: 'absolute', left: (i % n) * cell + dot, top: Math.floor(i / n) * cell + dot, width: cell - dot, height: cell - dot, backgroundColor: P[b], opacity: 0.25 }} />));
  return <Screen><View testID="game-dotsboxes"><Header title={$t("app.screens.Games5.dots_boxes", "Dots & Boxes")} sub={dbOver(s) ? `Done · ${sc[0]} – ${sc[1]}` : `Player ${s.turn + 1} · ${sc[0]} – ${sc[1]}`} />
    <View testID="game-dotsboxes-board" style={{ width: n * cell + dot, height: n * cell + dot, alignSelf: 'center', marginVertical: S.lg }}>{els}</View>
    <Btn kind="ghost" title={$t("app.screens.Games5.new_game", "New game")} onPress={() => setS(dbNew(3, 2))} /></View></Screen>;
}

// Snakes & Ladders is now the drawn Moksha Patam showcase (R75): src/screens/MokshaPatam.tsx.
export { GameSnakes } from './MokshaPatam';

export function GameReaction() {
  const on = useAllowed('reaction'); const [s, setS] = useState(rrNew); const [now, setNow] = useState(0); const t = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (t.current) clearTimeout(t.current); }, []);
  if (!on) return <Off title={$t("app.screens.Games5.reaction_race", "Reaction Race")} id="reaction" />;
  const start = () => { const d = 800 + Math.floor(Math.random() * 2500); const n0 = Date.now(); setS(x => rrStart(x, n0, d)); if (t.current) clearTimeout(t.current); t.current = setTimeout(() => setNow(Date.now()), d); };
  const green = s.goAt != null && now >= s.goAt;
  return <Screen><View testID="game-reaction"><Header title={$t("app.screens.Games5.reaction_race", "Reaction Race")} sub={rrDone(s) ? `Average ${rrAverage(s) ?? '—'} ms · misses ${s.times.filter(x => x == null).length}` : `Round ${s.round + 1} of 5`} />
    <Pressable testID="game-reaction-board" accessibilityRole="button" accessibilityLabel={s.goAt == null ? 'Start' : green ? 'Tap now' : 'Wait'} onPress={() => { if (rrDone(s)) return; if (s.goAt == null) return start(); setS(rrTap(s, Date.now())); setNow(0); }}
      style={{ height: 320, borderRadius: 20, marginVertical: S.lg, alignItems: 'center', justifyContent: 'center', backgroundColor: s.goAt == null ? C.surface : green ? noGreen('#30A46C') : '#E5484D' }}>
      <Text style={{ fontSize: 22, fontWeight: '800', color: s.goAt == null ? C.ink : '#fff' }}>{rrDone(s) ? 'Done' : s.goAt == null ? 'Tap to start' : green ? 'TAP!' : 'Wait for green…'}</Text></Pressable>
    <Btn kind="ghost" title={$t("app.screens.Games5.play_again", "Play again")} onPress={() => { setS(rrNew()); setNow(0); }} /></View></Screen>;
}

export function GameColours() {
  const on = useAllowed('colorsequence'); const [seed, setSeed] = useState(() => Date.now() % 100000); const [s, setS] = useState(() => csNew(seed)); const [show, setShow] = useState(true);
  if (!on) return <Off title={$t("app.screens.Games5.colour_sequence", "Colour Sequence")} id="colorsequence" />;
  return <Screen><View testID="game-colorsequence"><Header title={$t("app.screens.Games5.colour_sequence", "Colour Sequence")} sub={s.over ? `Out · best ${s.best}` : show ? `Remember ${s.seq.length}` : `Your turn · ${s.input.length}/${s.seq.length}`} />
    {show && !s.over ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.md }}>{s.seq.map((c, i) => <View key={i} style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: COLOURS[c] }} />)}</View> : null}
    {show && !s.over ? <Btn title={$t("app.screens.Games5.i_ve_got_it", "I've got it")} onPress={() => setShow(false)} /> : null}
    <View testID="game-colorsequence-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12, width: 260, alignSelf: 'center', marginVertical: S.lg }}>
      {COLOURS.map((col, i) => <Pressable key={col} accessibilityRole="button" accessibilityLabel={`Colour ${i + 1}`} disabled={show || s.over} onPress={() => { const n = csPress(s, i, seed); setS(n); if (n.seq.length > s.seq.length) setShow(true); }}
        style={{ width: 124, height: 124, borderRadius: 20, backgroundColor: col, opacity: show || s.over ? 0.5 : 1 }} />)}
    </View>
    <Btn kind="ghost" title={$t("app.screens.Games5.new_game", "New game")} onPress={() => { const n = Date.now() % 100000; setSeed(n); setS(csNew(n)); setShow(true); }} /></View></Screen>;
}

export function GameMaze() {
  const on = useAllowed('maze'); const [lvl, setLvl] = useState(1); const [seed] = useState(() => Date.now() % 100000);
  const start = useMemo(() => mzNew(4 + lvl, 4 + lvl, seed + lvl), [lvl, seed]); const [m, setM] = useState(start);
  useEffect(() => { setM(start); }, [start]);
  if (!on) return <Off title={$t("app.screens.Games5.maze_escape", "Maze Escape")} id="maze" />;
  const size = Math.floor(300 / m.w); const out = mzOut(m);
  return <Screen><View testID="game-maze"><Header title={$t("app.screens.Games5.maze_escape", "Maze Escape")} sub={out ? `Out in ${m.moves} moves` : `Level ${lvl} · reach the corner square`} />
    <View testID="game-maze-board" style={{ width: size * m.w, height: size * m.h, alignSelf: 'center', marginVertical: S.md }}>
      {m.walls.map((w, i) => <View key={i} style={{ position: 'absolute', left: (i % m.w) * size, top: Math.floor(i / m.w) * size, width: size, height: size, borderTopWidth: w[0] ? 2 : 0, borderRightWidth: w[1] ? 2 : 0, borderBottomWidth: w[2] ? 2 : 0, borderLeftWidth: w[3] ? 2 : 0, borderColor: C.ink, backgroundColor: i === m.at ? '#3E63DD' : i === m.w * m.h - 1 ? noGreen('#30A46C') : 'transparent' }} />)}
    </View>
    <View style={{ alignItems: 'center', gap: 6 }}>
      <Btn small title={$t("app.screens.Games5.up", "Up")} onPress={() => setM(mzMove(m, 'up'))} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><Btn small title={$t("app.screens.Games5.left", "Left")} onPress={() => setM(mzMove(m, 'left'))} /><Btn small title={$t("app.screens.Games5.down", "Down")} onPress={() => setM(mzMove(m, 'down'))} /><Btn small title={$t("app.screens.Games5.right", "Right")} onPress={() => setM(mzMove(m, 'right'))} /></View>
    </View>
    {out ? <Btn title={$t("app.screens.Games5.next_level", "Next level")} onPress={() => setLvl(l => Math.min(l + 1, 10))} style={{ marginTop: S.md }} /> : null}
  </View></Screen>;
}

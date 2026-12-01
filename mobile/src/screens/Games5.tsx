// R51 batch 1: Dots & Boxes, Snakes & Ladders, Reaction Race, Colour Sequence, Maze Escape — plain RN Views (no canvas),
// pass-the-phone or solo, each OFF unless the admin turned it on (chatGames AND game_<id> exactly true).
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Btn } from '../components/UI';
import { C, T, S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { gamesOn } from '../lib/games';
import { dbNew, dbPlay, dbOver, dbScores } from '../lib/games5/dotsBoxes';
import { slNew, slMove, JUMPS } from '../lib/games5/snakeLadder';
import { rrNew, rrStart, rrTap, rrDone, rrAverage } from '../lib/games5/reaction';
import { csNew, csPress, COLOURS } from '../lib/games5/colorSequence';
import { mzNew, mzMove, mzOut } from '../lib/games5/maze';

const useAllowed = (id: string) => useConfig(x => gamesOn(x.cfg.features) && x.cfg.features[`game_${id}`] === true);
const Off = ({ title }: { title: string }) => <Screen><Header title={title} /><Text style={T.small}>This game is turned off by VibeLoop.</Text></Screen>;
const P = ['#3E63DD', '#E5484D', '#30A46C', '#F5A524'];

export function GameDots() {
  const on = useAllowed('dotsboxes'); const [s, setS] = useState(() => dbNew(3, 2));
  if (!on) return <Off title="Dots & Boxes" />;
  const sc = dbScores(s); const cell = 64, dot = 10, n = s.n;
  const line = (k: string, st: any) => <Pressable key={k} accessibilityRole="button" accessibilityLabel={`Line ${k}`} onPress={() => setS(dbPlay(s, k))} style={[{ position: 'absolute', borderRadius: 4, backgroundColor: k in s.lines ? P[s.lines[k]] : C.line }, st]} />;
  const els: React.ReactNode[] = [];
  for (let r = 0; r <= n; r++) for (let c = 0; c < n; c++) els.push(line(`h ${r} ${c}`, { left: c * cell + dot, top: r * cell, width: cell - dot, height: dot }));
  for (let r = 0; r < n; r++) for (let c = 0; c <= n; c++) els.push(line(`v ${r} ${c}`, { left: c * cell, top: r * cell + dot, width: dot, height: cell - dot }));
  s.boxes.forEach((b, i) => b != null && els.push(<View key={`b${i}`} style={{ position: 'absolute', left: (i % n) * cell + dot, top: Math.floor(i / n) * cell + dot, width: cell - dot, height: cell - dot, backgroundColor: P[b], opacity: 0.25 }} />));
  return <Screen><View testID="game-dotsboxes"><Header title="Dots & Boxes" sub={dbOver(s) ? `Done · ${sc[0]} – ${sc[1]}` : `Player ${s.turn + 1} · ${sc[0]} – ${sc[1]}`} />
    <View testID="game-dotsboxes-board" style={{ width: n * cell + dot, height: n * cell + dot, alignSelf: 'center', marginVertical: S.lg }}>{els}</View>
    <Btn kind="ghost" title="New game" onPress={() => setS(dbNew(3, 2))} /></View></Screen>;
}

export function GameSnakes() {
  const on = useAllowed('snakeladder'); const [s, setS] = useState(() => slNew(2));
  if (!on) return <Off title="Snakes & Ladders" />;
  const roll = () => setS(slMove(s, 1 + Math.floor(Math.random() * 6)));
  const cells = Array.from({ length: 100 }, (_, i) => 100 - i);
  return <Screen><View testID="game-snakeladder"><Header title="Snakes & Ladders" sub={s.winner != null ? `Player ${s.winner + 1} wins` : `Player ${s.turn + 1} to roll${s.last ? ` · rolled ${s.last.roll}: ${s.last.from} → ${s.last.to}` : ''}`} />
    <View testID="game-snakeladder-board" style={{ flexDirection: 'row', flexWrap: 'wrap', width: 330, alignSelf: 'center', marginVertical: S.md }}>
      {cells.map(n => { const who = s.pos.map((p, i) => (p === n ? i : -1)).filter(i => i >= 0); const j = JUMPS[n];
        return <View key={n} style={{ width: 33, height: 33, borderWidth: 0.5, borderColor: C.line, alignItems: 'center', justifyContent: 'center', backgroundColor: j ? (j > n ? '#E9F7EF' : '#FDECEC') : C.surface }}>
          <Text style={{ fontSize: 9, color: C.inkSoft }}>{n}</Text>{who.length ? <Text style={{ fontSize: 12, fontWeight: '800', color: P[who[0]] }}>{who.map(w => w + 1).join('')}</Text> : null}</View>; })}
    </View>
    <Text style={T.small}>Green squares climb, red squares slide down. Exactly 100 wins; a 6 rolls again.</Text>
    {s.winner == null ? <Btn title="Roll" onPress={roll} style={{ marginTop: S.sm }} /> : <Btn kind="ghost" title="New game" onPress={() => setS(slNew(2))} style={{ marginTop: S.sm }} />}
  </View></Screen>;
}

export function GameReaction() {
  const on = useAllowed('reaction'); const [s, setS] = useState(rrNew); const [now, setNow] = useState(0); const t = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (t.current) clearTimeout(t.current); }, []);
  if (!on) return <Off title="Reaction Race" />;
  const start = () => { const d = 800 + Math.floor(Math.random() * 2500); const n0 = Date.now(); setS(x => rrStart(x, n0, d)); if (t.current) clearTimeout(t.current); t.current = setTimeout(() => setNow(Date.now()), d); };
  const green = s.goAt != null && now >= s.goAt;
  return <Screen><View testID="game-reaction"><Header title="Reaction Race" sub={rrDone(s) ? `Average ${rrAverage(s) ?? '—'} ms · misses ${s.times.filter(x => x == null).length}` : `Round ${s.round + 1} of 5`} />
    <Pressable testID="game-reaction-board" accessibilityRole="button" accessibilityLabel={s.goAt == null ? 'Start' : green ? 'Tap now' : 'Wait'} onPress={() => { if (rrDone(s)) return; if (s.goAt == null) return start(); setS(rrTap(s, Date.now())); setNow(0); }}
      style={{ height: 320, borderRadius: 20, marginVertical: S.lg, alignItems: 'center', justifyContent: 'center', backgroundColor: s.goAt == null ? C.surface : green ? '#30A46C' : '#E5484D' }}>
      <Text style={{ fontSize: 22, fontWeight: '800', color: s.goAt == null ? C.ink : '#fff' }}>{rrDone(s) ? 'Done' : s.goAt == null ? 'Tap to start' : green ? 'TAP!' : 'Wait for green…'}</Text></Pressable>
    <Btn kind="ghost" title="Play again" onPress={() => { setS(rrNew()); setNow(0); }} /></View></Screen>;
}

export function GameColours() {
  const on = useAllowed('colorsequence'); const [seed, setSeed] = useState(() => Date.now() % 100000); const [s, setS] = useState(() => csNew(seed)); const [show, setShow] = useState(true);
  if (!on) return <Off title="Colour Sequence" />;
  return <Screen><View testID="game-colorsequence"><Header title="Colour Sequence" sub={s.over ? `Out · best ${s.best}` : show ? `Remember ${s.seq.length}` : `Your turn · ${s.input.length}/${s.seq.length}`} />
    {show && !s.over ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.md }}>{s.seq.map((c, i) => <View key={i} style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: COLOURS[c] }} />)}</View> : null}
    {show && !s.over ? <Btn title="I've got it" onPress={() => setShow(false)} /> : null}
    <View testID="game-colorsequence-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12, width: 260, alignSelf: 'center', marginVertical: S.lg }}>
      {COLOURS.map((col, i) => <Pressable key={col} accessibilityRole="button" accessibilityLabel={`Colour ${i + 1}`} disabled={show || s.over} onPress={() => { const n = csPress(s, i, seed); setS(n); if (n.seq.length > s.seq.length) setShow(true); }}
        style={{ width: 124, height: 124, borderRadius: 20, backgroundColor: col, opacity: show || s.over ? 0.5 : 1 }} />)}
    </View>
    <Btn kind="ghost" title="New game" onPress={() => { const n = Date.now() % 100000; setSeed(n); setS(csNew(n)); setShow(true); }} /></View></Screen>;
}

export function GameMaze() {
  const on = useAllowed('maze'); const [lvl, setLvl] = useState(1); const [seed] = useState(() => Date.now() % 100000);
  const start = useMemo(() => mzNew(4 + lvl, 4 + lvl, seed + lvl), [lvl, seed]); const [m, setM] = useState(start);
  useEffect(() => { setM(start); }, [start]);
  if (!on) return <Off title="Maze Escape" />;
  const size = Math.floor(300 / m.w); const out = mzOut(m);
  return <Screen><View testID="game-maze"><Header title="Maze Escape" sub={out ? `Out in ${m.moves} moves` : `Level ${lvl} · reach the green square`} />
    <View testID="game-maze-board" style={{ width: size * m.w, height: size * m.h, alignSelf: 'center', marginVertical: S.md }}>
      {m.walls.map((w, i) => <View key={i} style={{ position: 'absolute', left: (i % m.w) * size, top: Math.floor(i / m.w) * size, width: size, height: size, borderTopWidth: w[0] ? 2 : 0, borderRightWidth: w[1] ? 2 : 0, borderBottomWidth: w[2] ? 2 : 0, borderLeftWidth: w[3] ? 2 : 0, borderColor: C.ink, backgroundColor: i === m.at ? '#3E63DD' : i === m.w * m.h - 1 ? '#30A46C' : 'transparent' }} />)}
    </View>
    <View style={{ alignItems: 'center', gap: 6 }}>
      <Btn small title="Up" onPress={() => setM(mzMove(m, 'up'))} />
      <View style={{ flexDirection: 'row', gap: 6 }}><Btn small title="Left" onPress={() => setM(mzMove(m, 'left'))} /><Btn small title="Down" onPress={() => setM(mzMove(m, 'down'))} /><Btn small title="Right" onPress={() => setM(mzMove(m, 'right'))} /></View>
    </View>
    {out ? <Btn title="Next level" onPress={() => setLvl(l => Math.min(l + 1, 10))} style={{ marginTop: S.md }} /> : null}
  </View></Screen>;
}

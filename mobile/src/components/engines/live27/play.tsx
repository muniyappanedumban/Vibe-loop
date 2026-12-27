// The seven light games (owner 26 Dec 2026, engines 108 to 114, all OFF, on top of Games; backend app/live27/crowd.py and app/live_games.py). Drawn by g_crowd.js.
// Alone they are pages of the engines list; with friends they are games of a chat (ChatGameRoom), on the sessions and the live line the chat games have. Nothing can be won.
import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Text, View } from 'react-native';
import { absUrl } from '../../../chat/media';
import type { ChatGame } from '../../../lib/chatGames';
import { call, useSession } from '../../../lib/api';
import { t as $t, useSwitch } from '../../../lib/config';
import { blocksOf, goodRun, HOCKEY, lostOf, overOf, puzzleOf, ringOwner, runFrom, standOf, turnOf, type Run, type Table } from '../../../lib/live27/play';
import type { LiveKey } from '../../../lib/liveEngines';
import { onEvent } from '../../../lib/realtime';
import { tabAlias } from '../../../lib/tabs';
import { useLiveGame } from '../../../lib/useGameLink';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { Btn, Chip, Field, Row } from '../../UI';
import { useCovered } from '../../VaultGate';
import { LivePhoto } from '../LivePhoto';
import { Failed, small } from '../LiveReal';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.play.';
const Note = ({ s }: { s: string }) => <Text style={[T.small, { color: C.inkSoft }]}>{s}</Text>;
type Act = (name: string, val: string | number | boolean) => void;

/** A game with buttons under it that do what a finger in the picture does, and a line that is read aloud after each. */
function Play({ engine, data, album, pad, onAct, navigation, bare }: { engine: LiveKey; data: Record<string, unknown>; album?: string[]; pad: [string, string][]; onAct?: Act; navigation: any; bare?: boolean }) {
  const [cmd, setCmd] = useState<[number, string]>([0, '']), [said, setSaid] = useState('');
  return <View style={{ gap: S.sm }}>
    <LivePhoto engine={engine} navigation={navigation} bare={bare} real={{ data: { ...data, cmd }, album, look: true }} onAct={(a, v) => (a === 'said' ? setSaid(String(v)) : onAct?.(a, v))} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'center' }}>{pad.map(([k, title]) => <Btn key={k} small kind="ghost" title={title} onPress={() => setCmd(c => [c[0] + 1, k])} />)}</View>
    {said && pad.length ? <Text style={[T.small, { textAlign: 'center' }]} accessibilityLiveRegion="polite">{said}</Text> : null}
  </View>;
}
const left = () => $t(K + 'left', 'Left'), right = () => $t(K + 'right', 'Right'), start = () => $t(K + 'start', 'Start');
const InChat = ({ navigation, s }: { navigation: any; s: string }) => <View style={{ gap: S.sm }}><Note s={s} /><Btn kind="ghost" icon="chat" title={$t(K + 'to_chats', 'Choose a chat')} onPress={() => navigation.navigate(tabAlias('Chats'))} /></View>;

// ---------------- ghost run ----------------
function Ghost({ run, who, onRun, navigation, bare }: { run: Run | null; who: string; onRun: (r: Run) => void; navigation: any; bare?: boolean }) {
  const at = useRef<unknown>('');
  return <Play engine="ghostRun" navigation={navigation} bare={bare} data={{ run, who }} pad={[['go', start()], ['left', left()], ['mid', $t(K + 'middle', 'Middle')], ['right', right()]]} onAct={(a, v) => { if (a === 'rx') at.current = v; if (a === 'rt') { const r = runFrom(at.current, v); if (r) onRun(r); } }} />;
}
function useMyRun(): [Run | null | undefined, (r: Run) => void] {
  const me = useSession(s => s.activeId), key = `vl_ghost_${me}`; const [run, setRun] = useState<Run | null | undefined>(undefined);
  useEffect(() => { let on = true; setRun(undefined); AsyncStorage.getItem(key).then(r => goodRun(JSON.parse(r ?? 'null'))).catch(() => null).then(r => { if (on) setRun(r); }); return () => { on = false; }; }, [key]);
  return [run, r => { setRun(r); AsyncStorage.setItem(key, JSON.stringify(r)).catch(() => {}); }];
}
function GhostRun({ navigation }: any) {
  const [run, keep] = useMyRun(); if (run === undefined) return <ListLoading />;
  return <View style={{ gap: S.md }}><Ghost run={run} who="" onRun={keep} navigation={navigation} /><InChat navigation={navigation} s={$t(K + 'ghost_note', 'Your last run stays on this phone. To race a friend, open a chat and start Ghost run under its games.')} /></View>;
}
type Rooms = { g: ChatGame; me: string | null; nameOf: (id?: string) => string; move: (m: unknown) => void; navigation: any };
function GhostRoom({ g, me, nameOf, move, navigation }: Rooms) {
  const runs: ({ by: string } & Run)[] = (g.state?.runs ?? []).filter((r: any) => goodRun(r)), others = runs.filter(r => r.by !== me), [pick, setPick] = useState<string | null>(null), [mine, setMine] = useState<Run | null>(null); const cur = others.find(r => r.by === pick) ?? others[others.length - 1] ?? null, shown = runs.some(r => r.by === me);
  if (!g.mine) return <Note s={g.state?.count ? $t(K + 'runs_wait', 'Runs shown in this game: {n}. Join to race them.').replace('{n}', String(g.state.count)) : $t(K + 'no_runs_join', 'Nobody has shown a run yet.')} />;
  return <View style={{ gap: S.sm }}>
    {others.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{others.map(r => <Chip key={r.by} label={nameOf(r.by)} active={cur?.by === r.by} onPress={() => setPick(r.by)} />)}</View> : null}
    {others.length ? null : <Note s={$t(K + 'no_runs', 'No friend has shown a run yet. Run first, and show them yours.')} />}
    <Ghost run={cur ? { s: cur.s, x: cur.x, t: cur.t } : null} who={cur ? nameOf(cur.by) : ''} onRun={setMine} navigation={navigation} bare />
    {mine && g.status === 'open' ? <Btn title={shown ? $t(K + 'show_new', 'Show this run instead of my last one') : $t(K + 'show_run', 'Show this run to the players')} onPress={() => { move(mine); setMine(null); }} /> : null}
    {shown ? <Btn small kind="ghost" title={$t(K + 'take_back', 'Take my run back')} onPress={() => move({ drop: true })} /> : null}
    <Note s={$t(K + 'run_note', 'Only where you ran and when is shown, to the players of this game. It is gone when you take it back or leave.')} />
  </View>;
}

// ---------------- alone ----------------
const Pose = ({ navigation }: any) => <View style={{ gap: S.md }}><Play engine="shadowPose" navigation={navigation} data={{}} pad={[['go', start()], ['next', $t(K + 'next_limb', 'Next hand or foot')], ['left', left()], ['right', right()], ['up', $t(K + 'up', 'Up')], ['down', $t(K + 'down', 'Down')]]} /><Note s={$t(K + 'pose_note', 'You move the drawn figure. The camera is not used.')} /></View>;
function Flyer({ navigation }: any) {
  const covered = useCovered(), [shut, setShut] = useState(0);      // another page, another app or the lock: the microphone closes
  useEffect(() => { const off = () => setShut(n => n + 1), away = navigation?.addListener?.('blur', off), app = AppState.addEventListener('change', s => { if (s !== 'active') off(); }); return () => { away?.(); app.remove(); }; }, [navigation]); useEffect(() => { if (covered) setShut(n => n + 1); }, [covered]);
  if (covered) return null;
  return <View style={{ gap: S.md }}><Play engine="voiceFlyer" navigation={navigation} data={{ mic: true, shut }} pad={[['go', start()], ['up', $t(K + 'up', 'Up')], ['down', $t(K + 'down', 'Down')], ['on', $t(K + 'fly_on', 'Fly on')]]} /><Note s={$t(K + 'flyer_note', 'With your voice, only how loud you are is measured, on this phone and only during a flight. Nothing is recorded or sent.')} /></View>;
}
function useToday() { const [d, setD] = useState(() => puzzleOf(Date.now())); useEffect(() => { const t = setInterval(() => setD(puzzleOf(Date.now())), 60_000); return () => clearInterval(t); }, []); return d; }
const Laser = ({ day, to, onAct, navigation, bare }: { day: number; to: string; onAct?: Act; navigation: any; bare?: boolean }) => <Play key={day} engine="laserLine" navigation={navigation} bare={bare} data={{ day, to }} onAct={onAct} pad={[['next', $t(K + 'next_mirror', 'Next mirror')], ['turn', $t(K + 'turn_mirror', 'Turn it')]]} />;
const LaserLine = ({ navigation }: any) => <View style={{ gap: S.md }}><Laser day={useToday()} to="" navigation={navigation} /><InChat navigation={navigation} s={$t(K + 'laser_note', 'One puzzle a day, the same for everybody. To send it to a friend, open a chat and start Laser line under its games.')} /></View>;
function LaserRoom({ g, me, nameOf, move, navigation }: Rooms) {
  const done: { by: string; turns: number }[] = g.state?.done ?? [], by = g.players[0] === me ? g.players[1] : g.players[0]; if (!g.mine && g.status === 'open') return <Note s={$t(K + 'laser_join', 'Join to solve the puzzle of the day.')} />;
  return <View style={{ gap: S.sm }}><Laser day={g.state?.day ?? 1} to={by ? nameOf(by) : ''} navigation={navigation} bare onAct={(a, v) => { if (a === 'solved' && g.status === 'open' && !done.some(d => d.by === me)) move({ turns: Math.min(999, Number(v)) }); }} />
    {done.map(d => <Row key={d.by} icon="check" title={nameOf(d.by)} sub={$t(K + 'solved_in', 'says: solved, turns {n}').replace('{n}', String(d.turns))} />)}{done.length ? null : <Note s={$t(K + 'nobody_solved', 'Nobody has solved it yet.')} />}</View>;
}

// ---------------- secret door ----------------
const SecretDoor = ({ navigation }: any) => <View style={{ gap: S.sm }}><Text style={T.body}>{$t(K + 'door_how', 'One heavy door with four rings. Each of you turns your own rings, and it opens only when all four are set. Whoever makes the door writes what is behind it.')}</Text><InChat navigation={navigation} s={$t(K + 'door_note', 'Two to four people. Open a chat and start Secret door under its games.')} /></View>;
function DoorRoom({ g, me, nameOf, move, navigation }: Rooms) {
  const s = g.state ?? {}, at: number[] = s.at ?? [0, 0, 0, 0], [live, setLive] = useState<Record<number, number>>({}), [say, setSay] = useState(''); const seq = useRef(0), two = g.players.length > 1, open = !!s.open;
  useEffect(() => { setLive({}); }, [g.version]);
  useEffect(() => onEvent('game.tick', (ev: any) => { const p = ev?.gid === g.id ? ev.m?.p : null, t = Array.isArray(p) ? turnOf(p.join()) : null; if (t && ringOwner(g.players, t.ring) === ev.from) setLive(x => ({ ...x, [t.ring]: t.at })); }) as any, [g.id, g.players]);
  /* the buttons turn a ring ten degrees at a time: only where it stops goes to the server, not each tap */
  const last = useRef<{ t: { ring: number; at: number }; h: ReturnType<typeof setTimeout> } | null>(null), send = useRef(move); send.current = move;
  const flush = useCallback(() => { const l = last.current; if (!l) return; clearTimeout(l.h); last.current = null; send.current(l.t); }, []); useEffect(() => flush, [flush]);
  const put = (t: { ring: number; at: number }) => { if (last.current && last.current.t.ring !== t.ring) flush(); if (last.current) clearTimeout(last.current.h); last.current = { t, h: setTimeout(flush, 450) }; };
  const mine = [0, 1, 2, 3].map(i => !!me && ringOwner(g.players, i) === me), who = [0, 1, 2, 3].map(i => nameOf(ringOwner(g.players, i)));
  return <View style={{ gap: S.sm }}>
    {!!me && s.maker === me && !open && g.status === 'open' ? <View style={{ gap: S.sm }}><Field label={$t(K + 'behind', 'What is behind the door')} value={say} maxLength={26} onChangeText={setSay} /><Btn small kind="ghost" title={$t(K + 'put_behind', 'Put it behind the door')} disabled={!say.trim()} onPress={() => { move({ say: say.trim() }); setSay(''); }} /></View> : null}
    {s.said && !open ? <Note s={$t(K + 'something', 'Something is written behind this door.')} /> : null}
    {open || two || s.together ? <Play engine="secretDoor" navigation={navigation} bare data={{ at: at.map((a, i) => (mine[i] ? a : live[i] ?? a)), mine, who, open, found: s.found ?? '' }} pad={open ? [] : [['left', $t(K + 'ring_left', 'Turn my ring left')], ['right', $t(K + 'ring_right', 'Turn my ring right')]]}
      onAct={(a, v) => { const t = turnOf(v); if (!t || !mine[t.ring] || g.status !== 'open') return; if (a === 'set') put(t); if (a === 'turn' && two) call('POST', `/games/${encodeURIComponent(g.id)}/tick`, { seq: ++seq.current, m: { p: [t.ring, t.at] } }).catch(() => {}); }} /> : null}
    {!two && s.together && !open && g.status === 'open' ? <Text style={T.small} accessibilityLiveRegion="polite">{$t(K + 'alone', 'The others have left. All four rings are yours now.')}</Text> : null}
    {open && s.found ? <Text style={[T.h3, { textAlign: 'center' }]}>{s.found}</Text> : null}
  </View>;
}

// ---------------- light hockey ----------------
const Alone = ({ navigation }: any) => <Play engine="lightHockey" navigation={navigation} data={{ live: false }} pad={[['go', start()], ['left', left()], ['right', right()]]} />;
const LightHockey = ({ navigation }: any) => <View style={{ gap: S.md }}><Alone navigation={navigation} /><InChat navigation={navigation} s={$t(K + 'hockey_note', 'Here you play against the phone. To play a friend on two phones, open a chat and start Light hockey under its games.')} /></View>;
function HockeyRoom({ g: room, me, nameOf, navigation }: Rooms) {
  const cur = useRef<Table>(HOCKEY.start(false, 0)), [t, setT] = useState<Table>(cur.current), [yo, setYo] = useState<number[] | null>(null), [alone, setAlone] = useState(false); const other = nameOf(room.players.find(p => p !== me)), play = room.players.length === 2 && !!room.mine;
  const { playing, put, notice, here } = useLiveGame<Table>(play ? room.id : undefined, play && !alone, navigation, HOCKEY, cur, setT, () => {});
  useEffect(() => { if (!playing) return; const i = setInterval(() => setYo(cur.current.yo), 150); return () => clearInterval(i); }, [playing]);      // where the other disc stands comes without a new picture of the table
  const act = useCallback<Act>((a, v) => { const n = cur.current; if (a === 'at') cur.current = standOf(n, v); if (a === 'over') put(overOf(n, v)); if (a === 'lost') put(lostOf(n)); }, [put]);
  if (alone) return <View style={{ gap: S.sm }}><Note s={$t(K + 'now_phone', 'You play against the phone now.')} /><Alone navigation={navigation} /></View>;
  const ended = play && room.status !== 'open', say = play ? notice(other) : null, solo = <Btn small kind="ghost" title={$t(K + 'go_on_alone', 'Go on against the phone')} onPress={() => setAlone(true)} />;
  return <View style={{ gap: S.sm }}>
    {say ? <Text style={T.small} accessibilityLiveRegion="polite">{say}</Text> : null}
    {playing ? <Play engine="lightHockey" navigation={navigation} bare data={{ live: true, name: other, a: t.a, b: t.b, puck: t.puck, yo }} pad={[['left', left()], ['right', right()]]} onAct={act} /> : null}
    {playing && !here ? <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{$t(K + 'not_here', '{name} is not on the line right now.').replace('{name}', other)}</Text>{solo}</View> : null}
    {ended || !play ? solo : null}
  </View>;
}

// ---------------- tower of us ----------------
const TowerOfUs = ({ navigation }: any) => <View style={{ gap: S.md }}><LivePhoto engine="towerOfUs" navigation={navigation} /><InChat navigation={navigation} s={$t(K + 'tower_note', 'Your photos become the blocks and stay on this phone. In a chat, its media page builds a tower from the photos you all sent this week.')} /></View>;
/** In the media page of a chat: a tower from this week's photos. Fewer than two: no door. */
export function TowerDoor({ items, nameOf }: { items: any[]; nameOf: (id?: string) => string }) {
  const on = useSwitch('towerOfUs'), covered = useCovered(), [open, setOpen] = useState(false); useEffect(() => { if (covered) setOpen(false); }, [covered]);
  const L = useMemo(() => (on ? blocksOf(items, Date.now()) : []), [on, items]); if (!on || covered || L.length < 2) return null;
  return <View style={{ gap: S.sm, marginBottom: S.sm }}><Btn small kind="ghost" icon={open ? 'close' : 'spark'} title={open ? $t(K + 'shut', 'Close the game') : $t(K + 'door_tower', 'Build a tower of this week’s photos')} onPress={() => setOpen(x => !x)} />{open ? <Tower blocks={L} nameOf={nameOf} /> : null}</View>;
}
function Tower({ blocks, nameOf }: { blocks: { url: string; from: string }[]; nameOf: (id?: string) => string }) {
  const L = useRef(blocks).current, [got, setGot] = useState<{ s: string; name: string }[] | null>(null), [n, setN] = useState(0);
  useEffect(() => { let on = true; setGot(null); Promise.allSettled(L.map(b => small(absUrl(b.url), 270))).then(r => { if (on) setGot(r.flatMap((q, i) => (q.status === 'fulfilled' ? [{ s: q.value, name: nameOf(L[i]!.from) }] : []))); }); return () => { on = false; }; }, [n]);
  const album = useMemo(() => got?.map(q => q.s), [got]); if (!got) return <ListLoading />; if (got.length < 2) return <Failed text={$t(K + 'no_photos', 'The photos could not be opened. Check your connection.')} again={() => setN(x => x + 1)} />;
  return <View style={{ gap: S.sm }}><Play engine="towerOfUs" navigation={null} bare album={album} data={{ names: got.map(q => q.name) }} pad={[['left', left()], ['right', right()], ['drop', $t(K + 'let_go', 'Let the block go')]]} /><Note s={$t(K + 'tower_private', 'Built on this phone from the photos of this chat. Nothing is sent.')} /></View>;
}

/** One of the light games inside a chat's game room. */
export function LightRoom(p: Rooms) { return p.g.game === 'ghostRun' ? <GhostRoom {...p} /> : p.g.game === 'secretDoor' ? <DoorRoom {...p} /> : p.g.game === 'lightHockey' ? <HockeyRoom {...p} /> : p.g.game === 'laserLine' ? <LaserRoom {...p} /> : null; }
export const playPages = (): EnginePage[] => [
  { key: 'ghostRun', title: $t(K + 'ghost', 'Ghost run'), sub: $t(K + 'ghost_sub', 'Race your own last run'), icon: 'play', page: GhostRun },
  { key: 'shadowPose', title: $t(K + 'pose', 'Shadow pose'), sub: $t(K + 'pose_sub', 'Fit through the wall of light'), icon: 'play', page: Pose },
  { key: 'voiceFlyer', title: $t(K + 'flyer', 'Voice flyer'), sub: $t(K + 'flyer_sub', 'Fly with your voice or a finger'), icon: 'mic', page: Flyer },
  { key: 'secretDoor', title: $t(K + 'door', 'Secret door'), sub: $t(K + 'door_sub', 'Friends open it together'), icon: 'play', page: SecretDoor },
  { key: 'lightHockey', title: $t(K + 'hockey', 'Light hockey'), sub: $t(K + 'hockey_sub', 'A quick duel with a puck of light'), icon: 'play', page: LightHockey },
  { key: 'towerOfUs', title: $t(K + 'tower', 'Tower of us'), sub: $t(K + 'tower_sub', 'Your photos as blocks'), icon: 'image', page: TowerOfUs },
  { key: 'laserLine', title: $t(K + 'laser', 'Laser line'), sub: $t(K + 'laser_sub', 'One small puzzle a day'), icon: 'bulb', page: LaserLine },
];
function LightLine({ p, navigation }: { p: EnginePage; navigation: any }) { return useSwitch(p.key as LiveKey) ? <Row icon={p.icon} title={p.title} sub={p.sub} onPress={() => navigation.navigate('Engines', { kind: p.key })} /> : null; }
/** On the Games page: the light games that are on. */
export const LightGames = ({ navigation }: any) => <View>{playPages().map(p => <LightLine key={p.key} p={p} navigation={navigation} />)}</View>;

import { inkOn } from '../lib/contrast';
import { usePageWindow } from '../lib/pageWidth';
// The pose coach (features.poseCoach, OFF; owner yes 26 Dec 2026): the phone leans on a wall, counts squats, lunges, push-ups, arm raises and jumping jacks, and tells whether a yoga pose is held. It draws the body as lines over the
// picture, colours what is not right yet, and counts aloud. The camera page (Eye.tsx) looks, poseRules.ts decides. No picture and no body is kept or sent; the best numbers stay on this phone.
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Pressable, Text, View } from 'react-native';
import Svg, { Circle, Line as Bar, Polyline } from 'react-native-svg';
import * as Speech from 'expo-speech';
import { buzz } from '../lib/comfort';
import { shownLang, t as $t, useConfig } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { num } from '../lib/locale';
import { useScreenFocused } from '../lib/oneSound';
import { speakLang } from '../lib/speechLang';
import { stayAwake } from '../lib/stayAwake';
import { Btn, Card, ToggleRow } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, Note, Page, wrap } from '../ideas/kit';
import { C, R, S, T, vfs } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { Eye, filesFor, whyWord, type EyeRef } from './Eye';
import { far, type Seen } from './eyeRules';
import { useKept } from './keep';
import { begin, holds, MOVES, poseStep, type MoveId, type Tip } from './poseRules';

const K = 'app.engines.Pose.', EVERY: string[] = MOVES.map(m => m.id), OK = '#7CF5B0', PLAIN = '#ffffff';
const nameOf = (m: MoveId): string => ({ squat: $t(K + 'squat', 'Squats'), lunge: $t(K + 'lunge', 'Lunges'), pushup: $t(K + 'pushup', 'Push-ups'), arms: $t(K + 'arms', 'Arm raises'), jack: $t(K + 'jack', 'Jumping jacks'), tree: $t(K + 'tree', 'Tree pose'), warrior: $t(K + 'warrior', 'Warrior pose'),
  chair: $t(K + 'chair', 'Chair pose'), mountain: $t(K + 'mountain', 'Mountain pose'), plank: $t(K + 'plank', 'Plank') })[m];
const tipWord = (x: Tip): string => (x ? { all: $t(K + 't_all', 'Step back until all of you is in the picture'), lower: $t(K + 't_lower', 'Go a little lower'), straight: $t(K + 't_straight', 'Make your body one straight line'), arms: $t(K + 't_arms', 'Look at your arms'), knee: $t(K + 't_knee', 'Bend the knee more'),
  leg: $t(K + 't_leg', 'Make the leg straight'), apart: $t(K + 't_apart', 'Feet further apart'), side: $t(K + 't_side', 'Lie down with your side to the phone') }[x] : '');
/** Each move as a small drawing: head, back, arms, legs. */
const ART: Record<MoveId, { h: [number, number]; l: string[] }> = { squat: { h: [22, 14], l: ['22,20 18,36', '21,24 36,26', '18,36 32,38 28,52'] }, lunge: { h: [28, 9], l: ['28,15 28,33', '28,19 24,28', '28,33 42,35 42,52', '28,33 18,43 8,51'] }, pushup: { h: [50, 24], l: ['45,27 10,42', '43,28 48,38 43,48', '10,42 7,48'] },
  arms: { h: [30, 16], l: ['30,22 30,38', '30,24 20,6', '30,24 40,6', '30,38 25,54', '30,38 35,54'] }, jack: { h: [30, 14], l: ['30,20 30,36', '30,23 14,8', '30,23 46,8', '30,36 16,54', '30,36 44,54'] }, tree: { h: [30, 14], l: ['30,20 30,36', '30,23 23,14 30,3', '30,23 37,14 30,3', '30,36 30,55', '30,36 42,42 31,46'] },
  warrior: { h: [30, 11], l: ['30,17 30,35', '30,21 8,21', '30,21 52,21', '30,35 45,37 45,53', '30,35 8,53'] }, chair: { h: [26, 14], l: ['26,20 18,36', '25,22 38,8', '18,36 34,40 28,54'] }, mountain: { h: [30, 14], l: ['30,20 30,38', '30,23 27,3', '30,23 33,3', '30,38 28,55', '30,38 32,55'] }, plank: { h: [50, 27], l: ['45,30 8,42', '44,31 42,44 50,44', '8,42 6,46'] } };
const Figure = ({ m, size, color }: { m: MoveId; size: number; color: string }) => <Svg width={size} height={size} viewBox="0 0 60 60"><Bar x1={4} y1={57} x2={56} y2={57} stroke={color} strokeOpacity={0.35} strokeWidth={2} strokeLinecap="round" /><Circle cx={ART[m].h[0]} cy={ART[m].h[1]} r={5.5} fill={color} />{ART[m].l.map(p => <Polyline key={p} points={p} fill="none" stroke={color} strokeWidth={4.5} strokeLinecap="round" strokeLinejoin="round" />)}</Svg>;
type Kept = { aloud: boolean; best: Partial<Record<MoveId, number>> };
const read = (r: any): Kept => ({ aloud: r?.aloud !== false, best: Object.fromEntries(MOVES.map(m => [m.id, r?.best?.[m.id]]).filter(([, n]) => typeof n === 'number' && n > 0 && n < 100_000)) as Kept['best'] });
const amount = (m: MoveId, n: number): string => (holds(m) ? $t(K + 'secs', '{n} s') : $t(K + 'times', '{n} times')).replace('{n}', String(n));

export function PoseCoach() {
  const may = useChoice('poseMoves', EVERY), mins = useMost('poseMinutes', 20), list = MOVES.filter(m => may.includes(m.id)), { width } = usePageWindow(), here = useScreenFocused(), lang = useConfig(c => shownLang(c.cfg));
  const [k, keep] = useKept<Kept>('pose', { aloud: true, best: {} }, read), [pick, setPick] = useState<MoveId>('squat'), move = list.some(m => m.id === pick) ? pick : list[0]?.id, [on, setOn] = useState(false), [size, setSize] = useState<number | null>(null);
  const [load, setLoad] = useState<number | null>(null), [ready, setReady] = useState(false), [n, setN] = useState(0), [part, setPart] = useState(0), [tip, setTip] = useState<Tip>(null), [no, setNo] = useState(''), [done, setDone] = useState<{ m: MoveId; n: number; best: boolean } | null>(null);
  const eye = useRef<EyeRef>(null), run = useRef(begin()), said = useRef(''), told = useRef({ tip: null as Tip, at: 0 }), count = useRef(0);
  useEffect(() => { let live = true; void filesFor('poses').then(x => { if (live) setSize(x); }); return () => { live = false; }; }, []);
  const say = (w: string) => { if (!k.aloud) return; try { Speech.stop(); Speech.speak(w, { language: speakLang(null, lang || 'en') }); } catch { /* no voice on this phone */ } };
  const start = () => { run.current = begin(); count.current = 0; said.current = ''; told.current = { tip: null, at: 0 }; setN(0); setPart(0); setTip(null); setNo(''); setDone(null); setReady(false); setLoad(null); setOn(true); };
  const stop = () => { if (!on || !move) return; setOn(false); Speech.stop(); const got = holds(move) ? Math.floor(run.current.top / 1000) : run.current.n; if (!got) return; const best = got > (k.best[move] ?? 0); setDone({ m: move, n: got, best }); if (best) keep(x => ({ ...x, best: { ...x.best, [move]: got } })); };
  const end = useRef(stop); end.current = stop;
  useEffect(() => { if (!on) return; stayAwake(true, 'pose'); const t = setTimeout(() => end.current(), mins * 60_000), s = AppState.addEventListener('change', x => { if (x === 'background') end.current(); }); return () => { stayAwake(false, 'pose'); clearTimeout(t); s.remove(); try { Speech.stop(); } catch { /* none */ } }; }, [on, mins]);
  useEffect(() => { if (!here) end.current(); }, [here]);
  const seen = (m: Seen) => {
    if (m.t === 'load') return setLoad(far(m.a, m.b)); if (m.t === 'ready') return setReady(true); if (m.t === 'no') { setOn(false); return setNo(whyWord(m.why)); } if (m.t !== 'pose' || !move) return;
    const now = Date.now(), r = poseStep(move, run.current, m.p, now); run.current = r.run; setPart(p => (Math.abs(p - r.part) < 0.05 ? p : r.part));
    const now_n = holds(move) ? Math.floor(r.run.held / 1000) : r.run.n; if (now_n !== count.current) { count.current = now_n; setN(now_n); if (r.rep) buzz(); if (now_n && (!holds(move) || now_n % 5 === 0)) say(String(now_n)); }
    if (r.tip !== told.current.tip) { told.current = { tip: r.tip, at: now }; if (r.tip || holds(move)) setTip(r.tip); else setTimeout(() => setTip(x => (told.current.tip === null ? null : x)), 1500); }      // a tip about a half move stays long enough to be read
    else if (r.tip && now - told.current.at > 1500) { told.current.at = now + 6000; say(tipWord(r.tip)); }
    const c = holds(move) ? (r.part ? OK : PLAIN) : r.part >= 0.98 ? OK : PLAIN, key = c + r.bad.join(); if (key !== said.current) { said.current = key; eye.current?.tell({ t: 'paint', c, bad: r.bad }); }
  };
  const title = $t(K + 'title', 'Pose coach'); if (isLowEnd()) return <Page title={title}><Card><Text style={T.body}>{$t(K + 'weak', 'This phone is not strong enough for it.')}</Text></Card></Page>;
  if (!move) return <Page title={title}><Card><Text style={T.body}>{$t(K + 'nothing', 'There is nothing to choose at the moment.')}</Text></Card></Page>;
  const w = Math.min(width - S.lg * 2, 520);
  return <Page title={title} sub={$t(K + 'sub', 'Counts for you and looks at your pose')}>
    {on ? <><View style={{ width: w, height: w * 1.25, borderRadius: R.lg, overflow: 'hidden', backgroundColor: '#000', alignSelf: 'center' }}><Eye ref={eye} look="pose" onSeen={seen} label={$t(K + 'you', 'You, seen by the camera')} style={{ flex: 1 }} />
        <View pointerEvents="none" style={{ position: 'absolute', left: 12, right: 12, top: 12, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' }}><View style={{ backgroundColor: 'rgba(0,0,0,0.55)', borderRadius: R.lg, paddingHorizontal: S.lg, paddingVertical: S.sm }}><Text accessibilityLiveRegion="polite" accessibilityLabel={amount(move, n)} style={{ color: '#fff', fontWeight: '900', fontSize: vfs(56) }}>{n}</Text></View>
          <View style={{ backgroundColor: 'rgba(0,0,0,0.55)', borderRadius: R.lg, padding: S.sm }}><Figure m={move} size={64} color="#fff" /></View></View>
        <View pointerEvents="none" style={{ position: 'absolute', left: 12, right: 12, bottom: 12, gap: S.sm }}>{!ready || tip ? <Text accessibilityLiveRegion="polite" style={{ color: '#fff', fontWeight: '800', fontSize: vfs(20), textAlign: 'center', backgroundColor: 'rgba(0,0,0,0.6)', borderRadius: R.md, padding: S.sm, overflow: 'hidden' }}>{ready ? tipWord(tip) : load === null ? $t(K + 'opens', 'Opening…') : $t(K + 'loads', 'Loading {n}%').replace('{n}', String(load))}</Text> : null}
          <View style={{ height: 8, borderRadius: 4, backgroundColor: 'rgba(255,255,255,0.3)' }}><View style={{ height: 8, borderRadius: 4, width: `${Math.round(part * 100)}%`, backgroundColor: part >= 0.98 ? OK : '#fff' }} /></View></View></View>
      <View style={wrap}><Btn title={$t(K + 'finish', 'Finish')} icon="check" onPress={stop} /><Btn kind="ghost" title={$t(K + 'flip', 'Other camera')} icon="camera" onPress={() => eye.current?.tell({ t: 'flip' })} /></View></>
      : <>{done ? <Card style={{ gap: S.sm, alignItems: 'center' }}><Figure m={done.m} size={90} color={C.violet} /><Text accessibilityRole="alert" style={T.h2}>{`${nameOf(done.m)}: ${amount(done.m, done.n)}`}</Text><Text style={T.body}>{done.best ? $t(K + 'best_now', 'Your best so far. Well done!') : $t(K + 'well', 'Well done!')}</Text></Card> : null}
        {no ? <Card><Text accessibilityRole="alert" style={T.body}>{no}</Text></Card> : null}
        <Card style={{ gap: S.sm }}><Head>{$t(K + 'which', 'What do you want to do?')}</Head><View accessibilityRole="radiogroup" style={[wrap, { justifyContent: 'center' }]}>{list.map(m => { const me = m.id === move; return <Pressable key={m.id} accessibilityRole="radio" accessibilityState={{ checked: me }} accessibilityLabel={nameOf(m.id)} onPress={() => setPick(m.id)}
          style={{ width: 98, minHeight: 112, borderRadius: R.lg, padding: S.sm, alignItems: 'center', gap: 4, backgroundColor: me ? C.violet : C.violetSoft }}><Figure m={m.id} size={58} color={me ? inkOn(C.violet) : C.violet} /><Text style={{ color: me ? inkOn(C.violet) : C.ink, fontWeight: '700', fontSize: vfs(12), textAlign: 'center' }}>{nameOf(m.id)}</Text>
          {k.best[m.id] ? <Text style={{ color: me ? inkOn(C.violet) : C.inkSoft, fontSize: vfs(11), textAlign: 'center' }}>{$t(K + 'best', 'Best: {n}').replace('{n}', amount(m.id, k.best[m.id]!))}</Text> : null}</Pressable>; })}</View></Card>
        <Card style={{ gap: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Icon name="camera" size={20} color={C.violet} /><Text style={[T.body, { flex: 1 }]}>{move === 'pushup' || move === 'plank' ? $t(K + 'put_side', 'Lean the phone on something low and lie with your side to it, so that it sees all of you.') : $t(K + 'put', 'Lean the phone on something, step back about two big steps, so that it sees all of you.')}</Text></View>
          <ToggleRow label={$t(K + 'aloud', 'Count aloud')} value={k.aloud} onChange={v => keep(x => ({ ...x, aloud: v }))} />
          {size === -1 ? <Text style={T.body}>{whyWord('offline')}</Text> : null}{size === 0 ? <Text style={T.body}>{$t(K + 'not_here', 'This is not ready yet. Please look again later.')}</Text> : null}
          <Btn title={$t(K + 'start', 'Start the camera')} icon="play" disabled={!size || size < 0} onPress={start} />{size && size > 0 ? <Note>{$t(K + 'once', 'The first time it loads {n} MB. After that it is on your phone.').replace('{n}', num(size))}</Note> : null}</Card>
        <Note>{$t(K + 'care', 'The picture stays on this phone and is not kept. Stop when something hurts. The coach sees only angles; it is no doctor and no trainer.')}</Note></>}</Page>;
}

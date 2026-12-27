// My Day: steps and walks, own activities, workouts and yoga (features.myDayMove, myDayActivities, myDayWorkouts, myDayYoga; OFF).
// Everything the person does stays on this phone. Workout and yoga texts come from the server only after a named person has checked them.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, LoadState, Row } from '../components/UI';
import { MyDayPart, NotRead, type Act } from '../components/MyDayPart';
import { t as $t } from '../lib/config';
import { useGet } from '../lib/useGet';
import { changeMyDay, dayOf, removeMyDay, saveMyDay, saveMyDayList, useMyDay, useMyDayList, type MyDayEntry } from '../lib/myDayStore';
import { clock, km, shape, stepMetres, whole, type Done, type Mode, type Trip } from '../lib/myDayMove';
import { dropWalk, endWalk, followSteps, pauseWalk, resumeWalk, secondsOf, startWalk, useWalk, type Steps } from '../lib/walk';
import { num } from '../lib/locale';

const K = 'app.screens.MyDayMove.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const gap = { marginBottom: S.md } as const;
export const MODE: Record<Mode, () => string> = { walk: () => $t(K + 'walk', 'Walk'), jog: () => $t(K + 'jog', 'Jog'), cycle: () => $t(K + 'cycle', 'Cycle') };
const mins = (n: number) => $t(K + 'minutes', '{n} min').replace('{n}', String(Math.round(n)));
const Big = ({ v, l }: { v: string; l: string }) => <View accessible style={{ flex: 1, minWidth: 90 }}><Text style={T.h2}>{v}</Text><Text style={T.small}>{l}</Text></View>;
const Line = ({ line, h = 120 }: { line: [number, number][]; h?: number }) => line.length < 2 ? null : <View accessible accessibilityLabel={$t(K + 'shape', 'The shape of your route')} style={{ marginTop: S.sm }}><Svg width="100%" height={h} viewBox={`0 0 300 ${h}`}><Path d={shape(line, 300, h)} stroke={C.violet} strokeWidth={4} fill="none" strokeLinecap="round" strokeLinejoin="round" /></Svg></View>;

export const MyDayMove = () => <MyDayPart part="move" title={$t(K + 'move', 'Move')}>{(act, busy) => <Move act={act} busy={busy} />}</MyDayPart>;
function Move({ act, busy }: { act: Act; busy: boolean }) {
  const today = dayOf(), d = useMyDay(today), goals = useMyDayList<{ steps?: number }>('goals', {}); const w = useWalk(); const [, tick] = useState(0);
  const [mode, setMode] = useState<Mode>('walk'); const [why, setWhy] = useState<string | null>(null); const [sure, setSure] = useState(false); const [goal, setGoal] = useState<string | null>(null);
  const [st, setSt] = useState<Steps['state']>('none'); const stop = useRef(() => {}), alive = useRef(true);
  const follow = async (ask: boolean) => {
    let day = dayOf(), base: number | null = null;
    const r = await followSteps(ask, (n, all) => { changeMyDay<{ n: number }>('steps', 'steps', o => {
      if (all) return { n }; if (dayOf() !== day) { day = dayOf(); base = -n; } if (base === null) base = o?.n ?? 0; return { n: Math.max(o?.n ?? 0, base + n) };
    }, dayOf()).catch(() => {}); });
    if (!alive.current) return r.stop(); stop.current(); stop.current = r.stop; setSt(r.state);
  };
  useEffect(() => { alive.current = true; follow(false); return () => { alive.current = false; stop.current(); stop.current = () => {}; }; }, []);
  useEffect(() => { if (!w.on || w.paused) return; const t = setInterval(() => tick(n => n + 1), 1000); return () => clearInterval(t); }, [w.on, w.paused]);
  if (d.failed || goals.failed) return <NotRead />; if (!d.ready || !goals.ready) return <LoadState loading />;
  const steps = d.value.find(e => e.kind === 'steps')?.value?.n as number | undefined, trips = d.value.filter(e => e.kind === 'route') as MyDayEntry<Trip>[], aim = goals.value.steps;
  const start = () => act(async () => { const r = await startWalk(mode); setWhy(r === 'ok' ? null : r === 'no-permission' ? $t(K + 'no_permission', 'To draw your route, allow Location for LoopVib in the phone’s settings. It is read only between Start and Stop.') : $t(K + 'no_place', 'This phone couldn’t find its place. Go outside and try again.')); });
  return <>
    <Card style={gap}>
      <Text style={T.h3}>{$t(K + 'steps_today', 'Steps today')}</Text>
      {st === 'none' && steps === undefined ? <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'no_steps', 'This phone or app version can’t count steps yet. You can still time a walk below.')}</Text>
        : <View style={wrap}><Big v={num(steps ?? 0)} l={aim ? $t(K + 'of_goal', 'of {n}').replace('{n}', num(aim, 3)) : $t(K + 'steps', 'steps')} /><Big v={km(stepMetres(steps ?? 0))} l={$t(K + 'estimate', 'estimate')} /></View>}
      {aim ? <View accessible accessibilityLabel={$t('app.screens.MyDayMove.steps_goal', 'Steps toward your goal')} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.min(100, Math.round((steps ?? 0) / aim * 100)) }} style={{ height: 10, borderRadius: 5, backgroundColor: C.line, marginTop: S.sm, overflow: 'hidden' }}><View style={{ height: 10, borderRadius: 5, width: `${Math.min(100, (steps ?? 0) / aim * 100)}%`, backgroundColor: C.violet }} /></View> : null}
      <View style={wrap}>{st === 'ask' ? <Btn small title={$t(K + 'count', 'Count my steps')} onPress={() => follow(true)} /> : null}
        {goal === null && st !== 'none' ? <Btn small kind="ghost" title={aim ? $t(K + 'change_goal', 'Change goal') : $t(K + 'set_goal', 'Set a goal')} onPress={() => setGoal(aim ? String(aim) : '')} /> : null}</View>
      {goal !== null ? <><Field label={$t(K + 'goal', 'Steps a day')} value={goal} onChangeText={setGoal} keyboardType="number-pad" maxLength={5} placeholder="6000" />
        <View style={wrap}><Btn small title={$t(K + 'save', 'Save')} disabled={busy || whole(goal, 500, 50_000) === null} onPress={() => act(() => saveMyDayList('goals', { ...goals.value, steps: whole(goal, 500, 50_000)! })).then(ok => { if (ok) setGoal(null); })} />
          {aim ? <Btn small kind="ghost" title={$t(K + 'no_goal', 'No goal')} disabled={busy} onPress={() => act(() => saveMyDayList('goals', { ...goals.value, steps: undefined }), undefined, true).then(ok => { if (ok) setGoal(null); })} /> : null}
          <Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setGoal(null)} /></View></> : null}
    </Card>
    <Card style={gap}>
      {w.on ? <><Text style={T.h3}>{w.paused ? $t(K + 'paused', 'Paused') : MODE[w.mode]()}</Text>
        <View style={wrap}><Big v={clock(secondsOf(w))} l={$t(K + 'time', 'time')} /><Big v={km(w.metres)} l={$t(K + 'distance', 'distance')} /></View>
        <Line line={w.line.map(p => [p.lat, p.lng])} />
        <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'keep_open', 'Keep LoopVib open: the route stops being drawn when the app is closed.')}</Text>
        {sure ? <><Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'drop_sure', 'Leave this one out? It is not saved.')}</Text><View style={wrap}><Btn small kind="danger" title={$t(K + 'drop', 'Leave it out')} onPress={() => { dropWalk(); setSure(false); }} /><Btn small kind="ghost" title={$t(K + 'keep', 'Keep it')} onPress={() => setSure(false)} /></View></>
          : <View style={wrap}><Btn small kind="ghost" icon={w.paused ? 'play' : 'pause'} title={w.paused ? $t(K + 'go_on', 'Go on') : $t(K + 'pause', 'Pause')} onPress={() => (w.paused ? resumeWalk() : pauseWalk())} />
            <Btn small icon="check" title={$t(K + 'stop', 'Stop and save')} disabled={busy} onPress={() => act(endWalk, $t(K + 'saved', 'Saved on this phone'), true)} /><Btn small kind="ghost" title={$t(K + 'drop', 'Leave it out')} onPress={() => setSure(true)} /></View>}
      </> : <><Text style={T.h3}>{$t(K + 'go', 'Go for a walk, jog or ride')}</Text>
        <View style={wrap}>{(['walk', 'jog', 'cycle'] as Mode[]).map(m => <Chip key={m} label={MODE[m]()} active={mode === m} onPress={() => setMode(m)} />)}</View>
        <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'place_note', 'Your place is read only between Start and Stop and stays on this phone.')}</Text>
        {why ? <Text style={[T.body, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{why}</Text> : null}
        <Btn style={{ marginTop: S.md }} icon="play" title={$t(K + 'start', 'Start')} disabled={busy} onPress={start} /></>}
    </Card>
    {trips.length ? <Card><Text style={T.h3}>{$t(K + 'today', 'Today')}</Text>{trips.map(e => <View key={e.id} style={{ marginTop: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text style={[T.body, { flex: 1 }]}>{MODE[e.value.mode]()} · {km(e.value.metres)} · {clock(e.value.sec)}</Text>
      <Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'remove', 'Remove')} onPress={() => act(() => removeMyDay(e.id, today), undefined, true)} /></View><Line line={e.value.line ?? []} h={80} /></View>)}</Card> : null}
  </>;
}

const IDEAS = () => [$t(K + 'i_garden', 'Gardening'), $t(K + 'i_cricket', 'Cricket'), $t(K + 'i_clean', 'Cleaning'), $t(K + 'i_dance', 'Dancing'), $t(K + 'i_play', 'Playing with children')];
export const MyDayActivities = () => <MyDayPart part="activities" title={$t(K + 'activities', 'My activities')}>{(act, busy) => <Own act={act} busy={busy} />}</MyDayPart>;
function Own({ act, busy }: { act: Act; busy: boolean }) {
  const today = dayOf(), d = useMyDay(today), own = useMyDayList<string[]>('activities', []); const [name, setName] = useState(''), [min, setMin] = useState('30');
  if (d.failed || own.failed) return <NotRead />; if (!d.ready || !own.ready) return <LoadState loading />;
  const n = whole(min, 1, 720), list = d.value.filter(e => e.kind === 'activity') as MyDayEntry<Done>[], picks = [...own.value, ...IDEAS().filter(x => !own.value.includes(x))].slice(0, 12);
  const add = () => act(async () => { const t = name.trim(); await saveMyDay<Done>('activity', { title: t, minutes: n! }, { day: today }); if (!IDEAS().includes(t)) await saveMyDayList('activities', [t, ...own.value.filter(x => x !== t)].slice(0, 12)); }).then(ok => { if (ok) setName(''); });
  return <>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'what_did', 'What did you do?')}</Text>
      <View style={wrap}>{picks.map(x => <Chip key={x} label={x} active={name === x} onPress={() => setName(x)} />)}</View>
      <View style={{ height: S.sm }} /><Field label={$t(K + 'own_name', 'Or type your own')} value={name} onChangeText={setName} maxLength={40} />
      <Field label={$t(K + 'how_long', 'Minutes')} value={min} onChangeText={setMin} keyboardType="number-pad" maxLength={3} />
      <Btn style={{ marginTop: S.md }} icon="plus" title={$t(K + 'add', 'Add')} disabled={busy || !name.trim() || n === null} onPress={add} /></Card>
    <DoneToday list={list} act={act} today={today} /></>;
}
function DoneToday({ list, act, today }: { list: MyDayEntry<Done>[]; act: Act; today: string }) {
  return <Card><Text style={T.h3}>{$t(K + 'today', 'Today')}</Text>{list.length ? list.map(e => <View key={e.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 48 }}><Text style={[T.body, { flex: 1 }]}>{e.value?.title} · {mins(e.value?.minutes ?? 0)}</Text>
    <Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'remove', 'Remove')} onPress={() => act(() => removeMyDay(e.id, today), undefined, true)} /></View>) : <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'nothing', 'Nothing noted yet.')}</Text>}</Card>;
}

type Item = { slug: string; title: string; level: 'easy' | 'medium' | 'hard'; seated: boolean; care: string; minutes: number; parts: number; checkedBy: { name: string; role: string } };
type Full = Item & { steps: { name: string; how: string; seconds: number }[] };
const LEVEL = { easy: () => $t(K + 'easy', 'Easy'), medium: () => $t(K + 'medium', 'Medium'), hard: () => $t(K + 'hard', 'Hard') };
const EMPTY = () => $t(K + 'none_yet', 'Nothing here yet. We show a routine only after a trainer or teacher has checked it.');
export const MyDayWorkouts = () => <MyDayPart part="workouts" title={$t(K + 'workouts', 'Workouts')}>{(act, busy) => <Routines kind="workouts" act={act} busy={busy} />}</MyDayPart>;
export const MyDayYoga = () => <MyDayPart part="yoga" title={$t(K + 'yoga', 'Yoga')}>{(act, busy) => <Routines kind="yoga" act={act} busy={busy} />}</MyDayPart>;
function Routines({ kind, act, busy }: { kind: 'workouts' | 'yoga'; act: Act; busy: boolean }) {
  const g = useGet<{ items: Item[] }>(`/myday/moves/${kind}`); const today = dayOf(), d = useMyDay(today); const [open, setOpen] = useState<string | null>(null); const [level, setLevel] = useState<Item['level'] | null>(null);
  if (open) return <Routine kind={kind} slug={open} act={act} busy={busy} back={() => setOpen(null)} />;
  if (g.err && !g.d) return <LoadState err={g.err} onRetry={g.load} />; if (!g.d) return <LoadState loading />;
  const what = kind === 'yoga' ? 'yoga' : 'workout', done = d.value.filter(e => e.kind === what) as MyDayEntry<Done>[], items = g.d.items.filter(x => !level || x.level === level);
  return <>
    {!g.d.items.length ? <LoadState empty={EMPTY()} /> : <Card style={gap}><View style={[wrap, { marginTop: 0 }]}>{(['easy', 'medium', 'hard'] as const).map(l => <Chip key={l} label={LEVEL[l]()} active={level === l} onPress={() => setLevel(level === l ? null : l)} />)}</View>
      {items.map(x => <Row key={x.slug} icon={kind === 'yoga' ? 'compass' : 'bolt'} title={x.title} sub={`${LEVEL[x.level]()} · ${mins(x.minutes)}${x.seated ? ` · ${$t(K + 'seated', 'on a chair')}` : ''}`} onPress={() => setOpen(x.slug)} />)}
      {!items.length ? <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'none_level', 'None at this level yet.')}</Text> : null}</Card>}
    {d.ready && done.length ? <DoneToday list={done} act={act} today={today} /> : null}</>;
}
function Routine({ kind, slug, act, busy, back }: { kind: 'workouts' | 'yoga'; slug: string; act: Act; busy: boolean; back: () => void }) {
  const g = useGet<Full>(`/myday/moves/${kind}/${slug}`); const [i, setI] = useState(-1); const [left, setLeft] = useState(0); const [run, setRun] = useState(false); const spent = useRef(0); const x = g.d;
  useEffect(() => { if (!run || !x) return; const t = setInterval(() => { spent.current++; setLeft(n => n - 1); }, 1000); return () => clearInterval(t); }, [run, x]);
  useEffect(() => { if (!run || !x || left > 0) return; if (i + 1 < x.steps.length) { setI(i + 1); setLeft(x.steps[i + 1].seconds); } else { setRun(false); setI(x.steps.length); } }, [left, run]);
  if (g.err && !x) return <><LoadState err={g.err} onRetry={g.load} /><Btn kind="ghost" title={$t(K + 'back', 'Back to the list')} onPress={back} /></>; if (!x) return <LoadState loading />;
  const go = (n: number) => { setI(n); setLeft(x.steps[n].seconds); }, s = x.steps[i], over = i >= x.steps.length;
  const save = () => act(() => saveMyDay<Done>(kind === 'yoga' ? 'yoga' : 'workout', { title: x.title, slug, minutes: Math.max(1, Math.round(spent.current / 60)) }), $t(K + 'saved', 'Saved on this phone')).then(ok => { if (ok) back(); });
  return <Card><Text style={T.h2}>{x.title}</Text><Text style={T.small}>{LEVEL[x.level]()} · {mins(x.minutes)} · {$t(K + 'checked', 'Checked by {n}, {r}').replace('{n}', x.checkedBy.name).replace('{r}', x.checkedBy.role)}</Text>
    <Text style={[T.body, { marginTop: S.md }]}>{x.care}</Text>
    {i < 0 ? <>{x.steps.map((p, n) => <View key={n} style={{ marginTop: S.md }}><Text style={T.h3}>{p.name} · {clock(p.seconds)}</Text><Text style={T.body}>{p.how}</Text></View>)}
      <View style={wrap}><Btn icon="play" title={$t(K + 'start', 'Start')} onPress={() => { spent.current = 0; go(0); setRun(true); }} /><Btn kind="ghost" title={$t(K + 'back', 'Back to the list')} onPress={back} /></View></>
      : over ? <><Text style={[T.h3, { marginTop: S.md }]} accessibilityLiveRegion="polite">{$t(K + 'well_done', 'Done. Well moved.')}</Text><View style={wrap}><Btn title={$t(K + 'note_it', 'Note it')} disabled={busy} onPress={save} /><Btn kind="ghost" title={$t(K + 'dont_note', 'Don’t note it')} onPress={back} /></View></>
      : <View style={{ marginTop: S.md }}><Text style={T.small}>{i + 1} / {x.steps.length}</Text><Text style={T.h2} accessibilityLiveRegion="polite">{s.name}</Text><Text style={[T.h1, { marginVertical: S.sm }]}>{clock(left)}</Text><Text style={T.body}>{s.how}</Text>
        <View style={wrap}><Btn small icon={run ? 'pause' : 'play'} title={run ? $t(K + 'pause', 'Pause') : $t(K + 'go_on', 'Go on')} onPress={() => setRun(!run)} />
          <Btn small kind="ghost" title={$t(K + 'next', 'Next')} onPress={() => (i + 1 < x.steps.length ? go(i + 1) : (setRun(false), setI(x.steps.length)))} /><Btn small kind="ghost" title={$t(K + 'finish', 'Finish')} onPress={() => { setRun(false); setI(x.steps.length); }} /></View></View>}
  </Card>;
}

// My Day: habit check, vibe meter and reminders (features.myDayHabits, myDayVibe, myDayReminders; OFF). Everything typed or tapped here stays on this phone.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Linking, Pressable, Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, LoadState, Toggle } from '../components/UI';
import { HabitRings, YearGarden } from './MyDayMore';
import { habitPart, type Habit } from '../lib/myDayMore';
import { MyDayPart, NotRead, useMyWeek, type Act } from '../components/MyDayPart';
import { changeMyDay, dayOf, saveMyDay, saveMyDayList, useMyDayList } from '../lib/myDayStore';
import { mayRing, syncMyDayReminders } from '../lib/myDayReminders';
import { CHECKS, dateLabel, lowForDays, MAX_TIMES, parseDate, parseTime, REM_KINDS, START_TIMES, timeLabel, timesUsed, tipsFor, VIBES, type Answers, type CheckId, type Reminder, type RemKind } from '../lib/myDayRules';

const K = 'app.screens.MyDayCare.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const gap = { marginBottom: S.md } as const;
const newId = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

const ASK: Record<CheckId, () => string> = {
  sleep: () => $t(K + 'ask_sleep', 'Did you sleep well?'), water: () => $t(K + 'ask_water', 'Did you drink enough water?'), move: () => $t(K + 'ask_move', 'Did you walk or move?'),
  food: () => $t(K + 'ask_food', 'Did you eat fruit or vegetables?'), screen: () => $t(K + 'ask_screen', 'Did you take breaks from the screen?') };
const TIP: Record<CheckId, () => string> = {
  sleep: () => $t(K + 'tip_sleep', 'Sleep: try going to bed at the same time tonight, with the phone away from the bed.'), water: () => $t(K + 'tip_water', 'Water: keep a bottle where you can see it.'),
  move: () => $t(K + 'tip_move', 'Moving: a ten minute walk after a meal counts.'), food: () => $t(K + 'tip_food', 'Food: a fruit or one more vegetable with the next meal is enough.'),
  screen: () => $t(K + 'tip_screen', 'Screen: look far away for a moment each time you change what you do.') };
const ANS = [() => $t(K + 'not_yet', 'Not yet'), () => $t(K + 'a_little', 'A little'), () => $t(K + 'yes', 'Yes')];
const may = (i: { parts: Record<string, { on: boolean; allowed: boolean }> }, p: string) => !!i.parts[p]?.on && i.parts[p].allowed;

export const MyDayHabits = () => <MyDayPart part="habits" title={$t(K + 'habits', 'Habit check')}>{(act, busy, info) => <Habits act={act} busy={busy} rings={may(info, 'rings')} />}</MyDayPart>;
function Habits({ act, busy, rings }: { act: Act; busy: boolean; rings: boolean }) {
  const today = dayOf(), w = useMyWeek(today), own = useMyDayList<Habit[]>('habits', []); const [name, setName] = useState(''); const [edit, setEdit] = useState(false); const [goal, setGoal] = useState(1);
  if (w.failed || own.failed) return <NotRead />; if (!w.ready || !own.ready) return <LoadState loading />;
  const a: Answers = w.week[6]?.find(e => e.id === 'check')?.value ?? {}, tips = tipsFor(a);
  const did = (id: string) => w.week.filter(d => d.some(e => e.id === `h:${id}` && habitPart(e.value, own.value.find(h => h.id === id)?.goal) === 1)).length;
  return <>
    {rings ? <HabitRings habits={own.value} act={act} busy={busy} /> : null}
    <Card style={gap}>{CHECKS.map((c, i) => <View key={c} style={i ? { marginTop: S.md } : null}><Text style={T.h3}>{ASK[c]()}</Text>
      <View style={wrap}>{ANS.map((l, n) => <Chip key={n} label={l()} active={a[c] === n} onPress={() => act(() => changeMyDay<Answers>('habit', 'check', o => ({ ...o, [c]: n }), today))} />)}</View></View>)}</Card>
    {tips.length ? <Card style={gap}><Text style={T.h3}>{$t(K + 'try', 'Something small to try')}</Text>{tips.map(t => <Text key={t} style={[T.body, { marginTop: S.sm }]}>{TIP[t]()}</Text>)}</Card> : null}
    <Card><View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{$t(K + 'own', 'My own habits')}</Text>{own.value.length ? <Btn small kind="ghost" title={edit ? $t(K + 'done', 'Done') : $t(K + 'edit', 'Edit')} onPress={() => setEdit(!edit)} /> : null}</View>
      {own.value.map(h => { const on = w.week[6]?.some(e => e.id === `h:${h.id}` && habitPart(e.value, h.goal) === 1);
        return <View key={h.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 56 }}><View style={{ flex: 1 }}><Text style={T.body}>{h.name}</Text><Text style={T.small}>{$t(K + 'days', '{n} of the last 7 days').replace('{n}', String(did(h.id)))}</Text></View>
          {edit ? <Btn small kind="danger" disabled={busy} title={$t(K + 'remove', 'Remove')} onPress={() => act(() => saveMyDayList('habits', own.value.filter(x => x.id !== h.id)), undefined, true)} />
            : <Toggle label={h.name} value={!!on} onChange={v => act(() => saveMyDay('habit', v, { id: `h:${h.id}`, day: today }))} />}</View>; })}
      {own.value.length < 10 ? <><Field label={$t(K + 'new_habit', 'New habit')} placeholder={$t(K + 'habit_example', 'Read ten pages')} value={name} onChangeText={setName} maxLength={60} />
        {rings ? <View style={[wrap, { marginTop: 0, marginBottom: S.sm }]}>{[1, 2, 3, 5, 8].map(n => <Chip key={n} label={n === 1 ? $t(K + 'once', 'Once a day') : $t(K + 'times', '{n} times').replace('{n}', String(n))} active={goal === n} onPress={() => setGoal(n)} />)}</View> : null}
        <Btn small icon="plus" title={$t(K + 'add_habit', 'Add habit')} disabled={busy || !name.trim()} style={{ alignSelf: 'flex-start' }} onPress={() => act(() => saveMyDayList('habits', [...own.value, { id: newId(), name: name.trim(), ...(rings && goal > 1 ? { goal } : {}) }])).then(ok => { if (ok) { setName(''); setGoal(1); } })} /></> : null}</Card>
  </>;
}

/** Our own drawn face: the mouth goes from a deep frown (1) to a wide smile (5). */
const MOUTH = ['', 'M7 18c2-4.5 8-4.5 10 0', 'M8 17c2-2 6-2 8 0', 'M8 16h8', 'M8 14.5c2 2.5 6 2.5 8 0', 'M7 13.5c1.5 5.5 8.5 5.5 10 0'];
const Face = ({ v, size }: { v: number; size: number }) => <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" strokeWidth={1.8} strokeLinecap="round"><Circle cx={12} cy={12} r={10} stroke={C.ink} /><Circle cx={8.7} cy={9.5} r={1.2} fill={C.ink} /><Circle cx={15.3} cy={9.5} r={1.2} fill={C.ink} /><Path d={MOUTH[v]} stroke={C.ink} /></Svg>;
const FEEL = [() => '', () => $t(K + 'v1', 'Very low'), () => $t(K + 'v2', 'Low'), () => $t(K + 'v3', 'Okay'), () => $t(K + 'v4', 'Good'), () => $t(K + 'v5', 'Great')];
const DAYS = () => [$t(K + 'sun', 'Sun'), $t(K + 'mon', 'Mon'), $t(K + 'tue', 'Tue'), $t(K + 'wed', 'Wed'), $t(K + 'thu', 'Thu'), $t(K + 'fri', 'Fri'), $t(K + 'sat', 'Sat')];
export const MyDayVibe = () => <MyDayPart part="vibe" title={$t(K + 'vibe', 'Vibe meter')}>{(act, _b, info) => <Vibe act={act} garden={may(info, 'garden')} />}</MyDayPart>;
function Vibe({ act, garden }: { act: Act; garden: boolean }) {
  const today = dayOf(), w = useMyWeek(today); const call = (n: string) => Linking.openURL(`tel:${n}`).catch(() => {});
  if (w.failed) return <NotRead />; if (!w.ready) return <LoadState loading />;
  const week = w.week.map(d => (d.find(e => e.id === 'vibe')?.value as number | undefined) ?? null), now = week[6];
  return <>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'how', 'How do you feel today?')}</Text>
      <View style={{ flexDirection: 'row', marginTop: S.md }}>{VIBES.map(v => <Pressable key={v} accessibilityRole="button" accessibilityState={{ selected: now === v }} accessibilityLabel={FEEL[v]()} onPress={() => act(() => saveMyDay('vibe', v, { id: 'vibe', day: today }))}
        style={{ flex: 1, minHeight: 72, alignItems: 'center', justifyContent: 'center', borderRadius: 16, borderWidth: 2, borderColor: now === v ? C.violet : 'transparent' }}><Face v={v} size={34} /><Text style={[T.small, { textAlign: 'center', marginTop: 4 }]}>{FEEL[v]()}</Text></Pressable>)}</View></Card>
    {lowForDays(week) ? <Card style={gap}><Text style={T.h3}>{$t(K + 'low_title', 'It has been a hard few days')}</Text><Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'low', 'You don’t have to carry it alone. Talk to someone you trust, or call Tele-MANAS on 14416: free, day and night, in many Indian languages. In danger now? Call 112.')}</Text>
      <View style={wrap}><Btn small title={$t(K + 'call_manas', 'Call 14416')} onPress={() => call('14416')} /><Btn small kind="ghost" title={$t(K + 'call_112', 'Call 112')} onPress={() => call('112')} /></View></Card> : null}
    <Card><Text style={T.h3}>{$t(K + 'week', 'Last 7 days')}</Text><View style={{ flexDirection: 'row', marginTop: S.md }}>{w.days.map((d, i) => { const v = week[i], n = DAYS()[new Date(d + 'T12:00:00').getDay()];
      return <View key={d} accessible accessibilityLabel={`${n}: ${v ? FEEL[v]() : $t(K + 'no_tap', 'nothing noted')}`} style={{ flex: 1, alignItems: 'center', gap: 4 }}>{v ? <Face v={v} size={24} /> : <View style={{ height: 24, justifyContent: 'center' }}><Text style={T.small}>–</Text></View>}<Text style={T.small}>{n}</Text></View>; })}</View></Card>
    {garden ? <YearGarden words={v => FEEL[v]()} /> : null}
  </>;
}

const KIND: Record<RemKind, () => string> = { water: () => $t(K + 'k_water', 'Water'), move: () => $t(K + 'k_move', 'Move'), medicine: () => $t(K + 'k_medicine', 'Medicine'), doctor: () => $t(K + 'k_doctor', 'Doctor’s visit'), own: () => $t(K + 'k_own', 'My own') };
export const MyDayReminders = () => <MyDayPart part="reminders" title={$t(K + 'reminders', 'Reminders')}>{(act, busy) => <Reminders act={act} busy={busy} />}</MyDayPart>;
function Reminders({ act, busy }: { act: Act; busy: boolean }) {
  const l = useMyDayList<Reminder[]>('reminders', []); const [kind, setKind] = useState<RemKind | null>(null); const [text, setText] = useState(''), [time, setTime] = useState(''), [date, setDate] = useState(''), [times, setTimes] = useState<string[]>([]); const [sure, setSure] = useState<string | null>(null); const [silent, setSilent] = useState(false);
  if (l.failed) return <NotRead />; if (!l.ready) return <LoadState loading />;
  const pick = (k: RemKind) => { setKind(k); setTimes(START_TIMES[k]); setText(''); setTime(''); setDate(''); };
  const typed = parseTime(time), day = parseDate(date), all = [...new Set([...times, ...(typed ? [typed] : [])])].sort(), needsText = kind !== 'water' && kind !== 'move';
  const draft: Reminder | null = kind && all.length && (!needsText || text.trim()) && (!time.trim() || typed) && (kind !== 'doctor' || (day && day >= dayOf())) ? { id: newId(), kind, text: needsText ? text.trim() : '', times: all, ...(kind === 'doctor' ? { date: day! } : {}), on: true } : null;
  const late = !!draft?.date && !timesUsed([draft], Date.now()), full = !!draft && timesUsed([...l.value, draft], Date.now()) > MAX_TIMES;
  const keep = (v: Reminder[], done?: string, free?: boolean) => act(async () => { await saveMyDayList('reminders', v); if (v.some(r => r.on)) setSilent(!(await mayRing()) || !(await syncMyDayReminders())); else { setSilent(false); await syncMyDayReminders(); } }, done, free);
  return <>
    {silent ? <Card style={gap}><Text style={T.body} accessibilityLiveRegion="polite">{$t(K + 'silent', 'Saved, but this phone won’t ring. Allow notifications for LoopVib in the phone’s settings.')}</Text><Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'open_settings', 'Open settings')} onPress={() => { Linking.openSettings().catch(() => {}); }} /></Card> : null}
    {l.value.length ? <Card style={gap}>{l.value.map(r => { const name = r.text || KIND[r.kind]();
      return <View key={r.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 60 }}><View style={{ flex: 1 }}><Text style={T.body}>{name}</Text><Text style={T.small}>{r.date ? `${dateLabel(r.date)}, ` : ''}{r.times.map(timeLabel).join(', ')}</Text></View>
        {sure === r.id ? <><Btn small kind="danger" disabled={busy} title={$t(K + 'remove', 'Remove')} onPress={() => keep(l.value.filter(x => x.id !== r.id), undefined, true).then(() => setSure(null))} /><Btn small kind="ghost" title={$t(K + 'keep', 'Keep')} onPress={() => setSure(null)} /></>
          : <><Toggle label={name} value={r.on} onChange={on => { const next = l.value.map(x => x.id === r.id ? { ...x, on } : x); if (!on || timesUsed(next, Date.now()) <= MAX_TIMES) keep(next, undefined, !on); }} /><Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'remove', 'Remove')} onPress={() => setSure(r.id)} /></>}</View>; })}</Card> : null}
    <Card><Text style={T.h3}>{$t(K + 'new_reminder', 'New reminder')}</Text><View style={wrap}>{REM_KINDS.map(k => <Chip key={k} label={KIND[k]()} active={kind === k} onPress={() => pick(k)} />)}</View>
      {kind ? <View style={{ marginTop: S.md }}>
        {needsText ? <Field label={$t(K + 'what', 'What is it for?')} value={text} onChangeText={setText} maxLength={80} /> : null}
        {kind === 'doctor' ? <Field label={$t(K + 'date', 'Date (day/month/year)')} placeholder="20/12/2026" value={date} onChangeText={setDate} maxLength={10} /> : null}
        {times.length ? <View style={[wrap, { marginTop: 0, marginBottom: S.sm }]}>{times.map(t => <Btn key={t} small kind="ghost" icon="close" title={timeLabel(t)} onPress={() => setTimes(times.filter(x => x !== t))} />)}</View> : null}
        <Field label={$t(K + 'time', 'Time')} placeholder="8:30 pm" value={time} onChangeText={setTime} maxLength={9} />
        {time.trim() && !typed ? <Text style={T.small}>{$t(K + 'time_help', 'Write it like 8:30 pm or 20:30.')}</Text> : null}
        {full ? <Text style={T.small}>{$t(K + 'full', 'That is more reminders than a phone can hold. Remove some times first.')}</Text> : late ? <Text style={T.small}>{$t(K + 'late', 'That time has already passed.')}</Text> : null}
        <View style={wrap}>{typed ? <Btn small kind="ghost" icon="plus" title={$t(K + 'more_time', 'Add another time')} onPress={() => { setTimes(all); setTime(''); }} /> : null}
          <Btn small title={$t(K + 'save', 'Save reminder')} disabled={busy || !draft || full || late} onPress={() => keep([...l.value, draft!], $t(K + 'saved', 'Reminder saved')).then(ok => { if (ok) setKind(null); })} /></View></View> : null}
      <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'rules', 'The notice never names your medicine or visit. It can come a few minutes late, and it stops while you are signed out, so don’t rely on it alone for medicine.')}</Text></Card>
  </>;
}

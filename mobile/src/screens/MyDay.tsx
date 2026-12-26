// My Day (features.myDay, OFF): one page in Tools. Today's numbers, then the parts this person may use, six first and the rest behind More.
// Also the activity view (day, week, month). The numbers come from this phone's own store and are never sent.
import { DayRings } from '../engines/AreaLook';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { notify } from '../lib/dialog';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Header, LoadState, Row, Screen, Segmented, useToast } from '../components/UI';
import { BirthDateCard } from '../components/BirthDateCard';
import { MyDayPart, NotRead, type MyDayInfo } from '../components/MyDayPart';
import type { IconName } from '../components/Icon';
import { dayWords, LiveSkyCard } from '../engines/Sky';
import { t as $t, useSwitch } from '../lib/config';
import { useSession } from '../lib/api';
import { reachableRoutes } from '../lib/meGate';
import { useGet } from '../lib/useGet';
import { dayOf, daysUpTo, deleteMyDay, onMyDay, readMyDay, useMyDay, type MyDayEntry } from '../lib/myDayStore';
import { km, minutesOf, stepMetres, totals } from '../lib/myDayMove';
import { num } from '../lib/locale';
import { HandyRow } from '../handy/Row';

const K = 'app.screens.MyDay.'; const gap = { marginBottom: S.md } as const;
/** Part id, its screen, picture and words; in the order of the page. A part whose screen isn't in this app version has no row. */
const PARTS: [string, string, IconName, () => string, () => string][] = [
  ['move', 'MyDayMove', 'bolt', () => $t(K + 'p_move', 'Move'), () => $t(K + 'd_move', 'Steps, walks, jogs and rides')],
  ['food', 'MyDayFood', 'heart', () => $t(K + 'p_food', 'Food and water'), () => $t(K + 'd_food', 'What you ate and drank')],
  ['habits', 'MyDayHabits', 'check', () => $t(K + 'p_habits', 'Habit check'), () => $t(K + 'd_habits', 'Five short questions and your own habits')],
  ['reminders', 'MyDayReminders', 'bell', () => $t(K + 'p_reminders', 'Reminders'), () => $t(K + 'd_reminders', 'Water, walk, medicine times')],
  ['sleep', 'MyDaySleep', 'clock', () => $t(K + 'p_sleep', 'Sleep'), () => $t(K + 'd_sleep', 'Bedtime and waking')],
  ['calendar', 'MyDayCalendar', 'calendar', () => $t(K + 'p_calendar', 'Calendar'), () => $t(K + 'd_calendar', 'Important days and Indian calendars')],
  ['vibe', 'MyDayVibe', 'smile', () => $t(K + 'p_vibe', 'Vibe meter'), () => $t(K + 'd_vibe', 'How you feel today')],
  ['workouts', 'MyDayWorkouts', 'flame', () => $t(K + 'p_workouts', 'Workouts'), () => $t(K + 'd_workouts', 'Short routines, easy to hard')],
  ['yoga', 'MyDayYoga', 'compass', () => $t(K + 'p_yoga', 'Yoga'), () => $t(K + 'd_yoga', 'Gentle poses and breathing')],
  ['activities', 'MyDayActivities', 'star', () => $t(K + 'p_activities', 'My activities'), () => $t(K + 'd_activities', 'Cricket, gardening, anything you do')],
  ['planner', 'MyDayPlanner', 'book', () => $t(K + 'p_planner', 'Meal plan'), () => $t(K + 'd_planner', 'Plan meals and a shopping list')],
  ['recipes', 'MyDayRecipes', 'book', () => $t(K + 'p_recipes', 'Recipes'), () => $t(K + 'd_recipes', 'Checked by a named person')],
  ['focus', 'FocusModes', 'eye', () => $t(K + 'p_focus', 'Focus'), () => $t(K + 'd_focus', 'Quiet time without alerts')],
  ['quick', 'MyDayQuick', 'layers', () => $t(K + 'p_quick', 'Quick actions'), () => $t(K + 'd_quick', 'Open your apps in one tap')],
  ['activityView', 'MyDayActivity', 'chart', () => $t(K + 'p_view', 'My activity'), () => $t(K + 'd_view', 'Day, week and month')],
  ['nearMe', 'MyDayNearMe', 'pin', () => $t(K + 'p_near', 'Near me'), () => $t(K + 'd_near', 'Parks, food and health places')],
  ['routines', 'MyDayRoutines', 'layers', () => $t(K + 'p_routines', 'Routines'), () => $t(K + 'd_routines', 'One small step after another')],
  ['timer', 'MyDayTimer', 'clock', () => $t(K + 'p_timer', 'Focus timer'), () => $t(K + 'd_timer', 'Quiet for 10 to 50 minutes')],
  ['friend', 'MyDayFriend', 'heart', () => $t(K + 'p_friend', 'Little friend'), () => $t(K + 'd_friend', 'Grows when you care for yourself')],
  ['jars', 'MyDayJars', 'wallet', () => $t(K + 'p_jars', 'Savings jars'), () => $t(K + 'd_jars', 'Note what you put aside')],
  ['gratitude', 'MyDayGratitude', 'heart', () => $t(K + 'p_gratitude', 'Three good things'), () => $t(K + 'd_gratitude', 'A small note each night')],
  ['study', 'MyDayStudy', 'book', () => $t(K + 'p_study', 'Study planner'), () => $t(K + 'd_study', 'Topics a day until the exam')],
  ['budget', 'MyDayBudget', 'wallet', () => $t(K + 'p_budget', 'Spend limit'), () => $t(K + 'd_budget', 'What is left for today')],
  ['weekend', 'MyDayWeekend', 'calendar', () => $t(K + 'p_weekend', 'Weekend planner'), () => $t(K + 'd_weekend', 'Saturday and Sunday plans')],
  ['commute', 'MyDayCommute', 'clock', () => $t(K + 'p_commute', 'Leave-by time'), () => $t(K + 'd_commute', 'When to start to reach on time')],
  ['times', 'MyDayTimes', 'clock', () => $t(K + 'p_times', 'Day times'), () => $t(K + 'd_times', 'Sunrise, sunset, prayer times, Rahu kalam')],
  ['brief', 'MyDayBrief', 'bell', () => $t(K + 'p_brief', 'Morning brief'), () => $t(K + 'd_brief', 'RAJI reads out your day')],
  ['head', 'MyDayHead', 'bulb', () => $t(K + 'p_head', 'Empty my head'), () => $t(K + 'd_head', 'Say everything, RAJI sorts it')],
  ['energy', 'MyDayEnergy', 'bolt', () => $t(K + 'p_energy', 'Plan by energy'), () => $t(K + 'd_energy', 'Hard work when you are strong')],
  ['raji', 'MyDayRaji', 'spark', () => $t(K + 'p_raji', 'Ask RAJI'), () => $t(K + 'd_raji', 'Plan the day together')],
];
const Num = ({ v, l }: { v: string; l: string }) => <View accessible style={{ flexGrow: 1, minWidth: 92 }}><Text style={T.h2}>{v}</Text><Text style={T.small}>{l}</Text></View>;
const n = (x: number) => num(x, 3);

export function MyDay({ navigation }: any) {
  const on = useSwitch('myDay'); const g = useGet<MyDayInfo>(on ? '/me/myday' : null); const today = dayOf(), d = useMyDay(today); const { toast, show } = useToast(); const [all, setAll] = useState(false); const [ask, setAsk] = useState(false);
  const names = reachableRoutes(navigation), parts = PARTS.filter(([id, to]) => { const p = g.d?.parts[id]; return !!p?.on && (p.allowed || p.why === 'plan' || p.why === 'uses') && (!names.length || names.includes(to)); });
  const may = (id: string) => parts.some(p => p[0] === id), t = totals([d.value]), rings = useSwitch('areaScreens') && !d.failed;
  const open = ([['steps', 'move'], ['minutes', 'activityView'], ['water', 'food'], ['meals', 'food']] as const).filter(([, id]) => may(id)).map(([k]) => k);
  const nums = [may('move') && [n(t.steps), $t(K + 'steps', 'steps')], (may('move') || may('workouts') || may('yoga') || may('activities')) && [n(t.minutes), $t(K + 'minutes', 'minutes moved')], may('food') && [n(t.water), $t(K + 'glasses', 'glasses of water')]].filter(Boolean) as [string, string][];
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'My Day')} sub={$t(K + 'sub', 'Your health notes stay on this phone')} />
    <LiveSkyCard where="myday" title={dayWords()} />
    {!on ? <LoadState empty={$t(K + 'off', 'This isn’t available right now.')} /> : g.err && !g.d ? <LoadState err={g.err} onRetry={g.load} /> : !g.d ? <LoadState loading /> : !parts.length ? <><LoadState empty={$t(K + 'none', 'No part of My Day is open for you yet.')} />{Object.values(g.d.parts).some(p => p.on && p.why === 'age') ? <BirthDateCard show={show} saved={g.load} /> : null}</> : <>
      {rings && open.length ? <DayRings totals={t} open={open} onOpen={r => navigation.navigate(r)} /> : nums.length ? <Card style={gap}><Text style={T.h3}>{$t(K + 'today', 'Today')}</Text>{d.failed ? <NotRead /> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.md, marginTop: S.sm }}>{nums.map(([v, l]) => <Num key={l} v={v} l={l} />)}</View>}</Card> : null}
      <Card style={[gap, { paddingVertical: vsp(4) }]}>{(all ? parts : parts.slice(0, 6)).map(([id, to, icon, title, sub]) => <Row key={id} icon={icon} title={title()} sub={sub()} onPress={() => navigation.navigate(to)} />)}</Card>
      {parts.length > 6 ? <Btn kind="ghost" style={gap} title={all ? $t(K + 'fewer', 'Show fewer') : $t(K + 'more', 'More')} onPress={() => setAll(!all)} /> : null}
      <Card style={gap}><Text style={T.body}>{$t(K + 'kept', 'We never see your steps, food, sleep or mood.')}</Text>
        {ask ? <><Text style={[T.body, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{$t(K + 'delete_sure', 'Everything you noted in My Day is deleted from this phone. There is no other copy.')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small kind="danger" title={$t(K + 'delete_yes', 'Delete it')} onPress={() => deleteMyDay().then(() => { setAsk(false); show($t(K + 'deleted', 'Deleted')); }).catch(() => show($t(K + 'not_deleted', 'This phone couldn’t delete it. Try again.'), 'err'))} /><Btn small kind="ghost" title={$t(K + 'keep', 'Keep it')} onPress={() => setAsk(false)} /></View></>
          : <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'delete', 'Delete my health data')} onPress={() => setAsk(true)} />}</Card>
      <Text style={T.small}>{g.d.notDoctor}</Text></>}
    <HandyRow sec="day" ids={['what-first', 'gap-filler', 'last-coffee', 'worry-box']} navigation={navigation} />
  </Screen>{toast}</View>;
}

/** Home: one row to My Day, only when the admin pinned it there. */
export function MyDayPin({ navigation }: any) {
  const on = useSwitch('myDay'), uid = useSession(s => s.activeId); const g = useGet<MyDayInfo & { pinHome?: boolean }>(on && uid ? '/me/myday' : null);
  return on && g.d?.pinHome ? <Card style={{ paddingVertical: vsp(4), marginTop: S.sm }}><Row icon="calendar" title={$t(K + 'title', 'My Day')} sub={$t(K + 'pin', 'Today’s steps, food and reminders')} onPress={() => navigation.navigate('MyDay')} /></Card> : null;
}

function useDays(last: string, count: number) {
  const uid = useSession(s => s.activeId); const [s, set] = useState<{ days: MyDayEntry[][] | null; failed: boolean }>({ days: null, failed: false });
  useEffect(() => { let live = true; set({ days: null, failed: false });
    const go = () => { if (uid) Promise.all(daysUpTo(last, count).map(d => readMyDay(d))).then(days => { if (live) set({ days, failed: false }); }, () => { if (live) set(x => ({ ...x, failed: true })); }); };
    go(); const off = onMyDay((u, k) => { if (u === uid && (k === null || k.startsWith('d:'))) go(); }); return () => { live = false; off(); }; }, [uid, last, count]);
  return s;
}
const SPAN = { day: 1, week: 7, month: 30 } as const;
export const MyDayActivity = () => <MyDayPart part="activityView" title={$t(K + 'p_view', 'My activity')}>{() => <View_ />}</MyDayPart>;
function View_() {
  const pdfOn = useSwitch('myDayMonthPdf');
  const [span, setSpan] = useState<keyof typeof SPAN>('week'); const today = dayOf(), s = useDays(today, SPAN[span]);
  const t = totals(s.days ?? []), dates = daysUpTo(today, SPAN[span]), bars = (s.days ?? []).map(minutesOf), top = Math.max(30, ...bars);
  const rows: [string, string, boolean][] = [
    [$t(K + 'steps', 'steps'), `${n(t.steps)} · ${$t(K + 'about', 'about')} ${km(stepMetres(t.steps))}`, t.steps > 0], [$t(K + 'trips', 'walks, jogs and rides'), `${n(t.trips)} · ${km(t.metres)}`, t.trips > 0],
    [$t(K + 'minutes', 'minutes moved'), n(t.minutes), t.minutes > 0], [$t(K + 'workouts', 'workouts'), n(t.workouts), t.workouts > 0], [$t(K + 'yoga', 'yoga'), n(t.yoga), t.yoga > 0], [$t(K + 'others', 'other activities'), n(t.activities), t.activities > 0],
    [$t(K + 'glasses', 'glasses of water'), n(t.water), t.water > 0], [$t(K + 'meals', 'meals noted'), n(t.meals), t.meals > 0]];
  const some = rows.filter(r => r[2]);
  return <><Segmented options={[{ key: 'day', label: $t(K + 'day', 'Day') }, { key: 'week', label: $t(K + 'week', 'Week') }, { key: 'month', label: $t(K + 'month', 'Month') }]} value={span} onChange={(v: any) => setSpan(v)} />
    {s.failed ? <NotRead /> : !s.days ? <LoadState loading /> : !some.length ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t(K + 'empty', 'Nothing noted in this time.')}</Text></Card> : <Card style={{ marginTop: S.md }}>
      {span !== 'day' ? <View accessible accessibilityLabel={$t(K + 'bars', 'Minutes moved each day; most on one day: {n}').replace('{n}', n(Math.max(0, ...bars)))} style={{ flexDirection: 'row', alignItems: 'flex-end', height: 110, gap: span === 'week' ? 8 : 2, marginBottom: S.md }}>
        {bars.map((b, i) => <View key={dates[i]} style={{ flex: 1, alignItems: 'center' }}><View style={{ width: '100%', height: Math.max(3, b / top * 84), borderRadius: 4, backgroundColor: b ? C.violet : C.line }} />{span === 'week' ? <Text style={T.small}>{+dates[i].slice(8)}</Text> : null}</View>)}</View> : null}
      {some.map(([l, v]) => <View key={l} accessible style={{ flexDirection: 'row', minHeight: 40, alignItems: 'center', gap: 8 }}><Text style={[T.body, { flex: 1 }]}>{l.charAt(0).toUpperCase() + l.slice(1)}</Text><Text style={T.h3}>{v}</Text></View>)}
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'estimate', 'Distance from steps is an estimate. Steps during a walk are also in the step count.')}</Text>
      {pdfOn ? <Btn small kind="ghost" style={{ marginTop: S.md, alignSelf: 'flex-start' }} icon="download" title={$t(K + 'pdf', 'Save as PDF')} onPress={() => monthPdf($t(K + 'title', 'My Day'), `${dates[0]} – ${today}`, some.map(([l, v]) => [l, v]))} /> : null}
      <Btn small kind="ghost" style={{ marginTop: S.md, alignSelf: 'flex-start' }} icon="send" title={$t(K + 'send', 'Send as text')} onPress={() => { Share.share({ message: [$t(K + 'title', 'My Day'), `${dates[0]} – ${today}`, ...some.map(([l, v]) => `${l}: ${v}`)].join('\n') }).catch(() => {}); }} />
    </Card>}</>;
}

/** Month as a PDF (myDayMonthPdf, OFF; owner's yes 21 Dec). Made on the phone by the system print page, which can save a PDF; nothing goes to the server.
 *  Works from the next app build (expo-print); before that the button says so. */
function monthPdf(title: string, span: string, rows: [string, string][]) {
  const esc = (x: string) => x.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]!));
  const html = `<html><body style="font-family:sans-serif;padding:24px"><h1>${esc(title)}</h1><p>${esc(span)}</p><table style="width:100%;border-collapse:collapse">${rows.map(([l, v]) => `<tr><td style="padding:8px;border-bottom:1px solid #ddd">${esc(l)}</td><td style="padding:8px;border-bottom:1px solid #ddd;text-align:right"><b>${esc(v)}</b></td></tr>`).join('')}</table><p style="color:#666;font-size:12px">${esc($t(K + 'estimate_pdf', 'Distances are estimates. Only you have this file.'))}</p></body></html>`;
  let P: any = null; try { P = require('expo-print'); } catch { P = null; }
  if (!P?.printAsync) { notify($t(K + 'pdf', 'Save as PDF'), $t(K + 'pdf_later', 'This works after the next app update.')); return; }
  P.printAsync({ html }).catch(() => {});
}

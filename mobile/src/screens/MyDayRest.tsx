// My Day: sleep, calendar and quick actions (features.myDaySleep, myDayCalendar, myDayQuick; OFF). Focus is the page FocusModes. Sleep and own dates stay on this phone.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useMemo, useState } from 'react';
import { Linking, Platform, Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, LoadState, Row, ToggleRow } from '../components/UI';
import type { IconName } from '../components/Icon';
import { MyDayPart, NotRead, useMyWeek, type Act } from '../components/MyDayPart';
import { t as $t } from '../lib/config';
import { dayOf, removeMyDay, saveMyDay, saveMyDayList, useMyDayList } from '../lib/myDayStore';
import { dateLabel, parseDate, parseTime, timeLabel } from '../lib/myDayRules';
import { datesOn, indiaDay, meanSleep, monthGrid, QUICK, SAKA, sakaOf, TAMIL, tamilOf, sleptMinutes, type OwnDate, type Quick, type Sleep } from '../lib/myDayRest';

const K = 'app.screens.MyDayRest.'; const gap = { marginBottom: S.md } as const; const line = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
const hm = (m: number) => $t(K + 'hm', '{h} h {m} min').replace('{h}', String(Math.floor(m / 60))).replace('{m}', String(m % 60));
const android = Platform.OS === 'android';
const intent = (action: string, p: object = {}) => (require('expo-intent-launcher') as typeof import('expo-intent-launcher')).startActivityAsync(action, p);

export const MyDaySleep = ({ navigation }: any) => <MyDayPart part="sleep" title={$t(K + 'sleep', 'Sleep')}>{(act, busy, info) => <SleepNotes act={act} busy={busy} focus={!!info.parts.focus?.on && info.parts.focus.allowed} navigation={navigation} />}</MyDayPart>;
function SleepNotes({ act, busy, focus, navigation }: { act: Act; busy: boolean; focus: boolean; navigation: any }) {
  const today = dayOf(), w = useMyWeek(today); const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [wake, setWake] = useState('6:30 AM'); const [said, setSaid] = useState('');
  if (w.failed) return <NotRead />; if (!w.ready) return <LoadState loading />;
  const nights = w.week.map(d => d.find(e => e.id === 'sleep')?.value as Sleep | undefined), last = nights[6], mean = meanSleep(nights), a = parseTime(from), b = parseTime(to), at = parseTime(wake);
  const alarm = async () => { if (!at) return; const [h, m] = at.split(':').map(Number); setSaid('');
    try { await intent('android.intent.action.SET_ALARM', { extra: { 'android.intent.extra.alarm.HOUR': h, 'android.intent.extra.alarm.MINUTES': m, 'android.intent.extra.alarm.MESSAGE': 'LoopVib' } }); } catch { setSaid($t(K + 'no_clock', 'This phone’s clock app didn’t open. Set the alarm there.')); } };
  return <>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'last_night', 'Last night')}</Text>
      {last ? <><Text style={[T.h2, { marginTop: S.sm }]}>{hm(sleptMinutes(last))}</Text><Text style={T.small}>{timeLabel(last.from)} – {timeLabel(last.to)}</Text>
        <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} disabled={busy} title={$t(K + 'remove', 'Remove')} onPress={() => act(() => removeMyDay('sleep', today), undefined, true)} /></>
        : <><Field label={$t(K + 'bed', 'I went to bed at')} placeholder="11 PM" value={from} onChangeText={setFrom} maxLength={8} /><Field label={$t(K + 'up', 'I got up at')} placeholder="6:30 AM" value={to} onChangeText={setTo} maxLength={8} />
          <Btn small title={$t(K + 'save', 'Save')} disabled={busy || !a || !b || a === b} style={{ alignSelf: 'flex-start' }} onPress={() => act(() => saveMyDay<Sleep>('sleep', { from: a!, to: b! }, { id: 'sleep', day: today })).then(ok => { if (ok) { setFrom(''); setTo(''); } })} /></>}
      {mean === null ? null : <Text style={[T.body, { marginTop: S.md }]}>{$t(K + 'mean', '{t} a night, from {n} of the last 7 nights').replace('{t}', hm(mean)).replace('{n}', String(nights.filter(Boolean).length))}</Text>}</Card>
    {android ? <Card style={gap}><Text style={T.h3}>{$t(K + 'alarm', 'Wake-up alarm')}</Text><Field label={$t(K + 'wake_at', 'Wake me at')} value={wake} onChangeText={setWake} maxLength={8} />
      <Btn small title={$t(K + 'set_alarm', 'Set it in the clock app')} disabled={!at} style={{ alignSelf: 'flex-start' }} onPress={alarm} />{said ? <Text accessibilityRole="alert" style={[T.small, { marginTop: S.sm }]}>{said}</Text> : null}</Card>
      : <Card style={gap}><Text style={T.h3}>{$t(K + 'alarm', 'Wake-up alarm')}</Text><Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'alarm_iphone', 'An iPhone lets no other app set its alarm. Open Clock and set it there.')}</Text></Card>}
    {focus ? <Card style={{ paddingVertical: vsp(4) }}><Row icon="eye" title={$t(K + 'quiet_night', 'Quiet at night')} sub={$t(K + 'quiet_night_sub', 'Hold back notifications while you sleep')} onPress={() => navigation.navigate('FocusModes')} /></Card> : null}
  </>;
}

const DAYS = () => [$t(K + 'mon', 'Mon'), $t(K + 'tue', 'Tue'), $t(K + 'wed', 'Wed'), $t(K + 'thu', 'Thu'), $t(K + 'fri', 'Fri'), $t(K + 'sat', 'Sat'), $t(K + 'sun', 'Sun')];
/** New and full moon of a month, by the day in India. Worked out on the phone (astronomy-engine, MIT): nothing is looked up. */
function moonDays(y: number, m: number): Record<number, 'new' | 'full'> {
  const { SearchMoonPhase } = require('astronomy-engine') as typeof import('astronomy-engine'); const out: Record<number, 'new' | 'full'> = {};
  for (const [lon, name] of [[0, 'new'], [180, 'full']] as const) { let at = new Date(Date.UTC(y, m, 1) - 19_800_000);
    for (let i = 0; i < 2; i++) { const hit = SearchMoonPhase(lon, at, 32); if (!hit) break; const d = indiaDay(hit.date.getTime()); if (d.m === m && d.y === y) out[d.d] = name; at = new Date(hit.date.getTime() + 86_400_000); } }
  return out;
}
export const MyDayCalendar = () => <MyDayPart part="calendar" title={$t(K + 'calendar', 'Calendar')}>{(act, busy, info) => <Month act={act} busy={busy} vakya={info.tradition === 'vakya'} />}</MyDayPart>;
const sunLon = (ms: number) => (require('astronomy-engine') as typeof import('astronomy-engine')).SunPosition(new Date(ms)).elon;
function Month({ act, busy, vakya }: { act: Act; busy: boolean; vakya: boolean }) {
  const now = new Date(); const [at, setAt] = useState({ y: now.getFullYear(), m: now.getMonth() }); const [day, setDay] = useState(dayOf()); const own = useMyDayList<OwnDate[]>('dates', []);
  const [name, setName] = useState(''); const [when, setWhen] = useState(''); const [yearly, setYearly] = useState(true);
  const moon = useMemo(() => moonDays(at.y, at.m), [at]); const key = (d: number) => `${at.y}-${String(at.m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  const turn = (n: number) => { const d = new Date(at.y, at.m + n, 1), here = d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth(); setAt({ y: d.getFullYear(), m: d.getMonth() }); setDay(here ? dayOf() : dayOf(new Date(d.getFullYear(), d.getMonth(), 1, 12))); };
  if (own.failed) return <NotRead />; if (!own.ready) return <LoadState loading />;
  const [py, pm, pd] = day.split('-').map(Number), s = sakaOf(py, pm - 1, pd), ta = tamilOf(py, pm - 1, pd, sunLon), phase = py === at.y && pm - 1 === at.m ? moon[pd] : undefined, picked = datesOn(own.value, day), iso = when.trim() ? parseDate(when) : day;
  return <>
    <Card style={gap}><View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
      <Btn small kind="ghost" iconOnly icon="back" title={$t(K + 'before', 'Month before')} onPress={() => turn(-1)} /><Text style={T.h3}>{new Date(at.y, at.m, 1).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })}</Text><Btn small kind="ghost" iconOnly icon="chevron" title={$t(K + 'after', 'Next month')} onPress={() => turn(1)} /></View>
      <View style={{ flexDirection: 'row', marginTop: S.sm }}>{DAYS().map(d => <Text key={d} style={[T.small, { flex: 1, textAlign: 'center' }]}>{d}</Text>)}</View>
      {monthGrid(at.y, at.m).map((w, i) => <View key={i} style={{ flexDirection: 'row' }}>{w.map((d, j) => { if (!d) return <View key={j} style={{ flex: 1, borderWidth: 2, borderColor: 'transparent' }} />; const k = key(d), mine = datesOn(own.value, k).length > 0, on = k === day;
        return <Pressable key={j} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={[dateLabel(k), moon[d] && (moon[d] === 'full' ? $t(K + 'full', 'Full moon') : $t(K + 'new', 'New moon')), mine && $t(K + 'own_day', 'your date')].filter(Boolean).join(', ')} onPress={() => setDay(k)}
          style={{ flex: 1, minHeight: 48, alignItems: 'center', justifyContent: 'center', borderRadius: 12, borderWidth: 2, borderColor: on ? C.violet : 'transparent' }}>
          <Text style={[T.body, k === dayOf() && { fontWeight: '700', color: linkInk() }]}>{d}</Text>
          <View style={{ flexDirection: 'row', gap: 3, height: 8 }}>{moon[d] ? <View style={{ width: 7, height: 7, borderRadius: 4, borderWidth: 1, borderColor: C.ink, backgroundColor: moon[d] === 'new' ? C.ink : 'transparent' }} /> : null}{mine ? <View style={{ width: 7, height: 7, borderRadius: 2, backgroundColor: C.violet }} /> : null}</View></Pressable>; })}</View>)}</Card>
    <Card style={gap}><Text style={T.h3}>{dateLabel(day)}</Text>
      <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'saka', 'Indian national calendar: {d} {m} {y} Saka').replace('{d}', String(s.day)).replace('{m}', SAKA[s.month]).replace('{y}', String(s.year))}</Text>
      <Text style={T.body}>{$t(K + 'tamil', 'Tamil calendar: {m} {d}').replace('{m}', TAMIL[ta.month]).replace('{d}', String(ta.day))}</Text>
      <Text style={T.small}>{vakya ? $t(K + 'tamil_vakya', 'Worked out from the sun (Thirukanitha). Vakya dates are not here yet and can differ by a day.') : $t(K + 'tamil_note', 'Worked out from the sun (Thirukanitha). A month can start a day apart from place to place.')}</Text>
      {phase ? <Text style={T.body}>{phase === 'full' ? $t(K + 'full', 'Full moon') : $t(K + 'new', 'New moon')}</Text> : null}
      {picked.map(x => <View key={x.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.sm }}><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{x.name}</Text><Btn small kind="danger" disabled={busy} title={$t(K + 'remove', 'Remove')} onPress={() => act(() => saveMyDayList('dates', own.value.filter(o => o.id !== x.id)), undefined, true)} /></View>)}
      <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'no_festivals', 'Festivals and other regional dates are not here: they differ from place to place, and a person has to check them first.')}</Text></Card>
    {own.value.length < 200 ? <Card><Text style={T.h3}>{$t(K + 'add_date', 'Add an important date')}</Text>
      <Field label={$t(K + 'what', 'What is it?')} placeholder={$t(K + 'what_example', 'Amma’s birthday')} value={name} onChangeText={setName} maxLength={60} />
      <Field label={$t(K + 'date', 'Date (day/month/year)')} placeholder={dateLabel(day)} value={when} onChangeText={setWhen} maxLength={10} />
      <ToggleRow label={$t(K + 'yearly', 'Every year')} value={yearly} onChange={setYearly} />
      <View style={line}><Btn small icon="plus" title={$t(K + 'add', 'Add')} disabled={busy || !name.trim() || !iso} onPress={() => act(() => saveMyDayList('dates', [...own.value, { id: Date.now().toString(36), name: name.trim(), date: iso!, yearly }]), $t(K + 'added', 'Added')).then(ok => { if (ok) { setName(''); setWhen(''); } })} /></View></Card> : null}
  </>;
}

const DO: Record<string, [IconName, () => string]> = {
  music: ['music', () => $t(K + 'q_music', 'Music')], calendar: ['calendar', () => $t(K + 'q_calendar', 'Calendar app')], maps: ['pin', () => $t(K + 'q_maps', 'Maps')], browser: ['globe', () => $t(K + 'q_browser', 'Browser')],
  phone: ['chat', () => $t(K + 'q_phone', 'Phone')], camera: ['camera', () => $t(K + 'q_camera', 'Camera')], sound: ['bell', () => $t(K + 'q_sound', 'Sound and vibration')], quiet: ['eye', () => $t(K + 'q_quiet', 'Do not disturb')] };
export const MyDayQuick = () => <MyDayPart part="quick" title={$t(K + 'quick', 'Quick actions')}>{act => <QuickList act={act} />}</MyDayPart>;
function QuickList({ act }: { act: Act }) {
  const [said, setSaid] = useState(''); const list = QUICK.filter(q => android || (Platform.OS === 'ios' && q.ios));
  const open = async (q: Quick) => { setSaid(''); try { await (android ? intent(q.android.action, { ...(q.android.category ? { category: q.android.category } : {}) }) : Linking.openURL(q.ios!)); } catch { setSaid($t(K + 'no_app', 'This phone has no app for that.')); } };
  return <>{list.length ? <Card style={[gap, { paddingVertical: vsp(4) }]}>{list.map(q => <Row key={q.id} icon={DO[q.id][0]} title={DO[q.id][1]()} onPress={() => act(() => open(q))} />)}</Card> : <LoadState empty={$t(K + 'in_app', 'Quick actions work in the app on your phone.')} />}
    {said ? <Text accessibilityRole="alert" style={T.body}>{said}</Text> : null}
    {Platform.OS === 'ios' ? <Text style={T.small}>{$t(K + 'iphone_less', 'An iPhone opens fewer apps this way. Sound and Do Not Disturb are in its Control Centre.')}</Text> : null}</>;
}

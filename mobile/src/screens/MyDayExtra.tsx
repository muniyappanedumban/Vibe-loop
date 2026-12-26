// My Day ideas (owner's yes 21 Dec, IDEAS_vl10_preview.md; each part its own switch, all OFF): three good things, study planner, today's spend limit,
// weekend planner and leave-by time. Everything stays on this phone; nothing is sent.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Row } from '../components/UI';
import { MyDayPart, type Act } from '../components/MyDayPart';
import { dayOf, saveMyDayList, useMyDayList } from '../lib/myDayStore';
import { dateLabel, parseDate } from '../lib/myDayRules';
import { dayTimes } from '../lib/dayTimes';
import { hereFor } from '../lib/hereFor';
import { studyPlan, spendLeft, leaveBy, type Subject, type Spend } from '../lib/myDayExtra';
import { num } from '../lib/locale';

const K = 'app.screens.MyDayExtra.'; const gap = { marginBottom: S.md } as const; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
const inr = (n: number) => `₹${num(n, 3)}`;

// ---- three good things ----
type Good = { day: string; lines: string[] };
export const MyDayGratitude = () => <MyDayPart part="gratitude" title={$t(K + 'gratitude', 'Three good things')}>{act => <Gratitude act={act} />}</MyDayPart>;
function Gratitude({ act }: { act: Act }) {
  const all = useMyDayList<Good[]>('gratitude', []).value; const today = dayOf(); const mine = all.find(g => g.day === today);
  const [l, setL] = useState<string[]>(mine?.lines ?? ['', '', '']);
  useEffect(() => { if (mine) setL([...mine.lines, '', '', ''].slice(0, 3)); }, [mine?.day]);   // eslint-disable-line react-hooks/exhaustive-deps
  const save = () => act(async () => { const next = [...all.filter(g => g.day !== today), { day: today, lines: l.map(x => x.trim()).filter(Boolean) }].slice(-366); await saveMyDayList('gratitude', next); }, $t(K + 'saved', 'Saved'));
  return <><Card style={gap}><Text style={T.small}>{$t(K + 'gratitude_s', 'Three small good things from today.')}</Text>
    {l.map((x, i) => <Field key={i} label={`${i + 1}`} value={x} onChangeText={v => setL(l.map((y, j) => j === i ? v : y))} />)}
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save')} disabled={!l.some(x => x.trim())} onPress={save} /></Card>
    {all.filter(g => g.day !== today).slice(-7).reverse().map(g => <Card key={g.day} style={gap}><Text style={T.small}>{g.day}</Text>{g.lines.map((x, i) => <Text key={i} style={T.body}>• {x}</Text>)}</Card>)}</>;
}

// ---- study planner ----
export const MyDayStudy = () => <MyDayPart part="study" title={$t(K + 'study', 'Study planner')}>{act => <Study act={act} />}</MyDayPart>;
function Study({ act }: { act: Act }) {
  const subs = useMyDayList<Subject[]>('study', []).value; const [name, setName] = useState(''); const [topics, setTopics] = useState(''); const [exam, setExam] = useState('');
  const plan = studyPlan(subs, dayOf());
  const add = () => act(async () => { const next = [...subs, { name: name.trim(), topics: Math.max(1, Math.min(200, +topics || 1)), done: 0, exam: parseDate(exam)! }].slice(0, 12); await saveMyDayList('study', next); setName(''); setTopics(''); setExam(''); });
  const tick = (i: number) => act(async () => { const next = subs.map((s, j) => j === i ? { ...s, done: Math.min(s.topics, s.done + 1) } : s); await saveMyDayList('study', next); });
  return <><Card style={gap}><Text style={T.h3}>{$t(K + 'today', 'Today')}</Text>
    {plan.length ? plan.map(p => <Row key={p.name} title={p.name} sub={$t(K + 'topics_today', '{n} topics today · {d} days left').replace('{n}', String(p.today)).replace('{d}', String(p.daysLeft))} onPress={() => tick(subs.findIndex(s => s.name === p.name))} />)
      : <Text style={T.small}>{$t(K + 'study_none', 'Add a subject with its exam date.')}</Text>}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'study_tip', 'Tap a subject when you finish a topic. A missed day is spread over the days left.')}</Text></Card>
    <Card style={gap}><Field label={$t(K + 'subject', 'Subject')} value={name} onChangeText={setName} /><Field label={$t(K + 'topics', 'Number of topics')} value={topics} onChangeText={setTopics} keyboardType="number-pad" />
      <Field label={$t(K + 'exam', 'Exam date (day/month/year)')} placeholder={dateLabel(dayOf())} maxLength={10} value={exam} onChangeText={setExam} />
      <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'add', 'Add')} disabled={!name.trim() || !parseDate(exam)} onPress={add} /></Card></>;
}

// ---- today's spend limit ----
type Budget = { month: number; spends: Spend[] };
export const MyDayBudget = () => <MyDayPart part="budget" title={$t(K + 'budget', 'Spend limit for today')}>{act => <BudgetPart act={act} />}</MyDayPart>;
function BudgetPart({ act }: { act: Act }) {
  const b = useMyDayList<Budget>('budget', { month: 0, spends: [] }).value; const [m, setM] = useState(b.month ? String(b.month) : ''); useEffect(() => { if (b.month) setM(String(b.month)); }, [b.month]); const [amt, setAmt] = useState('');
  const r = spendLeft(b.month, b.spends, dayOf());
  const put = (next: Budget) => act(async () => { await saveMyDayList('budget', next); });
  return <><Card style={gap}><Text style={T.h3}>{b.month ? inr(Math.max(0, r.today)) : '—'}</Text><Text style={T.small}>{$t(K + 'left_today', 'left to spend today')}</Text>
    {b.month ? <View style={{ height: 10, borderRadius: 5, backgroundColor: C.line, marginTop: S.sm }}><View style={{ height: 10, borderRadius: 5, width: `${Math.min(100, Math.round(r.spentToday / Math.max(1, r.perDay) * 100))}%`, backgroundColor: r.today < 0 ? C.danger : C.violet }} /></View> : null}
    {r.today < 0 ? <Text style={[T.small, { color: C.danger, marginTop: S.sm }]}>{$t(K + 'over', 'Over today\'s limit. Tomorrow\'s limit is a little lower.')}</Text> : null}
    <Field label={$t(K + 'spent', 'I spent (₹)')} value={amt} onChangeText={setAmt} keyboardType="number-pad" />
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'add', 'Add')} disabled={!b.month || !(+amt > 0)} onPress={() => { put({ ...b, spends: [...b.spends.filter(s => s.day.slice(0, 7) === dayOf().slice(0, 7)), { day: dayOf(), amount: Math.round(+amt) }] }); setAmt(''); }} /></Card>
    <Card style={gap}><Field label={$t(K + 'month_money', 'Money for this month (₹)')} value={m} onChangeText={setM} keyboardType="number-pad" />
      <Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save')} disabled={!(+m > 0)} onPress={() => put({ ...b, month: Math.round(+m) })} /></Card></>;
}

// ---- weekend planner ----
type Weekend = { sat: string[]; sun: string[] };
const IDEAS = ['Walk in a park', 'Visit family', 'Cook something new', 'Movie at home', 'Temple or place of worship', 'Clean one cupboard', 'Call an old friend', 'Play a sport'];
export const MyDayWeekend = () => <MyDayPart part="weekend" title={$t(K + 'weekend', 'Weekend planner')}>{act => <WeekendPart act={act} />}</MyDayPart>;
function WeekendPart({ act }: { act: Act }) {
  const w = useMyDayList<Weekend>('weekend', { sat: [], sun: [] }).value; const [own, setOwn] = useState('');
  const flip = (d: 'sat' | 'sun', x: string) => act(async () => { const next = { ...w, [d]: w[d].includes(x) ? w[d].filter(y => y !== x) : [...w[d], x].slice(0, 8) }; await saveMyDayList('weekend', next); });
  const all = [...IDEAS.map(i => $t(K + 'idea_' + IDEAS.indexOf(i), i)), ...new Set([...w.sat, ...w.sun].filter(x => !IDEAS.includes(x)))];
  return <>{(['sat', 'sun'] as const).map(d => <Card key={d} style={gap}><Text style={T.h3}>{d === 'sat' ? $t(K + 'sat', 'Saturday') : $t(K + 'sun', 'Sunday')}</Text>
    <View style={wrap}>{all.map(x => <Chip key={x} label={x} active={w[d].includes(x)} onPress={() => flip(d, x)} />)}</View></Card>)}
    <Card style={gap}><Field label={$t(K + 'own_idea', 'Your own plan')} value={own} onChangeText={setOwn} />
      <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'add_sat', 'Add to Saturday')} disabled={!own.trim()} onPress={() => { flip('sat', own.trim()); setOwn(''); }} /></Card></>;
}

// ---- leave-by time ----
type Place = { lat: number; lng: number; name: string; hanafi: boolean };
export const MyDayTimes = () => <MyDayPart part="times" title={$t(K + 'times', 'Day times')}>{act => <TimesPart act={act} />}</MyDayPart>;
function TimesPart({ act }: { act: Act }) {
  const pl = useMyDayList<Place | null>('times', null).value; const [err, setErr] = useState('');
  const t = pl ? dayTimes(new Date(), pl.lat, pl.lng, pl.hanafi ? 2 : 1) : null; const hm = (d?: Date) => d ? d.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }) : '—';
  const here = () => act(async () => { const h = await hereFor(); if (!h) { setErr($t(K + 'no_place', 'Could not find where you are. Allow location and try again.')); return; } await saveMyDayList('times', { ...h, hanafi: pl?.hanafi ?? false }); });
  const rows: [string, Date | undefined][] = t ? [[$t(K + 'fajr', 'Fajr'), t.fajr], [$t(K + 'sunrise', 'Sunrise'), t.sunrise], [$t(K + 'dhuhr', 'Dhuhr'), t.dhuhr], [$t(K + 'asr', 'Asr'), t.asr], [$t(K + 'sunset', 'Sunset / Maghrib'), t.sunset], [$t(K + 'isha', 'Isha'), t.isha]] : [];
  return <><Card style={gap}>{pl ? <Text style={T.small}>{pl.name}</Text> : <Text style={T.small}>{$t(K + 'times_none', 'Sun and prayer times for where you are.')}</Text>}
    {rows.map(([l, d]) => <Row key={l} title={l} sub={hm(d)} />)}
    {t?.rahu ? <Row title={$t(K + 'rahu', 'Rahu kalam')} sub={`${hm(t.rahu[0])} – ${hm(t.rahu[1])}`} /> : null}
    {pl ? <View style={wrap}><Chip label={$t(K + 'asr_std', 'Asr: standard')} active={!pl.hanafi} onPress={() => act(() => saveMyDayList('times', { ...pl, hanafi: false }))} /><Chip label={$t(K + 'asr_hanafi', 'Asr: Hanafi')} active={pl.hanafi} onPress={() => act(() => saveMyDayList('times', { ...pl, hanafi: true }))} /></View> : null}
    <Btn small kind="ghost" icon="pin" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={pl ? $t(K + 'update_place', 'Update my place') : $t(K + 'use_place', 'Use where I am')} onPress={here} />
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <Text style={[T.tiny, { marginTop: S.sm }]}>{$t(K + 'times_note', 'Calculated for your place (Fajr and Isha at 18°). Your mosque or temple may use other times.')}</Text></Card></>;
}

type Commute = { arrive: string; minutes: number; buffer: number };
export const MyDayCommute = () => <MyDayPart part="commute" title={$t(K + 'commute', 'Leave-by time')}>{act => <CommutePart act={act} />}</MyDayPart>;
function CommutePart({ act }: { act: Act }) {
  const c = useMyDayList<Commute>('commute', { arrive: '', minutes: 0, buffer: 10 }).value; const [a, setA] = useState(c.arrive); const [mins, setMins] = useState(c.minutes ? String(c.minutes) : ''); const [buf, setBuf] = useState(c.buffer);
  useEffect(() => { setA(c.arrive); setMins(c.minutes ? String(c.minutes) : ''); setBuf(c.buffer); }, [c.arrive, c.minutes, c.buffer]);
  const out = leaveBy(c.arrive, c.minutes, c.buffer);
  return <><Card style={gap}>{out ? <><Text style={T.h1}>{out}</Text><Text style={T.small}>{$t(K + 'leave_at', 'Leave at this time to reach by {t}.').replace('{t}', c.arrive)}</Text></> : <Text style={T.small}>{$t(K + 'commute_none', 'Add when you must reach and how long the trip takes.')}</Text>}
    <Text style={[T.tiny, { marginTop: S.sm }]}>{$t(K + 'commute_note', 'Uses the trip time you give. Traffic is not read.')}</Text></Card>
    <Card style={gap}><Field label={$t(K + 'arrive', 'Reach by (HH:MM)')} value={a} onChangeText={setA} /><Field label={$t(K + 'trip', 'Trip takes (minutes)')} value={mins} onChangeText={setMins} keyboardType="number-pad" />
      <View style={wrap}>{[0, 10, 20].map(x => <Chip key={x} label={$t(K + 'extra', '+{n} min').replace('{n}', String(x))} active={buf === x} onPress={() => setBuf(x)} />)}</View>
      <Btn small style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'save', 'Save')} disabled={!/^\d{1,2}:\d{2}$/.test(a.trim()) || !(+mins > 0)} onPress={() => act(async () => { const next = { arrive: a.trim(), minutes: Math.min(600, Math.round(+mins)), buffer: buf }; await saveMyDayList('commute', next); })} /></Card></>;
}

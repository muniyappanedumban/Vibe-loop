// My Day: RAJI plans the day (features.myDayRaji + rji; OFF). "Plan tomorrow", "what next?", "I have 20 minutes", "swap dinner".
// The plan and this chat are kept on this phone only. RAJI hears the words typed here and only what is ticked below; the server keeps nothing.
// Only the plan and its reminder are ever made without a tap ("Do it for me"); RAJI never calls, messages or pays from here.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Row, ToggleRow } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { MyDayPart, NotRead, type Act } from '../components/MyDayPart';
import { call } from '../lib/api';
import { dayOf, saveMyDay, saveMyDayList, useMyDay, useMyDayList } from '../lib/myDayStore';
import { syncMyDayReminders } from '../lib/myDayReminders';
import type { Reminder } from '../lib/myDayRules';
import { clock, include, keepChat, nextDay, retime, shouldAuto, sorted, tick, validTime, WANTS, withPlanReminder, without, type Answer, type Line, type Mode, type Plan, type RajiChoices, type Slot } from '../lib/myDayRaji';

const K = 'app.screens.MyDayRaji.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const gap = { marginBottom: S.md } as const;
const WANT: Record<string, () => string> = { walk: () => $t(K + 'walk', 'Walk'), workout: () => $t(K + 'workout', 'Workout'), yoga: () => $t(K + 'yoga', 'Yoga'), meals: () => $t(K + 'meals', 'Meals'),
  water: () => $t(K + 'water', 'Water'), focus: () => $t(K + 'focus', 'Focus time'), sleep: () => $t(K + 'sleep', 'Sleep') };
const ASKS: [string, () => string][] = [['plan tomorrow', () => $t(K + 'ask_tomorrow', 'Plan tomorrow')], ['what next?', () => $t(K + 'ask_next', 'What next?')],
  ['I have 20 minutes', () => $t(K + 'ask_minutes', 'I have 20 minutes')], ['swap dinner', () => $t(K + 'ask_swap', 'Swap dinner')]];

export const MyDayRaji = () => <MyDayPart part="raji" title={$t(K + 'title', 'Ask RAJI')}>{(act, busy) => <Raji act={act} busy={busy} />}</MyDayPart>;
function Raji({ act, busy }: { act: Act; busy: boolean }) {
  const nav = useNavigation<any>(); const today = dayOf(), tomorrow = nextDay(today);
  const d0 = useMyDay(today), d1 = useMyDay(tomorrow); const mine = useMyDayList<RajiChoices>('choices', {}); const rems = useMyDayList<Reminder[]>('reminders', []);
  const [text, setText] = useState(''); const [share, setShare] = useState(true); const [offer, setOffer] = useState<{ slots: Slot[]; day: string } | null>(null); const [last, setLast] = useState<Answer | null>(null); const auto = useRef(false);
  const planOf = (l: typeof d0.value) => (l.find(e => e.kind === 'plan')?.value as Plan | undefined) ?? null; const p0 = planOf(d0.value), p1 = planOf(d1.value);
  const chat = (d0.value.find(e => e.kind === 'chat')?.value as Line[] | undefined) ?? []; const c = mine.value; const ready = d0.ready && d1.ready && mine.ready && rems.ready;
  const choose = (change: Partial<RajiChoices>) => act(() => saveMyDayList('choices', { ...c, ...change }), undefined, true);
  const keep = (day: string, slots: Slot[], by: Plan['by']) => saveMyDay<Plan>('plan', { slots: sorted(slots), by }, { id: 'plan', day });
  const ask = (words: string, quiet = false) => act(async () => {
    const a = await call<Answer>('POST', '/raji/day/plan', { text: words, include: include(c, p0?.slots ?? null, clock(new Date()), share) });
    setLast(a); if (!quiet) await saveMyDay<Line[]>('chat', keepChat([...chat, { who: 'me', text: words }, { who: 'raji', text: a.say }]), { id: 'chat', day: today });
    if (a.kind === 'plan' && a.slots?.length) {
      if (quiet) { await keep(a.day ?? tomorrow, a.slots, 'raji'); await ring(a.slots, a.day ?? tomorrow); } else setOffer({ slots: a.slots, day: a.day ?? tomorrow });
    } else setOffer(null);
    setText('');
  });
  const ring = async (slots: Slot[], day: string) => { await saveMyDayList('reminders', withPlanReminder(rems.value, slots, day, $t(K + 'reminder', 'Your plan for the day'))); await syncMyDayReminders(); };
  const accept = () => offer && act(async () => { await keep(offer.day, offer.slots, 'raji'); await ring(offer.slots, offer.day); setOffer(null); }, $t(K + 'accepted', 'Plan kept on this phone'));
  // "Do it for me": tomorrow's plan is made once, in the evening, when this is opened and there is none yet. Nothing else is ever done without a tap.
  useEffect(() => { if (ready && !d1.failed && !auto.current && shouldAuto(c.rajiMode, !!p1, new Date().getHours())) { auto.current = true; ask('plan tomorrow', true); } }, [ready, c.rajiMode, !!p1]);
  if (d0.failed || d1.failed || mine.failed || rems.failed) return <NotRead />;
  const mode: Mode = c.rajiMode ?? 'ask';
  return <>
    <Card style={gap}><Text style={T.h3} accessibilityRole="header">{$t(K + 'what', 'What should RAJI plan around?')}</Text>
      <View style={wrap}>{WANTS.map(w => { const on = (c.want ?? []).includes(w); return <Chip key={w} label={WANT[w]()} active={on} onPress={() => choose({ want: on ? (c.want ?? []).filter(x => x !== w) : [...(c.want ?? []), w] })} />; })}</View>
      <View style={[wrap, { marginTop: S.md }]}><View style={{ flex: 1, minWidth: 120 }}><Time label={$t(K + 'wake', 'I wake at')} value={c.wake} none="06:30" save={v => choose({ wake: v })} /></View>
        <View style={{ flex: 1, minWidth: 120 }}><Time label={$t(K + 'sleep_at', 'I sleep at')} value={c.sleep} none="22:30" save={v => choose({ sleep: v })} /></View></View>
      <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'mode', 'Tomorrow’s plan')}</Text>
      <View style={wrap}><Chip label={$t(K + 'mode_ask', 'Ask me first')} active={mode === 'ask'} onPress={() => choose({ rajiMode: 'ask' })} /><Chip label={$t(K + 'mode_auto', 'Do it for me')} active={mode === 'auto'} onPress={() => choose({ rajiMode: 'auto' })} /></View>
      <Text style={[T.small, { marginTop: S.sm }]}>{mode === 'auto' ? $t(K + 'mode_auto_note', 'When you open this in the evening, RAJI makes tomorrow’s plan and its reminder. Nothing else is done without your tap.') : $t(K + 'mode_ask_note', 'RAJI shows a plan and waits for your yes.')}</Text></Card>

    <Card style={gap}><Text style={T.h3} accessibilityRole="header">{$t(K + 'ask', 'Ask')}</Text>
      <View style={wrap}>{ASKS.map(([w, label]) => <Chip key={w} label={label()} onPress={busy ? undefined : () => ask(w)} />)}</View>
      <Field label={$t(K + 'type', 'Or type it')} value={text} onChangeText={setText} maxLength={200} placeholder={$t(K + 'type_hint', 'I have 30 minutes')} returnKeyType="send" onSubmitEditing={() => text.trim().length > 1 && ask(text.trim())} />
      <Btn small title={$t(K + 'send', 'Ask RAJI')} disabled={busy || text.trim().length < 2} onPress={() => ask(text.trim())} style={{ alignSelf: 'flex-start', marginTop: S.sm }} />
      <ToggleRow value={share} onChange={setShare} label={$t(K + 'share', 'Include today’s plan with my question')} />
      <Text style={T.small}>{$t(K + 'share_note', 'RAJI gets your words, the choices above and, if this is on, today’s plan. Nothing else leaves this phone, and nothing is kept for learning.')}</Text></Card>

    {last ? <Card style={gap}><Text style={T.body} accessibilityLiveRegion="polite">{last.say}</Text>
      {last.kind === 'fits' || last.kind === 'next' ? null : last.recipes?.map(r => <Row key={r.slug} icon="book" title={r.title} sub={$t(K + 'minutes', '{n} minutes').replace('{n}', String(r.minutes))} onPress={() => nav.navigate('MyDayRecipes')} />)}
      {last.note ? <Text style={[T.small, { marginTop: S.sm }]}>{last.note}</Text> : null}</Card> : null}

    {offer ? <Card style={gap}><Text style={T.h3} accessibilityRole="header">{$t(K + 'offer', 'RAJI’s plan: change it, then keep it')}</Text>
      <Slots slots={offer.slots} change={s => setOffer({ ...offer, slots: s })} />
      <View style={wrap}><Btn small title={$t(K + 'accept', 'Keep this plan')} disabled={busy || !offer.slots.length} onPress={accept} /><Btn small kind="ghost" title={$t(K + 'drop', 'No, thanks')} onPress={() => setOffer(null)} /></View></Card> : null}

    {p0 ? <Card style={gap}><Text style={T.h3} accessibilityRole="header">{$t(K + 'today', 'Today')}</Text>
      <Slots slots={p0.slots} ticks change={s => act(() => keep(today, s, p0.by), undefined, true)} /></Card> : null}
    {p1 ? <Card style={gap}><Text style={T.h3} accessibilityRole="header">{$t(K + 'tomorrow', 'Tomorrow')}</Text>
      <Slots slots={p1.slots} change={s => act(async () => { await keep(tomorrow, s, p1.by); await ring(s, tomorrow); }, undefined, true)} /></Card> : null}
    {!p0 && !p1 && !offer ? <Card style={gap}><Text style={T.body}>{$t(K + 'none', 'No plan yet. Tap “Plan tomorrow” and RAJI will suggest one.')}</Text></Card> : null}

    {chat.length ? <Card><Text style={T.h3} accessibilityRole="header">{$t(K + 'chat', 'Today’s questions')}</Text>
      {chat.slice(-8).map((l, i) => <Text key={i} style={[l.who === 'me' ? T.small : T.body, { marginTop: S.sm }]}>{l.who === 'me' ? $t(K + 'you', 'You: {text}').replace('{text}', l.text) : l.text}</Text>)}
      <Btn small kind="ghost" title={$t(K + 'clear', 'Clear these')} disabled={busy} onPress={() => act(() => saveMyDay<Line[]>('chat', [], { id: 'chat', day: today }), undefined, true)} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></Card> : null}
  </>;
}

function Time({ label, value, none, save }: { label: string; value?: string; none: string; save: (v: string) => void }) {
  const [v, setV] = useState(value ?? ''); useEffect(() => { setV(value ?? ''); }, [value]);
  return <Field label={label} value={v} onChangeText={setV} placeholder={none} maxLength={5} keyboardType="numbers-and-punctuation" onBlur={() => { if (validTime(v) && v !== value) save(v); else if (!validTime(v)) setV(value ?? ''); }} />;
}

function Slots({ slots, change, ticks }: { slots: Slot[]; change: (s: Slot[]) => void; ticks?: boolean }) {
  const [edit, setEdit] = useState<number | null>(null); const [at, setAt] = useState('');
  return <>{slots.map((s, i) => <View key={`${s.time}${s.text}${i}`} style={{ marginTop: S.sm }}>
    <Row icon={s.done ? 'check' : 'clock'} title={`${s.time}  ${s.text}`} sub={s.fixed ? $t(K + 'own', 'Yours: RAJI doesn’t move it') : undefined} onPress={() => { setEdit(edit === i ? null : i); setAt(s.time); }} />
    {edit === i ? <FieldRow style={wrap}>
      <View style={{ width: 110 }}><Field label={$t(K + 'time', 'Time')} value={at} onChangeText={setAt} maxLength={5} keyboardType="numbers-and-punctuation" /></View>
      <Btn small kind="ghost" title={$t(K + 'set_time', 'Set time')} disabled={!validTime(at) || at === s.time} onPress={() => { change(retime(slots, i, at)); setEdit(null); }} />
      {ticks ? <Btn small kind="ghost" title={s.done ? $t(K + 'undone', 'Not done') : $t(K + 'done', 'Done')} onPress={() => { change(tick(slots, i)); setEdit(null); }} /> : null}
      <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => { change(without(slots, i)); setEdit(null); }} /></FieldRow> : null}</View>)}</>;
}

// Official meetings (features.meetingPages, OFF): a new meeting or interview, and one meeting with its answers, attendance, minutes and feedback.
import { useEditGuard } from '../lib/unsaved';
import { useScreenKey } from '../lib/usePulled';
import { OnMap } from '../components/OnMap';
import { BookingPay, useBookingPay } from '../components/BookingPay';
import { WorkFee } from '../components/WorkFee';
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { openLinkSafely } from '../lib/linkSafety';
import { ist } from '../lib/locale';
import { MyMeetings } from './Jobs';
import { Fx, useMotion } from '../lib/motion';
import { canJoin, handles, istDay, istTime, link, open, over, soon, started, type Item, type Meeting, type Person } from '../lib/meetings';

const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md } as const;
const KINDS = () => [['business', $t("app.screens.Meetings.business", "Business")], ['it', $t("app.screens.Meetings.it", "IT")], ['office', $t("app.screens.Meetings.office", "Office")], ['recruitment', $t("app.screens.Meetings.recruitment", "Recruitment")]] as const;
const MODES = () => [['video', $t("app.screens.Meetings.video", "Video")], ['in_person', $t("app.screens.Meetings.in_person", "In person")], ['phone', $t("app.screens.Meetings.phone", "Phone")]] as const;
const STATUS = (s: string) => ({ scheduled: $t("app.screens.Meetings.waiting", "Waiting for answers"), confirmed: $t("app.screens.Meetings.confirmed", "Confirmed"), cancelled: $t("app.screens.Meetings.cancelled", "Cancelled"), completed: $t("app.screens.Meetings.completed", "Completed") } as Record<string, string>)[s] ?? s;
const ANSWER = (p: Person) => p.role === 'host' && p.response === 'accepted' ? $t("app.screens.Meetings.host", "Host") : ({ pending: $t("app.screens.Meetings.no_answer", "No answer yet"), accepted: $t("app.screens.Meetings.accepted", "Accepted"), declined: $t("app.screens.Meetings.declined", "Declined"), proposed: $t("app.screens.Meetings.other_time", "Asked for another time") } as Record<string, string>)[p.response];

export const at = (ms: number) => ist(ms, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

function When({ day, time, set }: { day: string; time: string; set: (d: string, t: string) => void }) {
  return <>
    <Field label={$t("app.screens.Meetings.date", "Date")} placeholder={$t("app.screens.Meetings.date_example", "Day-month-year, like 25-12-2026")} value={day} onChangeText={x => set(x, time)} />
    <Field label={$t("app.screens.Meetings.time", "Time (India time, 24-hour)")} placeholder="15:30" value={time} onChangeText={x => set(day, x)} />
  </>;
}
const badTime = () => $t("app.screens.Meetings.bad_time", "Enter a date and time from 5 minutes to a year from now");

export function MeetingNew({ navigation, route }: any) {
  useEditGuard(navigation, useScreenKey());   // 26 Dec: ask before leaving typed, unsaved text
  const aid = route?.params?.applicationId as string | undefined;   // an interview, from the job board
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [f, setF] = useState({ kind: 'business', mode: 'video', title: '', agenda: '', day: '', time: '', mins: '30', place: '', who: '', recording: false }); const put = (x: Partial<typeof f>) => setF(o => ({ ...o, ...x })); const [fee, setFee] = useState(false);   // R149: the server asks the meeting fee
  const save = async (orderId?: string) => {
    const at = istTime(f.day, f.time), mins = Number(f.mins), place = f.place.trim(), invite = handles(f.who);
    const no = f.title.trim().length < 3 ? $t("app.screens.Meetings.need_title", "Add a title") : !at || !soon(at, Date.now()) ? badTime()
      : !Number.isInteger(mins) || mins < 5 || mins > 480 ? $t("app.screens.Meetings.bad_length", "A meeting lasts 5 to 480 minutes")
      : f.mode === 'video' && !link(place) ? $t("app.screens.Meetings.need_link", "Add the video link. It starts with https://") : f.mode !== 'video' && place.length < 5 ? (f.mode === 'phone' ? $t("app.screens.Meetings.need_phone", "Add the phone number to call") : $t("app.screens.Meetings.need_place", "Add the address"))
      : !aid && (!invite.length || invite.length > 50) ? $t("app.screens.Meetings.need_people", "Invite 1 to 50 people") : null;
    if (no) return show(no, 'err');
    setBusy(true);
    try { const m = await call<Meeting>('POST', '/meetings', { ...(aid ? { kind: 'interview', applicationId: aid } : { kind: f.kind }), mode: f.mode, title: f.title.trim(), agenda: f.agenda.trim(), startsAt: at, durationMin: mins, place, invite: aid ? [] : invite, ...(orderId ? { orderId } : {}), recording: f.recording }); navigation.replace('MeetingView', { id: m.id }); }
    catch (e: any) { if (e?.status === 402) setFee(true); show(e.message, 'err'); } finally { setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Meetings.new", "New meeting")} sub={$t("app.screens.Meetings.new_sub", "For professional and organisation accounts")} />
    {aid ? <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.Meetings.interview", "An interview with the person who applied. They’re invited automatically.")}</Text> : <View style={wrap}>{KINDS().map(([k, l]) => <Chip key={k} label={l} active={f.kind === k} onPress={() => put({ kind: k })} />)}</View>}
    <Field label={$t("app.screens.Meetings.name", "Title")} value={f.title} maxLength={120} onChangeText={title => put({ title })} />
    <Field label={$t("app.screens.Meetings.agenda", "Agenda")} value={f.agenda} maxLength={4000} multiline onChangeText={agenda => put({ agenda })} />
    <When day={f.day} time={f.time} set={(day, time) => put({ day, time })} />
    <Field label={$t("app.screens.Meetings.length", "Length in minutes")} value={f.mins} keyboardType="number-pad" onChangeText={mins => put({ mins })} />
    <View style={wrap}>{MODES().map(([k, l]) => <Chip key={k} label={l} active={f.mode === k} onPress={() => put({ mode: k, place: '' })} />)}</View>
    <Field label={f.mode === 'video' ? $t("app.screens.Meetings.video_link", "Video link") : f.mode === 'phone' ? $t("app.screens.Meetings.phone_number", "Phone number") : $t("app.screens.Meetings.address", "Address")} value={f.place} maxLength={300} autoCapitalize="none" onChangeText={place => put({ place })} />
    {aid ? null : <Field label={$t("app.screens.Meetings.invite", "Invite")} placeholder={$t("app.screens.Meetings.invite_example", "Usernames, with a space between them")} value={f.who} autoCapitalize="none" onChangeText={who => put({ who })} />}
    <Row title={$t("app.screens.Meetings.ask_recording", "Ask to record")} sub={$t("app.screens.Meetings.ask_recording_sub", "Allowed only when everybody agrees")} right={<Toggle label={$t("app.screens.Meetings.ask_recording", "Ask to record")} value={f.recording} onChange={recording => put({ recording })} />} />
    <Btn title={$t("app.screens.Meetings.send", "Send invitations")} disabled={busy} onPress={() => save()} style={{ marginTop: S.md }} />
    {fee ? <WorkFee sections={['meetings', 'company_meetings']} title={$t('app.components.WorkFee.meeting_title', 'Meeting fee')} onPaid={id => save(id)} /> : null}
  </Screen>{toast}</View>;
}

export function MeetingView({ route }: any) {
  const id = encodeURIComponent(String(route?.params?.id ?? route?.params?.meetingId ?? '')); const { d: m, setD, err, load } = useGet<Meeting>(`/meetings/${id}`);
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [now, setNow] = useState(Date.now());
  const [move, setMove] = useState(false); const [day, setDay] = useState(''); const [time, setTime] = useState(''); const [sure, setSure] = useState(false);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30_000); return () => clearInterval(t); }, []);
  const live = !!m && open(m) && started(m, now) && !over(m, now); useEffect(() => { if (live) load(); }, [live, now, load]);   // who agrees to a recording can change while it runs
  useEffect(() => { setMove(false); setSure(false); setDay(''); setTime(''); }, [id]);
  const run = async (what: string, body: object = {}) => {
    if (busy) return false; setBusy(true);
    try { setD(await call<Meeting>('POST', `/meetings/${id}/${what}`, body)); setMove(false); setSure(false); load(); return true; }   // load: a reload that began before this change is dropped
    catch (e: any) { show(e.message, 'err'); return false; } finally { setBusy(false); }
  };
  const pay = useBookingPay(m);   // what a booked service costs (servicePay, OFF)
  const moLink = useMotion('both.meeting_link');   // R124 (OFF)
  if (!m) return <Screen><Header title={$t("app.screens.Meetings.meeting", "Meeting")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const host = m.myRole === 'host', asked = m.myResponse === 'pending' && host, on = started(m, now), url = link(m.place);
  const other = () => { const at = istTime(day, time); if (!at || !soon(at, Date.now())) return show(badTime(), 'err'); run(host ? 'reschedule' : 'respond', host ? { startsAt: at } : { response: 'propose', proposeAt: at }); };
  const join = async () => { if (await run('join') && url) openLinkSafely(url); };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={m.title} sub={`${at(m.startsAt)} · ${m.durationMin} min`} />
    <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{STATUS(m.status)}</Text>
      <Text style={[T.small, { marginTop: 4 }]} selectable>{`${MODES().find(x => x[0] === m.mode)?.[1] ?? m.mode}${m.place ? ` · ${m.place}` : ''}`}</Text>
      {m.mode !== 'video' && m.mode !== 'phone' ? <OnMap place={m.place} side="hush" /> : null}
      <Text style={[T.small, { marginTop: 4 }]} selectable>{$t("app.screens.Meetings.id", "Meeting ID")} {m.code}</Text>
      {m.agenda ? <Text style={[T.body, { marginTop: 8 }]}>{m.agenda}</Text> : null}
      <BookingPay id={m.id} title={m.title} pay={pay} />
      {m.recording ? <Text style={[T.small, { marginTop: 8 }]}>{m.recordingAllowed ? $t("app.screens.Meetings.rec_yes", "Everybody agreed to a recording.") : $t("app.screens.Meetings.rec_no", "The host asked to record. Not everybody has agreed, so recording isn’t allowed.")}</Text> : null}
      {m.recording && !host && open(m) && !over(m, now) ? <Row title={$t("app.screens.Meetings.agree", "I agree to a recording")} sub={$t("app.screens.Meetings.agree_sub", "You can change this until the meeting ends")} right={<Toggle label={$t("app.screens.Meetings.agree", "I agree to a recording")} value={m.myRecordingConsent === true} onChange={recordingConsent => { run('respond', { recordingConsent }); }} />} /> : null}
      {canJoin(m, now) ? <Fx on={moLink && !!url} kind="nudge" loop={false}><Btn title={url ? $t("app.screens.Meetings.join", "Join") : $t("app.screens.Meetings.here", "I’m here")} disabled={busy} onPress={join} style={{ marginTop: S.md }} /></Fx> : null}
    </Card>
    {(!host || asked) && open(m) && !on ? <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.Meetings.your_answer", "Your answer")}</Text>
      <View style={[wrap, { marginTop: 8, marginBottom: 0 }]}>
        <Btn small title={m.myResponse === 'accepted' ? $t("app.screens.Meetings.accepted", "Accepted") : $t("app.screens.Meetings.accept", "Accept")} disabled={busy || m.myResponse === 'accepted'} onPress={() => run('respond', { response: 'accept' })} />
        <Btn small kind="ghost" title={m.myResponse === 'declined' ? $t("app.screens.Meetings.declined", "Declined") : $t("app.screens.Meetings.decline", "Decline")} disabled={busy || m.myResponse === 'declined'} onPress={() => run('respond', { response: 'decline' })} />
        {host ? null : <Btn small kind="ghost" title={$t("app.screens.Meetings.ask_other", "Ask for another time")} onPress={() => setMove(!move)} />}
      </View>
    </Card> : null}
    {host && open(m) ? <View style={wrap}>
      {on ? <Btn small title={$t("app.screens.Meetings.complete", "Mark as completed")} disabled={busy} onPress={() => run('complete')} /> : <>
        <Btn small kind="ghost" title={$t("app.screens.Meetings.change_time", "Change the time")} onPress={() => setMove(!move)} />
        {sure ? <><Btn small kind="danger" title={$t("app.screens.Meetings.yes_cancel", "Yes, cancel the meeting")} disabled={busy} onPress={() => run('cancel')} /><Btn small kind="ghost" title={$t("app.screens.Meetings.keep", "Keep it")} onPress={() => setSure(false)} /></>
          : <Btn small kind="ghost" title={$t("app.screens.Meetings.cancel", "Cancel the meeting")} onPress={() => setSure(true)} />}</>}
    </View> : null}
    {move && open(m) && !on ? <Card style={{ marginBottom: S.md }}><When day={day} time={time} set={(a, b) => { setDay(a); setTime(b); }} /><Btn small title={host ? $t("app.screens.Meetings.save_time", "Save the new time") : $t("app.screens.Meetings.send_time", "Send")} disabled={busy} onPress={other} /></Card> : null}
    <Text style={[T.h3, { marginBottom: 8 }]}>{$t("app.screens.Meetings.people", "People")}</Text>
    {m.participants.map(p => <Card key={p.userId} style={{ marginBottom: 8 }}>
      <Row title={p.name ?? $t("app.screens.Meetings.someone", "Someone")} sub={[p.handle ? `@${p.handle.replace(/^@/, '')}` : '', ANSWER(p), p.proposedAt ? at(p.proposedAt) : ''].filter(Boolean).join(' · ')}
        right={host && on && p.role !== 'host' ? <Toggle label={$t("app.screens.Meetings.attended", "Attended")} value={p.attended === true} onChange={attended => { run('attendance', { userId: p.userId, attended }); }} /> : undefined} />
      {host && on && p.role !== 'host' ? <Text style={T.small}>{p.attended === null ? $t("app.screens.Meetings.not_marked", "Attendance not marked") : p.attended ? $t("app.screens.Meetings.attended", "Attended") : $t("app.screens.Meetings.absent", "Didn’t attend")}</Text> : null}
      {host && open(m) && !on && p.response === 'proposed' && p.proposedAt ? <Btn small title={$t("app.screens.Meetings.use_time", "Use this time")} disabled={busy} onPress={() => run('reschedule', { startsAt: p.proposedAt })} /> : null}
      {host && on && p.role === 'candidate' ? <Feedback key={p.userId} p={p} busy={busy} save={b => run('feedback', { userId: p.userId, ...b })} /> : null}
    </Card>)}
    {on ? host ? <Minutes key={m.id} m={m} busy={busy} save={async b => { if (await run('minutes', b)) show($t("app.screens.Meetings.saved", "Saved")); }} /> : <Card>
      <Text style={T.h3}>{$t("app.screens.Meetings.minutes", "Minutes")}</Text>
      <Text style={T.body}>{m.minutes || $t("app.screens.Meetings.no_minutes", "The host hasn’t added minutes.")}</Text>
      {m.actionItems.map((x, i) => <Todo key={i} x={x} />)}
    </Card> : null}
  </Screen>{toast}</View>;
}

const Todo = ({ x, right }: { x: Item; right?: React.ReactNode }) => <Row title={x.text} sub={[x.owner, x.due && istDay(Date.parse(x.due))].filter(Boolean).join(' · ') || undefined} right={right} />;

function Minutes({ m, busy, save }: { m: Meeting; busy: boolean; save: (b: object) => void }) {
  const [text, setText] = useState(m.minutes); const [items, setItems] = useState<Item[]>(m.actionItems); const [x, setX] = useState({ text: '', owner: '', due: '' });
  const due = x.due.trim() ? istTime(x.due, '12:00') : 0;
  const all = x.text.trim() && due !== null ? [...items, { text: x.text.trim(), owner: x.owner.trim() || null, due: due ? istDay(due).split('-').reverse().join('-') : null }] : items;
  return <Card>
    <Field label={$t("app.screens.Meetings.minutes", "Minutes")} value={text} maxLength={20000} multiline onChangeText={setText} />
    {items.map((i, n) => <Todo key={n} x={i} right={<Btn small kind="ghost" title={$t("app.screens.Meetings.remove", "Remove")} onPress={() => setItems(items.filter((_, k) => k !== n))} />} />)}
    <Field label={$t("app.screens.Meetings.to_do", "To do")} value={x.text} maxLength={300} onChangeText={v => setX({ ...x, text: v })} />
    <Field label={$t("app.screens.Meetings.who", "Who does it")} value={x.owner} maxLength={60} onChangeText={v => setX({ ...x, owner: v })} />
    <Field label={$t("app.screens.Meetings.due", "By")} placeholder={$t("app.screens.Meetings.date_example", "Day-month-year, like 25-12-2026")} value={x.due} onChangeText={v => setX({ ...x, due: v })} />
    {due === null ? <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Meetings.bad_due", "Write the date like 25-12-2026")}</Text> : null}
    <View style={wrap}>
      <Btn small kind="ghost" title={$t("app.screens.Meetings.add", "Add to the list")} disabled={all === items || items.length >= 50} onPress={() => { setItems(all); setX({ text: '', owner: '', due: '' }); }} />
      <Btn small title={$t("app.screens.Meetings.save", "Save")} disabled={busy || due === null || all.length > 50} onPress={() => { setItems(all); setX({ text: '', owner: '', due: '' }); save({ minutes: text, actionItems: all }); }} />
    </View>
  </Card>;
}

function Feedback({ p, busy, save }: { p: Person; busy: boolean; save: (b: object) => void }) {
  const [rating, setRating] = useState(p.feedback?.rating ?? 0); const [notes, setNotes] = useState(p.feedback?.notes ?? ''); const [rec, setRec] = useState(p.feedback?.recommend ?? '');
  return <View style={{ marginTop: 8 }}>
    <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Meetings.feedback", "Your feedback. The candidate never sees it.")}</Text>
    <View style={wrap}>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={`${n}`} active={rating === n} onPress={() => setRating(n)} />)}</View>
    <View style={wrap}>{([['hire', $t("app.screens.Meetings.hire", "Hire")], ['maybe', $t("app.screens.Meetings.maybe", "Maybe")], ['no', $t("app.screens.Meetings.no", "No")]] as const).map(([k, l]) => <Chip key={k} label={l} active={rec === k} onPress={() => setRec(k)} />)}</View>
    <Field label={$t("app.screens.Meetings.notes", "Notes")} value={notes} maxLength={3000} multiline onChangeText={setNotes} />
    <Btn small title={$t("app.screens.Meetings.save_feedback", "Save feedback")} disabled={busy || !rating || !rec} onPress={() => save({ rating, notes: notes.trim(), recommend: rec })} />
  </View>;
}

/** A notice about a meeting opens its page, or the list while the pages are off. */
export function MeetingNotice(p: any) {
  const on = useConfig(x => (x.cfg.features as any).meetingPages === true);
  return on && p.route?.params?.meetingId ? <MeetingView {...p} /> : <MyMeetings {...p} />;
}

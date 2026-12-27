// Jobs — app screens for the hiring module (task/170): discovery (EM-17-101), details (102), apply (103),
// application status (104) and interview schedule (106). All data comes from /hiring/* and /meetings.
import { JobStack } from '../engines/AreaLook';
import { WarmHeader, useWarm } from '../components/WarmLook';
import { plainState } from '../lib/plainState';
import { OnMap } from '../components/OnMap';
import { SkyGlyph } from '../components/SkyGlyph';
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Tag, LoadError, useToast, LoadState } from '../components/UI';
import { Fx, SkeletonCard, useMotion } from '../lib/motion';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { MoreRows } from '../components/ShowMore';
import { confirm } from '../lib/dialog';
import { parseWhen } from '../lib/whenField';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { ist, num, dateTime, date } from '../lib/locale';
import { BookingPay, useBookingPay } from '../components/BookingPay';
import { count } from '../lib/plural';
import { HandyRow } from '../handy/Row';

const MODES: Record<string, string> = { onsite: 'On-site', remote: 'Remote', hybrid: 'Hybrid' };
const TYPES: Record<string, string> = { full_time: 'Full-time', part_time: 'Part-time', contract: 'Contract', internship: 'Internship', freelance: 'Freelance' };
const STATUS: Record<string, string> = { applied: 'Applied', reviewing: 'Being reviewed', shortlisted: 'Shortlisted', interview: 'Interview', offered: 'Offer', hired: 'Hired', rejected: 'Not selected', withdrawn: 'Withdrawn' };
const inr = (n?: number | null) => n == null ? '' : `₹${num(n, 3)}`;
const pay = (j: any) => j.salaryMin || j.salaryMax ? `${inr(j.salaryMin)}${j.salaryMax ? ` – ${inr(j.salaryMax)}` : '+'}` : 'Salary not listed';
const when = (ms: number) => dateTime(new Date(ms), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const WHEN = { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' } as const;

function JobRow({ j, onPress }: { j: any; onPress: () => void }) {
  const moVerified = useMotion('both.verified_company');   // R124 (OFF)
  return <Card style={{ marginBottom: 8 }} onPress={onPress}>
    <Text style={T.h3}>{j.title}</Text>
    <Text style={T.small}>{j.employer?.name ?? ''}{j.employer?.verified ? <> <Fx on={moVerified} kind="stamp"><SkyGlyph name="check" off="✓" size={13} /></Fx></> : ''} · {MODES[j.workMode] ?? j.workMode}{j.location ? ` · ${j.location}` : ''}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
      <Tag label={TYPES[j.jobType] ?? j.jobType} />{j.durationMonths ? <Tag label={`${j.durationMonths} mo`} /> : null}<Tag label={pay(j)} />
    </View>
  </Card>;
}

/** EM-17-101 job discovery */
export function Jobs({ navigation, route }: any) {
  const [cat, setCat] = useState<string | null>(route?.params?.category ?? null);      // a category opened from the search
  const [q, setQ] = useState(String(route?.params?.q ?? '')); const [mode, setMode] = useState<string | null>(null); const [type, setType] = useState<string | null>(null); const [state, setState] = useState(''); const [again, setAgain] = useState(0);
  const [list, setList] = useState<{ path: string; r: any } | null>(null); const rows: any[] | undefined = list?.r.items; const [err, setErr] = useState<string | null>(null); const ask = useNewest();
  const load = () => { setErr(null); const p = new URLSearchParams(); if (q.trim()) p.set('q', q.trim()); if (cat) p.set('category', cat); if (mode) p.set('mode', mode); if (type) p.set('type', type); if (state.trim()) p.set('state', state.trim());
    const path = `/hiring/jobs?${p}`; ask(call<any>('GET', path), r => setList({ path, r }), e => setErr(e.message)); };
  useEffect(load, [mode, type, cat, again]); const area = useSwitch('areaScreens'), [asList, setAsList] = useState(false); const warm = useWarm(); const row = (j: any) => <JobRow key={j.id} j={j} onPress={() => navigation.navigate('JobDetail', { id: j.id })} />;
  return (
    <View style={{ flex: 1 }}><Screen>
      {warm ? <WarmHeader kind="jobs" label={$t('app.warm.jobs', 'Jobs · work near you')} title={$t("app.screens.Jobs.jobs", "Jobs")} sub={$t("app.screens.Jobs.verified_employers_never_pay_to_apply", "Verified employers · never pay to apply")} /> : <Header title={$t("app.screens.Jobs.jobs", "Jobs")} sub={$t("app.screens.Jobs.verified_employers_never_pay_to_apply", "Verified employers · never pay to apply")} />}
      <Field placeholder={$t("app.screens.Jobs.search_jobs", "Search jobs")} value={q} onChangeText={setQ} onEndEditing={load} returnKeyType="search" />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 6 }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {cat ? <Chip key="cat" icon="close" label={String(route?.params?.label ?? cat)} active onPress={() => setCat(null)} /> : null}
        {Object.entries(MODES).map(([k, v]) => <Chip key={k} label={v} active={mode === k} onPress={() => setMode(mode === k ? null : k)} />)}
        {Object.entries(TYPES).map(([k, v]) => <Chip key={k} label={v} active={type === k} onPress={() => setType(type === k ? null : k)} />)}
      </View></ScrollView>
      <Field placeholder={$t("app.screens.Jobs.state_e_g_tn", "State (e.g. TN)")} value={state} onChangeText={setState} onEndEditing={load} autoCapitalize="characters" maxLength={40} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>
        <Btn small kind="ghost" title={$t("app.screens.Jobs.my_applications", "My applications")} onPress={() => navigation.navigate('MyApplications')} />
        <Btn small kind="ghost" title={$t("app.screens.Jobs.interviews", "Interviews")} onPress={() => navigation.navigate('MyMeetings')} />
      </View>
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={"No open jobs match."} action={q.trim() || cat || mode || type || state.trim() ? $t('app.next.no_filters', 'Take the filters off') : undefined} onAction={() => { setQ(''); setCat(null); setState(''); setMode(null); setType(null); setAgain(n => n + 1); }} /> :
        area && !asList ? <JobStack key={list!.path} jobs={rows.map(j => ({ id: j.id, title: j.title, who: j.employer?.name ?? '', where: [MODES[j.workMode] ?? j.workMode, j.location].filter(Boolean).join(', '), pay: pay(j), tags: [TYPES[j.jobType] ?? j.jobType].filter(Boolean) }))} onOpen={id => navigation.navigate('JobDetail', { id })} onList={() => setAsList(true)} /> :
        <>{rows.map(row)}<MoreRows path={list!.path} first={list!.r} row={row} /></>}
      <HandyRow sec="work" ids={['what-an-hour-really-pays', 'fake-job-marks', 'skills-you-lack', 'interview-answer-check']} navigation={navigation} />
    </Screen></View>
  );
}

/** EM-17-102 details + EM-17-103 apply */
export function JobDetail({ route, navigation }: any) {
  const id = route?.params?.id; const { toast, show } = useToast();
  const [j, setJ] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const [answers, setAnswers] = useState<string[]>([]); const [note, setNote] = useState(''); const [consent, setConsent] = useState(false); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<any>('GET', `/hiring/jobs/${id}`).then(setJ).catch(e => setErr(e.message)); };
  useEffect(load, [id]);
  const apply = () => { setBusy(true); call<any>('POST', `/hiring/jobs/${id}/apply`, { answers, coverNote: note, consent, source: 'glow' })
    .then(() => { show('Applied'); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  if (err) return <Screen><Header title={$t("app.screens.Jobs.job", "Job")} /><LoadError msg={err} onRetry={load} /></Screen>;
  if (!j) return <Screen><Header title={$t("app.screens.Jobs.job", "Job")} /><SkeletonCard media={false} /></Screen>;
  const qs: any[] = j.screening ?? [];
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={j.title} sub={`${j.employer?.name ?? ''}${j.employer?.verified ? ' ✓ verified' : ''}`} />
      <Card style={{ marginBottom: 10 }}>
        <Text style={T.small}>{MODES[j.workMode]}{j.location ? ` · ${j.location}` : ''}{j.state ? `, ${j.state}` : ''} · {TYPES[j.jobType]}{j.durationMonths ? ` · ${j.durationMonths} months` : ''}</Text>
        {j.workMode === 'remote' ? null : <OnMap place={[j.location, j.state].filter(Boolean).join(', ')} />}
        <Text style={T.small}>{pay(j)} · {$t("app.screens.Jobs.n_yrs", "{n} yrs").replace('{n}', () => `${j.expMin}${j.expMax != null ? `–${j.expMax}` : '+'}`)} · {count(j.vacancies, $t("app.screens.Jobs.opening_one", "opening"), $t("app.screens.Jobs.opening_other", "openings"))} · {$t("app.screens.Jobs.apply_by", "apply by {date}").replace('{date}', () => date(new Date(j.deadlineAt), { day: 'numeric', month: 'short', year: 'numeric' }))}</Text>
        {j.skills?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{j.skills.map((s: string) => <Tag key={s} label={s} />)}</View> : null}
        <Text style={[T.body, { marginTop: 10 }]}>{j.description}</Text>
        <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Jobs.real_employers_never_ask_you_to_pay_repo", "Real employers never ask you to pay. Report this job if anyone does.")}</Text>
      </Card>
      {j.myApplication ? <Card><Text style={T.h3}>{$t("app.screens.Jobs.you_applied", "You applied")} · {STATUS[j.myApplication.status] ?? j.myApplication.status}</Text>
        <Btn small kind="ghost" title={$t("app.screens.Jobs.see_my_applications", "See my applications")} onPress={() => navigation.navigate('MyApplications')} /></Card> : <>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.Jobs.apply", "Apply")}</Text>
        {qs.map((x, i) => <Field key={i} label={`${x.q}${x.required ? ' *' : ''}`} value={answers[i] ?? ''} onChangeText={v => setAnswers(a => { const n = [...a]; while (n.length <= i) n.push(''); n[i] = v; return n; })} maxLength={1000} />)}
        <Field label={$t("app.screens.Jobs.note_to_the_employer_optional", "Note to the employer (optional)")} value={note} onChangeText={setNote} multiline maxLength={2000} />
        <Chip label={consent ? '✓ I agree to share my professional profile with this employer' : 'I agree to share my professional profile with this employer'} active={consent} onPress={() => setConsent(!consent)} />
        <Btn style={{ marginTop: 10 }} title={$t("app.screens.Jobs.send_application", "Send application")} disabled={busy || !consent} onPress={apply} />
      </>}
      <Text style={[T.small, { marginTop: 12 }]}>{$t("app.screens.Jobs.report_this_job", "Report this job")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 }}>
        {([['fee_asked', 'Asked me to pay'], ['scam', 'Scam'], ['fake', 'Fake job'], ['misleading_pay', 'Misleading pay'], ['offensive', 'Offensive'], ['other', 'Other']] as const).map(([k, v]) =>
          <Chip key={k} label={v} onPress={() => call('POST', `/hiring/jobs/${id}/report`, { reason: k }).then(() => show('Reported — our team will review it')).catch(e => show(e.message, 'err'))} />)}
      </View>
    </Screen>{toast}</View>
  );
}

/** EM-17-104 application status */
export function MyApplications({ navigation }: any) {
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); call<any>('GET', '/hiring/me/applications').then(r => setRows(r.items)).catch(e => setErr(e.message)); };
  useEffect(load, []);
  const withdraw = (aid: string) => call<any>('POST', `/hiring/applications/${aid}/withdraw`).then(a => { setRows(r => (r ?? []).map(x => x.id === aid ? a : x)); show('Withdrawn'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Jobs.my_applications", "My applications")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={"You haven't applied to any jobs yet."} {...nextStep({ route: 'Jobs', title: $t('app.next.jobs', 'See open jobs') })} /> :
        rows.map(a => <Card holds key={a.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('JobDetail', { id: a.jobId })}>
          <Text style={T.h3}>{a.job?.title ?? 'Job'}</Text>
          <Text style={T.small}>{STATUS[a.status] ?? a.status} · updated {date(new Date(a.updatedAt ?? a.at), { day: 'numeric', month: 'short', year: 'numeric' })}{a.job?.status && a.job.status !== 'open' ? ` · job: ${plainState(a.job.status, $t)}` : ''}</Text>
          <View style={{ marginTop: 6 }}>{(a.history ?? []).map((h: any, i: number) => <Text key={i} style={T.small}>• {STATUS[h.status] ?? h.status} — {date(new Date(h.at), { day: 'numeric', month: 'short', year: 'numeric' })}</Text>)}</View>
          {!['hired', 'rejected', 'withdrawn'].includes(a.status) ? <Btn small kind="ghost" title={$t("app.screens.Jobs.withdraw", "Withdraw")} onPress={() => withdraw(a.id)} /> : null}
        </Card>)}
    </Screen>{toast}</View>
  );
}

/** EM-17-106 interview schedule (and other official meetings) */
export function MyMeetings({ navigation }: any) {
  const pages = useConfig(x => (x.cfg.features as any).meetingPages === true); const [host, setHost] = useState(false);
  const [tab, setTab] = useState<'upcoming' | 'past'>('upcoming'); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const ask = useNewest(); const load = () => { setErr(null); setRows(null); ask(call<any>('GET', `/meetings?when=${tab}`), r => { setRows(Array.isArray(r) ? r : r.items); setHost(r.canHost === true); }, e => setErr(e.message)); };
  useEffect(load, [tab]); useEffect(() => navigation?.addListener?.('focus', () => { if (pages) load(); }), [navigation, pages, tab]);
  const upd = (m: any) => setRows(r => (r ?? []).map(x => x.id === m.id ? m : x)); const moBooked = useMotion('both.interview_booked');   // R124 (OFF)
  const respond = (id: string, response: 'accept' | 'decline') => call<any>('POST', `/meetings/${id}/respond`, { response }).then(upd).catch(e => show(e.message, 'err'));
  // A new time: the host sets it and everybody answers again; a guest suggests it and the host decides.
  const [moving, setMoving] = useState<string | null>(null); const [time, setTime] = useState(''); const [busy, setBusy] = useState(false);
  const act = async (id: string, path: string, body: object, said: string) => { if (busy) return; setBusy(true); try { upd(await call<any>('POST', `/meetings/${id}/${path}`, body)); setMoving(null); setTime(''); show(said); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const move = (m: any) => { const at = parseWhen(time, 18); if (isNaN(at)) return show('Write the date like 24-12-2026 18:30', 'err');
    act(m.id, ...(m.myRole === 'host' ? ['reschedule', { startsAt: at }, 'New time sent'] : ['respond', { response: 'propose', proposeAt: at }, 'Time suggested']) as [string, object, string]); };
  const cancel = async (m: any) => { if (await confirm({ title: 'Cancel this meeting?', ok: 'Cancel meeting', cancel: 'Keep it', destructive: true })) act(m.id, 'cancel', {}, 'Cancelled'); };
  const pay = useBookingPay(rows);   // what a booked service costs (servicePay, OFF)
  const join = (id: string) => call<any>('POST', `/meetings/${id}/join`).then(m => { upd(m); show('Joined — marked as attended'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Jobs.interviews_meetings", "Interviews & meetings")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}><Chip label={$t("app.screens.Jobs.upcoming", "Upcoming")} active={tab === 'upcoming'} onPress={() => setTab('upcoming')} /><Chip label={$t("app.screens.Jobs.past", "Past")} active={tab === 'past'} onPress={() => setTab('past')} /></View>
      {pages && host ? <Btn small title={$t("app.screens.Meetings.new", "New meeting")} icon="plus" onPress={() => navigation.navigate('MeetingNew')} style={{ marginBottom: 8 }} /> : null}
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={"Nothing scheduled."} /> :
        rows.map(m => <Card key={m.id} holds style={{ marginBottom: 8 }} onPress={pages ? () => navigation.navigate('MeetingView', { id: m.id }) : undefined}>
          <Fx on={moBooked && m.myResponse === 'accepted'} kind="stamp" trigger={m.myResponse} changesOnly><Text style={T.h3}>{m.title}</Text></Fx>
          <Text style={T.small}>{ist(m.startsAt, WHEN)} · {$t("app.screens.Jobs.n_min", "{n} min").replace('{n}', () => String(m.durationMin))} · {m.mode === 'video' ? $t("app.screens.Jobs.video", "Video") : m.mode === 'phone' ? $t("app.screens.Jobs.phone", "Phone") : m.place || $t("app.screens.Jobs.in_person", "In person")} · {m.status !== 'scheduled' ? plainState(m.status, $t) : m.startsAt + m.durationMin * 60_000 > Date.now() ? $t("app.screens.Jobs.waiting_answer", "waiting for an answer") : $t("app.screens.Jobs.not_confirmed", "not confirmed")}</Text>
          {m.agenda ? <Text style={[T.small, { marginTop: 4 }]} numberOfLines={3}>{m.agenda}</Text> : null}
          {!pages && tab === 'upcoming' && m.status !== 'cancelled' && m.mode !== 'video' && m.mode !== 'phone' ? <OnMap place={m.place} side="hush" /> : null}
          <BookingPay id={m.id} title={m.title} pay={pay} />
          {tab === 'upcoming' && m.status !== 'cancelled' && m.startsAt + m.durationMin * 60_000 > Date.now() ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
            {(m.myRole !== 'host' ? m.myResponse !== 'accepted' : m.myResponse === 'pending') ? <Btn small title={$t("app.screens.Jobs.accept", "Accept")} onPress={() => respond(m.id, 'accept')} /> : null}
            {(m.myRole !== 'host' ? m.myResponse !== 'declined' : m.myResponse === 'pending') ? <Btn small kind="ghost" title={$t("app.screens.Jobs.decline", "Decline")} onPress={() => respond(m.id, 'decline')} /> : null}
            {!pages && m.myResponse !== 'declined' ? <Btn small kind="ghost" title={$t("app.screens.Jobs.join", "Join")} onPress={() => join(m.id)} /> : null}
            {m.startsAt > Date.now() && m.status !== 'completed' ? <Btn small kind="ghost" title={m.myRole === 'host' ? 'Change time' : 'Suggest a time'} onPress={() => { setMoving(moving === m.id ? null : m.id); setTime(''); }} /> : null}
            {m.startsAt > Date.now() && m.status !== 'completed' && m.myRole === 'host' && m.myResponse !== 'pending' ? <Btn small kind="danger" title={$t("app.screens.Jobs.cancel", "Cancel")} disabled={busy} onPress={() => cancel(m)} /> : null}
          </View> : null}
          {moving === m.id ? <View style={{ marginTop: 8 }}><Field label={$t("app.screens.Jobs.new_date_and_time", "New date and time")} value={time} onChangeText={setTime} placeholder="24-12-2026 18:30" maxLength={20} /><Btn small title={$t("app.screens.Jobs.send", "Send")} disabled={busy || !time.trim()} onPress={() => move(m)} /></View> : null}
          {tab === 'upcoming' && m.myRole === 'host' && m.status !== 'cancelled' ? (m.participants ?? []).filter((p: any) => p.proposedAt > Date.now()).map((p: any) => <View key={p.userId} style={{ marginTop: 8 }}>
            <Text style={T.small}>{$t("app.screens.Jobs.suggests", "{name} suggests {when}").replace('{name}', () => p.name).replace('{when}', () => when(p.proposedAt))}</Text><Btn small title={$t("app.screens.Jobs.use_this_time", "Use this time")} disabled={busy} onPress={() => act(m.id, 'reschedule', { startsAt: p.proposedAt }, 'New time sent')} style={{ marginTop: 4 }} /></View>) : null}
        </Card>)}
    </Screen>{toast}</View>
  );
}

// Jobs — app screens for the hiring module (task/170): discovery (EM-17-101), details (102), apply (103),
// application status (104) and interview schedule (106). All data comes from /hiring/* and /meetings.
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Tag, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { ist } from '../lib/locale';

const MODES: Record<string, string> = { onsite: 'On-site', remote: 'Remote', hybrid: 'Hybrid' };
const TYPES: Record<string, string> = { full_time: 'Full-time', part_time: 'Part-time', contract: 'Contract', internship: 'Internship', freelance: 'Freelance' };
const STATUS: Record<string, string> = { applied: 'Applied', reviewing: 'Being reviewed', shortlisted: 'Shortlisted', interview: 'Interview', offered: 'Offer', hired: 'Hired', rejected: 'Not selected', withdrawn: 'Withdrawn' };
const inr = (n?: number | null) => n == null ? '' : `₹${n.toLocaleString('en-IN')}`;
const pay = (j: any) => j.salaryMin || j.salaryMax ? `${inr(j.salaryMin)}${j.salaryMax ? ` – ${inr(j.salaryMax)}` : '+'}` : 'Salary not listed';
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const WHEN = { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' } as const;

function JobRow({ j, onPress }: { j: any; onPress: () => void }) {
  return <Card style={{ marginBottom: 8 }} onPress={onPress}>
    <Text style={T.h3}>{j.title}</Text>
    <Text style={T.small}>{j.employer?.name ?? ''}{j.employer?.verified ? ' ✓' : ''} · {MODES[j.workMode] ?? j.workMode}{j.location ? ` · ${j.location}` : ''}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
      <Tag label={TYPES[j.jobType] ?? j.jobType} />{j.durationMonths ? <Tag label={`${j.durationMonths} mo`} /> : null}<Tag label={pay(j)} />
    </View>
  </Card>;
}

/** EM-17-101 job discovery */
export function Jobs({ navigation }: any) {
  const [q, setQ] = useState(''); const [mode, setMode] = useState<string | null>(null); const [type, setType] = useState<string | null>(null); const [state, setState] = useState('');
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); const p = new URLSearchParams(); if (q.trim()) p.set('q', q.trim()); if (mode) p.set('mode', mode); if (type) p.set('type', type); if (state.trim()) p.set('state', state.trim());
    call<any>('GET', `/hiring/jobs?${p}`).then(r => setRows(r.items)).catch(e => setErr(e.message)); };
  useEffect(load, [mode, type]);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Jobs" sub="Verified employers · never pay to apply" />
      <Field placeholder="Search jobs" value={q} onChangeText={setQ} onEndEditing={load} returnKeyType="search" />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 6 }}><View style={{ flexDirection: 'row', gap: 6 }}>
        {Object.entries(MODES).map(([k, v]) => <Chip key={k} label={v} active={mode === k} onPress={() => setMode(mode === k ? null : k)} />)}
        {Object.entries(TYPES).map(([k, v]) => <Chip key={k} label={v} active={type === k} onPress={() => setType(type === k ? null : k)} />)}
      </View></ScrollView>
      <Field placeholder="State (e.g. TN)" value={state} onChangeText={setState} onEndEditing={load} autoCapitalize="characters" maxLength={40} />
      <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>
        <Btn small kind="ghost" title="My applications" onPress={() => navigation.navigate('MyApplications')} />
        <Btn small kind="ghost" title="Interviews" onPress={() => navigation.navigate('MyMeetings')} />
      </View>
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <Text style={T.small}>No open jobs match.</Text> :
        rows.map(j => <JobRow key={j.id} j={j} onPress={() => navigation.navigate('JobDetail', { id: j.id })} />)}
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
  if (err) return <Screen><Header title="Job" /><LoadError msg={err} onRetry={load} /></Screen>;
  if (!j) return <Screen><Header title="Job" /><SkeletonCard media={false} /></Screen>;
  const qs: any[] = j.screening ?? [];
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={j.title} sub={`${j.employer?.name ?? ''}${j.employer?.verified ? ' ✓ verified' : ''}`} />
      <Card style={{ marginBottom: 10 }}>
        <Text style={T.small}>{MODES[j.workMode]}{j.location ? ` · ${j.location}` : ''}{j.state ? `, ${j.state}` : ''} · {TYPES[j.jobType]}{j.durationMonths ? ` · ${j.durationMonths} months` : ''}</Text>
        <Text style={T.small}>{pay(j)} · {j.expMin}{j.expMax != null ? `–${j.expMax}` : '+'} yrs · {j.vacancies} opening{j.vacancies > 1 ? 's' : ''} · apply by {new Date(j.deadlineAt).toLocaleDateString('en-IN')}</Text>
        {j.skills?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{j.skills.map((s: string) => <Tag key={s} label={s} />)}</View> : null}
        <Text style={[T.body, { marginTop: 10 }]}>{j.description}</Text>
        <Text style={[T.small, { marginTop: 8 }]}>Real employers never ask you to pay. Report this job if anyone does.</Text>
      </Card>
      {j.myApplication ? <Card><Text style={T.h3}>You applied · {STATUS[j.myApplication.status] ?? j.myApplication.status}</Text>
        <Btn small kind="ghost" title="See my applications" onPress={() => navigation.navigate('MyApplications')} /></Card> : <>
        <Text style={[T.h3, { marginBottom: 6 }]}>Apply</Text>
        {qs.map((x, i) => <Field key={i} label={`${x.q}${x.required ? ' *' : ''}`} value={answers[i] ?? ''} onChangeText={v => setAnswers(a => { const n = [...a]; while (n.length <= i) n.push(''); n[i] = v; return n; })} maxLength={1000} />)}
        <Field label="Note to the employer (optional)" value={note} onChangeText={setNote} multiline maxLength={2000} />
        <Chip label={consent ? '✓ I agree to share my professional profile with this employer' : 'I agree to share my professional profile with this employer'} active={consent} onPress={() => setConsent(!consent)} />
        <Btn style={{ marginTop: 10 }} title="Send application" disabled={busy || !consent} onPress={apply} />
      </>}
      <Text style={[T.small, { marginTop: 12 }]}>Report this job</Text>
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
      <Header title="My applications" />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <Text style={T.small}>You haven't applied to any jobs yet.</Text> :
        rows.map(a => <Card holds key={a.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('JobDetail', { id: a.jobId })}>
          <Text style={T.h3}>{a.job?.title ?? 'Job'}</Text>
          <Text style={T.small}>{STATUS[a.status] ?? a.status} · updated {new Date(a.updatedAt ?? a.at).toLocaleDateString('en-IN')}{a.job?.status && a.job.status !== 'open' ? ` · job ${a.job.status}` : ''}</Text>
          <View style={{ marginTop: 6 }}>{(a.history ?? []).map((h: any, i: number) => <Text key={i} style={T.small}>• {STATUS[h.status] ?? h.status} — {new Date(h.at).toLocaleDateString('en-IN')}</Text>)}</View>
          {!['hired', 'rejected', 'withdrawn'].includes(a.status) ? <Btn small kind="ghost" title="Withdraw" onPress={() => withdraw(a.id)} /> : null}
        </Card>)}
    </Screen>{toast}</View>
  );
}

/** EM-17-106 interview schedule (and other official meetings) */
export function MyMeetings({ navigation }: any) {
  const pages = useConfig(x => (x.cfg.features as any).meetingPages === true); const [host, setHost] = useState(false);
  const [tab, setTab] = useState<'upcoming' | 'past'>('upcoming'); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); setRows(null); call<any>('GET', `/meetings?when=${tab}`).then(r => { setRows(Array.isArray(r) ? r : r.items); setHost(r.canHost === true); }).catch(e => setErr(e.message)); };
  useEffect(load, [tab]); useEffect(() => navigation?.addListener?.('focus', () => { if (pages) load(); }), [navigation, pages, tab]);
  const upd = (m: any) => setRows(r => (r ?? []).map(x => x.id === m.id ? m : x));
  const respond = (id: string, response: 'accept' | 'decline') => call<any>('POST', `/meetings/${id}/respond`, { response }).then(upd).catch(e => show(e.message, 'err'));
  const join = (id: string) => call<any>('POST', `/meetings/${id}/join`).then(m => { upd(m); show('Joined — marked as attended'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Interviews & meetings" />
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 8 }}><Chip label="Upcoming" active={tab === 'upcoming'} onPress={() => setTab('upcoming')} /><Chip label="Past" active={tab === 'past'} onPress={() => setTab('past')} /></View>
      {pages && host ? <Btn small title={$t("app.screens.Meetings.new", "New meeting")} icon="plus" onPress={() => navigation.navigate('MeetingNew')} style={{ marginBottom: 8 }} /> : null}
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <Text style={T.small}>Nothing scheduled.</Text> :
        rows.map(m => <Card key={m.id} holds style={{ marginBottom: 8 }} onPress={pages ? () => navigation.navigate('MeetingView', { id: m.id }) : undefined}>
          <Text style={T.h3}>{m.title}</Text>
          <Text style={T.small}>{ist(m.startsAt, WHEN)} · {m.durationMin} min · {m.mode === 'video' ? 'Video' : m.mode === 'phone' ? 'Phone' : m.place || 'In person'} · {m.status}</Text>
          {m.agenda ? <Text style={[T.small, { marginTop: 4 }]} numberOfLines={3}>{m.agenda}</Text> : null}
          {tab === 'upcoming' && m.status !== 'cancelled' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
            {(m.myRole !== 'host' || m.myResponse === 'pending') && m.myResponse !== 'accepted' ? <Btn small title="Accept" onPress={() => respond(m.id, 'accept')} /> : null}
            {(m.myRole !== 'host' || m.myResponse === 'pending') && m.myResponse !== 'declined' ? <Btn small kind="ghost" title="Decline" onPress={() => respond(m.id, 'decline')} /> : null}
            {!pages && m.myResponse !== 'declined' ? <Btn small kind="ghost" title="Join" onPress={() => join(m.id)} /> : null}
          </View> : null}
        </Card>)}
    </Screen>{toast}</View>
  );
}

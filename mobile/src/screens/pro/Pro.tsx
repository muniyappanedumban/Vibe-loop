// Professional section (Vibe Work) — app screens on the server (hiring branch + #254/#277/#292):
//   ProHome (EM-17-098 professional dashboard) · ProProfile (EM-15-004) · ProVerify (EM-17-100 verification submission)
//   BusinessRegister (EM-17-099) · EmployerJobs / PostJob / Applicants (EM-15-017 employer side)
//   Companies (EM-11-017 directory) · CompanyPage (EM-15-005) · CompanyEnquiry (EM-17-107) · OrgEnquiries (inbox)
//   LocalJobs (EM-11-012) · ProServices (EM-21-013 offerings) · BookService (EM-17-105 booking; the meetings list is MyMeetings in Jobs.tsx)
// Every number and list comes from the API — no sample data. Adults only (the server enforces it; screens explain it).
import { sayWith } from '../../lib/sayWith';
import { plainState } from '../../lib/plainState';
import { many } from '../../lib/plural';
import { PromoSlot } from '../../components/PromoSlot';
import { ReportFlag } from '../../components/ReportFlag';
import { WorkFee } from '../../components/WorkFee';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { T } from '../../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Tag, Row, Section, ToggleRow, LoadError, LoadState, Segmented, useToast } from '../../components/UI';
import { Fx, SkeletonCard, useMotion } from '../../lib/motion';
import { call } from '../../lib/api';
import { useNewest } from '../../lib/newest';
import { MoreRows } from '../../components/ShowMore';
import { t as $t, useConfig } from '../../lib/config';
import { uploadMedia } from '../../lib/uploads';
import { CompanyUpdates } from '../BusinessBuzz';
import { testName } from '../Assessments';
import { CompanyPageCard, usePages } from '../BusinessPage';
import { useFeature, useSwitch } from '../../lib/config';
import { num as fmtNum, dateTime, date } from '../../lib/locale';

const inr = (paise: number) => paise ? `₹${fmtNum(paise / 100, 3)}` : 'Free';
const when = (ms: number) => dateTime(new Date(ms), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const ROUTE: Record<string, string> = { Meetings: 'MyMeetings', HiringNewJob: 'PostJob' };   // server nextSteps → app routes
function useLoad<T>(path: string | null, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null); const [err, setErr] = useState<string | null>(null); const [status, setStatus] = useState<number | null>(null); const ask = useNewest();
  const load = () => { if (!path) return; setErr(null); setStatus(null); ask(call<T>('GET', path), setData, e => { setErr(e.message); setStatus(typeof e?.status === 'number' ? e.status : null); }); };
  useEffect(load, [path, ...deps]);
  return { data, err, status, load, setData };
}
export async function pickEvidence(): Promise<string | null> {
  const r = await DocumentPicker.getDocumentAsync({ type: ['image/*', 'application/pdf'], copyToCacheDirectory: true });
  const a = !r.canceled ? r.assets[0] : null; if (!a) return null;
  return (await uploadMedia(a.uri, a.mimeType ?? 'application/octet-stream', a.name)).url;   // private until used in a post — never is
}

/** EM-17-098 professional dashboard */
export function ProHome({ navigation }: any) {
  const pages = usePages();
  const { data: h, err, load } = useLoad<any>('/pro/home'); const companies = useFeature('businessPages'), allBiz = useSwitch('businessList');
  if (err || !h) return <Screen><Header title={$t("app.screens.pro.Pro.vibe_work", "Vibe Work")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.vibe_work", "Vibe Work")} sub={h.adult ? `${h.mode === 'general' ? 'Personal' : h.mode === 'professional' ? 'Professional' : 'Organisation'} account` : 'Opens at 18'} />
    {h.nextSteps.length ? <Card style={{ marginBottom: 12 }}><Text style={T.h3}>{$t("app.screens.pro.Pro.next_steps", "Next steps")}</Text>
      {h.nextSteps.map((x: any) => <Row key={x.id} title={x.text} onPress={x.route ? () => navigation.navigate(ROUTE[x.route] ?? x.route) : undefined} />)}</Card> : null}
    {h.adult ? <>
      <Row icon="user" title={$t("app.screens.pro.Pro.professional_profile", "Professional profile")} sub={!h.profile.exists ? 'Not created' : h.profile.verification === 'verified' ? 'Verified ✓' : h.profile.verification === 'pending' ? 'Verification under review' : 'Not verified'} onPress={() => navigation.navigate('ProProfile')} />
      <Row icon="user" title={$t("app.screens.pro.Pro.my_applications", "My applications")} sub={many(h.hiring.candidate.applications, $t('app.screens.pro.Pro.n_applications_1', '{n} application'), $t('app.screens.pro.Pro.n_applications', '{n} applications'))} onPress={() => navigation.navigate('MyApplications')} />
      <Row icon="user" title={$t("app.screens.pro.Pro.meetings", "Meetings")} sub={`${h.meetings.upcoming} upcoming · ${h.meetings.awaitingMyAnswer} need your answer`} onPress={() => navigation.navigate('MyMeetings')} />
      <Row icon="user" title={$t("app.screens.pro.Pro.find_jobs", "Find jobs")} sub={$t("app.screens.pro.Pro.all_jobs_or_near_you", "All jobs, or near you")} onPress={() => navigation.navigate('Jobs')} />
      <Row icon="user" title={$t("app.screens.pro.Pro.jobs_near_me", "Jobs near me")} onPress={() => navigation.navigate('LocalJobs')} />
      {companies ? <Row icon="user" title={$t("app.screens.pro.Pro.companies", "Companies")} sub={$t("app.screens.pro.Pro.verified_businesses_by_state", "Verified businesses by state")} onPress={() => navigation.navigate('Companies')} /> : null}
      {allBiz ? <Row icon="shop" title={$t('app.biz.title', 'All businesses')} sub={$t('app.biz.sub', 'Shops, food, stays, health and more')} onPress={() => navigation.navigate('AllBusiness')} /> : null}
      {h.hiring.employer.canPost ? <Row icon="user" title={$t("app.screens.pro.Pro.hiring", "Hiring")} sub={many(h.hiring.employer.jobs, $t('app.screens.pro.Pro.n_jobs_1', '{n} job'), $t('app.screens.pro.Pro.n_jobs', '{n} jobs'))} onPress={() => navigation.navigate('EmployerJobs')} /> : null}
      <Row icon="users" title={$t('app.screens.Pro.invitations', 'Workspace invitations')} sub={$t('app.screens.Pro.invitations_sub', 'Join a business that asked you')} onPress={() => navigation.navigate('OrgInvites')} />
      <Row icon="user" title={$t("app.screens.pro.Pro.my_services", "My services")} sub={`${h.services.active} active`} onPress={() => navigation.navigate('ProServices')} />
      {pages && h.organisation.orgId ? <Row icon="shop" title={$t('app.screens.BusinessPage.my_business', 'My business')} sub={$t('app.screens.BusinessPage.my_business_sub', 'Page, customers, team and ads in one place')} onPress={() => navigation.navigate('BusinessHome')} /> : null}
      <Row icon="user" title={$t("app.screens.pro.Pro.business_account", "Business account")} sub={h.organisation.orgId ? (h.organisation.verified ? 'Verified organisation' : 'Organisation workspace') : 'Register your business'} onPress={() => navigation.navigate(h.organisation.orgId && h.organisation.verified ? 'OrgEnquiries' : 'BusinessRegister')} />
      {h.organisation.owner && h.organisation.orgId && !h.organisation.verified ? <Row icon="check" title={$t('app.screens.BusinessPage.get_verified', 'Get verified (optional)')} onPress={() => navigation.navigate('BusinessRegister')} /> : null}
      {h.organisation.verified ? <Row icon="user" title={$t("app.screens.pro.Pro.local_updates", "Local updates")} sub={$t("app.screens.pro.Pro.post_news_offers_and_events", "Post news, offers and events")} onPress={() => navigation.navigate('OrgUpdates')} /> : null}
    </> : <Text style={T.small}>{$t("app.screens.pro.Pro.jobs_professional_profiles_and_business_", "Jobs, professional profiles and business tools are for adults (18+).")}</Text>}
  </Screen>;
}

/** EM-15-004 professional profile (create / edit) */
export function ProProfile({ navigation }: any) {
  const { toast, show } = useToast(); const { data, err, load } = useLoad<any>('/me/pro-profile');
  const [f, setF] = useState<any>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (data) setF(data.profile ?? { headline: '', about: '', skills: [], location: '', openToWork: false, jobApplicationsOptIn: false, visibility: 'public', workModes: [] }); }, [data]);
  if (err || !data || !f) return <Screen><Header title={$t("app.screens.pro.Pro.professional_profile", "Professional profile")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  if (!data.eligible) return <Screen><Header title={$t("app.screens.pro.Pro.professional_profile", "Professional profile")} /><Text style={T.small}>{$t("app.screens.pro.Pro.professional_profiles_are_for_adults_18", "Professional profiles are for adults (18+).")}</Text></Screen>;
  const set = (k: string) => (v: any) => setF({ ...f, [k]: v });
  const save = () => { setBusy(true); const { handle, name, verified, verifiedKind, verification, createdAt, updatedAt, ...body } = f;
    call('PUT', '/me/pro-profile', { ...body, skills: (typeof f.skills === 'string' ? f.skills.split(',') : f.skills).map((x: string) => x.trim()).filter(Boolean) })
      .then(() => { show('Saved'); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.professional_profile", "Professional profile")} sub={$t("app.screens.pro.Pro.separate_from_your_social_profile", "Separate from your social profile")} />
    <Field label={$t("app.screens.pro.Pro.headline", "Headline")} value={f.headline} onChangeText={set('headline')} maxLength={120} placeholder={$t("app.screens.pro.Pro.e_g_android_developer_kotlin", "e.g. Android developer · Kotlin")} />
    <Field label={$t("app.screens.pro.Pro.about", "About")} value={f.about} onChangeText={set('about')} maxLength={2000} multiline />
    <Field label={$t("app.screens.pro.Pro.skills_comma_separated", "Skills (comma separated)")} value={Array.isArray(f.skills) ? f.skills.join(', ') : f.skills} onChangeText={set('skills')} />
    <Field label={$t("app.screens.pro.Pro.location", "Location")} value={f.location} onChangeText={set('location')} maxLength={80} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{['onsite', 'remote', 'hybrid'].map(m =>
      <Chip key={m} label={m} active={f.workModes?.includes(m)} onPress={() => set('workModes')(f.workModes?.includes(m) ? f.workModes.filter((x: string) => x !== m) : [...(f.workModes ?? []), m])} />)}</View>
    <ToggleRow label={$t("app.screens.pro.Pro.open_to_work", "Open to work")} value={!!f.openToWork} onChange={set('openToWork')} />
    <ToggleRow label={$t("app.screens.pro.Pro.open_to_job_applications_needed_to_apply", "Open to job applications (needed to apply)")} value={!!f.jobApplicationsOptIn} onChange={set('jobApplicationsOptIn')} />
    <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.pro.Pro.who_can_see_it", "Who can see it")}</Text>
    <Segmented options={[{ key: 'public', label: 'Everyone' }, { key: 'connections', label: 'Mutual follows' }, { key: 'private', label: 'Only me' }]} value={f.visibility} onChange={set('visibility')} />
    <Btn title={busy ? 'Saving…' : 'Save'} disabled={busy} onPress={save} style={{ marginTop: 12 }} />
    {data.exists ? <Btn kind="ghost" title={data.profile?.verified ? 'Verified ✓' : 'Get verified'} disabled={data.profile?.verified} onPress={() => navigation.navigate('ProVerify')} style={{ marginTop: 8 }} /> : null}
    {toast}
  </Screen>;
}

/** EM-17-100 verification submission — professional profile or organisation */
export function ProVerify({ route }: any) {
  const org = route?.params?.org === true; const { toast, show } = useToast();
  const [kind, setKind] = useState<'work_email' | 'document' | 'portfolio'>('document'); const [note, setNote] = useState(''); const [files, setFiles] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  const add = async () => { try { const u = await pickEvidence(); if (u) setFiles([...files, u]); } catch (e: any) { show(e.message, 'err'); } };
  const [fee, setFee] = useState<string | false>(false);   // owner decision 1 (the server's words are the admin's: fees.companyReviewRefundText): the ₹49 company review (fees.companyReviewFee) is paid first, refunded if not reviewed
  const send = (orderId?: string) => { setBusy(true);
    (org ? call('POST', '/org/verify', { evidence: files, note, ...(orderId ? { orderId } : {}) }) : call('POST', '/me/pro-profile/verify', { kind, note, evidence: files }))
      .then(() => { setFee(false); show('Sent — our team reviews it and you\'ll get a notice'); }).catch(e => { if (org && e?.status === 402) setFee(String(e.message || '')); show(e.message, 'err'); }).finally(() => setBusy(false)); };
  return <Screen>
    <Header title={org ? 'Verify your organisation' : 'Get verified'} sub={$t("app.screens.pro.Pro.reviewed_by_people_never_bought", "Reviewed by people, never bought")} />
    {!org ? <Segmented options={[{ key: 'document', label: 'Document' }, { key: 'work_email', label: 'Work email' }, { key: 'portfolio', label: 'Portfolio' }]} value={kind} onChange={setKind as any} /> : null}
    <Field label={$t("app.screens.pro.Pro.what_should_the_reviewer_check", "What should the reviewer check?")} value={note} onChangeText={setNote} multiline maxLength={1000} />
    <Text style={T.small}>{org ? 'Any proof helps: a photo of your shop, a bill, your website or a certificate (images or PDF, up to 8). GST, CIN and Udyam papers are never required.' : 'Upload proof (up to 5). Files stay private — only reviewers see them.'}</Text>
    {files.map((f, i) => <Tag key={f} label={`File ${i + 1}`} />)}
    <Btn kind="ghost" small title={$t("app.screens.pro.Pro.add_a_file", "Add a file")} onPress={add} disabled={files.length >= (org ? 8 : 5)} style={{ marginVertical: 8 }} />
    <Btn title={busy ? 'Sending…' : 'Send for review'} disabled={busy || (note.trim().length < 10 && !(org && files.length))} onPress={() => send()} />
    {fee ? <><WorkFee kind="employer" sections={['verification']} title={$t('app.components.WorkFee.review_title', 'Company review fee')} onPaid={id => send(id)} />
      {fee ? <Text style={[T.small, { marginTop: 6 }]}>{fee}</Text> : null}</> : null}
    {toast}
  </Screen>;
}

/** EM-17-099 business registration: business account → legal identity → verification */
export function BusinessRegister({ navigation }: any) {
  const { toast, show } = useToast(); const [step, setStep] = useState<0 | 1 | null>(null); const [no, setNo] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [b, setB] = useState({ businessName: '', email: '', category: 'other' }); const [l, setL] = useState({ legalName: '', address: '', gstin: '', cin: '', udyam: '' });
  const read = () => { setNo(null); call<any>('GET', '/org').then(o => { const g = o.legal ?? {}; setL({ legalName: g.legalName ?? '', address: g.address ?? '', gstin: g.gstin ?? '', cin: g.cin ?? '', udyam: g.udyam ?? '' }); setStep(1); }).catch(e => { if (e?.status === 404) setStep(0); else setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }); };      // only 404 means: no business yet. Anything else must not offer an empty legal form to save
  useEffect(read, []);
  const go = (p: Promise<any>, next: () => void) => { setBusy(true); p.then(next).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const clean = (o: any) => Object.fromEntries(Object.entries(o).map(([k, v]: any) => [k, typeof v === 'string' && !v.trim() ? null : typeof v === 'string' ? v.trim().toUpperCase() === v.trim() ? v.trim() : v.trim() : v]));
  if (step === null) return <Screen><Header title={$t("app.screens.pro.Pro.register_your_business", "Register your business")} /><LoadState loading={!no} err={no} onRetry={read} /></Screen>;
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.register_your_business", "Register your business")} sub={step === 0 ? 'Step 1 of 2 · business account' : 'Step 2 of 2 · legal identity'} />
    {step === 0 ? <>
      <Field label={$t("app.screens.pro.Pro.business_name", "Business name")} value={b.businessName} onChangeText={v => setB({ ...b, businessName: v })} maxLength={120} />
      <Field label={$t("app.screens.pro.Pro.business_email", "Business email")} value={b.email} onChangeText={v => setB({ ...b, email: v })} keyboardType="email-address" autoCapitalize="none" />
      <Field label={$t("app.screens.pro.Pro.category", "Category")} value={b.category} onChangeText={v => setB({ ...b, category: v })} autoCapitalize="none" />
      <Btn title={$t("app.screens.pro.Pro.continue", "Continue")} disabled={busy || b.businessName.trim().length < 2} onPress={() => go(call('POST', '/business/account', b), () => setStep(1))} />
    </> : <>
      <Field label={$t("app.screens.pro.Pro.legal_name", "Legal name")} value={l.legalName} onChangeText={v => setL({ ...l, legalName: v })} maxLength={160} />
      <Field label={$t("app.screens.pro.Pro.registered_address", "Registered address")} value={l.address} onChangeText={v => setL({ ...l, address: v })} multiline maxLength={300} />
      <Field label={$t("app.screens.pro.Pro.gstin_optional", "GSTIN (optional)")} value={l.gstin} onChangeText={v => setL({ ...l, gstin: v.toUpperCase() })} autoCapitalize="characters" maxLength={15} />
      <Field label={$t("app.screens.pro.Pro.cin_optional", "CIN (optional)")} value={l.cin} onChangeText={v => setL({ ...l, cin: v.toUpperCase() })} autoCapitalize="characters" maxLength={21} />
      <Field label={$t("app.screens.pro.Pro.udyam_number_optional", "Udyam number (optional)")} value={l.udyam} onChangeText={v => setL({ ...l, udyam: v.toUpperCase() })} autoCapitalize="characters" maxLength={19} />
      <Text style={T.small}>{$t("app.screens.pro.Pro.numbers_are_checked_for_format_and_shown", "Numbers are checked for format and shown to reviewers only — your public page says just which ones were verified.")}</Text>
      <Btn title={$t("app.screens.pro.Pro.save", "Save")} disabled={busy} onPress={() => go(call('PUT', '/org/legal', clean(l)), () => navigation.goBack())} style={{ marginTop: 8 }} />
      <Btn kind="ghost" title={$t("app.screens.pro.Pro.save_and_get_verified_optional", "Save and get verified (optional)")} disabled={busy} onPress={() => go(call('PUT', '/org/legal', clean(l)), () => navigation.navigate('ProVerify', { org: true }))} style={{ marginTop: 8 }} />
    </>}
    {toast}
  </Screen>;
}

/** Employer: my jobs (EM-15-017) */
export function EmployerJobs({ navigation }: any) {
  const { data, err, load } = useLoad<any>('/hiring/employer/dashboard'); const jobs = useLoad<any>('/hiring/employer/jobs'); const moLive = useMotion('both.job_post_live');   // R124 (OFF)
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.hiring", "Hiring")} right={<Btn small title={$t("app.screens.pro.Pro.post_a_job", "Post a job")} onPress={() => navigation.navigate('PostJob')} />} />
    {data ? <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.pro.Pro.n_open", "{n} open").replace('{n}', () => String(data.openJobs))} · {Object.entries(data.totals ?? {}).map(([k, v]) => `${k} ${v}`).join(' · ')}{data.medianFirstResponseHours != null ? ` · ${$t("app.screens.pro.Pro.first_reply", "first reply in ~{n} h").replace('{n}', () => String(data.medianFirstResponseHours))}` : ''}</Text> : err ? <LoadError msg={err} onRetry={load} /> : null}
    {jobs.err ? <LoadError msg={jobs.err} onRetry={jobs.load} /> : !jobs.data ? <SkeletonCard media={false} /> : !jobs.data.items.length ? <Text style={T.small}>{$t("app.screens.pro.Pro.no_jobs_yet_jobs_are_reviewed_before_the", "No jobs yet. Jobs are reviewed before they go live.")}</Text> :
      jobs.data.items.map((j: any) => <Card key={j.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('Applicants', { id: j.id })}>
        <Text style={T.h3}>{j.title}</Text><Fx on={moLive && j.status === 'open'} kind="stamp" trigger={j.status}><Text style={T.small}>{plainState(j.status, $t)} · {sayWith($t('app.screens.pro.Pro.closes', 'closes {x}'), when(j.deadlineAt))}</Text></Fx></Card>)}
  </Screen>;
}

const CATS = ['it', 'office', 'sales', 'marketing', 'design', 'finance', 'hr', 'operations', 'education', 'healthcare', 'hospitality', 'retail', 'logistics', 'manufacturing', 'construction', 'legal', 'media', 'customer_support', 'other'];
/** Employer: post a job */
export function PostJob({ navigation }: any) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [j, setJ] = useState<any>({ title: '', category: 'it', description: '', workMode: 'onsite', location: '', state: '', jobType: 'full_time', durationMonths: '', salaryMin: '', salaryMax: '', vacancies: '1' });
  const set = (k: string) => (v: any) => setJ({ ...j, [k]: v }); const num = (v: string) => v.trim() ? Number(v) : null;
  const [fee, setFee] = useState(false);   // R149: the server asks the posting fee (fees.jobPostingFee)
  const send = (orderId?: string) => { setBusy(true); call('POST', '/hiring/jobs', { ...j, salaryMin: num(j.salaryMin), salaryMax: num(j.salaryMax), vacancies: num(j.vacancies) ?? 1, durationMonths: num(j.durationMonths), ...(orderId ? { orderId } : {}) })
    .then(() => { show('Sent for review'); navigation.goBack(); }).catch(e => { if (e?.status === 402) setFee(true); show(e.message, 'err'); }).finally(() => setBusy(false)); };
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.post_a_job", "Post a job")} sub={$t("app.screens.pro.Pro.never_ask_candidates_to_pay_such_jobs_ar", "Never ask candidates to pay — such jobs are refused")} />
    <Field label={$t("app.screens.pro.Pro.title", "Title")} value={j.title} onChangeText={set('title')} maxLength={120} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{CATS.map(c => <Chip key={c} label={c.replace('_', ' ')} active={j.category === c} onPress={() => set('category')(c)} />)}</View>
    <Field label={$t("app.screens.pro.Pro.description", "Description")} value={j.description} onChangeText={set('description')} multiline maxLength={8000} />
    <Segmented options={[{ key: 'onsite', label: 'On-site' }, { key: 'hybrid', label: 'Hybrid' }, { key: 'remote', label: 'Remote' }]} value={j.workMode} onChange={set('workMode')} />
    <Segmented options={[{ key: 'full_time', label: 'Full-time' }, { key: 'part_time', label: 'Part-time' }, { key: 'contract', label: 'Contract' }, { key: 'internship', label: 'Internship' }]} value={j.jobType} onChange={set('jobType')} style={{ marginTop: 6 }} />
    {['contract', 'internship'].includes(j.jobType) ? <Field label={$t("app.screens.pro.Pro.duration_months", "Duration (months)")} value={j.durationMonths} onChangeText={set('durationMonths')} keyboardType="number-pad" /> : null}
    {j.workMode !== 'remote' ? <><Field label={$t("app.screens.pro.Pro.location", "Location")} value={j.location} onChangeText={set('location')} /><Field label={$t("app.screens.pro.Pro.state_e_g_tn", "State (e.g. TN)")} value={j.state} onChangeText={set('state')} autoCapitalize="characters" /></> : null}
    <Field label={$t("app.screens.pro.Pro.salary_from_year", "Salary from (₹ / year)")} value={j.salaryMin} onChangeText={set('salaryMin')} keyboardType="number-pad" />
    <Field label={$t("app.screens.pro.Pro.salary_up_to_year", "Salary up to (₹ / year)")} value={j.salaryMax} onChangeText={set('salaryMax')} keyboardType="number-pad" />
    <Field label={$t("app.screens.pro.Pro.vacancies", "Vacancies")} value={j.vacancies} onChangeText={set('vacancies')} keyboardType="number-pad" />
    <Btn title={busy ? 'Sending…' : 'Send for review'} disabled={busy} onPress={() => send()} style={{ marginTop: 8 }} />
    {fee ? <WorkFee sections={['jobs', 'company_jobs']} title={$t('app.components.WorkFee.job_title', 'Job posting fee')} onPaid={id => send(id)} /> : null}
    {toast}
  </Screen>;
}

const NEXT: Record<string, string[]> = { applied: ['shortlisted', 'rejected'], shortlisted: ['interview', 'offer', 'rejected'], interview: ['offer', 'rejected'], offer: ['hired', 'rejected'] };
/** Employer: applicants for one job */
export function Applicants({ route, navigation }: any) {
  const pages = useConfig(x => (x.cfg.features as any).meetingPages === true && (x.cfg.features as any).officialMeetings !== false);
  const id = route?.params?.id ?? route?.params?.jobId; const { toast, show } = useToast(); const { data, err, load } = useLoad<any>(`/hiring/jobs/${id}/applications`, [id]);
  const move = (aid: string, status: string) => call('POST', `/hiring/applications/${aid}/status`, { status }).then(() => { show(`Moved to ${status}`); load(); }).catch(e => show(e.message, 'err'));
  return <Screen>
    <Header title={data?.job?.title ?? 'Applicants'} />
    {err ? <LoadError msg={err} onRetry={load} /> : !data ? <SkeletonCard media={false} /> : !data.items.length ? <Text style={T.small}>{$t("app.screens.pro.Pro.no_applications_yet", "No applications yet.")}</Text> :
      data.items.map((a: any) => <Card key={a.id} style={{ marginBottom: 8 }}>
        <Text style={T.h3}>{a.applicant?.name} <Text style={T.small}>{a.applicant?.handle}</Text></Text>
        <Text style={T.small}>{a.applicant?.profile?.headline ?? ''} · {plainState(a.status, $t)}</Text>
        {a.coverNote ? <Text style={[T.body, { marginTop: 4 }]}>{a.coverNote}</Text> : null}
        {a.tests?.length ? <Text style={[T.small, { marginTop: 4 }]}>{`${$t("app.screens.Meetings.tests", "Automatic tests, not a verification:")} ${a.tests.map((x: any) => `${testName(x)} ${x.score}%`).join(' · ')}`}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{(NEXT[a.status] ?? []).map(s => <Btn key={s} small kind={s === 'rejected' ? 'ghost' : 'prism'} title={s} onPress={() => move(a.id, s)} />)}
          {pages && ['shortlisted', 'interview'].includes(a.status) ? <Btn small kind="ghost" title={$t("app.screens.Meetings.set_interview", "Set up an interview")} onPress={() => navigation.navigate('MeetingNew', { applicationId: a.id })} /> : null}</View>
      </Card>)}
    {toast}
  </Screen>;
}

/** EM-11-012 jobs near me */
export function LocalJobs({ navigation }: any) {
  const { data, err, load } = useLoad<any>('/hiring/jobs/local');
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.jobs_near_me", "Jobs near me")} sub={data?.state ? `In ${data.state}, then remote` : undefined} />
    {err ? <LoadError msg={err} onRetry={load} /> : !data ? <SkeletonCard media={false} /> : data.needsRegion ?
      <Card><Text style={T.body}>{$t("app.screens.pro.Pro.set_your_home_state_in_your_profile_to_s", "Set your home state in your profile to see local jobs. We never use your device location for this.")}</Text>
        <Btn small title={$t("app.screens.pro.Pro.edit_profile", "Edit profile")} onPress={() => navigation.navigate('EditProfile')} style={{ marginTop: 8 }} /></Card> :
      !data.items.length ? <Text style={T.small}>{$t("app.screens.pro.Pro.no_open_jobs_near_you_yet", "No open jobs near you yet.")}</Text> :
      data.items.map((j: any) => <Card key={j.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('JobDetail', { id: j.id })}>
        <Text style={T.h3}>{j.title}</Text><Text style={T.small}>{j.local ? `${j.location || j.state}` : 'Remote'} · {j.employer?.name ?? ''}</Text></Card>)}
  </Screen>;
}

/** EM-11-017 company directory */
export function Companies({ navigation }: any) {
  const [state, setState] = useState(''); const [q, setQ] = useState(''); const [path, setPath] = useState('/companies');
  const { data, err, load } = useLoad<any>(path);
  const search = () => { const p = new URLSearchParams(); if (state.trim()) p.set('state', state.trim()); if (q.trim()) p.set('q', q.trim()); setPath(`/companies?${p}`); };
  const row = (c: any) => <Row key={c.id} title={`${c.name} ✓`} sub={`${c.category ?? ''}${c.state ? ` · ${c.state}` : ''} · ${many(c.openJobs, $t('app.screens.pro.Pro.n_open_jobs_1', '{n} open job'), $t('app.screens.pro.Pro.n_open_jobs', '{n} open jobs'))}`} onPress={() => navigation.navigate('CompanyPage', { id: c.id })} />;
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.companies", "Companies")} sub={$t("app.screens.pro.Pro.verified_businesses", "Verified businesses")} />
    <Field placeholder={$t("app.screens.pro.Pro.search_by_name", "Search by name")} value={q} onChangeText={setQ} onEndEditing={search} returnKeyType="search" />
    <Field placeholder={$t("app.screens.pro.Pro.state_e_g_tn_or_tamil_nadu", "State (e.g. TN or Tamil Nadu)")} value={state} onChangeText={setState} onEndEditing={search} />
    {err ? <LoadError msg={err} onRetry={load} /> : !data ? <SkeletonCard media={false} /> : !data.items.length ? <Text style={T.small}>{$t("app.screens.pro.Pro.no_verified_companies_match", "No verified companies match.")}</Text> :
      <>{data.items.map(row)}<MoreRows path={path} first={data} row={row} /></>}
  </Screen>;
}

/** EM-15-005 company page */
export function CompanyPage({ route, navigation }: any) {
  const id = route?.params?.id; const { data: c, err, status, load } = useLoad<any>(`/companies/${id}`, [id]);
  // a page hidden since it was found (search, a link): said plainly, not as an error with a retry
  if (status === 404) return <Screen><Header title={$t("app.screens.pro.Pro.company", "Company")} /><Card><Text style={T.body}>{$t('app.screens.CompanyPage.not_available', "This page isn't available.")}</Text></Card></Screen>;
  if (err || !c) return <Screen><Header title={$t("app.screens.pro.Pro.company", "Company")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen>
    <Header title={c.name} sub={[c.page?.handle, c.verified ? 'Verified' : $t('app.screens.BusinessPage.not_verified', 'Not verified'), c.category].filter(Boolean).join(' · ')} />
    {c.page ? <CompanyPageCard id={c.id} page={c.page} name={c.name} navigation={navigation} onChanged={load} /> : null}
    {c.legalName ? <Text style={T.small}>{c.legalName}</Text> : null}
    <View style={{ flexDirection: 'row', gap: 6, marginVertical: 6 }}>{Object.entries(c.registrations).filter(([, v]) => v).map(([k]) => <Tag key={k} label={`${k.toUpperCase()} verified`} />)}</View>
    {c.verified ? <>
      <Btn title={$t("app.screens.pro.Pro.send_an_enquiry", "Send an enquiry")} onPress={() => navigation.navigate('CompanyEnquiry', { id: c.id, name: c.name })} style={{ marginVertical: 8 }} />
      <CompanyUpdates companyId={c.id} />
      <Text style={[T.h3, { marginTop: 8 }]}>{$t("app.screens.pro.Pro.open_jobs", "Open jobs")}</Text>
      {!c.openJobs.length ? <Text style={T.small}>{$t("app.screens.pro.Pro.no_open_jobs_right_now", "No open jobs right now.")}</Text> : c.openJobs.map((j: any) => <Row key={j.id} title={j.title} sub={j.location || j.workMode} onPress={() => navigation.navigate('JobDetail', { id: j.id })} />)}
    </> : null}
    <View style={{ marginTop: 28 }}><PromoSlot placement="business" /></View>
  </Screen>;
}

const TOPICS = [{ key: 'general', label: 'General' }, { key: 'sales', label: 'Sales' }, { key: 'partnership', label: 'Partnership' }, { key: 'support', label: 'Support' }];
/** EM-17-107 business enquiry */
export function CompanyEnquiry({ route, navigation }: any) {
  const { id, name } = route?.params ?? {}; const { toast, show } = useToast();
  const [subject, setSubject] = useState(''); const [message, setMessage] = useState(''); const [topic, setTopic] = useState('general'); const [share, setShare] = useState(false); const [busy, setBusy] = useState(false);
  const past = useLoad<any>(id ? `/companies/${id}/enquiries` : null);
  const send = () => { setBusy(true); call('POST', `/companies/${id}/enquiries`, { subject, message, topic, shareContact: share })
    .then(() => { show('Sent'); navigation.goBack(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.enquiry", "Enquiry")} sub={name} />
    <Segmented options={TOPICS} value={topic} onChange={setTopic as any} />
    <Field label={$t("app.screens.pro.Pro.subject", "Subject")} value={subject} onChangeText={setSubject} maxLength={120} />
    <Field label={$t("app.screens.pro.Pro.message", "Message")} value={message} onChangeText={setMessage} multiline maxLength={3000} />
    <ToggleRow label={$t("app.screens.pro.Pro.share_my_email_so_they_can_reply_directl", "Share my email so they can reply directly")} value={share} onChange={setShare} />
    <Text style={T.small}>{$t("app.screens.pro.Pro.otherwise_they_reply_through_loopvib_enq", "Otherwise they reply through LoopVib. Enquiries are kept for 90 days.")}</Text>
    <Btn title={busy ? 'Sending…' : 'Send'} disabled={busy || subject.trim().length < 3 || message.trim().length < 10} onPress={send} style={{ marginTop: 8 }} />
    {past.err && past.status !== 404 ? <LoadError msg={past.err} onRetry={past.load} style={{ marginTop: 12 }} /> : null}
    {past.data?.items?.length ? <Section title={$t("app.screens.pro.Pro.your_questions", "Your questions")}>{past.data.items.map((e: any) => <Card key={e.id} style={{ marginBottom: 8 }}>
      <Text style={T.h3}>{e.subject}</Text><Text style={T.small}>{when(e.at)}</Text><Text style={[T.body, { marginTop: 4 }]}>{e.message}</Text>
      <Text style={[T.body, { marginTop: 8 }]}>{e.reply ? `${name}: ${e.reply}` : $t("app.screens.pro.Pro.no_answer_yet", "No answer yet")}</Text></Card>)}</Section> : null}
    {toast}
  </Screen>;
}

/** Organisation enquiry inbox (owner/admin) */
export function OrgEnquiries() {
  const [status, setStatus] = useState('open'); const { toast, show } = useToast(); const { data, err, load } = useLoad<any>(`/org/enquiries?status=${status}`, [status]);
  const [to, setTo] = useState<string | null>(null); const [reply, setReply] = useState(''); const [busy, setBusy] = useState(false);
  const answer = (eid: string) => { if (busy) return; setBusy(true); call('POST', `/org/enquiries/${eid}`, { status: 'replied', reply: reply.trim() }).then(() => { setTo(null); setReply(''); show($t("app.screens.pro.Pro.reply_sent", "Reply sent")); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const mark = (eid: string, s: string) => call('POST', `/org/enquiries/${eid}`, { status: s }).then(() => { show(`Marked ${s}`); load(); }).catch(e => show(e.message, 'err'));
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.enquiries", "Enquiries")} />
    <Segmented options={[{ key: 'open', label: 'Open' }, { key: 'replied', label: 'Replied' }, { key: 'closed', label: 'Closed' }]} value={status} onChange={setStatus as any} />
    {err ? <LoadError msg={err} onRetry={load} /> : !data ? <SkeletonCard media={false} /> : !data.items.length ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.pro.Pro.nothing_here", "Nothing here.")}</Text> :
      data.items.map((e: any) => <Card key={e.id} style={{ marginTop: 8 }}>
        <Text style={T.h3}>{e.subject}</Text><Text style={T.small}>{e.from.name} {e.from.handle}{e.from.email ? ` · ${e.from.email}` : ''} · {e.topic} · {when(e.at)}</Text>
        <Text style={[T.body, { marginTop: 4 }]}>{e.message}</Text>
        {e.reply ? <Text style={[T.body, { marginTop: 8 }]}>{$t("app.screens.pro.Pro.you_replied", "Your reply:")} {e.reply}</Text> : null}
        {to === e.id ? <View style={{ marginTop: 8 }}><Field label={$t("app.screens.pro.Pro.reply", "Reply")} value={reply} onChangeText={setReply} multiline maxLength={2000} />
          <Btn small title={$t("app.screens.pro.Pro.send_reply", "Send reply")} disabled={busy || !reply.trim()} onPress={() => answer(e.id)} style={{ alignSelf: 'flex-start' }} /></View> : null}
        {status === 'open' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{to === e.id ? null : <Btn small title={$t("app.screens.pro.Pro.reply", "Reply")} onPress={() => { setReply(''); setTo(e.id); }} />}<Btn small kind="ghost" title={$t("app.screens.pro.Pro.mark_replied", "Mark replied")} onPress={() => mark(e.id, 'replied')} /><Btn small kind="ghost" title={$t("app.screens.pro.Pro.close", "Close")} onPress={() => mark(e.id, 'closed')} /></View> : null}
      </Card>)}
    {toast}
  </Screen>;
}

/** EM-21-013 my service offerings */
export function ProServices() {
  const { toast, show } = useToast(); const { data, err, load } = useLoad<any>('/me/services'); const [items, setItems] = useState<any[]>([]);
  useEffect(() => { if (data) setItems(data.items); }, [data]);
  if (err || !data) return <Screen><Header title={$t("app.screens.pro.Pro.my_services", "My services")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  if (!data.eligible) return <Screen><Header title={$t("app.screens.pro.Pro.my_services", "My services")} /><Text style={T.small}>{$t("app.screens.pro.Pro.offering_services_needs_a_verified_profe", "Offering services needs a verified professional profile or organisation.")}</Text></Screen>;
  const upd = (i: number, k: string, v: any) => setItems(items.map((x, j) => j === i ? { ...x, [k]: v } : x));
  const save = () => call('PUT', '/me/services', items.map(x => ({ ...x, durationMin: Number(x.durationMin) || 30, pricePaise: Math.round((Number(x.priceInr) || x.pricePaise / 100 || 0) * 100) })))
    .then(() => { show('Saved'); load(); }).catch(e => show(e.message, 'err'));
  return <Screen>
    <Header title={$t("app.screens.pro.Pro.my_services", "My services")} sub={$t("app.screens.pro.Pro.people_book_these_as_meeting_requests_yo", "People book these as meeting requests you accept")} />
    {items.map((s, i) => <Card key={s.id ?? i} style={{ marginBottom: 8 }}>
      <Field label={$t("app.screens.pro.Pro.title", "Title")} value={s.title} onChangeText={v => upd(i, 'title', v)} maxLength={100} />
      <Field label={$t("app.screens.pro.Pro.description", "Description")} value={s.description} onChangeText={v => upd(i, 'description', v)} multiline maxLength={2000} />
      <Field label={$t("app.screens.pro.Pro.minutes", "Minutes")} value={String(s.durationMin)} onChangeText={v => upd(i, 'durationMin', v)} keyboardType="number-pad" />
      <Field label={$t("app.screens.pro.Pro.price_0_free_paid_bookings_open_with_che", "Price ₹ (0 = free; paid bookings open with checkout)")} value={String(s.priceInr ?? s.pricePaise / 100)} onChangeText={v => upd(i, 'priceInr', v)} keyboardType="decimal-pad" />
      <ToggleRow label={$t("app.screens.pro.Pro.bookable", "Bookable")} value={s.active} onChange={v => upd(i, 'active', v)} />
    </Card>)}
    <Btn kind="ghost" small title={$t("app.screens.pro.Pro.add_a_service", "Add a service")} disabled={items.length >= 20} onPress={() => setItems([...items, { title: '', description: '', durationMin: 30, pricePaise: 0, mode: 'video', active: true }])} />
    <Btn title={$t("app.screens.pro.Pro.save", "Save")} onPress={save} style={{ marginTop: 8 }} />
    {toast}
  </Screen>;
}

/** EM-17-105 meeting booking — book a professional's service; confirmed meetings appear in MyMeetings */
export function BookService({ route, navigation }: any) {
  const handle = route?.params?.handle; const { toast, show } = useToast(); const { data, err, load } = useLoad<any>(`/users/${handle}/services`, [handle]);
  const [sid, setSid] = useState<string | null>(null); const [day, setDay] = useState(1); const [slot, setSlot] = useState<number | null>(null); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const days = Array.from({ length: 7 }, (_, i) => i + 1); const slots = [10, 11, 12, 14, 15, 16, 17, 18];
  const at = (d: number, h: number) => { const x = new Date(Date.now() + d * 86_400_000); const ist = new Date(`${x.toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })}T${String(h).padStart(2, '0')}:00:00+05:30`); return ist.getTime(); };
  const book = () => { if (!sid || slot == null) return; setBusy(true); call<any>('POST', `/users/${handle}/services/${sid}/book`, { startsAt: at(day, slot), note })
    .then(() => { show('Requested — they\'ll confirm'); navigation.navigate('MyMeetings'); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  if (err || !data) return <Screen><Header title={$t("app.screens.pro.Pro.book", "Book")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen>
    <Header title={`Book ${data.provider.name}`} sub={$t("app.screens.pro.Pro.times_in_ist", "Times in IST")} />
    {!data.items.length ? <Text style={T.small}>{$t("app.screens.pro.Pro.no_bookable_services_right_now", "No bookable services right now.")}</Text> : data.items.map((s: any) =>
      <Card key={s.id} style={{ marginBottom: 8, borderWidth: sid === s.id ? 2 : 0 }} onPress={s.canBook === false ? undefined : () => setSid(s.id)}>
        <Text style={T.h3}>{s.title}</Text><Text style={T.small}>{$t("app.screens.pro.Pro.n_min", "{n} min").replace('{n}', () => String(s.durationMin))} · {s.mode.replace('_', ' ')} · {inr(s.pricePaise)}</Text>
        {s.canBook === false ? <Text style={T.small}>{$t('app.screens.pro.Pro.pay_later', 'This one can’t be booked yet: paying isn’t open.')}</Text> : s.pricePaise ? <Text style={T.small}>{$t('app.screens.pro.Pro.pay_after', 'You pay only after they say yes to the time.')}</Text> : null}
        {s.description ? <Text style={[T.body, { marginTop: 4 }]}>{s.description}</Text> : null}<ReportFlag type="service" id={`${String(handle).replace(/^@/, '')}:${s.id}`} /></Card>)}
    {sid ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{days.map(d => <Chip key={d} label={date(new Date(Date.now() + d * 86_400_000), { weekday: 'short', day: 'numeric' })} active={day === d} onPress={() => setDay(d)} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{slots.map(h => <Chip key={h} label={`${h > 12 ? h - 12 : h}:00 ${h >= 12 ? 'PM' : 'AM'}`} active={slot === h} onPress={() => setSlot(h)} />)}</View>
      <Field label={$t("app.screens.pro.Pro.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={500} multiline />
      <Btn title={busy ? 'Requesting…' : 'Request booking'} disabled={busy || slot == null} onPress={book} style={{ marginTop: 8 }} />
    </> : null}
    {toast}
  </Screen>;
}

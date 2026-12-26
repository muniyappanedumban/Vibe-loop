/* R114 port (WorkDesk from 7a0fdc288, reduced to what the server has today): review queues.
   - Organisations (business accounts with a team): verify or reject, change seats. /admin/orgs (finance perm); you can't decide your own.
   - Professional profiles: verify or reject the badge. /admin/pro-verifications (moderation perm); you can't decide your own.
   - Job posts (released app): waiting for review or reported. /admin/hiring/jobs (moderation perm).
   Every decision needs a note, is kept in the history and tells the person. */
import { ask } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { ApiError, api, useApi } from '../api';
import { LoopReviews } from './LoopSessionReview';
import { MetaCells, MetaHead, useWorkMeta } from './WorkMeta';
import { byUrgency } from '../workMeta';
import { decisionBody, decisionProblem, isStale, questionLines, REASON_MAX, type HeldForm } from '../leadReview';
import { codeWord } from '../plainWords';

type Org = { page?: { handle: string; about?: string | null; live?: boolean; removed?: { hold?: boolean; reason: string } | null; taken?: { about?: string | null; logo?: string | null; cover?: string | null } | null } | null; legal?: Record<string, string> | null; orgId: string; name: string; businessStatus: string; seats?: number; members: number; verification: { status?: string; at?: number; note?: string; evidence?: string[] } };
type Pro = { userId: string; handle: string; name: string; headline?: string; skills: string[]; status?: string; at?: number; note?: string; kind?: string; evidence?: string[]; decidedBy?: string; decidedAt?: number };
type Job = { id: string; title: string; description?: string; employer?: { name?: string; verified?: boolean } | null; salaryMin?: number | null; salaryMax?: number | null; jobType: string; workMode: string; state?: string | null; status: string; at: number; waits?: boolean; reportList?: { reason: string; details?: string }[] };
const STATUSES = ['pending', 'verified', 'rejected', 'all'] as const;
const day = (t?: number) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' }) : '—');

function Decide({ busy, onDecide }: { busy: boolean; onDecide: (d: 'verified' | 'rejected', note: string) => void }) {
  const [note, setNote] = useState('');
  return <span className="row">
    <input aria-label="Decision note (shown to the person)" placeholder="Note (3–500, shown to them)" maxLength={500} value={note} onChange={e => setNote(e.target.value)} />
    <button className="btn sm" disabled={busy || note.trim().length < 3} onClick={() => onDecide('verified', note.trim())}>Verify</button>
    <button className="btn sm ghost" disabled={busy || note.trim().length < 3} onClick={() => onDecide('rejected', note.trim())}>Reject</button>
  </span>;
}

/** The files somebody sent as proof. Ours open through their case (each opening is audited); a web address opens in a new tab. */
const Files = ({ urls, of }: { urls?: string[]; of: string }) => { const { CaseFile } = KIT; return <>{(urls ?? []).map((u, i) => u.startsWith('/media/') ? <div key={u}><CaseFile url={`/admin/case-files/${of}/${encodeURIComponent(u.slice(7))}`} label={`file ${i + 1}`} /></div>
  : u.startsWith('https://') ? <div key={u}><a className="small" href={u} target="_blank" rel="noreferrer">Link {i + 1}</a></div> : null)}</>; };
const inr = (n: number) => `₹${n.toLocaleString('en-IN')}`;
const JOB_TABS = [['pending_review', 'Waiting'], ['reported', 'Reported'], ['open', 'Open'], ['held', 'On hold'], ['all', 'All']] as const;

function Jobs() {
  const { Card, Gate } = KIT; const [status, setStatus] = useState('pending_review'); const r = useApi<{ items: Job[] }>(`/admin/hiring/jobs?status=${status}`);
  const [notes, setNotes] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const wj = useWorkMeta('jobs');      // UX 49
  const decide = async (j: Job, decision: 'approve' | 'reject' | 'remove' | 'hold') => { setBusy(true); setMsg(''); try { await api(`/admin/hiring/jobs/${encodeURIComponent(j.id)}/review`, { method: 'POST', body: { decision, note: notes[j.id].trim() } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); r.reload(); } finally { setBusy(false); } };
  return <Card title="Job posts" extra={<div className="tabs">{JOB_TABS.map(([k, l]) => <button key={k} className={status === k ? 'on' : ''} aria-pressed={status === k} onClick={() => setStatus(k)}>{l}</button>)}</div>}>
    {msg || wj.msg ? <p className="small" role="status">{msg || wj.msg}</p> : null}
    <Gate rs={[r]}>{() => !r.data!.items.length ? <p className="muted small">Nothing here.</p> : <table className="tbl"><thead><tr><th>Job</th><th>Employer</th><th>Pay and type</th><th>Reports</th><th>Status</th><th>Decide</th><MetaHead wm={wj} /></tr></thead><tbody>
      {byUrgency(r.data!.items, j => wj.meta[j.id], j => j.at).map(j => { const ok = (notes[j.id] ?? '').trim().length >= 3 && !busy; const btn = (d: 'approve' | 'reject' | 'remove' | 'hold', l: string) => <button className={d === 'approve' ? 'btn sm' : 'btn sm ghost'} disabled={!ok} onClick={() => decide(j, d)}>{l}</button>;
        return <tr key={j.id}><td><b>{j.title}</b><div className="small muted">{(j.description ?? '').slice(0, 240)}</div></td><td>{j.employer?.name ?? '—'}{j.employer?.verified ? ' (verified)' : ''}</td>
          <td className="small">{[j.salaryMin ? inr(j.salaryMin) + (j.salaryMax ? `–${inr(j.salaryMax)}` : '') : '', j.jobType, j.workMode, j.state].filter(Boolean).join(' · ')}</td>
          <td className="small">{j.reportList?.length ? j.reportList.map((x, i) => <div key={i}>{x.reason}{x.details ? `: ${x.details}` : ''}</div>) : '—'}</td><td>{j.status.replace(/_/g, ' ')}<div className="small muted">{day(j.at)}</div></td>
          <td><span className="row"><input aria-label={`Note for ${j.title}`} placeholder="Note (3–300)" maxLength={300} value={notes[j.id] ?? ''} onChange={e => setNotes({ ...notes, [j.id]: e.target.value })} />
            {['pending_review', 'rejected', 'removed', 'held'].includes(j.status) ? btn('approve', j.status === 'held' ? 'End the hold' : 'Approve') : j.waits || (j.status === 'open' && j.reportList?.length) ? btn('approve', 'Keep it') : null}{j.status === 'pending_review' ? btn('reject', 'Reject') : null}{j.status === 'open' || j.waits ? btn('hold', 'Hold') : null}{['open', 'paused', 'held'].includes(j.status) ? btn('remove', 'Remove') : null}</span></td><MetaCells wm={wj} id={j.id} at={j.at} label={j.title} /></tr>; })}</tbody></table>}</Gate></Card>;
}

export function WorkDesk() {
  const { Card, Pill } = KIT;
  const [os, setOs] = useState<string>('pending'); const [ps, setPs] = useState<string>('pending');
  const [orgs, setOrgs] = useState<Org[] | null>(null); const [pros, setPros] = useState<Pro[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [seat, setSeat] = useState<Record<string, string>>({});
  const wo = useWorkMeta('orgs'), wp = useWorkMeta('pros'), wf = useWorkMeta('leadforms');      // UX 49: waiting, priority, owner, due
  const [noOrgs, setNoOrgs] = useState(false); const [forms, setForms] = useState<HeldForm[] | null>(null); const [why, setWhy] = useState<Record<string, string>>({});
  const load = useCallback(async () => {
    try { setForms((await api<{ items: HeldForm[] }>('/admin/lead-forms/review?limit=100')).items); } catch (e) { setForms([]); setMsg((e as Error).message); }
    try { setOrgs((await api<{ items: Org[] }>(`/admin/orgs?status=${os}`)).items); } catch (e) { if (e instanceof ApiError && e.status === 403) setNoOrgs(true); else { setOrgs([]); setMsg((e as Error).message); } }   // organisations are for finance staff
    try { setPros((await api<{ items: Pro[] }>(`/admin/pro-verifications?status=${ps}`)).items); } catch (e) { setPros([]); setMsg((e as Error).message); }
  }, [os, ps]);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(ok); await load(); }
    catch (e) { setMsg(e instanceof ApiError && isStale(e.status) ? 'The form changed while you were reading it. The list is reloaded: read it again.' : (e as Error).message); if (e instanceof ApiError && isStale(e.status)) await load(); }
    finally { setBusy(false); } };
  const decide = (f: HeldForm, action: 'approve' | 'refuse') => run(() => api(`/admin/lead-forms/${encodeURIComponent(f.id)}/review`, { method: 'POST', body: decisionBody(f, action, why[f.id] ?? '') }), `${f.name}: ${action === 'approve' ? 'approved' : 'refused'}`);
  const tabs = (v: string, set: (s: string) => void) => <div className="tabs">{STATUSES.map(s => <button key={s} className={v === s ? 'on' : ''} aria-pressed={v === s} onClick={() => set(s)}>{codeWord(s)}</button>)}</div>;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}{[wo, wp, wf].map(w => w.msg).filter(Boolean).map((m, i) => <p key={i} className="small" role="status">{m}</p>)}
    {noOrgs ? null : <Card title={`Organisations · ${orgs?.length ?? '…'}`} extra={tabs(os, setOs)}>
      <table className="tbl"><thead><tr><th>Organisation</th><th>Business</th><th>Members / seats</th><th>Asked</th><th>Status</th><th>Decide</th><th>Seats</th><MetaHead wm={wo} /></tr></thead><tbody>
        {byUrgency(orgs ?? [], o => wo.meta[o.orgId], o => o.verification.at).map(o => <tr key={o.orgId}><td>{o.name}{o.page ? <div className="small">@{o.page.handle} · {o.page.removed?.hold ? `page taken down: ${o.page.removed.reason}` : o.page.live ? 'page is on' : 'page is off'}{o.page.about ? ` · ${o.page.about}` : ''}{' '}
            <button className="btn sm ghost" disabled={busy} onClick={async () => { const hold = !o.page?.removed?.hold; const reason = (await ask(hold ? 'Why is the page taken down? The business reads this.' : 'Why may it go up again? The business reads this.') ?? '').trim();
              if (reason.length >= 3) run(() => api(`/admin/orgs/${encodeURIComponent(o.orgId)}/page/remove`, { method: 'POST', body: { reason, hold } }), `${o.name}: ${hold ? 'page taken down' : 'page allowed again'}`); }}>{o.page.removed?.hold ? 'Allow again' : 'Take page down'}</button>
            {o.page.taken ? <div className="muted">What was on it: {o.page.taken.about || 'no text'}<Files urls={[o.page.taken.logo, o.page.taken.cover].filter((x): x is string => !!x)} of={`org/${encodeURIComponent(o.orgId)}`} /></div> : null}</div> : null}<div className="small muted">{[o.legal?.legalName, o.legal?.address, ...['gstin', 'cin', 'udyam'].map(k => o.legal?.[k] ? `${k.toUpperCase()} ${o.legal[k]}` : '')].filter(Boolean).join(' · ')}</div>{o.verification.status === 'pending' && o.verification.note ? <div className="small">They say: {o.verification.note}</div> : null}<Files urls={o.verification.evidence} of={`org/${encodeURIComponent(o.orgId)}`} /></td><td>{o.businessStatus}</td><td>{o.members} / {o.seats ?? '—'}</td><td>{day(o.verification.at)}</td>
          <td><Pill tone={o.verification.status === 'verified' ? 'mint' : o.verification.status === 'rejected' ? 'coral' : 'amber'}>{o.verification.status ?? '—'}</Pill></td>
          <td>{o.verification.status === 'pending' ? <Decide busy={busy} onDecide={(d, note) => run(() => api(`/admin/orgs/${encodeURIComponent(o.orgId)}/verify`, { method: 'POST', body: { decision: d, note } }), `${o.name}: ${d}`)} /> : (o.verification.note ?? '')}</td>
          <td><span className="row"><input aria-label={`Seats for ${o.name}`} type="number" min={1} max={10000} value={seat[o.orgId] ?? ''} placeholder={String(o.seats ?? '')} onChange={e => setSeat({ ...seat, [o.orgId]: e.target.value })} />
            <button className="btn sm ghost" disabled={busy || !(Number(seat[o.orgId]) >= 1)} onClick={async () => { const reason = await ask('Reason for the seat change (3–300)') ?? '';
              if (reason.trim().length >= 3) run(() => api(`/admin/orgs/${encodeURIComponent(o.orgId)}/seats`, { method: 'PUT', body: { seats: Number(seat[o.orgId]), reason: reason.trim() } }), `${o.name}: seats changed`); }}>Set</button></span></td><MetaCells wm={wo} id={o.orgId} at={o.verification.at} label={o.name} /></tr>)}
        {orgs && !orgs.length ? <tr><td colSpan={wo.ok ? 11 : 7} className="muted small">Nothing here.</td></tr> : null}
      </tbody></table>
    </Card>}
    <Card title={`Professional profiles · ${pros?.length ?? '…'}`} extra={tabs(ps, setPs)}>
      <table className="tbl"><thead><tr><th>Person</th><th>Headline</th><th>Skills</th><th>Asked</th><th>Status</th><th>Decide</th><MetaHead wm={wp} /></tr></thead><tbody>
        {byUrgency(pros ?? [], p => wp.meta[p.userId], p => p.at).map(p => <tr key={p.userId}><td>{p.name} <span className="muted small">{p.handle}</span></td><td>{p.headline ?? '—'}{p.kind ? <div className="small muted">Proof: {p.kind.replace(/_/g, ' ')}</div> : null}{p.status === 'pending' && p.note ? <div className="small">Their note: {p.note}</div> : null}<Files urls={p.evidence} of={`person/${encodeURIComponent(p.userId)}`} /></td><td>{p.skills.join(', ') || '—'}</td><td>{day(p.at)}</td>
          <td><Pill tone={p.status === 'verified' ? 'mint' : p.status === 'rejected' ? 'coral' : 'amber'}>{p.status ?? '—'}</Pill></td>
          <td>{p.status === 'pending' ? <Decide busy={busy} onDecide={(d, note) => run(() => api(`/admin/pro-verifications/${encodeURIComponent(p.userId)}`, { method: 'POST', body: { decision: d, note } }), `${p.handle}: ${d}`)} /> : <>{p.note ?? ''}{p.decidedBy ? <div className="small muted">{p.decidedBy}, {day(p.decidedAt)}</div> : null}</>}</td><MetaCells wm={wp} id={p.userId} at={p.at} label={p.handle} /></tr>)}
        {pros && !pros.length ? <tr><td colSpan={wp.ok ? 10 : 6} className="muted small">Nothing here.</td></tr> : null}
      </tbody></table>
    </Card>
    <Card title={`Lead forms waiting for review · ${forms?.length ?? '…'}`}>
      <p className="muted small">Only while Lead form review is ON: a new or edited form is held until approved. A refusal needs a reason, which the owner sees; your name is never shown to them.
        If the owner edits the form while you read it, the decision is refused and the list reloads.</p>
      <table className="tbl"><thead><tr><th>Form</th><th>Owner</th><th>Questions</th><th>Asked</th><th>Decide</th><MetaHead wm={wf} /></tr></thead><tbody>
        {byUrgency(forms ?? [], f => wf.meta[f.id], f => f.at).map(f => { const r = why[f.id] ?? ''; return <tr key={`${f.id}:${f.seen}`}><td>{f.name} <span className="muted small">v{f.seen}{f.purpose ? ` · ${f.purpose}` : ''}</span></td>
          <td>{f.owner.handle ?? f.owner.id}</td><td><ul className="small">{questionLines(f).map((l, i) => <li key={i}>{l}</li>)}</ul></td><td>{day(f.at)}</td>
          <td><span className="row"><input aria-label={`Reason for ${f.name} (shown to the owner)`} placeholder="Reason (needed to refuse)" maxLength={REASON_MAX} value={r} onChange={e => setWhy({ ...why, [f.id]: e.target.value })} />
            <button className="btn sm" disabled={busy || !!decisionProblem('approve', r)} onClick={() => decide(f, 'approve')}>Approve</button>
            <button className="btn sm ghost" disabled={busy || !!decisionProblem('refuse', r)} onClick={() => decide(f, 'refuse')}>Refuse</button></span></td><MetaCells wm={wf} id={f.id} at={f.at} label={f.name} /></tr>; })}
        {forms && !forms.length ? <tr><td colSpan={wf.ok ? 9 : 5} className="muted small">Nothing waiting.</td></tr> : null}
      </tbody></table>
    </Card>
    <Jobs /><LoopReviews />
  </div>;
}

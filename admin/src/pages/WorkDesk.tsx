/* Vibe Work desk (EM-02-016 / EM-02-017): staff review for the professional section — job posts waiting for review or
   reported, professional-profile verifications, organisation verifications and seats. Every decision needs a note and is
   in the Paper Trail; staff can't decide their own job or verification (the server refuses). Evidence files open through
   the normal signed media route. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, ApiError, useApi } from '../api';
import { decisionBody, decisionProblem, isStale, questionLines, REASON_MAX, type HeldForm } from '../leadReview';

const when = (t?: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
type Tab = 'jobs' | 'pros' | 'orgs' | 'forms';
const day = (t?: number) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' }) : '—');

function useDecide(reload: () => void) {
  const [notes, setNotes] = useState<Record<string, string>>({}); const [busy, setBusy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const run = async (id: string, path: string, body: object) => {
    setBusy(id); setMsg(null);
    try { await api(path, { method: 'POST', body }); setMsg('Saved'); reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(null); }
  };
  const note = (id: string) => (notes[id] ?? '').trim();
  const input = (id: string) => <input aria-label="Decision note" placeholder="Note (required)" value={notes[id] ?? ''} onChange={e => setNotes(n => ({ ...n, [id]: e.target.value }))} style={{ minWidth: 200 }} />;
  return { run, note, input, busy, msg };
}

function Jobs() {
  const { Card, Pill } = KIT; const [status, setStatus] = useState('pending_review');
  const list = useApi<{ items: any[] }>(`/admin/hiring/jobs?status=${status}`); const d = useDecide(list.reload);
  return <Card title="Job posts" extra={<div className="row">{['pending_review', 'reported', 'open', 'all'].map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} onClick={() => setStatus(s)}>{s.replace('_', ' ')}</button>)}</div>}>
    {d.msg ? <p className="small">{d.msg}</p> : null}
    {list.error ? <p className="muted">{list.error}</p> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">Nothing here.</p> :
      <table className="mt"><thead><tr><th>Job</th><th>Employer</th><th>Pay / type</th><th>Reports</th><th>Status</th><th /></tr></thead><tbody>
        {list.data.items.map(j => <tr key={j.id}>
          <td><b>{j.title}</b><div className="small muted" style={{ maxWidth: 360 }}>{(j.description ?? '').slice(0, 240)}</div></td>
          <td className="small">{j.employer?.name ?? '—'}{j.employer?.verified ? ' · verified' : ''}</td>
          <td className="small">{j.salaryMin ? `₹${j.salaryMin.toLocaleString('en-IN')}` : '—'}{j.salaryMax ? `–₹${j.salaryMax.toLocaleString('en-IN')}` : ''} · {j.jobType} · {j.workMode}{j.state ? ` · ${j.state}` : ''}</td>
          <td className="small">{(j.reportList ?? []).length ? (j.reportList as any[]).map((r, i) => <div key={i}>{r.reason}{r.details ? `: ${r.details}` : ''}</div>) : '—'}</td>
          <td><Pill tone={j.status === 'open' ? 'green' : j.status === 'pending_review' ? 'amber' : 'red'}>{j.status}</Pill><div className="small muted">{when(j.at)}</div></td>
          <td><div className="row" style={{ gap: 6 }}>{d.input(j.id)}
            {j.status !== 'open' ? <button className="btn sm prism" disabled={d.busy === j.id || d.note(j.id).length < 3} onClick={() => d.run(j.id, `/admin/hiring/jobs/${j.id}/review`, { decision: 'approve', note: d.note(j.id) })}>Approve</button> : null}
            {j.status === 'pending_review' ? <button className="btn sm ghost" disabled={d.busy === j.id || d.note(j.id).length < 3} onClick={() => d.run(j.id, `/admin/hiring/jobs/${j.id}/review`, { decision: 'reject', note: d.note(j.id) })}>Reject</button> : null}
            {j.status === 'open' || j.status === 'paused' ? <button className="btn sm ghost" disabled={d.busy === j.id || d.note(j.id).length < 3} onClick={() => d.run(j.id, `/admin/hiring/jobs/${j.id}/review`, { decision: 'remove', note: d.note(j.id) })}>Remove</button> : null}
          </div></td></tr>)}
      </tbody></table>}
    <p className="muted small">Jobs that ask candidates for any fee or deposit are refused automatically; reported jobs pause after repeated reports.</p>
  </Card>;
}

function Pros() {
  const { Card, Pill } = KIT; const [status, setStatus] = useState('pending');
  const list = useApi<{ items: any[] }>(`/admin/pro-verifications?status=${status}`); const d = useDecide(list.reload);
  return <Card title="Professional profile verification" extra={<div className="row">{['pending', 'verified', 'rejected', 'all'].map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} onClick={() => setStatus(s)}>{s}</button>)}</div>}>
    {d.msg ? <p className="small">{d.msg}</p> : null}
    {list.error ? <p className="muted">{list.error}</p> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">Nothing {status}.</p> :
      <table className="mt"><thead><tr><th>Person</th><th>Kind</th><th>Note</th><th>Evidence</th><th>Status</th><th /></tr></thead><tbody>
        {list.data.items.map(r => <tr key={r.userId}>
          <td><b>{r.name}</b> <span className="small muted">{r.handle}</span><div className="small muted">{r.headline}</div></td>
          <td className="small">{r.kind}</td><td className="small" style={{ maxWidth: 280 }}>{r.note}</td>
          <td className="small">{(r.evidence ?? []).map((u: string, i: number) => <div key={u}><a href={u} target="_blank" rel="noreferrer">File {i + 1}</a></div>)}</td>
          <td><Pill tone={r.status === 'verified' ? 'green' : r.status === 'pending' ? 'amber' : 'red'}>{r.status}</Pill><div className="small muted">{when(r.at)}</div></td>
          <td>{r.status === 'pending' ? <div className="row" style={{ gap: 6 }}>{d.input(r.userId)}
            <button className="btn sm prism" disabled={d.busy === r.userId || d.note(r.userId).length < 3} onClick={() => d.run(r.userId, `/admin/pro-verifications/${r.userId}`, { decision: 'verified', note: d.note(r.userId) })}>Verify</button>
            <button className="btn sm ghost" disabled={d.busy === r.userId || d.note(r.userId).length < 3} onClick={() => d.run(r.userId, `/admin/pro-verifications/${r.userId}`, { decision: 'rejected', note: d.note(r.userId) })}>Reject</button>
          </div> : <span className="small muted">{r.decidedBy} · {when(r.decidedAt)}</span>}</td></tr>)}
      </tbody></table>}
  </Card>;
}

function Orgs() {
  const { Card, Pill } = KIT; const [status, setStatus] = useState('pending');
  const list = useApi<{ items: any[] }>(`/admin/orgs?status=${status}`); const d = useDecide(list.reload);
  const [seats, setSeats] = useState<Record<string, string>>({});
  const saveSeats = async (oid: string) => { try { await api(`/admin/orgs/${oid}/seats`, { method: 'PUT', body: { seats: Number(seats[oid]), reason: d.note(oid) || 'seat change' } }); list.reload(); } catch (e) { alert((e as Error).message); } };
  return <Card title="Organisation verification" extra={<div className="row">{['pending', 'verified', 'rejected', 'all'].map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} onClick={() => setStatus(s)}>{s}</button>)}</div>}>
    {d.msg ? <p className="small">{d.msg}</p> : null}
    {list.error ? <p className="muted">{list.error}</p> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">Nothing {status}.</p> :
      <table className="mt"><thead><tr><th>Organisation</th><th>Legal identity</th><th>Evidence</th><th>Seats</th><th>Status</th><th /></tr></thead><tbody>
        {list.data.items.map(o => <tr key={o.orgId}>
          <td><b>{o.name}</b><div className="small muted">{o.members} member(s) · business {o.businessStatus}</div></td>
          <td className="small">{o.legal?.legalName}<div className="muted">{o.legal?.address}</div>{['gstin', 'cin', 'udyam'].filter(k => o.legal?.[k]).map(k => <div key={k}>{k.toUpperCase()} <code>{o.legal[k]}</code></div>)}</td>
          <td className="small">{(o.verification?.evidence ?? []).map((u: string, i: number) => <div key={u}><a href={u} target="_blank" rel="noreferrer">File {i + 1}</a></div>)}</td>
          <td className="small"><input aria-label="Seats" style={{ width: 70 }} value={seats[o.orgId] ?? String(o.seats ?? '')} onChange={e => setSeats(s => ({ ...s, [o.orgId]: e.target.value }))} /> <button className="btn sm ghost" onClick={() => saveSeats(o.orgId)}>Set</button></td>
          <td><Pill tone={o.verification?.status === 'verified' ? 'green' : o.verification?.status === 'pending' ? 'amber' : 'red'}>{o.verification?.status ?? 'none'}</Pill></td>
          <td>{o.verification?.status === 'pending' ? <div className="row" style={{ gap: 6 }}>{d.input(o.orgId)}
            <button className="btn sm prism" disabled={d.busy === o.orgId || d.note(o.orgId).length < 3} onClick={() => d.run(o.orgId, `/admin/orgs/${o.orgId}/verify`, { decision: 'verified', note: d.note(o.orgId) })}>Verify</button>
            <button className="btn sm ghost" disabled={d.busy === o.orgId || d.note(o.orgId).length < 3} onClick={() => d.run(o.orgId, `/admin/orgs/${o.orgId}/verify`, { decision: 'rejected', note: d.note(o.orgId) })}>Reject</button>
          </div> : null}</td></tr>)}
      </tbody></table>}
    <p className="muted small">Registration numbers are shown to staff only; the public company page says only which ones were verified.</p>
  </Card>;
}

/** Lead forms held for review (features.leadFormReview): approve, or refuse with a reason the owner sees. */
function LeadForms() {
  const { Card } = KIT; const [why, setWhy] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const list = useApi<{ items: HeldForm[] }>('/admin/lead-forms/review?limit=100'); const forms = list.data?.items;
  const decide = async (f: HeldForm, action: 'approve' | 'refuse') => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/lead-forms/${encodeURIComponent(f.id)}/review`, { method: 'POST', body: decisionBody(f, action, why[f.id] ?? '') }); setMsg(`${f.name}: ${action === 'approve' ? 'approved' : 'refused'}`); list.reload(); }
    catch (e) { const stale = e instanceof ApiError && isStale(e.status); setMsg(stale ? 'The form changed while you were reading it. The list is reloaded: read it again.' : (e as Error).message); if (stale) list.reload(); }
    finally { setBusy(false); }
  };
  return <>
    {msg || list.error ? <p className="small" role="status">{msg ?? list.error}</p> : null}
    <Card title={`Lead forms waiting for review · ${forms?.length ?? '…'}`}>
      <p className="muted small">Only while Lead form review is ON: a new or edited form is held until approved. A refusal needs a reason, which the owner sees; your name is never shown to them.
        If the owner edits the form while you read it, the decision is refused and the list reloads.</p>
      <table className="tbl"><thead><tr><th>Form</th><th>Owner</th><th>Questions</th><th>Asked</th><th>Decide</th></tr></thead><tbody>
        {(forms ?? []).map(f => { const r = why[f.id] ?? ''; return <tr key={`${f.id}:${f.seen}`}><td>{f.name} <span className="muted small">v{f.seen}{f.purpose ? ` · ${f.purpose}` : ''}</span></td>
          <td>{f.owner.handle ?? f.owner.id}</td><td><ul className="small">{questionLines(f).map((l, i) => <li key={i}>{l}</li>)}</ul></td><td>{day(f.at)}</td>
          <td><span className="row"><input aria-label={`Reason for ${f.name} (shown to the owner)`} placeholder="Reason (needed to refuse)" maxLength={REASON_MAX} value={r} onChange={e => setWhy({ ...why, [f.id]: e.target.value })} />
            <button className="btn sm" disabled={busy || !!decisionProblem('approve', r)} onClick={() => decide(f, 'approve')}>Approve</button>
            <button className="btn sm ghost" disabled={busy || !!decisionProblem('refuse', r)} onClick={() => decide(f, 'refuse')}>Refuse</button></span></td></tr>; })}
        {forms && !forms.length ? <tr><td colSpan={5} className="muted small">Nothing waiting.</td></tr> : null}
      </tbody></table>
    </Card>
  </>;
}

export function WorkDesk() {
  const [tab, setTab] = useState<Tab>('jobs');
  return <div className="grid">
    <div className="row">{([['jobs', 'Job posts'], ['pros', 'Professionals'], ['orgs', 'Organisations'], ['forms', 'Lead forms']] as const).map(([k, v]) =>
      <button key={k} className={'btn sm ' + (tab === k ? 'prism' : 'ghost')} onClick={() => setTab(k)}>{v}</button>)}</div>
    {tab === 'jobs' ? <Jobs /> : tab === 'pros' ? <Pros /> : tab === 'orgs' ? <Orgs /> : <LeadForms />}
  </div>;
}

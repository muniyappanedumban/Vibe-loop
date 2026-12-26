/* Fraud flags (MC7): money patterns the server found, and what staff decide. GET /admin/risk/flags|summary|settings, POST …/scan, …/resolve.
   Reading: finance.read. Deciding: finance.write; the server asks you to confirm it's you and writes every decision in the audit log. */
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { KINDS, LIMITS, evidence, fits, kept, shown } from '../riskFlags';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { SavedFilterBar } from './SavedFilterBar';

type Flag = { id: string; kind: string; severity: string; subjectType: string; subjectId: string; subjectHandle: string | null; evidence: Record<string, unknown>; status: string; action: string; reviewedBy: string | null; note: string; at: number; likely?: { score: number; why: string[] } };
type Sum = { open: Record<string, number>; payoutHolds: number; riskHolds: number };
type Settings = Record<string, number | boolean>;
const ACTIONS: [string, string, string][] = [['dismiss', 'Nothing wrong', 'Closes the flag and ends the payout hold it put on.'], ['confirm', 'Confirm', 'Marks the flag as real.'],
  ['hold', 'Hold payouts', 'Payouts of this account wait until released.'], ['release', 'Release payouts', 'Ends the hold and closes the flag.'], ['suspend', 'Suspend account', 'Signs the person out everywhere, stops the account and holds its payouts.']];
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const TONE: Record<string, string> = { high: 'red', medium: 'amber', low: 'gray' };

function Limits({ can }: { can: boolean }) {
  const { Gate, Toggle } = KIT; const r = useApi<Settings>('/admin/risk/settings');
  const [edit, setEdit] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const put = async (body: Settings) => { setBusy(true); setMsg(''); try { await api('/admin/risk/settings', { method: 'PUT', body }); setEdit({}); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Gate rs={[r]}>{() => { const s = r.data!; return <div className="mt">
    {([['enabled', 'Check by itself'], ['autoHoldOnHigh', 'Hold a creator’s payouts at once on a high flag'], ['adClickCheck', 'Check ad clicks once a day'], ['couponCheck', 'Check coupons for several accounts on one device'], ['failedCheck', 'Check for many payments that didn’t go through'],
      ['bookingCheck', 'Check for people who often don’t come or call off'], ['driverCheck', 'Check for odd deliveries and lifts'], ['inviteCheck', 'Check invited accounts on one phone'], ['signupCheck', 'Check for many new accounts on one phone'], ['staffCheck', 'Check for odd changes by staff']] as const).map(([k, l]) =>
      <div key={k} className="row" style={{ marginBottom: 8 }}><Toggle label={l} on={!!s[k]} disabled={busy || !can} onClick={() => put({ [k]: !s[k] })} /><span className="small">{l}</span></div>)}
    <table className="mt stack"><tbody>{LIMITS.map(([k, l, u]) => <tr key={k}><td><label htmlFor={`risk-${k}`}>{l}</label></td>
      <td className="r"><input id={`risk-${k}`} type="number" min={0} step="any" style={{ width: 120 }} disabled={!can} value={edit[k] ?? shown(Number(s[k]), u)} onChange={e => setEdit({ ...edit, [k]: e.target.value })} /></td></tr>)}</tbody></table>
    <button className="btn sm" disabled={busy || !can || !Object.keys(edit).length} onClick={() => put(Object.fromEntries(LIMITS.filter(([k]) => k in edit).map(([k, , u]) => [k, kept(edit[k], u)])))}>Save limits</button>
    {msg ? <span className="small" role="status"> {msg}</span> : null}</div>; }}</Gate>;
}

/** What staff looked at and found for one warning (switch riskCases: OFF, nothing is shown). Notes can't be changed or taken away. */
function CaseNotes({ id, can, label }: { id: string; can: boolean; label: string }) {
  const [open, setOpen] = useState(false); const [c, setC] = useState<{ notes: { by: string; at: number; text: string }[] } | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const path = `/admin/risk/flags/${encodeURIComponent(id)}`;
  const run = async (f: () => Promise<{ notes: { by: string; at: number; text: string }[] }>) => { setBusy(true); setMsg(''); try { setC(await f()); setText(''); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div><button type="button" className="linkbtn" aria-expanded={open} aria-label={`Notes about ${label}`} onClick={() => { setOpen(!open); if (!open) void run(() => api(`${path}/case`)); }}>{open ? 'Close notes' : 'Notes'}</button>
    {open ? <>{c?.notes.map((n, i) => <p key={i} className="small" style={{ margin: '4px 0' }}><b>{n.by}</b> <span className="muted">{when(n.at)}</span><br />{n.text}</p>)}
      {c && !c.notes.length ? <p className="small muted">No notes yet. Write what you looked at and what you found.</p> : null}
      {can && c ? <div className="row"><input aria-label="New note" placeholder="What did you look at?" maxLength={500} value={text} onChange={e => setText(e.target.value)} />
        <button type="button" className="btn sm" disabled={busy || text.trim().length < 2} onClick={() => run(() => api(`${path}/notes`, { method: 'POST', body: { text: text.trim() } }))}>Add note</button></div> : null}
      {msg ? <p className="small" role="status">{msg}</p> : null}</> : null}</div>;
}

export function RiskFlags() {
  const cases = useApi<unknown[]>('/admin/risk/cases');      // answers only while riskCases is on
  const { Card, Gate, Pill } = KIT; const first = useUrgentFirst('risk');
  const [status, setStatus] = useState('open'); const [kind, setKind] = useState(''); const [limits, setLimits] = useState(false); const [likely, setLikely] = useState(false);
  const list = useApi<Flag[]>(`/admin/risk/flags?status=${status}${kind ? `&kind=${kind}` : ''}${likely ? '&sort=likely' : ''}`); const sum = useApi<Sum>('/admin/risk/summary');
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('finance.write');
  const [open, setOpen] = useState<string | null>(null); const [act, setAct] = useState('dismiss'); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await fn()); list.reload(); sum.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const scan = () => go(async () => { const r = await api<{ newFlags?: number }>('/admin/risk/scan', { method: 'POST' }); return `Checked: ${r.newFlags ?? 0} new`; });
  const decide = async (f: Flag) => { if (act === 'suspend' && !await sure(`Suspend ${f.subjectHandle ?? 'this account'}?`)) return;
    void go(async () => { await api(`/admin/risk/flags/${encodeURIComponent(f.id)}/resolve`, { method: 'POST', body: { action: act, note: note.trim() } }); setOpen(null); setNote(''); return 'Saved successfully.'; }); };
  return <Card title="Fraud warnings" extra={<div className="row">
    {sum.data ? <>{(['high', 'medium', 'low'] as const).map(s => sum.data!.open[s] ? <Pill key={s} tone={TONE[s]}>{sum.data!.open[s]} {s}</Pill> : null)}<span className="small muted">{sum.data.payoutHolds} payout hold{sum.data.payoutHolds === 1 ? '' : 's'}</span></> : null}
    {can ? <button className="btn sm" disabled={busy} onClick={scan}>Check now</button> : null}
    <button className="btn sm ghost" aria-expanded={limits} onClick={() => setLimits(!limits)}>Limits</button></div>}>
    {limits ? <Limits can={can} /> : null}
    <div className="row mt"><select aria-label="State" value={status} onChange={e => setStatus(e.target.value)}><option value="open">Open</option><option value="confirmed">Confirmed</option><option value="dismissed">Closed</option></select>
      <select aria-label="Kind" value={kind} onChange={e => setKind(e.target.value)}><option value="">Every kind</option>{Object.entries(KINDS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      {likely || list.data?.some(f => f.likely) ? <button className={'btn sm ' + (likely ? '' : 'ghost')} aria-pressed={likely} onClick={() => setLikely(!likely)}>Likeliest first</button> : null}</div>
    <SavedFilterBar table="risk" f={{ status: [status, setStatus, 'open'], kind: [kind, setKind], likely: [likely ? 'yes' : '', v => setLikely(!!v)] }} />
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[list]}>{() => list.data!.length ? <table className="mt stack"><thead><tr><th>What</th><th>Account</th><th>When</th><th /></tr></thead><tbody>{first(list.data!, f => f.status === 'open' && f.id).map(f => <tr key={f.id}>
      <td><Pill tone={TONE[f.severity] ?? 'gray'}>{f.severity}</Pill> <b>{KINDS[f.kind] ?? f.kind}</b><br /><small className="muted">{evidence(f.evidence)}</small>
        {f.likely ? <><br /><small>{Math.round(f.likely.score * 100)}% likely real{f.likely.why.length ? `: ${f.likely.why.join(', ')}` : ''}</small></> : null}
        {f.action === 'auto_hold' ? <><br /><small>Payouts were put on hold by the check</small></> : null}{f.reviewedBy ? <><br /><small>{f.reviewedBy}: {f.note}</small></> : null}{f.status === 'open' ? <WorkLine q="risk" id={f.id} at={f.at} label={KINDS[f.kind] ?? f.kind} /> : null}{cases.data ? <CaseNotes id={f.id} can={can} label={KINDS[f.kind] ?? f.kind} /> : null}</td>
      <td>{f.subjectHandle ?? <code>{f.subjectId}</code>}</td><td className="small">{when(f.at)}</td>
      <td className="r">{!can ? null : open !== f.id ? <button className="btn sm ghost" onClick={() => { setOpen(f.id); setAct('dismiss'); setNote(''); }}>Decide</button> : <div className="grid" style={{ gap: 6 }}>
        <select aria-label="Decision" value={act} onChange={e => setAct(e.target.value)}>{ACTIONS.filter(([a]) => fits(f, a, me.data?.perms ?? [])).map(([a, l]) => <option key={a} value={a}>{l}</option>)}</select>
        <small className="muted">{ACTIONS.find(([a]) => a === act)?.[2]}</small>
        <input aria-label="Reason" placeholder="Why (goes in the audit log)" maxLength={300} value={note} onChange={e => setNote(e.target.value)} />
        <div className="row end"><button className={'btn sm ' + (act === 'suspend' ? 'danger' : '')} disabled={busy || note.trim().length < 3} onClick={() => decide(f)}>Save</button><button className="btn sm ghost" onClick={() => setOpen(null)}>Cancel</button></div></div>}</td></tr>)}</tbody></table>
      : <p className="muted">No warnings here.</p>}</Gate>
  </Card>;
}

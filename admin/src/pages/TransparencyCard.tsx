/* Audit A/L3: publish the half-yearly transparency report (GET/PUT /admin/transparency, privacy perm; features.transparencyReport, OFF: the card isn't there). */
import { Off } from '../TurnOn';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Report = { complaints: number | null; kinds: Record<string, number>; answeredInTime: number | null; solvedInTime: number | null; acted: number | null; appeals: number | null; appealsWon: number | null };
type Data = { half: string; over: boolean; report: Report; published: { at: number; report: Report } | null };
const now = new Date(); const halves = Array.from({ length: 6 }, (_, i) => { const n = now.getFullYear() * 2 + (now.getMonth() > 5 ? 1 : 0) - 1 - i; return `${Math.floor(n / 2)}-H${(n % 2) + 1}`; });
const name = (h: string) => `${h.endsWith('1') ? 'January to June' : 'July to December'} ${h.slice(0, 4)}`;
const count = (n: number | null) => n === null ? 'fewer than 10' : n.toLocaleString('en-IN'); const pct = (n: number | null) => n === null ? 'too few to show' : `${n}%`;

export function TransparencyCard() {
  const { Card, Pill } = KIT; const [half, setHalf] = useState(halves[0]); const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const q = useApi<Data>(`/admin/transparency?half=${half}`); const d = q.data?.half === half ? q.data : null; const r = d?.report;
  if (!q.data) return q.error ? <Off r={q} /> : <p className="muted" role="status">Loading…</p>;
  const go = async (publish: boolean) => { if (busy || !d) return; setBusy(true); setMsg('');
    try { await api('/admin/transparency', { method: 'PUT', body: { half, publish, seen: publish ? d.report : null, reason } }); setReason(''); setMsg(publish ? 'Published on the public website.' : 'Taken off the public website.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); q.reload(); } };
  const rows: [string, string][] = r ? [['Complaints received', count(r.complaints)], ...Object.entries(r.kinds).map(([k, n]): [string, string] => [`· ${k.replace(/_/g, ' ')}`, count(n)]), ['Answered in time', pct(r.answeredInTime)], ['Solved in time', pct(r.solvedInTime)],
    ['Action taken', pct(r.acted)], ['Appeals', count(r.appeals)], ['Decisions changed after an appeal', pct(r.appealsWon)]] : [];
  return (
    <Card title="Public transparency report" extra={<select aria-label="Half year" value={half} disabled={busy} onChange={e => { setHalf(e.target.value); setMsg(''); }}>{halves.map(h => <option key={h} value={h}>{name(h)}</option>)}</select>}>
      {!d ? <p className="muted">{q.error ?? 'Loading…'}</p> : <>
        <p className="small">{d.published ? <><Pill tone="green">Published</Pill> on {new Date(d.published.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}. The website keeps the numbers of that day; these are today's.</> : <><Pill tone="amber">Not published</Pill> This is what everyone would see.</>}</p>
        <table><tbody>{rows.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}</tbody></table>
        <div className="row mt"><input aria-label="Reason" placeholder="Reason (for the audit log)" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} />
          <button className="btn sm prism" disabled={busy || !d.over || reason.trim().length < 5} onClick={() => go(true)}>{d.published ? 'Publish these numbers instead' : 'Publish'}</button>
          {d.published ? <button className="btn sm ghost" disabled={busy || reason.trim().length < 5} onClick={() => go(false)}>Take off the website</button> : null}</div>
      </>}
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>
  );
}

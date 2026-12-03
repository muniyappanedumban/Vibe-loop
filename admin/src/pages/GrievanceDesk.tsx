/* ADMIN-8 Grievance desk: assignment queue with SLA, monthly IT Rules report, canned replies (support perm; audited).
   The ticket detail/actions stay on the Speak Up Desk page. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { TransparencyCard } from './TransparencyCard';

type Item = { id: string; code: string; category: string; priority: string; status: string; at: number; assignee: string | null;
  sla: { ackOverdue: boolean; resolveOverdue: boolean; resolveDueAt: number } };
type Report = { month: string; byCategory: Record<string, Record<string, number>>; totals: Record<string, number> };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function GrievanceDesk() {
  const { Card, Pill } = KIT;
  const [mine, setMine] = useState(false); const [overdue, setOverdue] = useState(false); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null);
  const me = useApi<{ handle: string }>('/me');
  const q = useApi<Item[]>(`/admin/speakup/queue?mine=${mine}&overdue=${overdue}`);
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7)); const [months, setMonths] = useState(1);
  const rep = useApi<Report>(`/admin/speakup/report?month=${month}&months=${months}`);
  const canned = useApi<{ id: string; title: string; text: string }[]>('/admin/speakup/canned');
  const [ct, setCt] = useState(''); useEffect(() => { if (canned.data) setCt(JSON.stringify(canned.data, null, 2)); }, [canned.data]);
  const go = async (key: string, fn: () => Promise<unknown>, ok: string) => { if (busy) return; setBusy(key); try { await fn(); setMsg(ok); q.reload(); canned.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(null); } };
  const keys = ['received', 'acknowledgedInTime', 'resolved', 'resolvedInTime', 'actioned', 'pending'];
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <Card title="Queue" extra={<div className="row">
        <button className={'btn sm ' + (mine ? 'prism' : 'ghost')} onClick={() => setMine(!mine)}>Mine</button>
        <button className={'btn sm ' + (overdue ? 'prism' : 'ghost')} onClick={() => setOverdue(!overdue)}>Overdue</button></div>}>
        {!q.data ? <p className="muted">{q.error ?? 'Loading…'}</p> : !q.data.length ? <p className="muted">Nothing waiting.</p> : (
          <table><thead><tr><th>Ticket</th><th>Category</th><th>Due</th><th>Assignee</th><th /></tr></thead>
            <tbody>{q.data.map(t => (
              <tr key={t.id}><td><b>{t.code}</b> <Pill tone={t.priority === 'urgent' ? 'red' : t.priority === 'high' ? 'amber' : 'green'}>{t.priority}</Pill><div className="small muted">{t.status} · {when(t.at)}</div></td>
                <td>{t.category}</td><td className="small">{when(t.sla.resolveDueAt)}{t.sla.ackOverdue || t.sla.resolveOverdue ? <Pill tone="red">overdue</Pill> : null}</td>
                <td>{t.assignee ?? '—'}</td>
                <td>{me.data && t.assignee !== me.data.handle ? <button className="btn sm ghost" disabled={busy !== null} aria-busy={busy === t.id} onClick={() => go(t.id, () => api(`/admin/speakup/${t.id}/assign`, { method: 'POST', body: { handle: me.data!.handle } }), `${t.code} assigned to you`)}>{busy === t.id ? 'Taking…' : 'Take'}</button> : null}</td></tr>))}</tbody></table>)}
      </Card>
      <Card title={months === 1 ? 'Monthly compliance report' : 'Six-month transparency report'} extra={<div className="row"><select aria-label="Period" value={months} onChange={e => setMonths(Number(e.target.value))}><option value={1}>One month</option><option value={6}>Six months, ending</option></select><input type="month" aria-label="Month" value={month} onChange={e => setMonth(e.target.value)} /></div>}>
        {!rep.data ? <p className="muted">{rep.error ?? 'Loading…'}</p> : (
          <table><thead><tr><th>Category</th>{keys.map(k => <th key={k}>{k}</th>)}</tr></thead>
            <tbody>{Object.entries(rep.data.byCategory).map(([c, v]) => <tr key={c}><td>{c}</td>{keys.map(k => <td key={k}>{v[k]}</td>)}</tr>)}
              <tr><td><b>Total</b></td>{keys.map(k => <td key={k}><b>{rep.data!.totals[k]}</b></td>)}</tr></tbody></table>)}
      </Card>
      <TransparencyCard />
      <Card title="Canned replies (JSON)">
        <textarea rows={8} style={{ width: '100%', fontFamily: 'monospace' }} value={ct} onChange={e => setCt(e.target.value)} />
        <div className="row mt"><button className="btn sm prism" disabled={busy !== null} aria-busy={busy === 'canned'} onClick={() => { let v: unknown; try { v = JSON.parse(ct); } catch { setMsg('Not valid JSON'); return; } go('canned', () => api('/admin/speakup/canned', { method: 'PUT', body: v }), 'Canned replies saved'); }}>{busy === 'canned' ? 'Saving…' : 'Save'}</button></div>
      </Card>
    </div>
  );
}

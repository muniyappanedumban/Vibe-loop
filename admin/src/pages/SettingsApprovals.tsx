/* Settings changes that wait for a second person (R67). GET /admin/config-approvals; decided through /admin/approvals/requests/{id}/approve | reject | cancel.
   The switch is approvals/settings.appSettings: turning it OFF needs a second person too. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Change = { path: string[]; old?: unknown; new?: unknown };
type Item = { id: string; status: string; layer: string; why: string; total: number; changes: Change[]; requestedBy: string; decidedBy: string | null; note: string; error: string; at: number; mine: boolean; mayDecide: boolean };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const show = (c: Change, k: 'old' | 'new') => { if (!(k in c)) return 'not set'; const t = typeof c[k] === 'string' ? c[k] as string : JSON.stringify(c[k]); return t.length > 160 ? t.slice(0, 160) + '…' : t; };
const SAYS: Record<string, string> = { pending: 'Waiting', executed: 'Live', rejected: 'Not approved', failed: 'Not saved', expired: 'Expired', executing: 'Being saved', unclear: 'Needs checking', closed: 'Closed' };

export function SettingsApprovals() {
  const { Card, Gate, Toggle } = KIT; const first = useUrgentFirst('settings'); const r = useApi<{ on: boolean; items: Item[] }>('/admin/config-approvals');
  const [notes, setNotes] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(''); try { const x = await f() as { status?: string } | undefined; setMsg(x?.status === 'failed' || x?.status === 'unclear' ? 'Nothing was saved. The reason is in the list.' : done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  const act = (x: Item, what: 'approve' | 'reject' | 'cancel') => run(() => api(`/admin/approvals/requests/${encodeURIComponent(x.id)}/${what}`, { method: 'POST', body: what === 'cancel' ? undefined : { note: (notes[x.id] ?? '').trim() } }), what === 'approve' ? 'Approved: it is live now' : what === 'reject' ? 'Not approved' : 'Taken back');
  return <div className="grid">
    <Card title="Settings changes need a second person">
      <Gate rs={[r]}>{() => <div className="row"><Toggle on={r.data!.on} disabled={busy} label="A second person approves settings changes" onClick={() => run(() => api('/admin/approvals/settings', { method: 'PUT', body: { appSettings: !r.data!.on } }), r.data!.on ? 'Off' : 'On')} />
        <span className="small muted">Feature schedules wait too. Holds, modes and rollouts don’t: they can only take something away. One person’s own settings, zones, languages, translations and theme campaigns don’t wait either. Changing this switch needs the finance permission. Keep at least two people who can approve: with only one left, nobody can approve that person’s changes.</span></div>}</Gate>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>
    <Card title="Changes">
      <Gate rs={[r]}>{() => !r.data!.items.length ? <p className="muted small">No changes are waiting.</p> : <table className="tbl"><thead><tr><th>Asked by</th><th>What changes</th><th>Status</th><th>Decide</th></tr></thead><tbody>
        {first(r.data!.items, x => x.status === 'pending' && x.id).map(x => <tr key={x.id}><td>{x.requestedBy}<div className="small muted">{when(x.at)}</div><div className="small">{x.why}</div>{x.status === 'pending' ? <WorkLine q="settings" id={x.id} at={x.at} label={`the change of ${x.requestedBy}`} /> : null}</td>
          <td><b>{x.layer}</b>{x.changes.map(c => <div key={c.path.join('.')} className="small"><code>{c.path.join('.') || 'all of it'}</code>: {show(c, 'old')} → {show(c, 'new')}</div>)}{x.total > x.changes.length ? <div className="small muted">and {x.total - x.changes.length} more</div> : null}</td>
          <td>{SAYS[x.status] ?? x.status}<div className="small muted">{[x.decidedBy, x.note, x.error].filter(Boolean).join(' · ')}</div></td>
          <td>{x.status !== 'pending' ? null : x.mine ? <button className="btn sm ghost" disabled={busy} onClick={() => act(x, 'cancel')}>Take back</button> : !x.mayDecide ? <span className="small muted">Needs another permission</span> : <span className="row">
            <input aria-label={`Note for the change by ${x.requestedBy}`} placeholder="Note (needed to refuse)" maxLength={300} value={notes[x.id] ?? ''} onChange={e => setNotes({ ...notes, [x.id]: e.target.value })} />
            <button className="btn sm" disabled={busy} onClick={() => act(x, 'approve')}>Approve</button><button className="btn sm ghost" disabled={busy || (notes[x.id] ?? '').trim().length < 3} onClick={() => act(x, 'reject')}>Refuse</button></span>}</td></tr>)}</tbody></table>}</Gate>
    </Card>
  </div>;
}

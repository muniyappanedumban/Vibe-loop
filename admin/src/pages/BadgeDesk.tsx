/* Badge desk (vlq #348): switch badge types on/off and rename them; review requests (approve / reject / unable to
   review → refund); revoke an awarded badge with a reason. Payment never buys approval. API: /admin/badges/*. */
import { PersonBox } from './PersonBox';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type TypeRow = { label: string; enabled: boolean; sku: string };
type Req = { user: string; handle: string | null; type: string; status: string; note?: string; orderId?: string | null; at?: number };

export function BadgeDesk() {
  const { Card, ApiErr } = KIT; const first = useUrgentFirst('badges');
  const types = useApi<Record<string, TypeRow>>('/admin/badges/types'); const [status, setStatus] = useState('pending');
  const reqs = useApi<Req[]>(`/admin/badges/requests?status=${status}`);
  const [reason, setReason] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  const [rv, setRv] = useState({ type: 'creator', user: '', reason: '' });
  const act = async (path: string, body: any, ok: string) => { setMsg(null); try { await api(path, { method: body === undefined ? 'GET' : path.includes('/types/') ? 'PUT' : 'POST', body }); setMsg(ok); types.reload(); reqs.reload(); } catch (e: any) { setMsg(e?.message ?? String(e)); } };
  return (
    <div className="grid">
      <Card title="Badge types">
        {msg ? <p className="small" role="status">{msg}</p> : null}
        {types.error ? <ApiErr msg={types.error} off={types.off} retry={types.reload} /> : Object.entries(types.data ?? {}).map(([k, t]) => (
          <div className="row small" key={k}>
            <label><input type="checkbox" checked={t.enabled} onChange={e => act(`/admin/badges/types/${k}`, { enabled: e.target.checked }, `${t.label} ${e.target.checked ? 'open' : 'closed'}`)} /> {t.label}</label>
            <a className="link" href="#/workpricing">Price of the review</a>
          </div>))}
      </Card>
      <Card title="Requests">
        <select value={status} onChange={e => setStatus(e.target.value)} aria-label="Status">{['pending', 'approved', 'rejected', 'withdrawn', 'closed_unreviewed', 'revoked', ''].map(s => <option key={s} value={s}>{s ? codeWord(s) : 'All'}</option>)}</select>
        {reqs.error ? <ApiErr msg={reqs.error} off={reqs.off} retry={reqs.reload} /> : (reqs.data ?? []).length === 0 ? <p className="muted small">No requests.</p> :
          <table className="tbl small mt"><thead><tr><th>Who</th><th>Badge</th><th>Note</th><th>Paid</th><th>Decision</th></tr></thead><tbody>
            {first(reqs.data ?? [], r => r.status === 'pending' && `${r.user}:${r.type}`).map(r => { const id = `${r.type}:${r.user}`; return <tr key={id}>
              <td>{r.handle ?? r.user}{r.status === 'pending' ? <WorkLine q="badges" id={`${r.user}:${r.type}`} at={r.at} label={`the ${r.type} badge of ${r.handle ?? r.user}`} /> : null}</td><td>{codeWord(r.type)}</td><td style={{ maxWidth: 260 }}>{r.note}</td><td>{r.orderId ? 'yes' : '—'}</td>
              <td>{r.status === 'pending' ? <div className="row">
                <input aria-label="Reason (shown to the user)" placeholder="Reason (shown to the user)" value={reason[id] ?? ''} onChange={e => setReason(x => ({ ...x, [id]: e.target.value }))} />
                {(['approve', 'reject', 'unable'] as const).map(d => <button key={d} className={`btn sm ${d === 'approve' ? 'prism' : 'ghost'}`} disabled={(reason[id] ?? '').trim().length < 3}
                  onClick={() => act(`/admin/badges/requests/${r.type}/${r.user}`, { decision: d, reason: reason[id] }, `${d} recorded`)}>{d === 'unable' ? 'Unable to review (refund)' : d}</button>)}
              </div> : r.status}</td></tr>; })}
          </tbody></table>}
      </Card>
      <Card title="Remove a badge">
        <div className="row">
          <select value={rv.type} onChange={e => setRv({ ...rv, type: e.target.value })} aria-label="Badge type">{Object.keys(types.data ?? {}).map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select>
          <PersonBox placeholder="Name, @name or ID" value={rv.user} onChange={e => setRv({ ...rv, user: e.target.value })} aria-label="User id" />
          <input placeholder="Reason (min 5 characters)" value={rv.reason} onChange={e => setRv({ ...rv, reason: e.target.value })} aria-label="Reason" style={{ flex: '1 1 200px' }} />
          <button className="btn sm" disabled={!rv.user || rv.reason.trim().length < 5} onClick={() => act(`/admin/badges/${rv.type}/${rv.user}/revoke`, { reason: rv.reason }, 'Badge removed; the user was told and can appeal')}>Remove</button>
        </div>
      </Card>
    </div>
  );
}

/* RIGHTS-2 creator upload review: sounds wait here (quarantined) until a rights reviewer approves them; reject / takedown
   (strike) / appeals; repeat infringers. GET /admin/rights/declarations, /admin/rights/strikes (rights perm; audited). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Decl = { id: string; soundId: string; soundTitle: string | null; kind: string; licenseName: string; evidenceRef: string; statement: string; status: string;
  reason: string; appeal: string; userId: string; strikes: number; at: number };

export function UploadRights() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('uploadrights');
  const [status, setStatus] = useState('open'); const [msg, setMsg] = useState<string | null>(null); const [reason, setReason] = useState<Record<string, string>>({});
  const q = useApi<{ counts: Record<string, number>; items: Decl[] }>(`/admin/rights/declarations?status=${status}`);
  const st = useApi<{ strikeLimit: number; users: { userId: string; strikes: number; repeatInfringer: boolean }[] }>('/admin/rights/strikes');
  const act = (d: Decl, a: string) => async () => {
    try { const body = { reason: reason[d.id] ?? '' }; await (a === 'approve' ? api(`/admin/rights/declarations/${d.id}/approve`, { method: 'POST', body }) : a === 'reject' ? api(`/admin/rights/declarations/${d.id}/reject`, { method: 'POST', body }) : api(`/admin/rights/declarations/${d.id}/takedown`, { method: 'POST', body })); setMsg(`${d.soundTitle}: ${a}`); q.reload(); st.reload(); }
    catch (e) { setMsg((e as Error).message); }
  };
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <Card title="Upload rights queue" extra={<div className="row">{['open', 'APPROVED', 'REJECTED', 'TAKEN_DOWN'].map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} aria-pressed={status === s} onClick={() => setStatus(s)}>{s.toLowerCase().replace('_', ' ')}</button>)}</div>}>
        {!q.data ? <p className="muted">{q.error ?? 'Loading…'}</p> : !q.data.items.length ? <p className="muted">Nothing waiting.</p> : (
          <table><thead><tr><th>Sound</th><th>Declaration</th><th>Status</th><th /></tr></thead>
            <tbody>{first(q.data.items, d => status === 'open' && d.id).map(d => (
              <tr key={d.id}><td><b>{d.soundTitle ?? d.soundId}</b><div className="small muted">{d.userId} · {d.strikes} strikes</div>{['PENDING_REVIEW', 'APPEALED'].includes(d.status) ? <WorkLine q="uploadrights" id={d.id} at={d.at} label={d.soundTitle ?? d.soundId} /> : null}</td>
                <td className="small">{codeWord(d.kind)}{d.licenseName ? ` · ${d.licenseName}` : ''}{d.evidenceRef ? ` · ${d.evidenceRef}` : ''}<div>{d.statement}</div>{d.appeal ? <div><b>Appeal:</b> {d.appeal}</div> : null}</td>
                <td><Pill tone={d.status === 'APPROVED' ? 'green' : d.status === 'PENDING_REVIEW' || d.status === 'APPEALED' ? 'amber' : 'red'}>{d.status}</Pill>{d.reason ? <div className="small muted">{d.reason}</div> : null}</td>
                <td><input aria-label="Reason" placeholder="Reason" value={reason[d.id] ?? ''} onChange={e => setReason({ ...reason, [d.id]: e.target.value })} />
                  <div className="row">{['PENDING_REVIEW', 'APPEALED'].includes(d.status) ? <><button className="btn sm prism" onClick={act(d, 'approve')}>Approve</button><button className="btn sm ghost" onClick={act(d, 'reject')}>Reject</button></> : null}
                    {d.status === 'APPROVED' ? <button className="btn sm ghost" onClick={act(d, 'takedown')}>Take down</button> : null}</div></td></tr>))}</tbody></table>)}
      </Card>
      <Card title="Strikes" extra={st.data ? <span className="small muted">limit {st.data.strikeLimit}</span> : null}>
        {!st.data?.users.length ? <p className="muted small">No strikes.</p> : <table><tbody>{st.data.users.map(u => <tr key={u.userId}><td>{u.userId}</td><td>{u.strikes}</td><td>{u.repeatInfringer ? <Pill tone="red">repeat infringer</Pill> : null}</td></tr>)}</tbody></table>}
      </Card>
    </div>
  );
}

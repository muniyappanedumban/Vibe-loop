/* R114 port (WorkDesk from 7a0fdc288, reduced to what the server has today): two review queues.
   - Organisations (business accounts with a team): verify or reject, change seats. /admin/orgs (finance perm); you can't decide your own.
   - Professional profiles: verify or reject the badge. /admin/pro-verifications (moderation perm); you can't decide your own.
   Every decision needs a note, is audited and tells the person. The hiring-jobs list of the old page has no server today, so it isn't here. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Org = { orgId: string; name: string; businessStatus: string; seats?: number; members: number; verification: { status?: string; at?: number; note?: string } };
type Pro = { userId: string; handle: string; name: string; headline?: string; skills: string[]; status?: string; at?: number; note?: string };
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

export function WorkDesk() {
  const { Card, Pill } = KIT;
  const [os, setOs] = useState<string>('pending'); const [ps, setPs] = useState<string>('pending');
  const [orgs, setOrgs] = useState<Org[] | null>(null); const [pros, setPros] = useState<Pro[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [seat, setSeat] = useState<Record<string, string>>({});
  const load = useCallback(async () => {
    try { setOrgs((await api<{ items: Org[] }>(`/admin/orgs?status=${os}`)).items); } catch (e) { setOrgs([]); setMsg((e as Error).message); }
    try { setPros((await api<{ items: Pro[] }>(`/admin/pro-verifications?status=${ps}`)).items); } catch (e) { setPros([]); setMsg((e as Error).message); }
  }, [os, ps]);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(ok); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const tabs = (v: string, set: (s: string) => void) => <div className="tabs">{STATUSES.map(s => <button key={s} className={v === s ? 'on' : ''} onClick={() => set(s)}>{s}</button>)}</div>;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title={`Organisations · ${orgs?.length ?? '…'}`} extra={tabs(os, setOs)}>
      <table className="tbl"><thead><tr><th>Organisation</th><th>Business</th><th>Members / seats</th><th>Asked</th><th>Status</th><th>Decide</th><th>Seats</th></tr></thead><tbody>
        {(orgs ?? []).map(o => <tr key={o.orgId}><td>{o.name}</td><td>{o.businessStatus}</td><td>{o.members} / {o.seats ?? '—'}</td><td>{day(o.verification.at)}</td>
          <td><Pill tone={o.verification.status === 'verified' ? 'mint' : o.verification.status === 'rejected' ? 'coral' : 'amber'}>{o.verification.status ?? '—'}</Pill></td>
          <td>{o.verification.status === 'pending' ? <Decide busy={busy} onDecide={(d, note) => run(() => api(`/admin/orgs/${encodeURIComponent(o.orgId)}/verify`, { method: 'POST', body: { decision: d, note } }), `${o.name}: ${d}`)} /> : (o.verification.note ?? '')}</td>
          <td><span className="row"><input aria-label={`Seats for ${o.name}`} type="number" min={1} max={10000} value={seat[o.orgId] ?? ''} placeholder={String(o.seats ?? '')} onChange={e => setSeat({ ...seat, [o.orgId]: e.target.value })} />
            <button className="btn sm ghost" disabled={busy || !(Number(seat[o.orgId]) >= 1)} onClick={() => { const reason = window.prompt('Reason for the seat change (3–300)') ?? '';
              if (reason.trim().length >= 3) run(() => api(`/admin/orgs/${encodeURIComponent(o.orgId)}/seats`, { method: 'PUT', body: { seats: Number(seat[o.orgId]), reason: reason.trim() } }), `${o.name}: seats changed`); }}>Set</button></span></td></tr>)}
        {orgs && !orgs.length ? <tr><td colSpan={7} className="muted small">Nothing here.</td></tr> : null}
      </tbody></table>
    </Card>
    <Card title={`Professional profiles · ${pros?.length ?? '…'}`} extra={tabs(ps, setPs)}>
      <table className="tbl"><thead><tr><th>Person</th><th>Headline</th><th>Skills</th><th>Asked</th><th>Status</th><th>Decide</th></tr></thead><tbody>
        {(pros ?? []).map(p => <tr key={p.userId}><td>{p.name} <span className="muted small">{p.handle}</span></td><td>{p.headline ?? '—'}</td><td>{p.skills.join(', ') || '—'}</td><td>{day(p.at)}</td>
          <td><Pill tone={p.status === 'verified' ? 'mint' : p.status === 'rejected' ? 'coral' : 'amber'}>{p.status ?? '—'}</Pill></td>
          <td>{p.status === 'pending' ? <Decide busy={busy} onDecide={(d, note) => run(() => api(`/admin/pro-verifications/${encodeURIComponent(p.userId)}`, { method: 'POST', body: { decision: d, note } }), `${p.handle}: ${d}`)} /> : (p.note ?? '')}</td></tr>)}
        {pros && !pros.length ? <tr><td colSpan={6} className="muted small">Nothing here.</td></tr> : null}
      </tbody></table>
    </Card>
  </div>;
}

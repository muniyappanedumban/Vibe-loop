/* Who of the staff is signed in, on which device, who has no second step yet, and failed tries. One device can be signed out. (S9.54, S9.55) */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { roleWord, staffFirst, type StaffRow } from '../staffSignIns';

const when = (t: number | null) => t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }) : 'Never';

export function StaffSignIns() {
  const { Card, Gate, Pill } = KIT; const r = useApi<{ stepNeeded: boolean; more: boolean; items: StaffRow[] }>('/admin/staff/sign-ins');
  const [open, setOpen] = useState<string | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [only, setOnly] = useState(false);
  const end = async (p: StaffRow, id: string, device: string) => {
    const reason = (await ask(`Sign out ${device} of ${p.handle}? Why (5 characters or more; kept in the history)`) ?? '').trim();
    if (reason.length < 5) { setMsg('Nothing was changed: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { await api(`/admin/users/${encodeURIComponent(p.id)}/sessions/${encodeURIComponent(id)}/end`, { method: 'POST', body: { reason } }); setMsg('This device is signed out.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Staff sign-ins">{msg ? <p className="small" role="status">{msg}</p> : null}<Gate rs={[r]}>{() => { const d = r.data!; const rows = staffFirst(d.items, only); const none = d.items.filter(p => !p.twoFactor).length;
    return <><p className="muted small">{none ? `${none} of ${d.items.length} have no second step. ` : 'Everybody has a second step. '}{d.stepNeeded ? 'Without it nobody opens this panel.' : 'The rule that asks for it is off.'}{d.more ? ' Only the first 300 people are shown.' : ''}</p>
      <label className="small"><input type="checkbox" checked={only} onChange={e => setOnly(e.target.checked)} /> Only who needs a look: no second step, or failed tries</label>
      {rows.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Person</th><th>Role</th><th>Second step</th><th>Last sign-in</th><th>Failed tries, 30 days</th><th>Signed in on</th></tr></thead><tbody>{rows.flatMap(p => [
        <tr key={p.id}><td><b>{p.name}</b><br /><span className="muted small">{p.handle}{p.suspended ? ', suspended' : ''}</span></td><td>{roleWord(p.role)}</td><td><Pill tone={p.twoFactor ? 'mint' : 'amber'}>{p.twoFactor ? 'On' : 'Not set up'}</Pill></td><td>{when(p.last)}</td><td>{p.failed30}</td>
          <td>{p.hidden ? 'Only the owner sees this' : p.devices.length ? <button className="btn sm ghost" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>{p.devices.length} {p.devices.length === 1 ? 'device' : 'devices'}</button> : 'None'}</td></tr>,
        ...(open === p.id ? p.devices.map(x => <tr key={x.id}><td colSpan={5}>{x.device || 'Unknown device'} <span className="muted small">since {when(x.createdAt)}, last used {when(x.lastSeen)}{x.ip ? `, ${x.ip}` : ''}</span></td>
          <td>{p.canEnd ? <button className="btn sm danger" disabled={busy} onClick={() => end(p, x.id, x.device || 'this device')}>Sign out</button> : null}</td></tr>) : [])])}</tbody></table></div> : <p className="muted">Nobody needs a look.</p>}</>; }}</Gate></Card>;
}

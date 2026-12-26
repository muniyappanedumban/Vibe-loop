/* R136 item 3: people who ask for a feature, and what must be in place before one can ask. features.accessRequests, OFF: then this card only says so.
   GET /admin/access/requests, POST …/{id}/decide, GET and PUT /admin/access/policies. */
import { ask } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { TurnOn } from '../TurnOn';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Ask = { id: string; feature: string; mode: string; note: string; status: string; reason: string | null; sentAt: number; user: { id: string; handle: string }; missing: string[]; own: boolean };
type Policy = { feature: string; verification: boolean; mobile: boolean; documents: string[]; admin_approval: boolean; valid_days: number | null; renew: 'none' | 'ask'; adults_only: boolean };
const DOCS: [string, string][] = [['pan', 'PAN'], ['aadhaar', 'Aadhaar'], ['passport', 'Passport'], ['driving_licence', 'Driving licence'], ['voter_id', 'Voter ID'], ['bank', 'Bank details'], ['business_reg', 'Business registration'],
  ['professional_licence', 'Professional licence'], ['charity_reg', 'Charity registration'], ['selfie', 'Selfie'], ['fssai', 'FSSAI licence or registration'], ['public_proof', 'Public proof'], ['mcmc_certificate', 'Election ad certificate'], ['regulator_licence', 'Regulator licence']];
const NEED: Record<string, string> = { adult: 'is 18 or older', mobile: 'a confirmed mobile number', verification: 'a RealMark seal' };
const need = (m: string) => NEED[m] ?? (m.startsWith('document:') ? `accepted document: ${DOCS.find(([k]) => k === m.slice(9))?.[1] ?? m.slice(9)}` : m);
const STATES = ['pending', 'approved', 'rejected', 'withdrawn'];

function Rules({ p, saved }: { p: Policy; saved: (p: Policy) => void }) {
  const [v, setV] = useState(p); const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const tick = (label: string, on: boolean, set: (x: boolean) => void) => <label className="small"><input type="checkbox" checked={on} onChange={e => set(e.target.checked)} /> {label}</label>;
  const save = async () => { setBusy(true); setMsg(null);
    try { const { verification, mobile, documents, admin_approval, valid_days, renew } = v;
      saved(await api<Policy>(`/admin/access/policies/${encodeURIComponent(p.feature)}`, { method: 'PUT', body: { verification, mobile, documents, admin_approval, valid_days, renew, reason: reason.trim() } })); setReason(''); setMsg('Saved successfully.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid" style={{ gap: 8 }}>
    <p className="muted small">A person always decides each request{p.adults_only ? ', and only adults can ask for this one' : ''}.</p>
    {tick('Needs a RealMark seal', v.verification, verification => setV({ ...v, verification }))}{tick('Needs a confirmed mobile number', v.mobile, mobile => setV({ ...v, mobile }))}
    {tick('Only the owner or an admin decides', v.admin_approval, admin_approval => setV({ ...v, admin_approval }))}{tick('They may ask again when it ends', v.renew === 'ask', x => setV({ ...v, renew: x ? 'ask' : 'none' }))}
    <label className="small">Days it lasts (empty = no end) <input type="number" min={1} max={3650} value={v.valid_days ?? ''} onChange={e => setV({ ...v, valid_days: e.target.value ? Number(e.target.value) : null })} /></label>
    <fieldset><legend className="small">Documents needed (at most 5)</legend>{DOCS.map(([k, l]) => <label key={k} className="small" style={{ marginRight: 12 }}><input type="checkbox" checked={v.documents.includes(k)}
      disabled={!v.documents.includes(k) && v.documents.length >= 5} onChange={e => setV({ ...v, documents: e.target.checked ? [...v.documents, k] : v.documents.filter(x => x !== k) })} /> {l}</label>)}</fieldset>
    <div className="row"><input aria-label="Reason for the rule change" placeholder="Why" maxLength={300} value={reason} onChange={e => setReason(e.target.value)} /><button className="btn sm" disabled={busy || reason.trim().length < 5} onClick={save}>Save rules</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </div>;
}

export function AccessRequests() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('access');
  const [status, setStatus] = useState('pending'); const [rows, setRows] = useState<Ask[] | null>(null); const [next, setNext] = useState<string | null>(null);
  const [rules, setRules] = useState<Policy[]>([]); const [f, setF] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [off, setOff] = useState(false);
  const get = useCallback((cursor: string) => api<{ items: Ask[]; next: string | null }>(`/admin/access/requests?status=${status}&cursor=${encodeURIComponent(cursor)}`), [status]);
  const load = useCallback(async () => { try { const r = await get(''); setRows(r.items); setNext(r.next); setOff(false); }
    catch (e) { if ((e as { status?: number }).status === 404) setOff(true); else setMsg((e as Error).message); } }, [get]);
  useEffect(() => { setRows(null); load(); }, [load]);
  useEffect(() => { api<Policy[]>('/admin/access/policies').then(setRules).catch(() => setRules([])); }, []);
  if (off) return <Card title="Access requests"><TurnOn k="accessRequests" title="Access requests" then={load} /></Card>;
  const more = async () => { setBusy(true); try { const r = await get(next!); setRows([...(rows ?? []), ...r.items]); setNext(r.next); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const decide = async (r: Ask, action: 'approve' | 'reject') => {
    const reason = (await ask(`Why ${action} this? @${r.user.handle} will read it.`) ?? '').trim(); if (!reason) return;
    if (reason.length < 5) { setMsg('The reason needs at least 5 characters'); return; }
    setBusy(true); setMsg(null);
    try { await api(`/admin/access/requests/${encodeURIComponent(r.id)}/decide`, { method: 'POST', body: { action, reason } }); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const rule = rules.find(p => p.feature === f);
  return <>
    <Card title="Access requests" extra={<select aria-label="Which requests" value={status} onChange={e => setStatus(e.target.value)}>{STATES.map(s => <option key={s} value={s}>{codeWord(s)}</option>)}</select>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Who</th><th>Feature</th><th>Their note</th><th>Still missing</th><th /></tr></thead><tbody>
        {first(rows ?? [], r => r.status === 'pending' && r.id).map(r => <tr key={r.id}><td>@{r.user.handle}{r.status === 'pending' ? <WorkLine q="access" id={r.id} at={r.sentAt} label={`the request of ${r.user.handle}`} /> : null}</td><td>{r.feature} <small className="muted">{r.mode}</small></td><td className="small">{r.note}</td>
          <td className="small">{r.status === 'pending' ? r.missing.length ? r.missing.map(need).join(', ') : <Pill tone="mint">Nothing</Pill> : r.reason}</td>
          <td className="r">{r.status !== 'pending' ? null : r.own ? <small className="muted">Yours: somebody else decides</small> : <>
            <button className="btn sm" disabled={busy || r.missing.length > 0} onClick={() => decide(r, 'approve')}>Approve</button> <button className="btn sm ghost" disabled={busy} onClick={() => decide(r, 'reject')}>Reject</button></>}</td></tr>)}
        {rows && !rows.length ? <tr><td colSpan={5} className="muted small">None.</td></tr> : null}</tbody></table></div>
      {next ? <button className="btn sm ghost" disabled={busy} onClick={more}>Show more</button> : null}
    </Card>
    <Card title="Rules for asking"><label className="small">Feature <select value={f} onChange={e => setF(e.target.value)}><option value="">Choose one</option>{rules.map(p => <option key={p.feature}>{p.feature}</option>)}</select></label>
      {rule ? <Rules key={f} p={rule} saved={n => setRules(rules.map(p => (p.feature === n.feature ? n : p)))} /> : null}</Card>
  </>;
}

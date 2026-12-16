/* R136 item 6 + EM-19: one staff member's admin access limits. Modules and zones always apply; the other limits apply only while
   features.staff_scopes is ON. Each limit is "as today" (unset), on, or off: an unset limit never takes a right away. The owner is never
   limited; nobody sets their own. Saving asks you to confirm it's you and is kept in the history with your reason. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { EMPTY, scopeBody, type Scope, type Tri } from '../staffScope';
import { istToMs, msToIst } from '../schedules';
import { ReencryptCard } from './ReencryptCard';
import { BreakGlassCard } from './BreakGlassCard';

type Hit = { id: string; handle: string; name: string; role: string };
const TRI: [Tri, string][] = [[null, 'as today'], [true, 'yes'], [false, 'no']];
const LIMITS: [keyof Scope, string][] = [['readOnly', 'Read-only'], ['draftOnly', 'Prepare only (never approve or publish)'], ['canApprove', 'Can approve / publish'],
  ['moneyVisible', 'Can see money'], ['export', 'Can export']];

export function StaffAccess() {
  const { Card, Pill } = KIT;
  const [q, setQ] = useState(''); const [hits, setHits] = useState<Hit[] | null>(null); const [who, setWho] = useState<Hit | null>(null);
  const [s, setS] = useState<Scope>(EMPTY); const [zones, setZones] = useState(''); const [camps, setCamps] = useState(''); const [ends, setEnds] = useState('');
  const [why, setWhy] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [brands, setBrands] = useState<{ id: string; name: string }[]>([]); useEffect(() => { api<{ id: string; name: string }[]>('/admin/brands').then(setBrands, () => {}); }, []);
  const find = async () => { setMsg(null); try { const r = await api<{ items?: Hit[] } | Hit[]>(`/admin/users?q=${encodeURIComponent(q.trim())}&limit=20`); const list = Array.isArray(r) ? r : r.items ?? [];
    setHits(list.filter(x => x.role && !['user', 'creator', 'owner'].includes(x.role))); } catch (e) { setMsg((e as Error).message); } };
  const open = async (h: Hit) => { setWho(null); setMsg(null);   // nobody is shown until THEIR limits have loaded: a failed load must never leave another person's limits under this name
    try { const v = await api<Scope>(`/admin/staff/${encodeURIComponent(h.id)}/scope`); setS({ ...EMPTY, ...v }); setZones((v.zones ?? []).join(', ')); setCamps((v.campaignIds ?? []).join(', '));
      setEnds(msToIst(v.endsAt)); setWho(h); } catch (e) { setMsg((e as Error).message); } };
  const save = async () => { if (!who) return; const endsAt = istToMs(ends); const r = scopeBody({ ...s, endsAt }, zones, camps, why, Date.now());
    if (r.problem) { setMsg(r.problem); return; } setBusy(true); setMsg(null);
    try { await api(`/admin/staff/${encodeURIComponent(who.id)}/scope`, { method: 'PUT', body: r.body }); setWhy(''); await open(who); setMsg(`Saved for ${who.handle} (kept in the history)`); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const tri = (k: keyof Scope) => <select aria-label={String(k)} value={String(s[k])} onChange={e => setS({ ...s, [k]: e.target.value === 'null' ? null : e.target.value === 'true' })}>
    {TRI.map(([v, l]) => <option key={String(v)} value={String(v)}>{l}</option>)}</select>;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Find a staff member">
      <div className="row"><input aria-label="Search staff" placeholder="Name, handle or email" value={q} onChange={e => setQ(e.target.value)} /><button className="btn sm" disabled={!q.trim()} onClick={find}>Search</button></div>
      {hits ? <ul>{hits.map(h => <li key={h.id}><button className="btn sm ghost" onClick={() => open(h)}>{h.name} · {h.handle}</button> <Pill tone="gray">{h.role}</Pill></li>)}{!hits.length ? <li className="muted small">No staff found.</li> : null}</ul> : null}
    </Card>
    {who ? <Card title={`Access limits · ${who.handle}`} extra={<Pill tone={s.enforced ? 'mint' : 'gray'}>{s.enforced ? 'limits ON' : 'limits OFF (only modules and zones apply)'}</Pill>}>
      <div className="row small">{(['hush', 'glow'] as const).map(m => <label key={m}><input type="checkbox" checked={s.modules.includes(m)} onChange={e => setS({ ...s, modules: e.target.checked ? [...s.modules, m] : s.modules.filter(x => x !== m) })} /> {m}</label>)}
        <span className="muted">(none ticked = both)</span></div>
      {brands.length ? <div className="row small" style={{ flexWrap: 'wrap' }}><b>Only these brands</b>{brands.map(b => <label key={b.id}><input type="checkbox" checked={!!s.brands?.includes(b.id)} onChange={e => setS({ ...s, brands: e.target.checked ? [...(s.brands ?? []), b.id] : (s.brands ?? []).filter(x => x !== b.id) })} /> {b.name}</label>)}
        <span className="muted">(none ticked = no brand limit; with one ticked they see only that brand’s section and promotions)</span></div> : null}
      <p className="muted small">Zones limit opening a person, the member list and reports. They don't limit payouts, tickets or privacy requests yet.</p>
      <div className="row"><input aria-label="Zones" placeholder="Zones, e.g. TN, KA (empty = all)" value={zones} onChange={e => setZones(e.target.value)} />
        <input aria-label="Campaigns" placeholder="Campaign ids (empty = all)" value={camps} onChange={e => setCamps(e.target.value)} />
        <label className="small">Ends (India time) <input type="datetime-local" aria-label="Ends at" value={ends} onChange={e => setEnds(e.target.value)} /></label></div>
      <table className="tbl"><tbody>{LIMITS.map(([k, l]) => <tr key={String(k)}><td>{l}</td><td>{tri(k)}</td></tr>)}</tbody></table>
      <div className="row"><input aria-label="Reason" placeholder="Why (goes in the audit log)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm" disabled={busy} onClick={save}>Save</button></div>
    </Card> : null}
    <ReencryptCard />
    <BreakGlassCard />
  </div>;
}

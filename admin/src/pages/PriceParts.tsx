/* Parts of the ONE price page (WorkPricing.tsx hosts: list, drafts, publish, rollback). No page shell here.
   SlabEditor / SlabSimulator are pure: the host saves the slab through its draft PUT. PriceRules saves its own rules. */
import { useState } from 'react';

// One literal path per action, so the API-map test can read each call (backend/tests/test_app_api_map.py).
function ruleDecision(id: string, what: 'approve' | 'reject' | 'cancel', note: string) {
  type R = { status: string; result?: { error?: string } };
  if (what === 'approve') return api<R>(`/admin/prices/rule-requests/${id}/approve`, { method: 'POST', body: { note } });
  if (what === 'reject') return api<R>(`/admin/prices/rule-requests/${id}/reject`, { method: 'POST', body: { note } });
  return api<R>(`/admin/prices/rule-requests/${id}/cancel`, { method: 'POST' });
}
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { codeWord } from '../plainWords';
import { Columns } from './AnyTable';

export type Tier = { from: number; to?: number | null; unit: number };
export type Slab = { type: string; amount?: number; unit?: number; per?: string; tiers?: Tier[]; bps?: number; min?: number; cap?: number; packs?: { qty: number; amount: number }[]; free?: number; then?: Slab };
type RuleReq = { id: string; summary: string; requestedBy: string; expiresAt: number; mine: boolean; canApprove: boolean; payload: { code: string } };
const TYPES = ['flat', 'per_unit', 'time', 'graduated', 'volume', 'pct_cap', 'package', 'free'];
const rupee = (p?: number | null) => p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const toP = (r: string) => Math.round(Number(r || 0) * 100);

export function blankSlab(t: string): Slab {
  switch (t) {
    case 'flat': return { type: t, amount: 900 };
    case 'per_unit': return { type: t, unit: 500 };
    case 'time': return { type: t, unit: 500, per: 'day' };
    case 'graduated': case 'volume': return { type: t, tiers: [{ from: 1, to: 10, unit: 500 }, { from: 11, to: null, unit: 400 }] };
    case 'pct_cap': return { type: t, bps: 500, min: 100, cap: 900 };
    case 'package': return { type: t, packs: [{ qty: 10, amount: 900 }] };
    default: return { type: 'free', free: 3, then: { type: 'per_unit', unit: 500 } };
  }
}

export function SlabEditor({ value: s, onChange: set }: { value: Slab; onChange: (s: Slab) => void }) {
  const num = (label: string, v: number | undefined, on: (n: number) => void, rupees = true) => (
    <label className="row small" key={label}>{label} <input type="number" min={0} step={rupees ? 0.01 : 1} value={v == null ? '' : rupees ? v / 100 : v}
      onChange={e => on(rupees ? toP(e.target.value) : Math.round(Number(e.target.value || 0)))} style={{ width: 110 }} /></label>);
  const tiers = s.tiers ?? [];
  const setTier = (i: number, t: Partial<Tier>) => set({ ...s, tiers: tiers.map((x, j) => j === i ? { ...x, ...t } : x) });
  return (
    <div className="col" style={{ gap: 6 }}>
      <label className="row small">Type <select value={s.type} onChange={e => set(blankSlab(e.target.value))}>{TYPES.map(t => <option key={t} value={t}>{codeWord(t)}</option>)}</select></label>
      {s.type === 'flat' ? num('Amount ₹', s.amount, n => set({ ...s, amount: n })) : null}
      {s.type === 'per_unit' ? num('Per unit ₹', s.unit, n => set({ ...s, unit: n })) : null}
      {s.type === 'time' ? <>{num('Per period ₹', s.unit, n => set({ ...s, unit: n }))}
        <label className="row small">Period <select value={s.per} onChange={e => set({ ...s, per: e.target.value })}>{['hour', 'day', 'week', 'month'].map(p => <option key={p} value={p}>{codeWord(p)}</option>)}</select></label></> : null}
      {s.type === 'graduated' || s.type === 'volume' ? <>
        <table className="tbl small"><thead><tr><th>From</th><th>To (blank = and up)</th><th>Unit ₹</th><th /></tr></thead><tbody>
          {tiers.map((t, i) => <tr key={i}>
            <td>{t.from}</td>
            <td><input type="number" min={t.from} aria-label="Up to" value={t.to ?? ''} onChange={e => { const to = e.target.value === '' ? null : Math.round(Number(e.target.value));
              const next = tiers.map((x, j) => j === i ? { ...x, to } : j === i + 1 && to != null ? { ...x, from: to + 1 } : x); set({ ...s, tiers: next }); }} style={{ width: 90 }} /></td>
            <td><input type="number" min={0} step={0.01} aria-label="Price per unit" value={t.unit / 100} onChange={e => setTier(i, { unit: toP(e.target.value) })} style={{ width: 90 }} /></td>
            <td>{tiers.length > 1 && i === tiers.length - 1 ? <button className="btn sm ghost" onClick={() => set({ ...s, tiers: tiers.slice(0, -1).map((x, j, a) => j === a.length - 1 ? { ...x, to: null } : x) })}>Remove</button> : null}</td>
          </tr>)}
        </tbody></table>
        <button className="btn sm ghost" onClick={() => { const last = tiers[tiers.length - 1]; const to = (last.to ?? last.from) as number;
          set({ ...s, tiers: [...tiers.slice(0, -1), { ...last, to }, { from: to + 1, to: null, unit: last.unit }] }); }}>Add tier</button>
        <p className="muted small">{s.type === 'graduated' ? 'Each tier is priced at its own rate.' : 'The whole quantity is priced at the rate of the tier it falls in.'} Tiers start at 1 with no gaps; only the last is open-ended.</p>
      </> : null}
      {s.type === 'pct_cap' ? <>{num('Percent (basis points, 100 = 1%)', s.bps, n => set({ ...s, bps: n }), false)}{num('Minimum ₹', s.min, n => set({ ...s, min: n }))}{num('Cap ₹', s.cap, n => set({ ...s, cap: n }))}</> : null}
      {s.type === 'package' ? <>{(s.packs ?? []).map((p, i) => <div className="row small" key={i}>Pack of <input type="number" min={1} aria-label="Pack size" value={p.qty} style={{ width: 70 }} onChange={e => set({ ...s, packs: s.packs!.map((x, j) => j === i ? { ...x, qty: Math.round(Number(e.target.value)) } : x) })} />
        for ₹<input type="number" min={0} step={0.01} aria-label="Pack price" value={p.amount / 100} style={{ width: 90 }} onChange={e => set({ ...s, packs: s.packs!.map((x, j) => j === i ? { ...x, amount: toP(e.target.value) } : x) })} /></div>)}
        <button className="btn sm ghost" onClick={() => set({ ...s, packs: [...(s.packs ?? []), { qty: 50, amount: 900 }] })}>Add pack</button></> : null}
      {s.type === 'free' ? <>{num('Free units', s.free, n => set({ ...s, free: n }), false)}<p className="small">Then:</p>
        <SlabEditor value={s.then ?? { type: 'per_unit', unit: 500 }} onChange={t => set({ ...s, then: t.type === 'free' ? s.then : t })} /></> : null}
    </div>
  );
}

export function SlabSimulator({ slab }: { slab: Slab }) {
  const [qty, setQty] = useState('10'); const [sim, setSim] = useState<any>(null);
  const run = async () => { try { setSim(await api('/admin/prices/simulate', { method: 'POST', body: { slab, qty: Math.round(Number(qty)) } })); } catch (e: any) { setSim({ error: e?.message ?? String(e) }); } };
  return (
    <div>
      <div className="row"><label className="small">Quantity {slab.type === 'pct_cap' ? '(base amount in paise)' : ''} <input type="number" min={1} value={qty} onChange={e => setQty(e.target.value)} style={{ width: 110 }} /></label>
        <button className="btn sm ghost" onClick={run}>Preview</button></div>
      {sim?.error ? <p className="small" role="alert">{sim.error}</p> : sim ? <table className="tbl small"><tbody>
        {sim.lines.map((l: any, i: number) => <tr key={i}><td>{l.label ?? `${l.from}–${l.to ?? '…'}`}</td><td>{l.qty ?? ''}</td><td>{l.unit != null ? rupee(l.unit) : ''}</td><td>{rupee(l.amount)}</td></tr>)}
        <tr><td><b>Total (before GST rules)</b></td><td /><td /><td><b>{rupee(sim.total)}</b></td></tr></tbody></table> : null}
    </div>
  );
}

const slabText = (s: any): string => {
  if (!s) return 'none';
  switch (s.type) {
    case 'flat': return `flat ${rupee(s.amount)}`;
    case 'per_unit': return `${rupee(s.unit)} each`;
    case 'time': return `${rupee(s.unit)} per ${s.per}`;
    case 'graduated': case 'volume': return `${s.type}: ` + (s.tiers ?? []).map((t: any) => `${t.from}${t.to ? `–${t.to}` : '+'} at ${rupee(t.unit)}`).join(', ');
    case 'pct_cap': return `${s.bps / 100}%${s.min != null ? `, at least ${rupee(s.min)}` : ''}, at most ${rupee(s.cap)}`;
    case 'package': return 'packs: ' + (s.packs ?? []).map((k: any) => `${k.qty} for ${rupee(k.amount)}`).join(', ');
    case 'free': return `first ${s.free} free, then ${slabText(s.then)}`;
    default: return JSON.stringify(s);
  }
};
/** A publish or rollback waiting for its second person: exactly what would go live, from the request itself. */
export function PendingPublish({ version, onChanged }: { version: number; onChanged?: () => void }) {
  const pend = useApi<any[]>('/admin/prices/rule-requests'); const [why, setWhy] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const r = (pend.data ?? []).find(x => x.target === 'prices.publish' || x.target === 'prices.rollback');
  const decide = async (what: 'approve' | 'reject' | 'cancel') => { setBusy(true); setMsg(null);
    try { const x = await ruleDecision(r!.id, what, why);
      setMsg(x.status === 'failed' ? `Not applied: ${x.result?.error ?? 'it could not be carried out'}` : x.status === 'executed' ? 'Approved. Live now' : 'Closed. Drafts are kept'); }
    catch (e: any) { setMsg(e?.message ?? String(e)); } setBusy(false); setWhy(''); pend.reload(); onChanged?.(); };
  const show = (k: string, v: any) => v === undefined || v === null ? '—' : k === 'price' ? rupee(v) : k === 'active' ? (v ? 'on' : 'off') : k === 'slab' ? slabText(v) : String(v);
  return <div className="mt">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {pend.error ? <p className="small">Couldn't load waiting requests. <button className="btn sm ghost" onClick={pend.reload}>Try again</button></p> : null}
    {r ? <div><b>Waiting for a second person:</b> {r.summary} <span className="muted small">asked by {r.requestedBy} · expires {new Date(r.expiresAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</span>
      {r.target === 'prices.rollback' ? <><p className="small">Goes back to version {r.payload.version} (now {version}) and drops all unpublished drafts. Every line that changes:</p>
        <table className="tbl small"><thead><tr><th>Price</th><th>Change</th><th>Note</th></tr></thead><tbody>
          {Object.entries<any>(r.payload.plan ?? {}).map(([code, p]) => <tr key={code}><td>{code}</td><td>{['price', 'active', 'name', 'slab'].filter(k => JSON.stringify(p.live[k] ?? null) !== JSON.stringify(p.to[k] ?? null)).map(k => `${k}: ${show(k, p.live[k])} → ${show(k, p.to[k])}`).join('; ')}</td><td>{p.why ? `Switched off: ${p.why}` : ''}</td></tr>)}
          {Object.keys(r.payload.plan ?? {}).length === 0 ? <tr><td colSpan={3}>No live line changes.</td></tr> : null}</tbody></table></> :
        <table className="tbl small"><thead><tr><th>Price</th><th>Change</th><th>Draft by</th></tr></thead><tbody>
          {Object.entries<any>(r.payload.seen ?? {}).map(([code, s]) => <tr key={code}><td>{code}</td><td>{Object.keys(s.draft).map(k => `${k}: ${show(k, s.live[k])} → ${show(k, s.draft[k])}`).join('; ')}</td><td>{s.by}</td></tr>)}</tbody></table>}
      <div className="row small" style={{ flexWrap: 'wrap', gap: 6 }}>
        {r.canApprove ? <><input placeholder="Note (needed to reject)" value={why} onChange={e => setWhy(e.target.value)} aria-label="Decision note" />
          <button className="btn sm prism" disabled={busy} onClick={() => decide('approve')}>Approve</button>
          <button className="btn sm ghost" disabled={busy || why.trim().length < 3} onClick={() => decide('reject')}>Reject</button></> : null}
        {r.mine ? <button className="btn sm ghost" disabled={busy} onClick={() => decide('cancel')}>Cancel my request</button> : null}
      </div></div> : null}
  </div>;
}

/** Plan changes waiting for their second person: every plan that would change, before and after, from the request itself. */
export function PendingPlans({ onChanged }: { onChanged?: () => void }) {
  const pend = useApi<any[]>('/admin/prices/rule-requests'); const [why, setWhy] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const decide = async (id: string, what: 'approve' | 'reject' | 'cancel') => { setBusy(true); setMsg(null);
    try { const x = await ruleDecision(id, what, why[id] ?? '');
      setMsg(x.status === 'failed' ? `Not applied: ${x.result?.error ?? 'it could not be carried out'}` : x.status === 'executed' ? 'Approved. Live now' : 'Closed. Nothing changed'); }
    catch (e: any) { setMsg(e?.message ?? String(e)); } setBusy(false); pend.reload(); onChanged?.(); };
  const val = (k: string, v: any, cs: any) => k === 'prices' ? Object.entries<number>(v ?? {}).map(([c, n]) => `${c} ${cs?.[c]?.symbol ?? ''}${(n / 100).toFixed(2)}`).join(', ') || 'no price' : k === 'active' ? (v ? 'on sale' : 'off sale') : Array.isArray(v) ? v.join(', ') || 'none' : String(v ?? '—');
  const KEYS = ['name', 'period', 'prices', 'active', 'trialDays', 'features', 'perks', 'sort'];
  const lines = (r: any): string[] => {
    if (r.target === 'plans.meta') return Object.keys(r.payload.meta).filter(k => r.payload.meta[k] !== r.payload.seen[k]).map(k => `${r.payload.pid} · ${k}: ${r.payload.seen[k]} → ${r.payload.meta[k]}`);
    const was = r.payload.seen.plans, cs = r.payload.seen.countries, ids = new Set(r.payload.items.map((i: any) => i.id));
    const out = r.payload.items.flatMap((i: any) => { const o = i.id ? was[i.id] : null;
      const ks = KEYS.filter(k => k === 'features' ? JSON.stringify([...(o?.features ?? [])].sort()) !== JSON.stringify([...new Set(i.features)].sort()) : JSON.stringify(val(k, o?.[k], cs)) !== JSON.stringify(val(k, i[k], cs)));
      return ks.length ? [`${o ? o.name : `New plan ${i.name}`} · ${ks.map(k => o ? `${k}: ${val(k, o[k], cs)} → ${val(k, i[k], cs)}` : `${k}: ${val(k, i[k], cs)}`).join('; ')}`] : []; });
    return [...out, ...Object.values<any>(was).filter(o => o.active && !ids.has(o.id)).map(o => `${o.name} · removed: goes off sale`)];
  };
  const rs = (pend.data ?? []).filter(r => r.target === 'plans.set' || r.target === 'plans.meta');
  return <>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {pend.error ? <p className="small">Couldn't load waiting requests. <button className="btn sm ghost" onClick={pend.reload}>Try again</button></p> : null}
    {rs.map(r => <div className="mt" key={r.id}><b>Waiting for a second person</b> <span className="muted small">asked by {r.requestedBy} · expires {new Date(r.expiresAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</span>
      <ul className="small">{lines(r).map((l, i) => <li key={i}>{l}</li>)}</ul>
      <div className="row small" style={{ flexWrap: 'wrap', gap: 6 }}>
        {r.canApprove ? <><input placeholder="Note (needed to reject)" value={why[r.id] ?? ''} onChange={e => setWhy({ ...why, [r.id]: e.target.value })} aria-label="Decision note" />
          <button className="btn sm prism" disabled={busy} onClick={() => decide(r.id, 'approve')}>Approve</button>
          <button className="btn sm ghost" disabled={busy || (why[r.id] ?? '').trim().length < 3} onClick={() => decide(r.id, 'reject')}>Reject</button></> : null}
        {r.mine ? <button className="btn sm ghost" disabled={busy} onClick={() => decide(r.id, 'cancel')}>Cancel my request</button> : null}
      </div></div>)}
  </>;
}

type Near = { people: string; areas: string; cities: string; districts: string };
const NEAR: [keyof Near, string, string][] = [['areas', 'PIN codes', '636701'], ['cities', 'Cities', 'Dharmapuri'], ['districts', 'Districts', 'Dharmapuri'], ['people', 'Persons (account numbers)', 'usr_…']];
/** near: also by person, PIN code, city and district. group: a percentage for a whole group. book: a line of the price book, which may have its own tiers at a place. */
export function PriceRules({ code, canWrite, onChanged, near = false, group = false, book = false }: { code: string; canWrite: boolean; onChanged?: () => void; near?: boolean; group?: boolean; book?: boolean }) {
  const [how, setHow] = useState<'price' | 'pct'>(group ? 'pct' : 'price'); const [tiers, setTiers] = useState<Slab | null>(null);
  const [by, setBy] = useState<Near>({ people: '', areas: '', cities: '', districts: '' });
  const rules = useApi<any[]>(`/admin/prices/${code}/rules`);
  const pend = useApi<RuleReq[]>('/admin/prices/rule-requests'); const [why, setWhy] = useState<Record<string, string>>({});
  const decide = async (id: string, what: 'approve' | 'reject' | 'cancel') => { setMsg(null); try { const r = await ruleDecision(id, what, why[id] ?? '');
    setMsg(r.status === 'failed' ? `Not applied: ${r.result?.error ?? 'it could not be carried out'}` : r.status === 'executed' ? 'Approved — live now' : 'Closed'); } catch (e: any) { setMsg(e?.message ?? String(e)); } pend.reload(); rules.reload(); onChanged?.(); };
  const [price, setPrice] = useState(''); const [states, setStates] = useState(''); const [zones, setZones] = useState('');
  const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [note, setNote] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const ist = (d: string) => d ? new Date(`${d}T00:00:00+05:30`).getTime() : null;
  const list = (v: string) => v.split(',').map(x => x.trim()).filter(Boolean);
  const add = async () => { setMsg(null); try { await api(`/admin/prices/${code}/rules`, { method: 'POST', body: { ...(how === 'pct' ? { pct: Math.round(Number(price)) } : { price: toP(price), ...(tiers ? { slab: tiers } : {}) }), states: list(states).map(x => x.toUpperCase()), zones: list(zones), ...(near ? Object.fromEntries(NEAR.map(([k]) => [k, list(by[k])])) : {}), startAt: ist(from), endAt: ist(to), note } }); setMsg('Sent for a second person to approve. Nothing is live yet'); pend.reload(); setPrice(''); setTiers(null); rules.reload(); onChanged?.(); } catch (e: any) { setMsg(e?.message ?? String(e)); pend.reload(); } };
  const del = async (id: string) => { setMsg(null); try { await api(`/admin/prices/${code}/rules/${id}`, { method: 'DELETE' }); setMsg('Sent for a second person to approve. The rule stays until then'); pend.reload(); rules.reload(); onChanged?.(); } catch (e: any) { setMsg(e?.message ?? String(e)); } };
  const when = (ms?: number | null) => ms ? new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' }) : '—';
  return (
    <div className="mt">
      <h4>Location & time rules</h4>
      <p className="muted small">A matching price replaces the usual price and its tiers. A percentage changes the usual price and keeps its tiers. Adding or deleting a rule takes effect after a second person approves it.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <Columns><table className="tbl small"><thead><tr><th>Price</th><th>Where</th><th>From</th><th>To</th><th>Note</th><th /></tr></thead><tbody>
        {(rules.data ?? []).map(r => <tr key={r.id}><td>{r.pct != null ? `${r.pct > 0 ? '+' : ''}${r.pct}%` : rupee(r.price)}{r.slab ? <div className="muted">{slabText(r.slab)}</div> : null}</td><td>{r.states?.length ? r.states.join(', ') : r.zones?.length ? r.zones.join(', ') : NEAR.map(([k, l]) => r[k]?.length ? `${l}: ${r[k].join(', ')}` : '').filter(Boolean).join(' · ') || 'All India'}</td><td>{when(r.startAt)}</td><td>{when(r.endAt)}</td><td>{r.note}</td>
          <td>{canWrite ? <button className="btn sm ghost" onClick={() => del(r.id)}>Delete</button> : null}</td></tr>)}
        {(rules.data ?? []).length === 0 ? <tr><td colSpan={6} className="muted">No rules — everyone pays the base price.</td></tr> : null}
      </tbody></table></Columns>
      {(pend.data ?? []).filter(r => r.payload.code === code).map(r => <div className="row small" key={r.id} style={{ flexWrap: 'wrap', gap: 6 }}>
        <b>Waiting for a second person:</b> <span>{r.summary}</span> <span className="muted">asked by {r.requestedBy} · expires {new Date(r.expiresAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</span>
        {r.canApprove ? <><input placeholder="Note (needed to reject)" value={why[r.id] ?? ''} onChange={e => setWhy({ ...why, [r.id]: e.target.value })} aria-label="Decision note" />
          <button className="btn sm prism" onClick={() => decide(r.id, 'approve')}>Approve</button>
          <button className="btn sm ghost" disabled={(why[r.id] ?? '').trim().length < 3} onClick={() => decide(r.id, 'reject')}>Reject</button></> : null}
        {r.mine ? <button className="btn sm ghost" onClick={() => decide(r.id, 'cancel')}>Cancel my request</button> : null}
      </div>)}
      <div className="row mt" style={{ flexWrap: 'wrap', gap: 6 }}>
        {group || (!near && !book) || code.startsWith('join.') ? null : <select aria-label="Price or percentage" value={how} onChange={e => { setHow(e.target.value as 'price' | 'pct'); setTiers(null); }}><option value="price">A price</option><option value="pct">A percentage</option></select>}
        <label className="small">{how === 'pct' ? '% more, or with − less' : '₹'} <input type="number" {...(how === 'pct' ? { min: -90, max: 200, step: 1 } : { min: 0, step: 0.01 })} value={price} onChange={e => setPrice(e.target.value)} style={{ width: 90 }} /></label>
        <input placeholder="States (TN, KA) or blank" value={states} onChange={e => setStates(e.target.value)} aria-label="States" />
        <input placeholder="or zones (IN-SOUTH)" value={zones} onChange={e => setZones(e.target.value)} aria-label="Zones" />
        {near ? NEAR.map(([k, l, eg]) => <input key={k} placeholder={`or ${l}: ${eg}`} value={by[k]} onChange={e => setBy({ ...by, [k]: e.target.value })} aria-label={l} />) : null}
        <label className="small">From (IST) <input type="date" value={from} onChange={e => setFrom(e.target.value)} /></label>
        <label className="small">To <input type="date" value={to} onChange={e => setTo(e.target.value)} /></label>
        <input placeholder="Why (required)" value={note} onChange={e => setNote(e.target.value)} aria-label="Note" />
        {book && how === 'price' ? <button className="btn sm ghost" onClick={() => setTiers(tiers ? null : blankSlab('graduated'))}>{tiers ? 'No tiers' : 'Add tiers'}</button> : null}
        <button className="btn sm" disabled={!canWrite || !price || note.trim().length < 3} onClick={add}>Add rule</button>
      </div>
      {tiers ? <div className="mt"><SlabEditor value={tiers} onChange={setTiers} /><SlabSimulator slab={tiers} /></div> : null}
    </div>
  );
}

type Was = { price: number; active: boolean; name: string; slab?: Slab } | null;
export type Change = { version: number; at: number; from: Was; to: Was; why: string; askedBy: string | null; approvedBy: string };
export const shown = (x: Was) => x ? `${rupee(x.price)} ${x.active ? 'on' : 'off'}${x.slab ? `, ${slabText(x.slab)}` : ''}` : '—';
/** Everything about one price line: its tiers (saved as a draft by the host), its place and time rules, and each change so far. */
export function PriceLine({ code, name, slab, draft, busy, saveDraft, onChanged }: { code: string; name: string; slab?: Slab; /** saved, not live yet; null: the tiers are to go */ draft?: Slab | null; busy: boolean; saveDraft: (body: object) => void; onChanged: () => void }) {
  const past = useApi<Change[]>(`/admin/prices/${code}/history`); const [s, setS] = useState<Slab | null>(draft === undefined ? slab ?? null : draft);
  return <div>
    <h4>Tiers for {name}</h4>
    {draft !== undefined ? <p className="small">{draft ? 'This is the saved draft.' : 'A draft removes the tiers.'} Live now: {slabText(slab)}.</p> : null}
    {s ? <><SlabEditor value={s} onChange={setS} /><SlabSimulator slab={s} /></> : <p className="muted small">No tiers: everyone pays the base price.</p>}
    <div className="row mt">{s ? <button className="btn sm" disabled={busy} onClick={() => saveDraft({ slab: s })}>Save tiers as a draft</button> : <button className="btn sm ghost" onClick={() => setS(blankSlab('per_unit'))}>Add tiers</button>}
      {slab ? <button className="btn sm ghost" disabled={busy} onClick={() => saveDraft({ clearSlab: true })}>Draft: remove tiers</button> : null}</div>
    <PriceRules code={code} canWrite onChanged={onChanged} near book />
    <h4>History</h4>
    {past.error ? <Off r={past} /> : !past.data ? <p className="muted small">Loading…</p> : <Columns><table className="tbl small"><thead><tr><th>When (IST)</th><th>Before</th><th>After</th><th>Why</th><th>Asked by</th><th>Approved by</th></tr></thead>
      <tbody>{past.data.map(x => <tr key={x.version}><td>{new Date(x.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })}</td><td>{shown(x.from)}</td><td>{shown(x.to)}</td><td>{x.why}</td><td>{x.askedBy ?? '—'}</td><td>{x.approvedBy}</td></tr>)}</tbody></table></Columns>}
  </div>;
}

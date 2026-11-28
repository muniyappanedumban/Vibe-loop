/* Price Book (India pricing spec §5, V2 §0.7): the ONE canonical price list. INR only, integer paise.
   Draft a price / on-off / slab per SKU → preview in the simulator → someone else publishes (maker-checker,
   four-eyes) → every publish is a version; rollback affects future quotes only. Status: approved (can go live
   inside the owner's ranges), proposed (owner hasn't approved an amount — cannot go live), historical (reference
   only). API: /admin/prices, /admin/prices/{code}, /admin/prices/publish, /admin/prices/versions,
   /admin/prices/rollback, /admin/prices/simulate, /admin/prices/ranges. */
import { useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Tier = { from: number; to?: number | null; unit: number };
type Slab = { type: string; amount?: number; unit?: number; per?: string; tiers?: Tier[]; bps?: number; min?: number; cap?: number; packs?: { qty: number; amount: number }[]; free?: number; then?: Slab };
type Item = { code: string; section: string; name: string; price: number; active: boolean; status: string; feeType: string; refundable: boolean; draft: any; draftBy: string | null; slab?: Slab };
type Book = { version: number; sections: string[]; items: Item[]; drafts: number };
const TYPES = ['flat', 'per_unit', 'time', 'graduated', 'volume', 'pct_cap', 'package', 'free'];
const rupee = (p?: number | null) => p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const toP = (r: string) => Math.round(Number(r || 0) * 100);

function blank(t: string): Slab {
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

function SlabEditor({ s, set }: { s: Slab; set: (s: Slab) => void }) {
  const num = (label: string, v: number | undefined, on: (n: number) => void, rupees = true) => (
    <label className="row small" key={label}>{label} <input type="number" min={0} step={rupees ? 0.01 : 1} value={v == null ? '' : rupees ? v / 100 : v}
      onChange={e => on(rupees ? toP(e.target.value) : Math.round(Number(e.target.value || 0)))} style={{ width: 110 }} /></label>);
  const tiers = s.tiers ?? [];
  const setTier = (i: number, t: Partial<Tier>) => set({ ...s, tiers: tiers.map((x, j) => j === i ? { ...x, ...t } : x) });
  return (
    <div className="col" style={{ gap: 6 }}>
      <label className="row small">Type <select value={s.type} onChange={e => set(blank(e.target.value))}>{TYPES.map(t => <option key={t}>{t}</option>)}</select></label>
      {s.type === 'flat' ? num('Amount ₹', s.amount, n => set({ ...s, amount: n })) : null}
      {s.type === 'per_unit' ? num('Per unit ₹', s.unit, n => set({ ...s, unit: n })) : null}
      {s.type === 'time' ? <>{num('Per period ₹', s.unit, n => set({ ...s, unit: n }))}
        <label className="row small">Period <select value={s.per} onChange={e => set({ ...s, per: e.target.value })}>{['hour', 'day', 'week', 'month'].map(p => <option key={p}>{p}</option>)}</select></label></> : null}
      {s.type === 'graduated' || s.type === 'volume' ? <>
        <table className="tbl small"><thead><tr><th>From</th><th>To (blank = and up)</th><th>Unit ₹</th><th /></tr></thead><tbody>
          {tiers.map((t, i) => <tr key={i}>
            <td>{t.from}</td>
            <td><input type="number" min={t.from} value={t.to ?? ''} onChange={e => { const to = e.target.value === '' ? null : Math.round(Number(e.target.value));
              const next = tiers.map((x, j) => j === i ? { ...x, to } : j === i + 1 && to != null ? { ...x, from: to + 1 } : x); set({ ...s, tiers: next }); }} style={{ width: 90 }} /></td>
            <td><input type="number" min={0} step={0.01} value={t.unit / 100} onChange={e => setTier(i, { unit: toP(e.target.value) })} style={{ width: 90 }} /></td>
            <td>{tiers.length > 1 && i === tiers.length - 1 ? <button className="btn sm ghost" onClick={() => set({ ...s, tiers: tiers.slice(0, -1).map((x, j, a) => j === a.length - 1 ? { ...x, to: null } : x) })}>Remove</button> : null}</td>
          </tr>)}
        </tbody></table>
        <button className="btn sm ghost" onClick={() => { const last = tiers[tiers.length - 1]; const to = (last.to ?? last.from) as number;
          set({ ...s, tiers: [...tiers.slice(0, -1), { ...last, to }, { from: to + 1, to: null, unit: last.unit }] }); }}>Add tier</button>
        <p className="muted small">{s.type === 'graduated' ? 'Each tier is priced at its own rate.' : 'The whole quantity is priced at the rate of the tier it falls in.'} Tiers start at 1 with no gaps; only the last is open-ended.</p>
      </> : null}
      {s.type === 'pct_cap' ? <>{num('Percent (basis points, 100 = 1%)', s.bps, n => set({ ...s, bps: n }), false)}{num('Minimum ₹', s.min, n => set({ ...s, min: n }))}{num('Cap ₹', s.cap, n => set({ ...s, cap: n }))}</> : null}
      {s.type === 'package' ? <>{(s.packs ?? []).map((p, i) => <div className="row small" key={i}>Pack of <input type="number" min={1} value={p.qty} style={{ width: 70 }} onChange={e => set({ ...s, packs: s.packs!.map((x, j) => j === i ? { ...x, qty: Math.round(Number(e.target.value)) } : x) })} />
        for ₹<input type="number" min={0} step={0.01} value={p.amount / 100} style={{ width: 90 }} onChange={e => set({ ...s, packs: s.packs!.map((x, j) => j === i ? { ...x, amount: toP(e.target.value) } : x) })} /></div>)}
        <button className="btn sm ghost" onClick={() => set({ ...s, packs: [...(s.packs ?? []), { qty: 50, amount: 900 }] })}>Add pack</button></> : null}
      {s.type === 'free' ? <>{num('Free units', s.free, n => set({ ...s, free: n }), false)}<p className="small">Then:</p>
        <SlabEditor s={s.then ?? { type: 'per_unit', unit: 500 }} set={t => set({ ...s, then: t.type === 'free' ? s.then : t })} /></> : null}
    </div>
  );
}

export function PriceBook() {
  const { Card, ApiErr } = KIT;
  const book = useApi<Book>('/admin/prices'); const vers = useApi<any[]>('/admin/prices/versions');
  const [sec, setSec] = useState('all'); const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const [slab, setSlab] = useState<Slab | null>(null); const [price, setPrice] = useState(''); const [qty, setQty] = useState('10');
  const [sim, setSim] = useState<any>(null); const [msg, setMsg] = useState<string | null>(null); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const items = useMemo(() => (book.data?.items ?? []).filter(i => (sec === 'all' || i.section === sec) && (!q || (i.name + i.code).toLowerCase().includes(q.toLowerCase()))), [book.data, sec, q]);
  if (!book.data) return book.error ? <ApiErr msg={book.error} retry={book.reload} /> : <Card title="Price Book"><p className="muted">Loading…</p></Card>;
  const run = async (fn: () => Promise<any>, ok: string) => { if (busy) return; setBusy(true); setMsg(null);
    try { await fn(); setMsg(ok); book.reload(); vers.reload(); } catch (e: any) { setMsg(e?.message ?? String(e)); } finally { setBusy(false); } };
  const pick = (i: Item) => { setOpen(i.code); setSlab(i.draft?.slab ?? i.slab ?? null); setPrice(String((i.draft?.price ?? i.price) / 100)); setSim(null); };
  const cur = items.find(i => i.code === open) ?? book.data.items.find(i => i.code === open);
  return (
    <div className="grid">
      <Card title={`Price Book · v${book.data.version} · INR only`}>
        {msg ? <p className="small" role="status">{msg}</p> : null}
        <div className="row">
          <select value={sec} onChange={e => setSec(e.target.value)} aria-label="Section"><option value="all">All sections</option>{book.data.sections.map(s => <option key={s}>{s}</option>)}</select>
          <input placeholder="Search prices" value={q} onChange={e => setQ(e.target.value)} aria-label="Search prices" />
          <span className="muted small">{book.data.drafts} draft change(s)</span>
        </div>
        <table className="tbl small mt"><thead><tr><th>Item</th><th>Status</th><th>Price</th><th>Slab</th><th>Live</th><th>Draft</th></tr></thead><tbody>
          {items.map(i => <tr key={i.code} onClick={() => pick(i)} style={{ cursor: 'pointer', background: open === i.code ? 'var(--soft, #f3f4f8)' : undefined }}>
            <td><b>{i.name}</b><div className="muted">{i.code}</div></td>
            <td>{i.status}</td><td>{i.price ? rupee(i.price) : 'not set'}</td><td>{i.slab?.type ?? '—'}</td><td>{i.active ? 'on' : 'off'}</td>
            <td>{i.draft ? `by ${i.draftBy ?? '?'}` : ''}</td></tr>)}
        </tbody></table>
      </Card>
      {cur ? <Card title={cur.name}>
        <p className="small muted">{cur.code} · {cur.status}{cur.status !== 'approved' ? ' — the owner hasn’t approved an amount, so this can’t go live' : ''}</p>
        <label className="row small">Base price ₹ <input type="number" min={1} step={0.01} value={price} onChange={e => setPrice(e.target.value)} style={{ width: 110 }} /></label>
        <div className="row">
          <button className="btn sm" disabled={busy} onClick={() => run(() => api(`/admin/prices/${cur.code}`, { method: 'PUT', body: { price: toP(price) } }), 'Draft saved')}>Save price draft</button>
          <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/prices/${cur.code}`, { method: 'PUT', body: { active: !cur.active } }), cur.active ? 'Draft: switch off' : 'Draft: switch on')}>{cur.active ? 'Draft switch off' : 'Draft switch on'}</button>
          {cur.draft ? <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/prices/${cur.code}/draft`, { method: 'DELETE' }), 'Draft dropped')}>Drop draft</button> : null}
        </div>
        <PriceRules code={cur.code} />
        <h4 className="mt">Slab</h4>
        {slab ? <SlabEditor s={slab} set={setSlab} /> : <button className="btn sm ghost" onClick={() => setSlab(blank('graduated'))}>Add a slab</button>}
        {slab ? <div className="row mt">
          <button className="btn sm" disabled={busy} onClick={() => run(() => api(`/admin/prices/${cur.code}`, { method: 'PUT', body: { slab } }), 'Slab draft saved')}>Save slab draft</button>
          {cur.slab ? <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/prices/${cur.code}`, { method: 'PUT', body: { clearSlab: true } }), 'Draft: remove slab')}>Remove slab</button> : null}
        </div> : null}
        <h4 className="mt">Simulator</h4>
        <div className="row"><label className="small">Quantity {slab?.type === 'pct_cap' ? '(base ₹ in paise)' : ''} <input type="number" min={1} value={qty} onChange={e => setQty(e.target.value)} style={{ width: 110 }} /></label>
          <button className="btn sm ghost" disabled={busy || !slab} onClick={async () => { try { setSim(await api('/admin/prices/simulate', { method: 'POST', body: { slab, qty: Math.round(Number(qty)) } })); } catch (e: any) { setSim({ error: e?.message }); } }}>Preview</button></div>
        {sim ? sim.error ? <p className="small" role="alert">{sim.error}</p> : <table className="tbl small"><tbody>
          {sim.lines.map((l: any, i: number) => <tr key={i}><td>{l.label ?? `${l.from}–${l.to ?? '…'}`}</td><td>{l.qty ?? ''}</td><td>{l.unit != null ? rupee(l.unit) : ''}</td><td>{rupee(l.amount)}</td></tr>)}
          <tr><td><b>Total (before GST rules)</b></td><td /><td /><td><b>{rupee(sim.total)}</b></td></tr></tbody></table> : null}
      </Card> : null}
      <Card title="Publish & history">
        <p className="small muted">Someone other than the author of each draft must publish. Accepted quotes and orders keep their own prices; changes apply to new quotes only.</p>
        <div className="row"><input placeholder="Publish note (why)" value={note} onChange={e => setNote(e.target.value)} style={{ flex: 1 }} />
          <button className="btn sm prism" disabled={busy || !book.data.drafts} onClick={() => run(() => api('/admin/prices/publish', { method: 'POST', body: { note } }), 'Published (or sent for approval)')}>Publish drafts</button></div>
        <table className="tbl small mt"><thead><tr><th>Version</th><th>Note</th><th>By</th><th /></tr></thead><tbody>
          {(vers.data ?? []).map(v => <tr key={v.version}><td>v{v.version}</td><td>{v.note}</td><td>{v.by}</td>
            <td>{v.version !== book.data!.version ? <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api('/admin/prices/rollback', { method: 'POST', body: { version: v.version } }), `Rolled back to v${v.version} (as a new version)`)}>Roll back to this</button> : 'current'}</td></tr>)}
        </tbody></table>
      </Card>
    </div>
  );
}

/* Location + time rules (owner 29 Nov): apply instantly, audited, any amount (owner decision), note required; most specific wins
   (state > zone > all-India), newest on a tie; quotes freeze the price. */
function PriceRules({ code }: { code: string }) {
  const rules = useApi<any[]>(`/admin/prices/${code}/rules`);
  const [price, setPrice] = useState(''); const [states, setStates] = useState(''); const [zones, setZones] = useState('');
  const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [note, setNote] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const ist = (d: string) => d ? new Date(`${d}T00:00:00+05:30`).getTime() : null;
  const list = (v: string) => v.split(',').map(x => x.trim()).filter(Boolean);
  const add = async () => { setMsg(null); try { await api(`/admin/prices/${code}/rules`, { method: 'POST', body: { price: toP(price), states: list(states).map(x => x.toUpperCase()), zones: list(zones), startAt: ist(from), endAt: ist(to), note } }); setMsg('Rule added — live now'); setPrice(''); rules.reload(); } catch (e: any) { setMsg(e?.message ?? String(e)); } };
  const del = async (id: string) => { setMsg(null); try { await api(`/admin/prices/${code}/rules/${id}`, { method: 'DELETE' }); setMsg('Rule removed — live now'); rules.reload(); } catch (e: any) { setMsg(e?.message ?? String(e)); } };
  const when = (ms?: number | null) => ms ? new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' }) : '—';
  return (
    <div className="mt">
      <h4>Location & time rules</h4>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <table className="tbl small"><thead><tr><th>Price</th><th>Where</th><th>From</th><th>To</th><th>Note</th><th /></tr></thead><tbody>
        {(rules.data ?? []).map(r => <tr key={r.id}><td>{rupee(r.price)}</td><td>{r.states?.length ? r.states.join(', ') : r.zones?.length ? r.zones.join(', ') : 'All India'}</td><td>{when(r.startAt)}</td><td>{when(r.endAt)}</td><td>{r.note}</td>
          <td><button className="btn sm ghost" onClick={() => del(r.id)}>Delete</button></td></tr>)}
        {(rules.data ?? []).length === 0 ? <tr><td colSpan={6} className="muted">No rules — everyone pays the base price.</td></tr> : null}
      </tbody></table>
      <div className="row mt" style={{ flexWrap: 'wrap', gap: 6 }}>
        <label className="small">₹ <input type="number" min={0} step={0.01} value={price} onChange={e => setPrice(e.target.value)} style={{ width: 90 }} /></label>
        <input placeholder="States (TN, KA) or blank" value={states} onChange={e => setStates(e.target.value)} aria-label="States" />
        <input placeholder="or zones (IN-SOUTH)" value={zones} onChange={e => setZones(e.target.value)} aria-label="Zones" />
        <label className="small">From (IST) <input type="date" value={from} onChange={e => setFrom(e.target.value)} /></label>
        <label className="small">To <input type="date" value={to} onChange={e => setTo(e.target.value)} /></label>
        <input placeholder="Why (required)" value={note} onChange={e => setNote(e.target.value)} aria-label="Note" />
        <button className="btn sm" disabled={!price || note.trim().length < 3} onClick={add}>Add rule</button>
      </div>
    </div>
  );
}

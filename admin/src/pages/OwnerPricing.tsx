/* R82 (owner, 2 Dec): the figures only the owner sets.
   1. Ad prices by place + platform fees (ads policy placeRates / fees). The Ads Manager quote and the price locked at approval use the
      same server function (ad_pricing.price), so what an advertiser sees is what they pay. Empty lists = one all-India rate, no fee.
   2. GST invoice / credit-note number series (OFF until the owner turns it on with the CA's confirmation). */
import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import { KIT } from '../App';
import { codeWord } from '../plainWords';

type PlaceRate = { id: string; name: string; states: string[]; districts?: string[]; pins?: string[]; cpmRate: number };
type Fee = { id: string; name: string; bps: number; places?: { states?: string[]; districts?: string[]; pins?: string[] } };
type Series = { enabled: boolean; invoicePrefix: string; creditPrefix: string; debitPrefix: string; digits: number; caReference: string; fy: string; maxLength: number;
  series: Record<'inv' | 'cn', { issued: number; next: string }>; by?: string };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30) || 'x';

export function AdPlacePrices() {
  const { Card } = KIT;
  const [rates, setRates] = useState<PlaceRate[] | null>(null); const [highest, setHighest] = useState(false); const [fees, setFees] = useState<Fee[]>([]); const [base, setBase] = useState(0);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [nr, setNr] = useState({ name: '', states: '', rupees: '' }); const [nf, setNf] = useState({ name: '', pct: '', places: '' });
  const [stale, setStale] = useState<{ id: string; name: string; why: string }[]>([]);      // read-only: saved fee places that are not geo ids (vibeloop1)
  const load = useCallback(async () => {
    try { const p = await api<{ cpmRate: number; placeRates?: PlaceRate[]; fees?: Fee[]; allIndiaUsesHighest?: boolean }>('/admin/ads/policy'); setRates(p.placeRates ?? []); setHighest(!!p.allIndiaUsesHighest); setFees(p.fees ?? []); setBase(p.cpmRate); }
    catch (e) { setMsg((e as Error).message); }
    try { setStale((await api<{ rows: { id: string; name: string; why: string }[] }>('/admin/ads/fee-places-check')).rows); } catch { setStale([]); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (body: { placeRates?: PlaceRate[]; fees?: Fee[]; allIndiaUsesHighest?: boolean }, ok: string) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<{ approvalRequired?: boolean }>('/admin/ads/policy', { method: 'PUT', body });
      setMsg(r && r.approvalRequired ? 'Sent for approval: a change to platform fees needs a second person before it takes effect.' : ok); await load();
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  if (!rates) return <Card title="Ad prices by place"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const feePct = fees.reduce((s, f) => s + f.bps, 0) / 100;
  const addRate = () => {
    const all = nr.states.split(/[\s,]+/).filter(Boolean); const pins = all.filter(x => /^\d/.test(x)); const cpm = Math.round(Number(nr.rupees) * 100);
    save({ placeRates: [...rates, { id: slug(nr.name), name: nr.name.trim(), states: all.filter(x => !/^\d|:/.test(x)).map(x => x.toUpperCase()), districts: all.filter(x => x.includes(':')).map(x => x.slice(0, 2).toUpperCase() + x.slice(2).toLowerCase()), pins, cpmRate: cpm }] }, `${nr.name}: ${rs(cpm)} per 1,000`).then(() => setNr({ name: '', states: '', rupees: '' }));
  };
  const addFee = () => {
    const all = nf.places.split(/[\s,]+/).filter(Boolean);      // C41: optional: only campaigns aimed at these places pay the fee; blank = all India
    const places = { states: all.filter(x => /^[A-Za-z]{2}$/.test(x)).map(x => x.toUpperCase()), districts: all.filter(x => /^[A-Za-z]{2}:[A-Za-z0-9-]+$/.test(x)).map(x => x.slice(0, 2).toUpperCase() + ':' + x.slice(3).toLowerCase()), pins: all.filter(x => /^\d{6}$/.test(x)) };
    const understood = places.states.length + places.districts.length + places.pins.length;
    const readable = (x: string) => /^[A-Za-z]{2}$/.test(x) || /^[A-Za-z]{2}:[A-Za-z0-9-]+$/.test(x) || /^\d{6}$/.test(x);
    const unread = all.filter(x => !readable(x));
    if (unread.length) { setMsg(`Not understood: ${unread.join(', ')}. Use state codes (TN), districts (TN:coimbatore) or 6-digit PINs. Nothing was saved.`); return; }      // never saved as all India by mistake (vibeloop8)      // never saved as all India by mistake (vibeloop8)
    const named = understood > 0;
    return save({ fees: [...fees, { id: slug(nf.name), name: nf.name.trim(), bps: Math.round(Number(nf.pct) * 100), ...(named ? { places } : {}) }] }, `${nf.name}: ${nf.pct}%`).then(() => setNf({ name: '', pct: '', places: '' }));
  };
  return (
    <Card title="Ad prices by place and platform fees">
      <p className="muted small">All-India rate: {rs(base)} per 1,000 people shown (set above). A campaign aimed at places listed here pays the highest matching
        place rate. A PIN’s own rate counts before its district’s, and a district’s before its state’s. Fees are added on top as a share of that rate. Campaigns keep the price they had when approved (shown on the campaign); changes apply to new approvals and quotes. If an advertiser changes the states after the estimate, the approved price follows the saved states.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <label className="row small"><input type="checkbox" checked={highest} disabled={busy || !rates.length} onChange={e => save({ allIndiaUsesHighest: e.target.checked }, e.target.checked ? 'All-India campaigns now pay the highest place price' : 'All-India campaigns pay the all-India rate')} />
        All-India campaigns (no place chosen) pay the highest place price instead of the all-India rate</label>
      <table className="tbl"><thead><tr><th>Name</th><th>Places</th><th className="num">Per 1,000</th><th className="num">With fees</th><th /></tr></thead>
        <tbody>{rates.map(r => <tr key={r.id}><td>{r.name}</td><td className="small">{[...(r.states ?? []), ...(r.districts ?? []), ...(r.pins ?? [])].join(', ')}</td><td className="num">{rs(r.cpmRate)}</td>
          <td className="num">{rs(Math.round(r.cpmRate * (1 + feePct / 100)))}</td>
          <td><button className="btn sm ghost" disabled={busy} onClick={() => save({ placeRates: rates.filter(x => x.id !== r.id) }, `${r.name} removed`)}>Remove</button></td></tr>)}
          {!rates.length ? <tr><td colSpan={5} className="muted small">No place prices: every campaign pays the all-India rate.</td></tr> : null}</tbody></table>
      <div className="row">
        <input aria-label="Place name" placeholder="Name (e.g. Metro states)" value={nr.name} maxLength={60} onChange={e => setNr({ ...nr, name: e.target.value })} />
        <input aria-label="States, districts or PINs" placeholder="MH, TN:coimbatore or 641001" value={nr.states} onChange={e => setNr({ ...nr, states: e.target.value })} />
        <input aria-label="Rupees per 1,000" type="number" min={1} placeholder="₹ per 1,000" value={nr.rupees} onChange={e => setNr({ ...nr, rupees: e.target.value })} />
        <button className="btn sm" disabled={busy || nr.name.trim().length < 2 || !nr.states.trim() || !(Number(nr.rupees) >= 1)} onClick={addRate}>Add place price</button>
      </div>
      <h4>Platform fees · {feePct}% in total</h4>
      {stale.length ? <div className="note" role="status"><strong>Fee places needing a fix</strong> (not geo ids; nothing is changed automatically, fix or remove them): {stale.map(r => `${r.name ?? r.id}: ${r.why}`).join(' · ')}</div> : null}
      <table className="tbl"><tbody>{fees.map(f => <tr key={f.id}><td>{f.name}</td><td className="small">{f.places ? [...(f.places.states ?? []), ...(f.places.districts ?? []), ...(f.places.pins ?? [])].join(', ') : 'All India'}</td><td className="num">{f.bps / 100}%</td>
        <td><button className="btn sm ghost" disabled={busy} onClick={() => save({ fees: fees.filter(x => x.id !== f.id) }, `${f.name} removed`)}>Remove</button></td></tr>)}
        {!fees.length ? <tr><td colSpan={4} className="muted small">No platform fee.</td></tr> : null}</tbody></table>
      <div className="row">
        <input aria-label="Fee name" placeholder="Fee name" value={nf.name} maxLength={60} onChange={e => setNf({ ...nf, name: e.target.value })} />
        <input aria-label="Fee percent" type="number" min={0} max={50} step={0.01} placeholder="%" value={nf.pct} onChange={e => setNf({ ...nf, pct: e.target.value })} />
        <input aria-label="Fee places (optional)" placeholder="Places: TN, TN:coimbatore or 641001 (blank = all India)" value={nf.places} onChange={e => setNf({ ...nf, places: e.target.value })} />
        <button className="btn sm" disabled={busy || nf.name.trim().length < 2 || !(Number(nf.pct) >= 0 && Number(nf.pct) <= 50)} onClick={addFee}>Add fee</button>
      </div>
      <p className="muted small">Every change is kept in the history. A fee with places is charged only on campaigns aimed at those places; a change to platform fees waits for a second person.</p>
    </Card>
  );
}

export function GstSeriesCard() {
  const { Card, Pill } = KIT;
  const [s, setS] = useState<Series | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [f, setF] = useState({ invoicePrefix: '', creditPrefix: '', debitPrefix: 'VLDN', digits: 5, caReference: '', reason: '' });
  const load = useCallback(async () => {
    try { const v = await api<Series>('/admin/finance/gst-series'); setS(v); setF(x => ({ ...x, invoicePrefix: v.invoicePrefix, creditPrefix: v.creditPrefix, debitPrefix: v.debitPrefix, digits: v.digits, caReference: v.caReference })); }
    catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!s) return <Card title="GST invoice numbers"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const put = async (enabled: boolean) => {
    setBusy(true); setMsg(null);
    try { setS(await api<Series>('/admin/finance/gst-series', { method: 'PUT', body: { ...f, enabled } })); setMsg(enabled ? 'Numbering is on' : 'Saved successfully.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const ok = f.reason.trim().length >= 5;
  return (
    <Card title="GST invoice numbers" extra={<Pill tone={s.enabled ? 'mint' : 'amber'}>{s.enabled ? 'ON' : 'OFF'}</Pill>}>
      <p className="muted small">One consecutive series per financial year (1 April), at most {s.maxLength} characters. While OFF, people get a
        "Receipt with tax details" and no invoice number. Turn it on only after your CA confirms the format. Only the owner can change this.</p>
      <p className="small">FY {s.fy}: invoices issued {s.series.inv.issued}, next <code>{s.series.inv.next}</code> · credit notes issued {s.series.cn.issued}, next <code>{s.series.cn.next}</code></p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <div className="row">
        <label className="small">Invoice prefix <input aria-label="Invoice prefix" value={f.invoicePrefix} maxLength={6} onChange={e => setF({ ...f, invoicePrefix: e.target.value.toUpperCase() })} /></label>
        <label className="small">Credit note prefix <input aria-label="Credit note prefix" value={f.creditPrefix} maxLength={6} onChange={e => setF({ ...f, creditPrefix: e.target.value.toUpperCase() })} /></label>
        <label className="small">Debit note prefix <input aria-label="Debit note prefix" value={f.debitPrefix} maxLength={6} onChange={e => setF({ ...f, debitPrefix: e.target.value.toUpperCase() })} /></label>
        <label className="small">Digits <select aria-label="Digits" value={f.digits} onChange={e => setF({ ...f, digits: Number(e.target.value) })}>{[3, 4, 5, 6].map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></label>
      </div>
      <label className="small">CA confirmation (who, date, document) <input aria-label="CA confirmation" value={f.caReference} maxLength={200} onChange={e => setF({ ...f, caReference: e.target.value })} /></label>
      <label className="small">Reason (kept in the history) <input aria-label="Reason" value={f.reason} maxLength={300} onChange={e => setF({ ...f, reason: e.target.value })} /></label>
      <div className="row">
        <button className="btn sm" disabled={busy || !ok} onClick={() => put(s.enabled)}>Save</button>
        {s.enabled ? <button className="btn sm ghost" disabled={busy || !ok} onClick={() => put(false)}>Turn numbering off</button>
          : <button className="btn sm prism" disabled={busy || !ok || f.caReference.trim().length < 5} onClick={() => put(true)}>Turn numbering on</button>}
      </div>
    </Card>
  );
}

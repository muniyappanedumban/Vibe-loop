/* C/27: GST details, the GST report with its file, and the invoices for ads. Servers: routes_ad_billing.py (finance permission).
   Changing the GST details can need a second person (approvals, "tax"). Amounts are in paise. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';

type Gst = { enabled: boolean; on: boolean; gstin: string; stateCode: string; rateBps: number; legalName: string; gstLegalName: string; address: string };
type Sum = { gross: number; taxable: number; cgst: number; sgst: number; igst: number; count: number };
type Report = { totals: Sum; bySource: Record<string, Sum>; byPlaceOfSupply: Record<string, Sum> };
type Inv = { id: string; number: string; kind: string; month: string; gross: number; taxable: number; tax: number; taxInvoice: boolean; buyerGstin: string; at: number };
type Full = Inv & { seller: Record<string, unknown>; buyer: { name: string; address: string; gstin: string } };
const rs = (p: number) => (p / 100).toLocaleString('en-IN', { style: 'currency', currency: 'INR' });
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const thisMonth = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }).slice(0, 7);
const word = (s: string) => s.replace(/_/g, ' ');

function Details() {
  const { Card, Gate, Pill, Toggle } = KIT; const r = useApi<Gst>('/admin/gst/settings'); const [edit, setEdit] = useState<Partial<Gst> & { rate?: string }>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const save = async (g: Gst) => {
    const x = { ...g, ...edit }; const gstin = x.gstin.trim().toUpperCase(); setBusy(true); setMsg('');
    try {
      await api('/admin/gst/settings', { method: 'PUT', body: { enabled: x.enabled, gstin, stateCode: gstin ? gstin.slice(0, 2) : x.stateCode, rateBps: edit.rate === undefined ? g.rateBps : Math.round(Number(edit.rate) * 100), legalName: x.legalName, gstLegalName: x.gstLegalName.trim(), address: x.address } });
      setEdit({}); setMsg('Saved'); r.reload();
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Gate rs={[r]}>{() => {
    const g = r.data!; const x = { ...g, ...edit }; const rate = edit.rate ?? String(g.rateBps / 100); const n = Number(rate);
    const bad = (x.gstin.trim() !== '' && !/^\d{2}[A-Z0-9]{13}$/i.test(x.gstin.trim())) || rate.trim() === '' || !(n >= 0 && n <= 28) || x.gstLegalName.trim().length < 2;
    return <Card title="GST details" extra={<Pill tone={g.on ? 'mint' : 'amber'}>{g.on ? 'GST is charged' : 'GST is off'}</Pill>}>
      <div className="fgrid">
        <label><small>GSTIN</small><input maxLength={15} value={x.gstin} onChange={e => setEdit({ ...edit, gstin: e.target.value })} /></label>
        <label><small>Rate in %</small><input type="number" min={0} max={28} step={0.5} value={rate} onChange={e => setEdit({ ...edit, rate: e.target.value })} /></label>
        <label><small>Registered name on invoices</small><input maxLength={160} value={x.gstLegalName} onChange={e => setEdit({ ...edit, gstLegalName: e.target.value })} /></label>
        <label><small>Address, ending with the PIN code</small><input maxLength={300} value={x.address} onChange={e => setEdit({ ...edit, address: e.target.value })} /></label></div>
      <div className="row mt"><Toggle on={x.enabled} onClick={() => setEdit({ ...edit, enabled: !x.enabled })} label="Charge GST" /><span className="small">Charge GST</span>
        <button className="btn sm" disabled={busy || bad || !Object.keys(edit).length} onClick={() => save(g)}>Save</button></div>
      {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
  }}</Gate>;
}

function Summary() {
  const { Card } = KIT; const [from, setFrom] = useState(thisMonth); const [to, setTo] = useState(thisMonth); const [test, setTest] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const ok = !!from && !!to && from <= to; const q = `from=${from}&to=${to}&includeTest=${test}`;
  const file = async () => { setBusy(true); setMsg(''); try { await downloadCsv(`/admin/gst/report.csv?${q}`, `gst-${from}-${to}.csv`); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="GST report" extra={<button className="btn sm ghost" disabled={busy || !ok} onClick={file}>Download file</button>}>
    <div className="row"><label className="small">From <input type="month" value={from} onChange={e => setFrom(e.target.value)} /></label><label className="small">To <input type="month" value={to} onChange={e => setTo(e.target.value)} /></label>
      <label className="small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> With test payments</label></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}{ok ? <Rows key={q} q={q} /> : <p className="muted">Choose a first month that isn't after the last.</p>}</Card>;
}
function Rows({ q }: { q: string }) {
  const { Gate } = KIT; const r = useApi<Report>(`/admin/gst/report?${q}`);
  const head = (t: string) => <tr key={t}><th colSpan={6} scope="colgroup">{t}</th></tr>;
  const line = (k: string, s: Sum) => <tr key={k}><td>{k}</td><td className="num">{s.count}</td><td className="num">{rs(s.taxable)}</td><td className="num">{rs(s.cgst)}</td><td className="num">{rs(s.sgst)}</td><td className="num">{rs(s.igst)}</td></tr>;
  return <Gate rs={[r]}>{() => !r.data!.totals.count ? <p className="muted">No GST was recorded in these months.</p> : <div className="tablewrap"><table><thead><tr><th /><th>Entries</th><th>Before tax</th><th>CGST</th><th>SGST</th><th>IGST</th></tr></thead><tbody>
    {head('By source')}{Object.entries(r.data!.bySource).map(([k, s]) => line(word(k), s))}{head('The same, by state')}{Object.entries(r.data!.byPlaceOfSupply).map(([k, s]) => line(`State code ${k}`, s))}{line('Total', r.data!.totals)}</tbody></table><p className="muted small">GST on ads counts in the month its invoice was made.</p></div>}</Gate>;
}

function Invoices() {
  const { Card, Gate } = KIT; const [month, setMonth] = useState(''); const r = useApi<{ invoices: Inv[] }>(`/admin/ads/invoices${month ? `?month=${month}` : ''}`);
  const [open, setOpen] = useState<Full | null>(null); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (fn: () => Promise<void>) => { setBusy(true); setMsg(''); try { await fn(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const make = () => run(async () => { const d = await api<{ issued: Inv[] }>(`/admin/ads/invoices/run?month=${month}`, { method: 'POST' }); setSure(false); setMsg(d.issued.length ? `${d.issued.length} made` : 'Nothing was missing'); r.reload(); });
  return <Card title="Invoices for ads" extra={<label className="small">Month <input type="month" value={month} onChange={e => { setMonth(e.target.value); setSure(false); setOpen(null); }} /></label>}>
    {month && month < thisMonth() ? <div className="row">{sure ? <><span className="small">They get today's GST details and rate, and can't be deleted afterwards.</span><button className="btn sm" disabled={busy} onClick={make}>Make them</button><button className="btn sm ghost" onClick={() => setSure(false)}>Cancel</button></> : <button className="btn sm ghost" onClick={() => setSure(true)}>Make missing invoices</button>}</div> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => !r.data!.invoices.length ? <p className="muted">No invoices{month ? ' for this month' : ' yet'}.</p> : <div className="tablewrap"><table><thead><tr><th>Number</th><th>Month</th><th>Date</th><th>Before tax</th><th>GST</th><th>Total</th><th /></tr></thead><tbody>
      {r.data!.invoices.map(i => <tr key={i.id}><td>{i.number}<div className="muted small">{i.kind === 'credit_note' ? 'Credit note' : i.taxInvoice ? 'Tax invoice' : 'Invoice without GST'}</div>{open?.id === i.id ? <div className="small">{[open.buyer.name, open.buyer.address, open.buyer.gstin].filter(Boolean).join(' · ') || 'No buyer details'}</div> : null}</td>
        <td>{i.month}</td><td>{day(i.at)}</td><td className="num">{rs(i.taxable)}</td><td className="num">{rs(i.tax)}</td><td className="num">{rs(i.gross)}</td>
        <td className="r"><button className="btn sm ghost" disabled={busy} onClick={() => open?.id === i.id ? setOpen(null) : run(async () => setOpen(await api<Full>(`/admin/ads/invoices/${i.id}`)))}>{open?.id === i.id ? 'Close' : 'Buyer'}</button></td></tr>)}</tbody></table>{r.data!.invoices.length >= 500 ? <p className="muted small">Only the newest 500 are shown. Choose a month to see the others.</p> : null}</div>}</Gate></Card>;
}

export function TaxDesk() { return <div className="grid"><Details /><Summary /><Invoices /></div>; }

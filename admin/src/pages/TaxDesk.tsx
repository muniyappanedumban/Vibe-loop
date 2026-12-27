/* C/27: GST details, the GST report with its file, and the invoices for ads. Servers: routes_ad_billing.py (finance permission).
   Changing the GST details can need a second person (approvals, "tax"). Amounts are in paise. */
import { DebitNotes } from './DebitNotes';
import { lastDay, usePeriod } from '../period';
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { Off } from '../TurnOn';
import { ruleForm, ruleOf, ruleProblem, type Rule, type RuleForm } from '../payoutTaxModel';
import { codeWord } from '../plainWords';
import { RuleFields, TaxHanded } from './PayoutTax';
import { PlatformPays, PriceSteps } from './ShopTax';
import { paysOf, rowsOf, shopTaxProblem, stepsOf, type Pays, type Step, type StepRow } from '../shopTaxModel';

type Gst = { enabled: boolean; on: boolean; gstin: string; stateCode: string; rateBps: number | null; noRate?: string[]; legalName: string; gstLegalName: string; address: string; /** switch taxCare: every rate needs the accountant's reference */ careful?: boolean };
type Sum = { gross: number; taxable: number; cgst: number; sgst: number; igst: number; count: number };
type Report = { shopTax?: number; platformPays?: { food: number; delivery: number }; totals: Sum; bySource: Record<string, Sum>; byPlaceOfSupply: Record<string, Sum> };
type Inv = { id: string; number: string; kind: string; month: string; gross: number; taxable: number; tax: number; taxInvoice: boolean; buyerGstin: string; at: number };
type Full = Inv & { seller: Record<string, unknown>; buyer: { name: string; address: string; gstin: string } };
const rs = (p: number) => (p / 100).toLocaleString('en-IN', { style: 'currency', currency: 'INR' });
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const thisMonth = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }).slice(0, 7);
const word = (s: string) => s.replace(/_/g, ' ');

function Details() {
  const { Card, Gate, Pill, Toggle } = KIT; const r = useApi<Gst>('/admin/gst/settings'); const [edit, setEdit] = useState<Partial<Gst> & { rate?: string; ca?: string }>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const save = async (g: Gst) => {
    const x = { ...g, ...edit }; const gstin = x.gstin.trim().toUpperCase(); setBusy(true); setMsg('');
    try {
      await api('/admin/gst/settings', { method: 'PUT', body: { enabled: x.enabled, gstin, stateCode: gstin ? gstin.slice(0, 2) : x.stateCode, rateBps: edit.rate === undefined ? g.rateBps : edit.rate.trim() === '' ? null : Math.round(Number(edit.rate) * 100), legalName: x.legalName, gstLegalName: x.gstLegalName.trim(), address: x.address, ...(edit.ca?.trim() ? { caReference: edit.ca.trim() } : {}) } });
      setEdit({}); setMsg('Saved successfully.'); r.reload();
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Gate rs={[r]}>{() => {
    const g = r.data!; const x = { ...g, ...edit }; const rate = edit.rate ?? (g.rateBps === null ? '' : String(g.rateBps / 100)); const n = Number(rate);
    const bad = (x.gstin.trim() !== '' && !/^\d{2}[A-Z0-9]{13}$/i.test(x.gstin.trim())) || !(n >= 0 && n <= 40) || x.gstLegalName.trim().length < 2 || (!!g.careful && !!edit.rate?.trim() && !edit.ca?.trim());
    return <Card title="GST details" extra={<Pill tone={g.on ? 'mint' : 'amber'}>{g.on ? 'GST is charged' : 'GST is off'}</Pill>}>
      {g.on && g.noRate?.length ? <p className="note" role="alert">No GST rate is set for: {g.noRate.join(', ')}. These are sold without a GST line. Type the rate here, or one for each kind under Tax rules.</p> : null}
      <div className="fgrid">
        <label><small>GSTIN</small><input maxLength={15} value={x.gstin} onChange={e => setEdit({ ...edit, gstin: e.target.value })} /></label>
        <label><small>Rate in %</small><input type="number" min={0} max={40} step={0.5} value={rate} onChange={e => setEdit({ ...edit, rate: e.target.value })} /></label>
        <label><small>Registered name on invoices</small><input maxLength={160} value={x.gstLegalName} onChange={e => setEdit({ ...edit, gstLegalName: e.target.value })} /></label>
        <label><small>Address, ending with the PIN code</small><input maxLength={300} value={x.address} onChange={e => setEdit({ ...edit, address: e.target.value })} /></label>
        {g.careful && edit.rate?.trim() ? <label><small>The accountant's reference for this rate</small><input maxLength={200} value={edit.ca ?? ''} onChange={e => setEdit({ ...edit, ca: e.target.value })} /></label> : null}</div>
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
  return <Gate rs={[r]}>{() => <>{r.data!.shopTax ? <p className="note">Not in this list: ₹{(r.data!.shopTax / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })} of tax booked for the shop (its fees, fees from wallets, TCS and TDS). See Shop, Reports, GST.</p> : null}{r.data!.platformPays?.food || r.data!.platformPays?.delivery ? <p className="note">Of it, GST that LoopVib pays itself: {rs(r.data!.platformPays.food)} for food of stores, {rs(r.data!.platformPays.delivery)} for delivery.</p> : null}{!r.data!.totals.count ? <p className="muted">No GST was recorded in these months.</p> : <div className="tablewrap"><table><thead><tr><th /><th>Entries</th><th>Before tax</th><th>CGST</th><th>SGST</th><th>IGST</th></tr></thead><tbody>
    {head('By source')}{Object.entries(r.data!.bySource).map(([k, s]) => line(word(k), s))}{head('The same, by state')}{Object.entries(r.data!.byPlaceOfSupply).map(([k, s]) => line(`State code ${k}`, s))}{line('Total', r.data!.totals)}</tbody></table><p className="muted small">GST on ads counts in the month its invoice was made.</p></div>}</>}</Gate>;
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

type Rules = { sac: Record<string, string>; tdsBps: number | null; tcsBps: number | null; promoCredit: 'discount' | 'expense'; caReference: string; categories: string[]; rateBps?: Record<string, number>; names?: Record<string, string>; /** creators' payouts; shown while the switch payoutTax is on */ payout?: Partial<Rule>; payoutOn?: boolean; careful?: boolean;
  /** the shop: the lists come only while the switches platformGst and gstPriceSteps are on */ platformPays?: Partial<Pays>; priceSteps?: Record<string, Step>; storeKinds?: { id: string; name: string }[]; productKinds?: { id: string; name: string; under?: string | null }[] };
const RATES = [0, 500, 1200, 1800, 2800, 4000];
/** Owner decision 2: SAC per category, TDS/TCS and promo credit booking (tax_rules.py, switch taxRules). Nothing is preset: values come from the CA. */
function TaxRules() {
  const { Card, Gate } = KIT; const r = useApi<Rules>('/admin/finance/tax-rules'); const [e, setE] = useState<Partial<Rules> & { tds?: string; tcs?: string; reason?: string; pay?: RuleForm; pays?: Pays; steps?: StepRow[] }>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  return <Gate rs={[r]}>{() => {
    const g = r.data!; const sac = { ...g.sac, ...(e.sac ?? {}) }; const rates = e.rateBps ?? g.rateBps ?? {}; const called = (c: string) => g.names?.[c] ?? word(c); const pct = (v: number | null) => v === null ? '' : String(v / 100);
    const tds = e.tds ?? pct(g.tdsBps), tcs = e.tcs ?? pct(g.tcsBps); const bps = (v: string) => v.trim() === '' ? null : Math.round(Number(v) * 100);
    const bad = Object.values(sac).some(v => v && !/^99\d{4}$/.test(v)) || [tds, tcs].some(v => v.trim() !== '' && !(Number(v) >= 0 && Number(v) <= 30)) || (e.reason ?? '').trim().length < 5;
    const pay = e.pay ?? ruleForm(g.payout), ca = e.caReference ?? g.caReference, payBad = (g.payoutOn ? ruleProblem(pay, ca) : '') || (g.careful && !ca.trim() && (e.rateBps || e.tds?.trim() || e.tcs?.trim()) ? 'Write the accountant’s reference: every tax rate comes from them.' : '') || shopTaxProblem(e.pays, e.steps, ca);
    const save = async () => { setBusy(true); setMsg('');
      try { const res = await api<any>('/admin/finance/tax-rules', { method: 'PUT', body: { sac, rateBps: rates, tdsBps: bps(tds), tcsBps: bps(tcs), promoCredit: e.promoCredit ?? g.promoCredit, caReference: ca, ...(g.payoutOn ? { payout: ruleOf(pay) } : {}), ...(e.pays ? { platformPays: e.pays } : {}), ...(e.steps ? { priceSteps: stepsOf(e.steps) } : {}), reason: e.reason } });
        setE({}); setMsg(res?.approvalRequired ? 'Sent for approval: a second finance person must approve it' : 'Saved successfully.'); r.reload(); } catch (x) { setMsg((x as Error).message); } finally { setBusy(false); } };
    return <Card title="Tax rules (from your CA)">
      <p className="small">One line for each kind of payment. No rate chosen: the one GST rate above counts. No SAC: none is printed. Nothing is guessed.</p>
      <table className="tbl"><thead><tr><th>Kind of payment</th><th>GST rate</th><th>SAC</th></tr></thead><tbody>{g.categories.map(c => <tr key={c}><td>{called(c)}</td>
        <td><select aria-label={`GST rate: ${called(c)}`} value={rates[c] ?? ''} onChange={ev => { const n = { ...rates }; if (ev.target.value === '') delete n[c]; else n[c] = Number(ev.target.value); setE({ ...e, rateBps: n }); }}><option value="">The one rate</option>{RATES.map(r => <option key={r} value={r}>{r / 100}%</option>)}</select></td>
        <td><input aria-label={`SAC: ${called(c)}`} maxLength={6} style={{ width: 90 }} value={sac[c] ?? ''} placeholder="99xxxx" onChange={ev => setE({ ...e, sac: { ...(e.sac ?? {}), [c]: ev.target.value.trim() } })} /></td></tr>)}</tbody></table>
      <div className="fgrid mt">
        <label><small>TDS of stores in %</small><input type="number" min={0} max={30} step={0.1} value={tds} onChange={ev => setE({ ...e, tds: ev.target.value })} /></label>
        <label><small>TCS of stores in %</small><input type="number" min={0} max={30} step={0.1} value={tcs} onChange={ev => setE({ ...e, tcs: ev.target.value })} /></label>
        <label><small>Promo credit is</small><select value={e.promoCredit ?? g.promoCredit} onChange={ev => setE({ ...e, promoCredit: ev.target.value as Rules['promoCredit'] })}><option value="discount">a discount on the invoice</option><option value="expense">a marketing expense</option></select></label>
        <label><small>CA reference</small><input maxLength={200} value={e.caReference ?? g.caReference} onChange={ev => setE({ ...e, caReference: ev.target.value })} /></label>
        <label><small>Why (for the record)</small><input maxLength={300} value={e.reason ?? ''} onChange={ev => setE({ ...e, reason: ev.target.value })} /></label></div>
      {g.payoutOn ? <RuleFields f={pay} set={p => setE({ ...e, pay: p })} ca={ca} /> : null}
      {g.storeKinds ? <PlatformPays p={e.pays ?? paysOf(g.platformPays)} set={pays => setE({ ...e, pays })} kinds={g.storeKinds} /> : null}{g.productKinds ? <PriceSteps rows={e.steps ?? rowsOf(g.priceSteps)} set={steps => setE({ ...e, steps })} kinds={g.productKinds} /> : null}
      <div className="row mt"><button className="btn sm" disabled={busy || bad || !!payBad} onClick={save}>Save</button></div>
      {payBad && (g.careful || e.pays || e.steps) ? <p className="small">{payBad}</p> : null}{g.careful ? <WithGst kinds={g.categories.map(c => [c, called(c)])} /> : null}
      {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
  }}</Gate>;
}

/** A price without GST: what to type, because every price in LoopVib is typed with GST inside. */
function WithGst({ kinds }: { kinds: string[][] }) {
  const [kind, setKind] = useState('subscription'); const [n, setN] = useState(''); const [out, setOut] = useState('');
  const go = async () => { try { const x = await api<{ total: number; tax: number; bps: number }>(`/admin/finance/with-gst?kind=${encodeURIComponent(kind)}&amount=${Math.round(Number(n) * 100)}`); setOut(`Type ${rs(x.total)}: ${rs(x.tax)} of it is GST (${x.bps / 100}%).`); } catch (e) { setOut((e as Error).message); } };
  return <div className="row mt"><label className="small">Price without GST ₹<input className="input" inputMode="decimal" value={n} onChange={e => setN(e.target.value.replace(/[^0-9.]/g, ''))} /></label><label className="small">For<select value={kind} onChange={e => setKind(e.target.value)}>{kinds.map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select></label>
    <button className="btn sm ghost" disabled={!(Number(n) > 0)} onClick={go}>Work out the price with GST</button><span className="small" aria-live="polite">{out}</span></div>;
}

/** R193: every invoice and receipt in one list (routes_invoice_register.py, switch invoiceRegister). */
function Register() {
  const { Card } = KIT; const [p, setP] = usePeriod({ from: thisMonth() + '-01', to: lastDay(thisMonth()) }); const from = p.from.slice(0, 7), to = p.to.slice(0, 7); const setFrom = (v: string) => v && setP({ from: v + '-01' }), setTo = (v: string) => v && setP({ to: lastDay(v) }); const [cat, setCat] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const ok = !!from && !!to && from <= to; const q = `from=${from}&to=${to}&category=${cat}`;
  const r = useApi<{ items: { at: number; category: string; document: string; number: string; ref: string; gross: number; status: string }[]; count: number }>(ok ? `/admin/finance/invoices?${q}` : null);
  const file = async (kind: 'csv' | 'xlsx' | 'zip') => { setBusy(true); setMsg(''); try { await downloadCsv(kind === 'zip' ? `/admin/finance/invoices.zip?${q}` : `/admin/finance/invoices?${q}&format=${kind}`, `invoices-${from}-${to}.${kind}`); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Invoice register" extra={<><button className="btn sm ghost" disabled={busy || !ok} onClick={() => void file('csv')}>Download file</button> <button className="btn sm ghost" disabled={busy || !ok} onClick={() => void file('xlsx')}>Excel</button> <button className="btn sm ghost" disabled={busy || !ok} onClick={() => void file('zip')}>All PDFs (ZIP)</button></>}>
    <div className="row"><input type="month" aria-label="From month" value={from} onChange={e => setFrom(e.target.value)} /><input type="month" aria-label="To month" value={to} onChange={e => setTo(e.target.value)} />
      <select aria-label="Category" value={cat} onChange={e => setCat(e.target.value)}><option value="">All</option><option value="orders">Payments</option><option value="ads">Advertising</option></select></div>
    {r.error ? <Off r={r} /> : r.data ? <><table className="mt"><thead><tr><th>Date</th><th>Category</th><th>Document</th><th>Number</th><th>Amount</th><th>Status</th></tr></thead>
      <tbody>{r.data.items.slice(0, 200).map(x => <tr key={x.ref}><td>{day(x.at)}</td><td>{codeWord(x.category)}</td><td>{x.document}</td><td>{x.number || '—'}</td><td>{rs(x.gross)}</td><td>{codeWord(x.status)}</td></tr>)}</tbody></table>
      {r.data.items.length > 200 ? <p className="small muted">The first 200 of {r.data.items.length} are shown; the download has all of them.</p> : null}</> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

export function TaxDesk() { return <div className="grid"><Details /><TaxRules /><TaxHanded /><Summary /><Register /><DebitNotes /><Invoices /></div>; }

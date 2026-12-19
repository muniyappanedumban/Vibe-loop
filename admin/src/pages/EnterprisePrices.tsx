// LoopVib for Enterprise: agreed prices (server: enterprise_money.py, switch entSlabs). Every change is sent for a second finance person to approve.
// Only the "view" charge changes a bill; the server marks it, and every other price is shown as "Quote only".
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { ask } from '../Ask';
import { reasonOk, rupees, type EntCompany } from '../enterpriseDesk';
import { KIND_NAMES, brandsOf, partWords, billing, bodyOf, buildModel, chargeName, dayMs, kindsFor, modelWords, state, unitName, type EntPrice, type Kind, type StepRow } from '../enterprisePrices';

type Say = (m: string | null) => void;
type Sent = { approvalRequired?: boolean } | null;
const WAITS = 'Sent. A second finance person must approve it in Approvals before it takes effect.';

function AddPrice({ companies, charges, say, done }: { companies: EntCompany[]; charges: string[]; say: Say; done: () => void }) {
  const [company, setCompany] = useState(''); const [charge, setCharge] = useState('view'); const [kind, setKind] = useState<Kind>('rate'); const [amount, setAmount] = useState('');
  const [steps, setSteps] = useState<StepRow[]>([{ upTo: '', rupees: '' }]); const [on, setOn] = useState(true); const [from, setFrom] = useState(''); const [to, setTo] = useState('');
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [brand, setBrand] = useState(''); const [module, setModule] = useState(''); const [zone, setZone] = useState('');
  const all = useApi<{ id: string; name: string; advertiserId: string | null }[]>(company ? '/admin/brands' : null);        // marketing staff only; without it the price is for the whole company
  const brands = brandsOf(all.data, company); const brandId = brands.some(b => b.id === brand) ? brand : '';
  const kinds = kindsFor(charge); const k = kinds.includes(kind) ? kind : 'rate';
  const step = (i: number, p: Partial<StepRow>) => setSteps(steps.map((s, j) => j === i ? { ...s, ...p } : s));
  const send = async () => {
    const m = buildModel(k, charge, amount, steps); if (m.error) { setErr(m.error); return; }
    const startAt = from ? dayMs(from) : null; const endAt = to ? dayMs(to) : null;
    if (startAt && endAt && endAt <= startAt) { setErr('The end must be after the start.'); return; }
    setErr(null);
    const who = company ? companies.find(c => c.id === company)?.name ?? company : 'every company';
    const part = partWords(brands.find(b => b.id === brandId)?.name ?? '', zone, module);
    const reason = await ask(`New price for ${who}${part ? ` (${part})` : ''}: ${chargeName(charge)}, ${modelWords(m.model!, charge)}. ${charge === 'view' ? 'It changes the bill of campaigns approved after it is on.' : 'Quote only: it charges nothing by itself.'}\nWhy? (kept in the activity record)`);
    if (reason === null) { say('Cancelled: nothing was sent.'); return; }
    if (!reasonOk(reason)) { say('Not sent: write a reason of 3 characters or more.'); return; }
    setBusy(true);
    try { const r = await api<Sent>('/admin/ent/prices', { method: 'POST', body: { companyId: company || null, brandId, module, zone: zone.trim(), charge, model: m.model, on, startAt, endAt, reason: reason.trim() } }); say(r?.approvalRequired ? WAITS : 'Saved successfully.'); done(); }
    catch (e) { if (e instanceof ApprovalPending) { say(WAITS); done(); } else say(`Not sent: ${(e as Error).message}`); }
    finally { setBusy(false); }
  };
  return <form className="grid" style={{ gap: 10, maxWidth: 640 }} onSubmit={e => { e.preventDefault(); void send(); }}>
    <label>Company<select value={company} onChange={e => setCompany(e.target.value)}><option value="">Every company</option>{companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
    {company ? <label>Brand<select value={brandId} onChange={e => setBrand(e.target.value)}><option value="">Every brand of the company</option>{brands.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select>
      {all.error ? <small className="muted">The brand list needs the marketing permission. This price will cover every brand.</small> : null}</label> : null}
    <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
      <label>Side<select value={module} onChange={e => setModule(e.target.value)}><option value="">Glow and Hush</option><option value="glow">Glow only</option><option value="hush">Hush only</option></select></label>
      <label>Zone (optional)<input value={zone} maxLength={60} onChange={e => setZone(e.target.value)} placeholder="Every zone" /></label></div>
    <p className="muted" style={{ margin: 0 }}>The closest price wins: a brand's price before the company's, then zone, then side.</p>
    <label>Charge<select value={charge} onChange={e => setCharge(e.target.value)}>{charges.map(c => <option key={c} value={c}>{chargeName(c)}{c === 'view' ? '' : ' (quote only)'}</option>)}</select></label>
    <label>Kind of price<select value={k} onChange={e => setKind(e.target.value as Kind)}>{kinds.map(x => <option key={x} value={x}>{KIND_NAMES[x]}</option>)}</select></label>
    {k !== 'steps' ? <label>{k === 'rate' ? `Rupees per ${unitName(charge)}` : 'Rupees'}<input inputMode="decimal" value={amount} maxLength={14} onChange={e => setAmount(e.target.value)} placeholder="120" /></label> : <div>
      <p className="muted">The whole quantity is priced at the step it reaches. Leave "up to" empty on the last step.</p>
      {steps.map((s, i) => <div key={i} className="row" style={{ gap: 6, marginBottom: 6 }}>
        <input aria-label={`Step ${i + 1}: up to`} placeholder={i === steps.length - 1 ? 'No upper end' : `Up to (${unitName(charge)})`} inputMode="numeric" value={s.upTo} maxLength={11} onChange={e => step(i, { upTo: e.target.value })} />
        <input aria-label={`Step ${i + 1}: rupees`} placeholder="Rupees" inputMode="decimal" value={s.rupees} maxLength={14} onChange={e => step(i, { rupees: e.target.value })} />
        {steps.length > 1 ? <button type="button" className="btn sm ghost" onClick={() => setSteps(steps.filter((_, j) => j !== i))}>Remove</button> : null}</div>)}
      {steps.length < 20 ? <button type="button" className="btn sm ghost" onClick={() => setSteps([...steps, { upTo: '', rupees: '' }])}>Add a step</button> : null}</div>}
    <div className="row" style={{ gap: 10 }}><label>From (optional)<input type="date" value={from} onChange={e => setFrom(e.target.value)} /></label><label>Until (optional)<input type="date" value={to} onChange={e => setTo(e.target.value)} /></label></div>
    <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={on} onChange={e => setOn(e.target.checked)} /> On once approved</label>
    {err ? <p role="alert" style={{ color: 'var(--danger, #B3261E)' }}>{err}</p> : null}
    <div><button className="btn" disabled={busy}>{busy ? 'Sending…' : 'Review and send for approval'}</button></div>
  </form>;
}

function Quote({ companies, charges }: { companies: EntCompany[]; charges: string[] }) {
  const [chosen, setCompany] = useState(''); const company = chosen || companies[0]?.id || ''; const [charge, setCharge] = useState('view'); const [qty, setQty] = useState(''); const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<{ price: EntPrice | null; total: number | null } | null>(null); const [err, setErr] = useState<string | null>(null);
  const run = async () => {
    const n = Number(qty.trim().replace(/,/g, '')); if (!company || !Number.isInteger(n) || n < 1 || n > 100_000_000) { setErr('Choose a company and write a whole quantity.'); return; }
    setErr(null); setBusy(true);
    try { setOut(await api('/admin/ent/prices/quote', { method: 'POST', body: { companyId: company, charge, qty: n } })); }
    catch (e) { setErr((e as Error).message); setOut(null); }
    finally { setBusy(false); }
  };
  if (!companies.length) return <p className="muted">A quote needs a company. No company has been opened yet.</p>;
  return <>
    <form className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'end' }} onSubmit={e => { e.preventDefault(); void run(); }}>
      <label>Company<select value={company} onChange={e => setCompany(e.target.value)}>{companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label>Charge<select value={charge} onChange={e => setCharge(e.target.value)}>{charges.map(c => <option key={c} value={c}>{chargeName(c)}</option>)}</select></label>
      <label>{charge === 'view' ? 'Thousands of views' : 'Quantity'}<input inputMode="numeric" value={qty} maxLength={11} onChange={e => setQty(e.target.value)} /></label>
      <button className="btn ghost" disabled={busy}>{busy ? 'Working…' : 'Work out'}</button></form>
    {err ? <p role="alert" className="muted">{err}</p> : null}
    {out ? out.price && out.total !== null ? <p><b>{rupees(out.total)}</b> at {modelWords(out.price.model, out.price.charge)} ({out.price.companyId ? "the company's own price" : 'the price for every company'}). {billing(out.price)}.</p>
      : <p className="muted">No agreed price holds for this. LoopVib's usual price applies.</p> : null}
  </>;
}

export function Prices({ say }: { say: Say }) {
  const { Card, Pill } = KIT; const q = useApi<{ items: EntPrice[]; charges: string[]; applied: string[] }>('/admin/ent/prices'); const co = useApi<{ items: EntCompany[] }>('/admin/ent/companies?q=');
  const [adding, setAdding] = useState(false); const [busy, setBusy] = useState<string | null>(null);
  if (q.error) return <Card title="Agreed prices"><p className="muted">Agreed prices are switched off on the server (switch "entSlabs"), or your account is not finance staff. ({q.error})</p></Card>;
  if (!q.data) return <Card title="Agreed prices"><p className="muted">Loading…</p></Card>;
  const companies = co.data?.items ?? []; const name = (id: string | null) => id ? companies.find(c => c.id === id)?.name ?? id : 'Every company'; const now = Date.now();
  const change = async (p: EntPrice, what: 'on' | 'off' | 'remove') => {
    const reason = await ask(`${what === 'remove' ? 'Remove' : what === 'on' ? 'Turn on' : 'Turn off'} the ${chargeName(p.charge)} price of ${name(p.companyId)} (${modelWords(p.model, p.charge)}).\nWhy? (kept in the activity record)`);
    if (reason === null) { say('Cancelled: nothing was sent.'); return; }
    if (!reasonOk(reason)) { say('Not sent: write a reason of 3 characters or more.'); return; }
    setBusy(p.id);
    try {
      const r = what === 'remove' ? await api<Sent>(`/admin/ent/prices/${encodeURIComponent(p.id)}?reason=${encodeURIComponent(reason.trim())}`, { method: 'DELETE' })
        : await api<Sent>(`/admin/ent/prices/${encodeURIComponent(p.id)}`, { method: 'PUT', body: bodyOf(p, { on: what === 'on' }, reason.trim()) });
      say(r?.approvalRequired ? WAITS : 'Saved successfully.'); q.reload();
    } catch (e) { if (e instanceof ApprovalPending) { say(WAITS); q.reload(); } else say(`Not sent: ${(e as Error).message}`); }
    finally { setBusy(null); }
  };
  const day = (ms: number | null) => ms ? new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' }) : '';
  return <>
    <Card title="Agreed prices" extra={<button className="btn sm" onClick={() => setAdding(!adding)}>{adding ? 'Close' : 'Add a price'}</button>}>
      <p className="muted">A company's own price comes before the price for every company. Every change waits for a second finance person. Only a Views price changes a bill; the others answer a quote and charge nothing by themselves.</p>
      {adding ? <AddPrice companies={companies} charges={q.data.charges} say={say} done={() => { setAdding(false); q.reload(); }} /> : null}
      {!q.data.items.length ? <p className="muted">No agreed price yet. LoopVib's usual prices apply to every company.</p> :
        <table><thead><tr><th>Company</th><th>Charge</th><th>Price</th><th>Billing</th><th>State</th><th>Dates</th><th>Set by</th><th /></tr></thead><tbody>
          {q.data.items.map(p => { const s = state(p, now); return <tr key={p.id}>
            <td><b>{name(p.companyId)}</b>{p.brandId || p.zone || p.module ? <div className="muted">{[p.brandId && `brand ${p.brandId}`, p.zone && `zone ${p.zone}`, p.module].filter(Boolean).join(' · ')}</div> : null}</td>
            <td>{chargeName(p.charge)}</td><td>{modelWords(p.model, p.charge)}</td>
            <td><Pill tone={p.applied ? 'violet' : 'gray'}>{billing(p)}</Pill></td>
            <td><Pill tone={s === 'on' ? 'good' : s === 'ended' ? 'red' : 'gray'}>{s === 'on' ? 'On' : s === 'off' ? 'Off' : s === 'ended' ? 'Ended' : 'Not started'}</Pill></td>
            <td>{p.startAt || p.endAt ? `${day(p.startAt) || 'Now'} to ${day(p.endAt) || 'no end'}` : 'No dates'}</td>
            <td>@{p.by.replace(/^@/, '')}{p.approvedBy ? <div className="muted">approved by @{p.approvedBy.replace(/^@/, '')}</div> : null}</td>
            <td style={{ whiteSpace: 'nowrap' }}>{s !== 'ended' ? <button className="btn sm ghost" disabled={busy === p.id} onClick={() => change(p, p.on ? 'off' : 'on')}>{p.on ? 'Turn off' : 'Turn on'}</button> : null}{' '}
              <button className="btn sm danger" disabled={busy === p.id} onClick={() => change(p, 'remove')}>Remove</button></td></tr>; })}</tbody></table>}
    </Card>
    <Card title="Work out a price"><Quote companies={companies} charges={q.data.charges} /></Card>
  </>;
}

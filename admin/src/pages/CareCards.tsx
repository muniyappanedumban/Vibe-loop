/* Cards for rules and lists the server already had without buttons. Each is shown inside an existing page.
   ApprovalRules: GET/PUT /admin/approvals/settings (Approvals). PrivacyDue: GET /admin/privacy/queue and /admin/privacy/purge-left (Data retention).
   StoreRules: GET/PUT /admin/money/billing-rules (Payment Methods). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Rules = { enabled: boolean; commissionRules: boolean; taxSettings: boolean; feeSwitches: boolean; adjustmentAbove: number; refundAbove: number; payoutAbove: number; expiryHours: number };
const YES = [['enabled', 'A second person has to approve money actions'], ['commissionRules', 'Also for commission rules'], ['taxSettings', 'Also for tax settings'], ['feeSwitches', 'Also for fee switches']] as const;
const ABOVE = [['refundAbove', 'Refunds above (₹)'], ['payoutAbove', 'Payouts above (₹)'], ['adjustmentAbove', 'Ledger adjustments above (₹)']] as const;
const when = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });

export function ApprovalRules() {
  const { Card, ApiErr } = KIT; const r = useApi<Rules>('/admin/approvals/settings'); const [d, setD] = useState<Partial<Rules>>({}); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (r.error) return <ApiErr msg={r.error} retry={r.reload} />;
  if (!r.data) return <Card title="What needs a second person"><p className="muted">Loading…</p></Card>;
  const v = { ...r.data, ...d };
  const save = async () => { setBusy(true); setMsg(''); try { const x = await api<{ approvalRequired?: boolean }>('/admin/approvals/settings', { method: 'PUT', body: d }); setMsg(x.approvalRequired ? 'Less strict rules need a second person too. The request is waiting above.' : 'Saved'); setD({}); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="What needs a second person">
    {YES.map(([k, l]) => <label key={k} className="row"><input type="checkbox" checked={v[k]} onChange={e => setD({ ...d, [k]: e.target.checked })} /> {l}</label>)}
    <div className="row mt">{ABOVE.map(([k, l]) => <label key={k} className="small">{l} <input type="number" min={0} max={10_000_000} value={v[k] / 100} onChange={e => setD({ ...d, [k]: Math.round(Number(e.target.value) * 100) })} /></label>)}
      <label className="small">A request ends after (hours) <input type="number" min={1} max={720} value={v.expiryHours} onChange={e => setD({ ...d, expiryHours: Math.round(Number(e.target.value)) })} /></label></div>
    <div className="row mt"><button className="btn sm prism" disabled={busy || !Object.keys(d).length} onClick={save}>Save</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>
  </Card>;
}

type Due = { id: string; user: string; kind: string; at: number; dueAt: number; overdue: boolean }; type Left = { userId: string; steps: string[]; ageHours: number | null; tries: number; nextTry: number };
export function PrivacyDue() {
  const { Card, Pill, ApiErr } = KIT; const q = useApi<Due[]>('/admin/privacy/queue'); const left = useApi<{ items: Left[] }>('/admin/privacy/purge-left');
  return <><Card title="Data requests waiting">
    {q.error ? <ApiErr msg={q.error} retry={q.reload} /> : !q.data ? <p className="muted">Loading…</p> : !q.data.length ? <p className="muted">Nobody is waiting.</p> : <table><thead><tr><th>Person</th><th>Asked for</th><th>Asked on</th><th>Due</th></tr></thead>
      <tbody>{q.data.map(x => <tr key={x.id}><td>{x.user}</td><td>{x.kind}</td><td>{when(x.at)}</td><td>{when(x.dueAt)} {x.overdue ? <Pill tone="red">late</Pill> : null}</td></tr>)}</tbody></table>}</Card>
    <Card title="Deleted accounts with something left">
      {left.error ? <ApiErr msg={left.error} retry={left.reload} /> : !left.data ? <p className="muted">Loading…</p> : !left.data.items.length ? <p className="muted">Every deletion finished.</p> : <table><thead><tr><th>Account</th><th>Not finished</th><th>For</th><th>Tries</th></tr></thead>
        <tbody>{left.data.items.map(x => <tr key={x.userId}><td><code>{x.userId}</code></td><td>{x.steps.join(', ')}</td><td>{x.ageHours == null ? 'unknown' : `${x.ageHours} hours`}</td><td>{x.tries}</td></tr>)}</tbody></table>}
      <p className="muted small">The server tries these again by itself.</p></Card></>;
}

type Store = { enabled: boolean; rules: Record<string, 'store' | 'direct' | null>; itemTypes: string[]; storeBillingBuilt: boolean };
export function StoreRules() {
  const { Card, ApiErr } = KIT; const r = useApi<Store>('/admin/money/billing-rules'); const [d, setD] = useState<{ enabled?: boolean; rules: Store['rules'] }>({ rules: {} }); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (r.error) return <ApiErr msg={r.error} retry={r.reload} />;
  if (!r.data) return <Card title="App store or our own payment"><p className="muted">Loading…</p></Card>;
  const on = d.enabled ?? r.data.enabled, rules = { ...r.data.rules, ...d.rules };
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/money/billing-rules', { method: 'PUT', body: { ...d, reason: why.trim() } }); setD({ rules: {} }); setWhy(''); setMsg('Saved'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="App store or our own payment">
    <p className="muted small">Apple and Google ask that some digital items are paid through their store. {r.data.storeBillingBuilt ? '' : 'Store payment is not built yet, so an item set to "App store" cannot be bought while these rules are on.'}</p>
    <label className="row"><input type="checkbox" checked={on} onChange={e => setD({ ...d, enabled: e.target.checked })} /> Use these rules</label>
    <table><tbody>{r.data.itemTypes.map(k => <tr key={k}><td>{k.replace('_', ' ')}</td><td><select aria-label={`How ${k.replace('_', ' ')} is paid`} value={rules[k] ?? ''} onChange={e => setD({ ...d, rules: { ...d.rules, [k]: (e.target.value || null) as 'store' | 'direct' | null } })}>
      <option value="">Not decided (our own payment)</option><option value="direct">Our own payment</option><option value="store">App store</option></select></td></tr>)}</tbody></table>
    <div className="row mt"><input aria-label="Reason" placeholder="Reason" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm prism" disabled={busy || why.trim().length < 3 || (d.enabled === undefined && !Object.keys(d.rules).length)} onClick={save}>Save</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>
  </Card>;
}

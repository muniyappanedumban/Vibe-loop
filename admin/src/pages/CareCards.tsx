/* Cards for rules and lists the server already had without buttons. Each is shown inside an existing page.
   PrivacyDue: GET /admin/privacy/queue and /admin/privacy/purge-left (Data retention).
   StoreRules: GET/PUT /admin/money/billing-rules (Payment methods). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

const when = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });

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
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/money/billing-rules', { method: 'PUT', body: { ...d, reason: why.trim() } }); setD({ rules: {} }); setWhy(''); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="App store or our own payment">
    <p className="muted small">Apple and Google ask that some digital items are paid through their store. {r.data.storeBillingBuilt ? '' : 'Store payment is not built yet, so an item set to "App store" cannot be bought while these rules are on.'}</p>
    <label className="row"><input type="checkbox" checked={on} onChange={e => setD({ ...d, enabled: e.target.checked })} /> Use these rules</label>
    <table><tbody>{r.data.itemTypes.map(k => <tr key={k}><td>{k.replace('_', ' ')}</td><td><select aria-label={`How ${k.replace('_', ' ')} is paid`} value={rules[k] ?? ''} onChange={e => setD({ ...d, rules: { ...d.rules, [k]: (e.target.value || null) as 'store' | 'direct' | null } })}>
      <option value="">Not decided (our own payment)</option><option value="direct">Our own payment</option><option value="store">App store</option></select></td></tr>)}</tbody></table>
    <div className="row mt"><input aria-label="Reason" placeholder="Reason" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm prism" disabled={busy || why.trim().length < 3 || (d.enabled === undefined && !Object.keys(d.rules).length)} onClick={save}>Save</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>
  </Card>;
}

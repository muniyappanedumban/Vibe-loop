/* Cards for rules and lists the server already had without buttons. Each is shown inside an existing page.
   PrivacyDue: GET /admin/privacy/queue and /admin/privacy/purge-left (Data retention).
   StoreRules: GET/PUT /admin/money/billing-rules (Payment methods). */
import { useState } from 'react';
import { KIT } from '../App';
import { codeWord, keyInWords } from '../plainWords';
import { api, useApi } from '../api';

const when = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });

type Due = { id: string; user: string; kind: string; at: number; dueAt: number; overdue: boolean }; type Left = { userId: string; steps: string[]; ageHours: number | null; tries: number; nextTry: number };
export function PrivacyDue() {
  const { Card, Pill, ApiErr } = KIT; const q = useApi<Due[]>('/admin/privacy/queue'); const left = useApi<{ items: Left[] }>('/admin/privacy/purge-left');
  return <><Card title="Data requests waiting">
    {q.error ? <ApiErr msg={q.error} off={q.off} retry={q.reload} /> : !q.data ? <p className="muted">Loading…</p> : !q.data.length ? <p className="muted">Nobody is waiting.</p> : <table><thead><tr><th>Person</th><th>Asked for</th><th>Asked on</th><th>Due</th></tr></thead>
      <tbody>{q.data.map(x => <tr key={x.id}><td>{x.user}</td><td>{codeWord(x.kind)}</td><td>{when(x.at)}</td><td>{when(x.dueAt)} {x.overdue ? <Pill tone="red">late</Pill> : null}</td></tr>)}</tbody></table>}</Card>
    <Card title="Deleted accounts with something left">
      {left.error ? <ApiErr msg={left.error} off={left.off} retry={left.reload} /> : !left.data ? <p className="muted">Loading…</p> : !left.data.items.length ? <p className="muted">Every deletion finished.</p> : <table><thead><tr><th>Account</th><th>Not finished</th><th>For</th><th>Tries</th></tr></thead>
        <tbody>{left.data.items.map(x => <tr key={x.userId}><td><code>{x.userId}</code></td><td>{x.steps.join(', ')}</td><td>{x.ageHours == null ? 'unknown' : `${x.ageHours} hours`}</td><td>{x.tries}</td></tr>)}</tbody></table>}
      <p className="muted small">The server tries these again by itself.</p></Card></>;
}

/** What can be bought, in words (backend billing_rules.py ITEM_TYPES). */
const ITEM: Record<string, [string, string]> = { subscription: ['Backstage Pass and other plans', 'Paid every month or year.'], membership: ['Creator membership', 'A fan pays a creator every month.'], tip: ['Tip', 'Money a person gives a creator.'], gift: ['Gift', 'A paid gift sent in a live video or chat.'], product: ['Product in the Stash', 'Something a creator sells.'], coaching: ['Coaching', 'A paid talk with a creator or expert.'],
  ad_topup: ['Money for ads', 'A business fills up its ad account.'], service: ['Paid service', 'Such as a check or a verification.'], brief: ['Work for a creator', 'A business pays a creator for a job.'], shop: ['Credit pack', 'Credits people buy.'], ticket: ['Event ticket', 'A ticket for an event.'], rji: ['RAJI plan', 'A paid plan of the assistant.'], myday: ['My Day plan', 'A paid plan of My Day.'], early: ['See a post early', 'A fan pays to see a post before others.'], apply_fee: ['Application fee', 'Paid when somebody applies.'],
  shop_order: ['Shop order', 'Goods from a store.'], shop_fee: ['Shop fee', 'What a store pays us.'], shop_wallet: ['Shop wallet', 'Money put in the shop wallet.'], shop_banner: ['Shop banner', 'A store pays to be shown on top.'], lift_fee: ['Lift fee', 'A fee for sharing a ride.'], booking: ['Booking', 'A paid appointment or slot.'], join_fee: ['Opening an account', 'The joining fee.'], join_second: ['Opening another account', 'The fee for a second account.'], edition_fee: ['Creator or brand account', 'The fee for that kind of account.'] };
type Store = { enabled: boolean; rules: Record<string, 'store' | 'direct' | null>; itemTypes: string[]; storeBillingBuilt: boolean };
export function StoreRules() {
  const { Card, ApiErr, Toggle } = KIT; const r = useApi<Store>('/admin/money/billing-rules'); const [d, setD] = useState<{ enabled?: boolean; rules: Store['rules'] }>({ rules: {} }); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (r.error) return <ApiErr msg={r.error} off={r.off} retry={r.reload} />;
  if (!r.data) return <Card title="App store or our own payment"><p className="muted">Loading…</p></Card>;
  const on = d.enabled ?? r.data.enabled, rules = { ...r.data.rules, ...d.rules };
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/money/billing-rules', { method: 'PUT', body: { ...d, reason: why.trim() } }); setD({ rules: {} }); setWhy(''); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="App store or our own payment">
    <p className="muted small">Apple and Google want some digital things to be paid through their store. Choose for each thing how it is paid; what is not decided yet uses our own payment. {r.data.storeBillingBuilt ? '' : 'Paying through the store is not built yet: a thing set to “App store” cannot be bought while these rules are on.'}</p>
    <div className="frow"><div className="grow"><b>Use these rules</b><small>Off: everything is paid through our own payment.</small></div><Toggle label="Use these rules" on={on} onClick={() => setD({ ...d, enabled: !on })} /></div>
    {r.data.itemTypes.map(k => <div className="frow" key={k}><div className="grow"><b>{ITEM[k]?.[0] ?? keyInWords(k)}</b>{ITEM[k] ? <small>{ITEM[k][1]}</small> : null}</div><select aria-label={`How is this paid: ${ITEM[k]?.[0] ?? keyInWords(k)}`} value={rules[k] ?? ''} onChange={e => setD({ ...d, rules: { ...d.rules, [k]: (e.target.value || null) as 'store' | 'direct' | null } })}>
      <option value="">Not decided yet</option><option value="direct">Our own payment</option><option value="store">App store</option></select></div>)}
    <div className="row mt"><input aria-label="Reason" placeholder="Reason" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm prism" disabled={busy || why.trim().length < 3 || (d.enabled === undefined && !Object.keys(d.rules).length)} onClick={save}>Save</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>
  </Card>;
}

/* "Google Play" on the Payments page (backend play_billing.py, switch playBilling, OFF): plans sold in the app from the Play Store. Our own UPI and the payment companies above stay as they are.
   The key typed here is kept encrypted and never shown again. The live-payments lock above holds here as well. */
import { useState } from 'react';
import { KIT } from '../App';
import { ask } from '../Ask';
import { API_URL, api, useApi } from '../api';
import { Off } from '../TurnOn';
import { STATES, filled, planName, wrong, type PlayPlan, type Products } from '../playPay';

type Play = { on: boolean; package: string; products: Products; testers: boolean; push: { audience?: string; email?: string }; missing: string[]; serviceAccount: string | null; live: boolean; plans: PlayPlan[];
  counts: Record<string, number>; notConfirmed: number; lastMessageAt: number | null; moneyBackCheckedAt: number | null; note: string;
  purchases: { user: string; name: string; state: string; until: number; renewsItself: boolean; test: boolean; orderId: string | null; at: number }[] };
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' });
const rupees = (n: number | null) => (n ? `₹${(n / 100).toLocaleString('en-IN')}` : 'no price');

export function PlayPay() {
  const { Card, Pill } = KIT; const r = useApi<Play>('/admin/play'); const write = (useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? []).includes('finance.write');
  const [open, setOpen] = useState(false); const [pkg, setPkg] = useState<string | null>(null); const [prod, setProd] = useState<Products | null>(null); const [key, setKey] = useState(''); const [push, setPush] = useState<{ audience: string; email: string } | null>(null);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; if (!d) return <Card title="Google Play">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const v = prod ?? d.products, bad = wrong(v), hook = `${API_URL}/webhooks/play`, p = push ?? { audience: d.push.audience || hook, email: d.push.email ?? '' };
  const go = async (f: () => Promise<string>) => { if (busy) return; setBusy(true); setMsg(''); try { setMsg(await f()); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  const running = ['active', 'grace', 'cancelled', 'hold', 'paused', 'pending'].reduce((n, k) => n + (d.counts[k] ?? 0), 0);
  const put = async (path: string, body: object, done: string, warn = '') => { const reason = await ask(`${warn}Why? (kept in the record)`); if (!reason) return; await go(async () => { await api(path, { method: 'PUT', body: { ...body, reason: reason.slice(0, 200) } }); setPkg(null); setProd(null); setKey(''); setPush(null); return done; }); };
  const type = (item: string, f: 'product' | 'base', t: string) => setProd({ ...v, [item]: { ...(v[item] ?? { product: '', base: '' }), [f]: t } });
  return <Card title="Google Play" extra={<Pill tone={d.on && !d.missing.length ? 'mint' : 'amber'}>{!d.on ? 'Off' : d.missing.length ? 'Not ready' : 'On'}</Pill>}>
    <p className="muted small">For people who have the app from the Play Store. Google takes the payment, renews the plan and pays it out to you after its own fee. Everywhere else your own UPI stays first.</p>
    {d.missing.length ? <p className="note">Still needed: {d.missing.join(', ')}.</p> : !d.on ? <p className="note">Everything is filled in. The switch “Google Play payment” is off.</p> : !d.live ? <p className="note">Real payments are stopped above, so only test purchases are taken{d.testers ? '' : ', and those are off'}.</p> : null}
    {d.notConfirmed ? <p className="note">{d.notConfirmed} purchase{d.notConfirmed === 1 ? ' is' : 's are'} not confirmed to Google yet. We try again every ten minutes; after three days Google gives the money back.</p> : null}
    <div className="row"><button className="btn sm" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close set-up' : 'Set up'}</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => void go(async () => (await api<{ message: string }>('/admin/play/check', { method: 'POST' })).message)}>Test the connection</button></div>
    {open ? <>
      <h4>1. The app</h4>
      <div className="row"><input aria-label="Package name" placeholder="Package name, as in Play Console" value={pkg ?? d.package} disabled={!write} onChange={e => setPkg(e.target.value)} />
        <button className="btn sm" disabled={busy || !write || pkg === null || pkg.trim() === d.package} onClick={() => void put('/admin/play', { package: (pkg ?? '').trim() }, 'Saved')}>Save</button></div>
      <h4>2. The key {d.serviceAccount ? <Pill tone="mint">Saved</Pill> : null}</h4>
      <p className="muted small">{d.serviceAccount ? `Account: ${d.serviceAccount}` : 'In Google Cloud, make a service account and download its JSON file. In Play Console, under Users and permissions, invite its address and allow orders and subscriptions.'}</p>
      <div className="row"><input type="file" accept="application/json,.json" aria-label="Key file of the service account" disabled={!write} onChange={e => { const f = e.target.files?.[0]; if (f && f.size < 8000) void f.text().then(setKey); else setMsg('Choose the JSON file of the service account'); }} />
        <button className="btn sm" disabled={busy || !write || !key} onClick={() => void put('/admin/play/key', { serviceAccount: key }, 'The key is saved')}>Save the key</button>
        {d.serviceAccount ? <button className="btn sm ghost" disabled={busy || !write} onClick={() => void put('/admin/play/key', { serviceAccount: null }, 'The key is removed', running ? `${running} plan${running === 1 ? ' still runs' : 's still run'} through Google Play. Without a key we can’t see who renewed or stopped. ` : '')}>Remove</button> : null}</div>
      <h4>3. Plans</h4>
      <p className="muted small">Make a subscription with one base plan in Play Console for each plan you want to sell there, at the same price, then write both names here. An empty line isn’t sold through Google Play.</p>
      <table className="tbl stack"><thead><tr><th>Plan here</th><th>Price here</th><th>Product</th><th>Base plan</th></tr></thead><tbody>{d.plans.map(x => <tr key={x.item}><td>{planName(x)}{x.on ? null : <div className="small muted">off now</div>}</td><td>{rupees(x.amount)}</td>
        <td><input aria-label={`${planName(x)}: product`} value={v[x.item]?.product ?? ''} disabled={!write} onChange={e => type(x.item, 'product', e.target.value)} /></td><td><input aria-label={`${planName(x)}: base plan`} value={v[x.item]?.base ?? ''} disabled={!write} onChange={e => type(x.item, 'base', e.target.value)} /></td></tr>)}</tbody></table>
      {bad ? <p className="note" role="alert">{bad}</p> : null}
      <button className="btn sm" disabled={busy || !write || !prod || !!bad} onClick={() => void put('/admin/play', { products: filled(v) }, 'Plans saved')}>Save plans</button>
      <h4>4. Google’s messages (good to have)</h4>
      <p className="muted small">In Google Cloud Pub/Sub, make a push subscription to the address below, with authentication by a service account. Write that account here. Without it we ask Google once a day for each plan.</p>
      <div className="row"><input aria-label="Address of the messages" value={p.audience} disabled={!write} onChange={e => setPush({ ...p, audience: e.target.value })} /><input aria-label="Account that signs the messages" placeholder="name@project.iam.gserviceaccount.com" value={p.email} disabled={!write} onChange={e => setPush({ ...p, email: e.target.value })} />
        <button className="btn sm" disabled={busy || !write || !push || !p.audience.trim() || !p.email.trim()} onClick={() => void put('/admin/play', { push: { audience: p.audience.trim(), email: p.email.trim() } }, 'Saved')}>Save</button></div>
      <p className="muted small">{d.lastMessageAt ? `Last message from Google: ${when(d.lastMessageAt)}` : 'No message from Google yet.'} {d.moneyBackCheckedAt ? `Returned money looked up: ${when(d.moneyBackCheckedAt)}` : ''}</p>
      <h4>5. Test purchases</h4>
      <div className="row"><button className="btn sm ghost" disabled={busy || !write} onClick={() => void put('/admin/play', { testers: !d.testers }, d.testers ? 'Test purchases are off' : 'Test purchases are on')}>{d.testers ? 'Switch test purchases off' : 'Allow test purchases'}</button><span className="muted small">Only for testers named in Play Console. They pay nothing and are never counted as money.</span></div>
    </> : null}
    {d.purchases.length ? <><h4>Latest purchases</h4><p className="muted small">{Object.entries(d.counts).map(([k, n]) => `${STATES[k] ?? k}: ${n}`).join(' · ')}</p>
      <table className="tbl stack"><thead><tr><th>Person</th><th>Plan</th><th>Now</th><th>Until</th></tr></thead><tbody>{d.purchases.map(x => <tr key={`${x.user}${x.at}`}><td>{x.user}</td><td>{x.name}{x.test ? ' (test)' : ''}</td><td>{STATES[x.state] ?? x.state}</td><td>{when(x.until)}</td></tr>)}</tbody></table></> : null}
    <p className="muted small">{d.note}</p>
    {msg ? <p className="note" role="alert">{msg}</p> : null}
  </Card>;
}

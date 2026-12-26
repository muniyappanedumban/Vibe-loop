/* "Payments" on the Finance home (backend pay_live.py). Owner, 17 Dec: enter the keys, tap Activate, and everyone can pay. The server tests the keys at that moment and opens everything the first payment needs.
   Keys typed here go to the same store as the Keys page and are never shown again. Only the owner activates; any finance person stops payments at once. */
import { useState } from 'react';
import { KIT } from '../App';
import { sure } from '../Ask';
import { API_URL, api, useApi } from '../api';
import { Off } from '../TurnOn';
import { GATEWAYS, keysBody, stateOf, type Gateway } from '../payReady';
import { money, paiseOf } from '../refundModel';
import { todayIST } from '../financeHome';
import { useRun } from './SmallCards';

type Ready = { live: boolean; ready: boolean; serverLock: boolean; stopped: boolean; reminders: string[]; gateways: Gateway[];
  accountant?: { name: string; date: string; ok: boolean; by: string } | null; trial?: { gateway: string; reference: string; amount: number; ok: boolean; by: string } | null };

/** What people do outside the app before and after the first real payment. Ticked here and kept in the history; it opens nothing by itself (PUT /admin/money/live/steps). */
function Outside({ d, name, again }: { d: Ready; name: string; again: () => void }) {
  const { busy, run, said } = useRun(again); const [open, setOpen] = useState<'' | 'accountant' | 'trial'>(''); const [who, setWho] = useState(''), [date, setDate] = useState(todayIST()), [amount, setAmount] = useState('');
  const put = (body: object) => void run(async () => { await api('/admin/money/live/steps', { method: 'PUT', body }); setOpen(''); setWho(''); setAmount(''); return 'Saved successfully.'; });
  const show = (x: 'accountant' | 'trial') => { setWho(''); setAmount(''); setOpen(x); }; const a = d.accountant, t = d.trial, n = paiseOf(amount), small = !!n && n >= 100 && n <= 100_000;
  return <div className="small">{said}<p><b>Good to do, it stops nothing</b></p>
    <div className="row wrap">{a?.ok ? <>The accountant {a.name} checked the bills and the GST on {a.date}. <button className="btn sm ghost" disabled={busy} onClick={() => put({ accountant: { name: a.name, date: a.date, ok: false } })}>Not checked after all</button></>
      : open === 'accountant' ? <><label>Name of the accountant <input maxLength={80} value={who} onChange={e => setWho(e.target.value)} /></label><label>Checked on <input type="date" max={todayIST()} value={date} onChange={e => setDate(e.target.value)} /></label>
        <button className="btn sm" disabled={busy || who.trim().length < 2 || !date} onClick={() => put({ accountant: { name: who.trim(), date, ok: true } })}>Save</button><button className="btn sm ghost" onClick={() => setOpen('')}>Cancel</button></>
      : <>Let the accountant look at a bill and at the GST. <button className="btn sm ghost" onClick={() => show('accountant')}>It was checked</button></>}</div>
    <div className="row wrap mt">{t?.ok ? <>A small real payment of {money(t.amount)} with {GATEWAYS[t.gateway]?.label ?? t.gateway} worked ({t.reference}). <button className="btn sm ghost" disabled={busy} onClick={() => put({ trial: { gateway: t.gateway, reference: t.reference, amount: t.amount, ok: false } })}>It did not work after all</button></>
      : open === 'trial' ? <><label>Number of the payment <input maxLength={80} value={who} placeholder="ord_…" onChange={e => setWho(e.target.value)} /></label><label>Amount, ₹1 to ₹1,000 <input inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} /></label>
        <button className="btn sm" disabled={busy || who.trim().length < 4 || !small} onClick={() => put({ trial: { gateway: name, reference: who.trim(), amount: n, ok: true } })}>Save</button><button className="btn sm ghost" onClick={() => setOpen('')}>Cancel</button></>
      : <>After activating, pay one small amount yourself and give it back. <button className="btn sm ghost" onClick={() => show('trial')}>It worked</button></>}</div></div>;
}

export function PayReady() {
  const { Card, Pill } = KIT; const r = useApi<Ready>('/admin/money/live'); const me = useApi<{ role: string }>('/admin/me/permissions');
  const [pick, setPick] = useState(''); const [v, setV] = useState<Record<string, string>>({}); const [test, setTest] = useState(false); const [ours, setOurs] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; if (!d) return <Card title="Payments">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const name = pick || d.gateways.find(g => g.first)?.name || d.gateways.find(g => g.set)?.name || 'razorpay'; const g = d.gateways.find(x => x.name === name)!, spec = GATEWAYS[name], owner = me.data?.role === 'owner';
  const go = async (f: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await f()); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  const body = keysBody(name, v, test);
  const save = async () => { if (!body) return; await api('/admin/integrations', { method: 'PUT', body: { [name]: body } }); setV({}); };
  const activate = () => go(async () => {
    await save();
    const x = await api<{ message?: string; request?: unknown }>('/admin/money/activate', { method: 'POST', body: { gateway: name, ours } });
    return x.request ? 'Asked. A second person must approve it in Approvals, then tap Activate again.' : `${spec.label} is on. ${x.message ?? ''}`;
  });
  const stop = async () => { if (d.live && !(await sure('Stop all real payments now?'))) return; await go(async () => { await api('/admin/money/live', { method: 'PUT', body: { on: !d.live } }); return d.live ? 'Payments are stopped.' : 'Payments are on again.'; }); };
  return <Card title="Payments" extra={<Pill tone={d.live ? 'mint' : 'amber'}>{d.live ? 'On' : 'Off'}</Pill>}>
    {d.serverLock ? <p className="note">Payments are locked on the server itself until this version goes live.</p> : null}
    {d.stopped ? <p className="note">The emergency stop for outside services is on. <a href="#/connect">Open Connect</a></p> : null}
    <h4>1. Choose the payment company</h4>
    <div className="row">{d.gateways.map(x => <button key={x.name} className={`btn sm${x.name === name ? '' : ' ghost'}`} aria-pressed={x.name === name} disabled={busy} onClick={() => { setPick(x.name); setV({}); setOurs(false); setMsg(''); }}>{GATEWAYS[x.name].label} <span className="small">{stateOf(x)}</span></button>)}</div>
    <h4>2. Enter its keys {g.set ? <Pill tone="mint">Saved</Pill> : null}</h4>
    {g.source === 'server' ? <p className="muted small">The keys come from the server’s own settings.</p> : <>
      <div className="row">{spec.fields.map(([k, label, secret]) => <input key={name + k} aria-label={label} placeholder={g.set ? `${label} (saved, type to change)` : label} type={secret ? 'password' : 'text'} autoComplete="off" value={v[k] ?? ''} onChange={e => setV({ ...v, [k]: e.target.value })} />)}</div>
      {name !== 'razorpay' ? <label className="small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> These are test keys (no real money)</label> : <p className="muted small">Razorpay’s own key says whether it is for testing.</p>}</>}
    <details><summary className="small">Quicker confirmation (optional)</summary><p className="muted small">In {spec.label}, add this webhook address: <code>{API_URL}/webhooks/{name}</code>. {spec.hook} Without it payments are still confirmed: the server asks {spec.label} itself.</p></details>
    <h4>3. Activate</h4>
    <label className="small"><input type="checkbox" checked={ours} onChange={e => setOurs(e.target.checked)} /> This {spec.label} account pays into our company’s own bank account</label>
    {g.newKeys ? <p className="note">The keys were changed. Nobody can pay with them until you activate again.</p> : null}
    <div className="row"><button className="btn" disabled={busy || !owner || d.serverLock || (!g.set && !body)} onClick={() => void activate()}>{busy ? 'Please wait…' : `Activate ${spec.label}`}</button>
      {d.live || d.gateways.some(x => x.set && x.mode === 'live') ? <button className="btn danger" disabled={busy || (!d.live && !owner)} onClick={() => void stop()}>{d.live ? 'Stop all payments' : 'Start again'}</button> : null}</div>
    {!owner && me.data ? <p className="muted small">Only the owner can activate.</p> : null}
    {msg ? <p className="note" role="alert">{msg}</p> : null}
    {(rest => rest.length ? <p className="muted small">Also good to do: {rest.join(', ')}.</p> : null)(d.reminders.filter(x => !['accountant check', 'one small real payment'].includes(x)))}
    <Outside d={d} name={name} again={r.reload} />
  </Card>;
}

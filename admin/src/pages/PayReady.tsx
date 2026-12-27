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

type OwnUpi = { set: boolean; upiId: string; on: boolean; stopped: boolean; kinds: number; of: number };
type Ready = { live: boolean; upi: OwnUpi; ready: boolean; serverLock: boolean; stopped: boolean; reminders: string[]; gateways: Gateway[];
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
    <div className="row wrap mt">{t?.ok ? <>A small real payment of {money(t.amount)} {t.gateway === 'upi' ? 'to your own UPI ID' : `with ${GATEWAYS[t.gateway]?.label ?? t.gateway}`} worked ({t.reference}). <button className="btn sm ghost" hidden={t.gateway === 'upi'} disabled={busy} onClick={() => put({ trial: { gateway: t.gateway, reference: t.reference, amount: t.amount, ok: false } })}>It did not work after all</button></>
      : open === 'trial' ? <><label>Number of the payment <input maxLength={80} value={who} placeholder="ord_…" onChange={e => setWho(e.target.value)} /></label><label>Amount, ₹1 to ₹1,000 <input inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} /></label>
        <button className="btn sm" disabled={busy || who.trim().length < 4 || !small} onClick={() => put({ trial: { gateway: name, reference: who.trim(), amount: n, ok: true } })}>Save</button><button className="btn sm ghost" onClick={() => setOpen('')}>Cancel</button></>
      : <>After activating, pay one small amount yourself and give it back. <button className="btn sm ghost" onClick={() => show('trial')}>It worked</button></>}</div></div>;
}

type KindRow = { kind: string; name: string; price: 'set' | 'missing' | 'theirs'; priceBy: string; page: string; on: boolean; needs: { key: string; name: string }[]; upi: boolean; canUpi: boolean; gateway: boolean; open: boolean; blocked: string | null; missing: string[] };
/** Every kind of payment: price, switch, the two ways, and what is still missing (GET /admin/money/live/kinds). A tick opens the part of that kind together with Activate. */
function Kinds({ items, parts, setParts, owner }: { items: KindRow[]; parts: string[]; setParts: (v: string[]) => void; owner: boolean }) {
  const { Pill } = KIT; const open = items.filter(k => k.open).length, noPrice = items.filter(k => k.price === 'missing').length, off = items.filter(k => k.price !== 'missing' && !k.blocked && (k.needs.length || !k.on)); const yes = (b: boolean) => b ? 'Yes' : 'No';
  const all = off.length > 0 && off.every(k => parts.includes(k.kind));
  return <><h4>What people can pay for</h4>
    <p className="small">{open} of {items.length} open now. {noPrice ? `${noPrice} without a price: people don’t see them until you type one. ` : ''}{off.length ? `${off.length} belong to a part that is off: tick the ones you want, then press Activate.` : ''}</p>
    {off.length && owner ? <label className="small"><input type="checkbox" checked={all} onChange={() => setParts(all ? [] : off.map(k => k.kind))} /> Tick all {off.length}</label> : null}
    <table className="tbl stack"><thead><tr><th>Kind of payment</th><th>Price</th><th>Own UPI ID</th><th>Payment company</th><th>Now</th></tr></thead><tbody>
      {items.map(k => { const may = owner && k.price !== 'missing' && !k.blocked && (k.needs.length > 0 || !k.on);
        return <tr key={k.kind}><td>{may ? <label><input type="checkbox" checked={parts.includes(k.kind)} onChange={() => setParts(parts.includes(k.kind) ? parts.filter(x => x !== k.kind) : [...parts, k.kind])} /> <b>{k.name}</b></label> : <b>{k.name}</b>}</td>
          <td>{k.price === 'set' ? 'Set' : k.price === 'missing' ? 'Price missing' : k.priceBy} <a className="small" href={`#/${k.page}`}>{k.price === 'missing' ? 'Type it' : 'Open'}</a></td><td>{yes(k.canUpi)}</td><td>{yes(k.gateway)}</td>
          <td><Pill tone={k.open ? 'mint' : 'gray'}>{k.open ? 'Open' : 'Closed'}</Pill>{k.missing.length ? <div className="small muted">{k.missing.join('. ')}</div> : null}</td></tr>; })}</tbody></table></>;
}

/** Our own UPI ID instead of a payment company: no keys, one tap (POST /admin/money/activate {gateway: "upi"}). */
function OwnUpiPart({ d, more, owner, busy, ours, setOurs, activate, stop }: { d: Ready; more: boolean; owner: boolean; busy: boolean; ours: boolean; setOurs: (v: boolean) => void; activate: () => void; stop: () => void }) {
  const u = d.upi;
  return <><h4>2. Your UPI ID</h4>
    {u.set ? <p>{u.upiId} <a className="small" href="#/myupi?tab=upi">Change</a></p> : <p>No UPI ID is saved yet. <a href="#/myupi?tab=upi">Add your UPI ID</a></p>}
    <p className="muted small">People pay with any UPI app and send us the 12-digit number (UTR). What they bought opens after you find the payment in your bank and press Paid.</p>
    <h4>3. Activate</h4>
    <label className="small"><input type="checkbox" checked={ours} onChange={e => setOurs(e.target.checked)} /> This UPI ID belongs to our company’s own bank account</label>
    <div className="row"><button className="btn" disabled={busy || !owner || d.serverLock || !u.set || !ours || (u.on && !more)} onClick={activate}>{busy ? 'Please wait…' : u.on ? more ? 'Open the ticked ones too' : 'It is on' : 'Activate my UPI ID'}</button>
      {u.on || u.stopped ? <button className="btn danger" disabled={busy || (!u.on && !owner)} onClick={stop}>{u.on ? 'Stop all payments' : 'Start again'}</button> : null}</div>
    {u.on && u.kinds < u.of ? <p className="muted small">{u.kinds} of {u.of} kinds of payment go to your UPI ID. <a href="#/myupi?tab=ways">Choose</a></p> : null}</>;
}

export function PayReady() {
  const { Card, Pill } = KIT; const kinds = useApi<{ items: KindRow[] }>('/admin/money/live/kinds'); const [parts, setParts] = useState<string[]>([]); const r = useApi<Ready>('/admin/money/live'); const me = useApi<{ role: string }>('/admin/me/permissions');
  const [pick, setPick] = useState(''); const [v, setV] = useState<Record<string, string>>({}); const [test, setTest] = useState(false); const [ours, setOurs] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; if (!d) return <Card title="Payments">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const own = d.upi, upi = pick === 'upi' || (!pick && (own.on || own.stopped || !d.gateways.some(g => g.set)));
  const name = (upi ? '' : pick) || d.gateways.find(g => g.first)?.name || d.gateways.find(g => g.set)?.name || 'razorpay'; const g = d.gateways.find(x => x.name === name)!, spec = GATEWAYS[name], owner = me.data?.role === 'owner';
  const go = async (f: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await f()); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); kinds.reload(); } };
  const body = keysBody(name, v, test);
  const save = async () => { if (!body) return; await api('/admin/integrations', { method: 'PUT', body: { [name]: body } }); setV({}); };
  const activate = () => go(async () => {
    await save();
    const x = await api<{ message?: string; request?: unknown }>('/admin/money/activate', { method: 'POST', body: { gateway: name, ours, parts } }); setParts([]);
    return x.request ? 'Asked. A second person must approve it in Approvals, then tap Activate again.' : `${spec.label} is on. ${x.message ?? ''}`;
  });
  const openUpi = () => go(async () => { const x = await api<{ message?: string; request?: unknown }>('/admin/money/activate', { method: 'POST', body: { gateway: 'upi', ours, parts } }); setParts([]); return x.request ? 'Asked. A second person must approve it in Approvals, then tap Activate again.' : `Your UPI ID is on. ${x.message ?? ''}`; });
  const stop = async () => { if (d.live && !(await sure('Stop all real payments now?'))) return; await go(async () => { await api('/admin/money/live', { method: 'PUT', body: { on: !d.live } }); return d.live ? 'Payments are stopped.' : 'Payments are on again.'; }); };
  return <Card title="Payments" extra={<Pill tone={d.live ? 'mint' : 'amber'}>{d.live ? 'On' : 'Off'}</Pill>}>
    {d.serverLock ? <p className="note">Payments are locked on the server itself until this version goes live.</p> : null}
    {d.stopped ? <p className="note">The emergency stop for outside services is on. <a href="#/connect">Open Connect</a></p> : null}
    <h4>1. Choose who takes the money</h4>
    <div className="row"><button className={`btn sm${upi ? '' : ' ghost'}`} aria-pressed={upi} disabled={busy} onClick={() => { setPick('upi'); setOurs(false); setMsg(''); }}>Your own UPI ID <span className="small">{own.on ? '· on' : own.set ? '· saved' : ''}</span></button>
      {d.gateways.map(x => <button key={x.name} className={`btn sm${!upi && x.name === name ? '' : ' ghost'}`} aria-pressed={!upi && x.name === name} disabled={busy} onClick={() => { setPick(x.name); setV({}); setOurs(false); setMsg(''); }}>{GATEWAYS[x.name].label} <span className="small">{stateOf(x)}</span></button>)}</div>
    {upi ? <OwnUpiPart d={d} more={parts.length > 0} owner={owner} busy={busy} ours={ours} setOurs={setOurs} activate={() => void openUpi()} stop={() => void stop()} /> : <>
    <h4>2. Enter its keys {g.set ? <Pill tone="mint">Saved</Pill> : null}</h4>
    {g.source === 'server' ? <p className="muted small">The keys come from the server’s own settings.</p> : <>
      <div className="row">{spec.fields.map(([k, label, secret]) => <input key={name + k} aria-label={label} placeholder={g.set ? `${label} (saved, type to change)` : label} type={secret ? 'password' : 'text'} autoComplete="off" value={v[k] ?? ''} onChange={e => setV({ ...v, [k]: e.target.value })} />)}</div>
      {name !== 'razorpay' ? <label className="small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> These are test keys (no real money)</label> : <p className="muted small">Razorpay’s own key says whether it is for testing.</p>}</>}
    <details><summary className="small">Quicker confirmation (optional)</summary><p className="muted small">In {spec.label}, add this webhook address: <code>{API_URL}/webhooks/{name}</code>. {spec.hook} Without it payments are still confirmed: the server asks {spec.label} itself.</p></details>
    <h4>3. Activate</h4>
    <label className="small"><input type="checkbox" checked={ours} onChange={e => setOurs(e.target.checked)} /> This {spec.label} account pays into our company’s own bank account</label>
    {g.newKeys ? <p className="note">The keys were changed. Nobody can pay with them until you activate again.</p> : null}
    <div className="row"><button className="btn" disabled={busy || !owner || d.serverLock || (!g.set && !body)} onClick={() => void activate()}>{busy ? 'Please wait…' : `Activate ${spec.label}`}</button>
      {d.live || d.gateways.some(x => x.set && x.mode === 'live') ? <button className="btn danger" disabled={busy || (!d.live && !owner)} onClick={() => void stop()}>{d.live ? 'Stop all payments' : 'Start again'}</button> : null}</div></>}
    {!owner && me.data ? <p className="muted small">Only the owner can activate.</p> : null}
    {msg ? <p className="note" role="alert">{msg}</p> : null}
    {(rest => rest.length ? <p className="muted small">Also good to do: {rest.join(', ')}.</p> : null)(d.reminders.filter(x => !['accountant check', 'one small real payment'].includes(x)))}
    {kinds.error ? <Off r={kinds} /> : kinds.data ? <Kinds items={kinds.data.items} parts={parts} setParts={setParts} owner={owner} /> : <p className="loading">Loading…</p>}
    <Outside d={d} name={name} again={r.reload} />
  </Card>;
}

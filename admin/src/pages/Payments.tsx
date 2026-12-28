/* Payments, all in one place (owner, 26 Dec: "zero confusion"): Start here, My UPI IDs, Ways to pay, Plans, To check, Everything we collect. The menu's "Ways to pay" and "Plans and prices" open the same page at that part.
   Every switch saves by itself. Nothing asks "are you sure"; removing has an Undo. The server asks who you are when it must (api.ts keeps that answer while it is good).
   Backend: pay_accounts.py (UPI IDs), pay_methods.py (ways), plan_slots.py (the eight plans), pay_direct.py (UTR checks). */
import { type ReactNode, useEffect, useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { Off } from '../TurnOn';
import { changedModes, flipWay, toPaise, upiFault, wayOn, WAYS, type Methods } from '../myUpi';
import { PayLimits } from './PayMethods';
import { EveryKind } from './EveryKind';
import { PlacePrices } from './PlacePrices';
import { PayReady } from './PayReady';
import { PlanLengths, PlanMoves, PlanSeats } from './PlanTerms';
import { RuleChanges } from './RuleChanges';
import { PayInParts } from './PayParts';
import { PlayPay } from './PlayPay';
import { PayConfig, PayProblems, SellerWays, UtrChecks } from './PayWays';
import { OwnTest } from './PayOwnTest';

type Upi = { id: string; upiId: string; payee: string; label: string; on: boolean; default: boolean };
type Upis = { /** the seller name of the GST settings: the name a new UPI ID starts with */ seller?: string; items: Upi[]; guarded: boolean; most: number };
type Modes = { kinds: { kind: string; name: string; mode: string }[] };
type Live = { live: boolean; serverLock: boolean; gateways: { name: string; active: boolean }[] };
type Slot = { slot: string; id: string; name: string; what: string; period: string; lengths: string[]; price: number | null; active: boolean; features: string[]; all: boolean; perks: string[]; trialDays: number; people: number };
type Slots = { plans: Slot[]; features: { key: string; name: string }[]; others: { id: string; name: string }[] };
type Res<T> = { data: T | null; error: string | null; off?: string | null; reload: () => void };
const SWITCH = 'payDirectUpi', WHY = 'Changed on the Payments page';
const TABS = [['start', 'Start here'], ['upi', 'My UPI IDs'], ['ways', 'Ways to pay'], ['plans', 'Plans'], ['check', 'Payments to check'], ['all', 'Everything we collect'], ['places', 'Prices by place']] as const;
type Tab = typeof TABS[number][0];
const base64 = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] ?? ''); r.onerror = () => no(new Error('That picture could not be opened')); r.readAsDataURL(f); });
const asked = (): Tab | null => { const t = new URLSearchParams(location.hash.split('?')[1] ?? '').get('tab'); return TABS.find(([k]) => k === t)?.[0] ?? null; };

/** One action at a time, with its answer in plain words beside it. */
function useSay() {
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const run = async (f: () => Promise<unknown>, done: string) => { if (busy) return false; setBusy(true); setMsg(''); try { await f(); setMsg(done); return true; } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals.' : (e as Error).message); return false; } finally { setBusy(false); } };
  return { busy, msg, setMsg, run };
}

export function Payments({ at = 'start' }: { at?: Tab }) {
  const [tab, setTab] = useState<Tab>(() => asked() ?? at);
  const upis = useApi<Upis>('/admin/money/upis'), ways = useApi<Methods>('/admin/money/methods'), modes = useApi<Modes>('/admin/money/pay-modes'), own = useApi<{ on: boolean }>(`/admin/turn-on/${SWITCH}`), live = useApi<Live>('/admin/money/live'), slots = useApi<Slots>('/admin/money/plan-slots');
  const perms = useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? [], write = perms.includes('finance.write');
  const waiting = useApi<{ total: number }>('/admin/money/utr-checks?limit=1').data?.total ?? 0;      // the count alone, never the whole list
  if (upis.error) return <KIT.Card title="Payments"><Off r={upis} /></KIT.Card>;
  if (!upis.data || !modes.data || !slots.data || !ways.data) { const bad = [modes, slots, ways].find(r => r.error); return bad ? <KIT.Card title="Payments"><Off r={bad} /></KIT.Card> : <p className="loading">Loading…</p>; }
  const s = { upis: upis as Res<Upis>, modes: modes as Res<Modes>, slots: slots as Res<Slots>, ways: ways as Res<Methods>, own: { on: own.data?.on ?? false, reload: own.reload }, live: live.data, write, go: setTab };
  return <div className="pays">
    <div className="tabs" role="tablist" aria-label="Payments">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={'tab' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}{k === 'check' && waiting ? ` (${waiting})` : ''}</button>)}</div>
    {!write ? <p className="note">You can look at this page. Only people with finance rights can change it.</p> : null}
    {tab === 'start' ? <Start {...s} /> : tab === 'upi' ? <UpiIds {...s} /> : tab === 'ways' ? <><Ways {...s} /><PayInParts write={write} /></> : tab === 'plans' ? <Plans {...s} /> : tab === 'all' ? <EveryKind write={write} /> : tab === 'places' ? <PlacePrices write={perms.includes('pricing.write')} /> : <div className="grid"><UtrChecks write={write} /><PayProblems write={write} /></div>}
  </div>;
}
type P = { upis: Res<Upis>; modes: Res<Modes>; slots: Res<Slots>; ways: Res<Methods>; own: { on: boolean; reload: () => void }; live: Live | null; write: boolean; go: (t: Tab) => void };

// ---------------------------------------------------------------- start here
function Start({ upis, slots, own, live, write, go }: P) {
  const { Card, Pill, Toggle } = KIT; const set = useApi<{ money: boolean; subscriptions: boolean }>('/admin/money/settings'), main = useApi<{ main: boolean }>('/admin/money/pay-kinds'); const a = useSay();
  const dft = upis.data!.items.find(x => x.default), sold = slots.data!.plans.filter(p => p.active).length, gate = !!live?.gateways.some(g => g.active), shown = !!set.data?.money && !!set.data.subscriptions && !!main.data?.main;
  const show = () => void a.run(async () => {
    await api('/admin/money/settings', { method: 'PUT', body: shown ? { subscriptions: false } : { money: true, subscriptions: true } });
    if (!shown && !main.data?.main) await api('/admin/turn-on/payments', { method: 'PUT' });
    set.reload(); main.reload();
  }, shown ? 'Plans are hidden in the app.' : live?.serverLock ? 'Saved. People see the plans when the server lock is opened.' : 'Plans are shown in the app.');
  const steps: [string, string, boolean, ReactNode][] = [
    ['Add your UPI ID', dft ? `${dft.upiId}${upis.data!.items.length > 1 ? ` and ${upis.data!.items.length - 1} more` : ''}` : 'Upload your QR or type the ID.', !!dft, <button key="b" className="btn sm" onClick={() => go('upi')}>{dft ? 'Change' : 'Add'}</button>],
    ['Choose the ways to pay', own.on ? 'Your own UPI ID and QR are on.' : gate ? 'Your payment company is on.' : 'Nothing is on yet.', own.on || gate, <button key="b" className="btn sm" onClick={() => go('ways')}>{own.on || gate ? 'Change' : 'Choose'}</button>],
    ['Set your plan prices', sold ? `${sold} of 8 plans on sale.` : 'No plan is on sale yet.', sold > 0, <button key="b" className="btn sm" onClick={() => go('plans')}>{sold ? 'Change' : 'Set prices'}</button>],
    ['Show the plans in the app', shown ? (live?.serverLock ? 'Ready. Hidden until the server lock below is opened.' : 'People can see them.') : 'Nobody sees a plan or a price now.', shown, <Toggle key="b" label="Show the plans in the app" on={shown} disabled={!write || a.busy || !set.data || !main.data} onClick={show} />],
    ['Payments open on the server', live?.serverLock ? 'Locked. Everything above can be prepared; nobody can pay until this lock is opened.' : 'Open.', !live?.serverLock, null],
  ];
  const left = steps.filter(x => !x[2]).length;
  return <div className="grid"><Card title="Get paid in five steps" extra={<Pill tone={left ? 'amber' : 'mint'}>{left ? `${left} to do` : 'Everything is ready'}</Pill>}>
    <ol className="paysteps">{steps.map(([name, note, done, act], i) => <li key={name}><span className={done ? 'done' : ''} aria-hidden>{i + 1}</span><div className="grow"><b>{name}</b><small>{note}</small></div><Pill tone={done ? 'mint' : 'gray'}>{done ? 'Done' : 'To do'}</Pill><div className="act">{act}</div></li>)}</ol>
    {a.msg ? <p className="note" role="status">{a.msg}</p> : null}</Card>
    <PayReady /></div>;
}

// ---------------------------------------------------------------- my UPI IDs
function Qr({ upi, payee, big }: { upi: string; payee: string; big?: boolean }) {
  const [p, setP] = useState('');
  useEffect(() => {
    let here = true; const t = setTimeout(() => { api<{ picture: string }>(`/admin/money/upi-qr?upiId=${encodeURIComponent(upi)}&payee=${encodeURIComponent(payee)}`).then(r => { if (here) setP(r.picture); }, () => { if (here) setP(''); }); }, 250);
    return () => { here = false; clearTimeout(t); };
  }, [upi, payee]);
  return <div className={'payqr' + (big ? ' big' : '')}>{p ? <><img src={p} alt={`UPI QR code for ${upi}`} />{big ? <a className="btn sm ghost" download={`upi-qr-${upi.replace(/[^a-z0-9]+/gi, '-')}.png`} href={p}>Download QR</a> : null}</> : <div />}</div>;
}
type Form = { upiId: string; payee: string; label: string };
const EMPTY: Form = { upiId: '', payee: '', label: '' };
function UpiForm({ start, save, cancel, busy, word }: { start: Form; save: (f: Form) => void; cancel?: () => void; busy: boolean; word: string }) {
  const [f, setF] = useState(start), [said, setSaid] = useState(''), [reading, setReading] = useState(false); const fault = upiFault(f.upiId), good = !!f.upiId.trim() && !fault && !!f.payee.trim();
  const read = async (x: File | undefined) => {
    if (!x) return; if (x.size > 4_000_000) { setSaid('That picture is over 4 MB. Crop it to the QR code.'); return; }
    setReading(true); setSaid('Reading the QR…');
    try { const r = await api<{ upiId: string; payee: string }>('/admin/money/upi-qr/read', { method: 'POST', body: { image: await base64(x) } }); setF({ ...f, upiId: r.upiId, payee: r.payee || f.payee }); setSaid(`Found ${r.upiId}.`); } catch (e) { setSaid((e as Error).message); } finally { setReading(false); }
  };
  return <form className="upi-set" onSubmit={e => { e.preventDefault(); if (good) save({ upiId: f.upiId.trim(), payee: f.payee.trim(), label: f.label.trim() }); }}>
    <div>
      <div className="row wrap"><label className="btn sm">Upload my QR<input type="file" accept="image/png,image/jpeg,image/webp" hidden disabled={busy || reading} onChange={e => { void read(e.target.files?.[0]); e.target.value = ''; }} /></label><span className="small muted">From your UPI app or your bank. It fills in the rest.</span></div>
      {said ? <p className="small" role="status">{said}</p> : null}
      <label className="upi-field">UPI ID<input value={f.upiId} placeholder="name@bank" autoComplete="off" spellCheck={false} aria-invalid={!!fault} onChange={e => { setF({ ...f, upiId: e.target.value.replace(/\s/g, '') }); setSaid(''); }} /></label>{fault ? <p className="small neg" role="alert">{fault}</p> : null}
      <label className="upi-field">Name people see<input value={f.payee} maxLength={50} onChange={e => setF({ ...f, payee: e.target.value })} /></label><p className="small muted">Use the name your bank has for this account. A UPI app shows the bank's own name before the person pays.</p>
      <label className="upi-field">Your own name for it (optional)<input value={f.label} maxLength={40} placeholder="For example: main bank account" onChange={e => setF({ ...f, label: e.target.value })} /></label>
      <div className="row mt"><button className="btn" disabled={!good || busy || reading}>{busy ? 'Saving…' : word}</button>{cancel ? <button type="button" className="btn ghost" onClick={cancel}>Cancel</button> : null}</div>
    </div>
    {good ? <Qr upi={f.upiId.trim()} payee={f.payee.trim()} big /> : <div className="payqr big"><div><small>Your QR code shows here</small></div></div>}
  </form>;
}
function UpiIds({ upis, own, write, go }: P) {
  const { Card, Pill, Toggle } = KIT; const a = useSay(), [got, setGot] = useState<Upis | null>(null), l = (got ?? upis.data!).items, guarded = upis.data!.guarded; const [open, setOpen] = useState<string | null>(l.length || guarded ? null : 'new'), [gone, setGone] = useState<Upi | null>(null);
  const U = '/admin/money/upis', may = write && !guarded;
  const act = async (f: () => Promise<Upis>, done: string, keep?: Upi) => { const ok = await a.run(async () => { setGot(await f()); }, done); setGone(ok && keep ? keep : null); if (ok) setOpen(null); upis.reload(); return ok; };
  return <div className="grid">
    <Card title="My UPI IDs" extra={may && open !== 'new' ? <button className="btn sm" onClick={() => { setOpen('new'); a.setMsg(''); }}>Add a UPI ID</button> : undefined}>
      <p className="small muted">People pay to the default one. They can choose another one that is on before they pay.</p>
      {a.msg ? <p className="note" role="status">{a.msg} {gone ? <button className="btn sm ghost" onClick={() => void act(() => api<Upis>(U, { method: 'POST', body: { upiId: gone.upiId, payee: gone.payee, label: gone.label, makeDefault: gone.default, on: gone.on } }), `${gone.upiId} is back.`)}>Undo</button> : null}</p> : null}
      {open === 'new' ? <section className="upi-new"><h4>Add a UPI ID</h4><UpiForm start={{ ...EMPTY, payee: upis.data!.seller ?? '' }} busy={a.busy} word="Save UPI ID" cancel={l.length ? () => setOpen(null) : undefined} save={f => void act(() => api<Upis>(U, { method: 'POST', body: f }), `${f.upiId} is saved.`)} /></section> : null}
      <ul className="upi-list">{l.map(x => <li key={x.id} className={x.on ? '' : 'off'}>{open === x.id ? <div className="grow"><UpiForm start={x} busy={a.busy} word="Save" cancel={() => setOpen(null)} save={f => void act(() => api<Upis>(`${U}/${x.id}`, { method: 'PUT', body: f }), 'Saved.')} /></div> : <>
        <Qr upi={x.upiId} payee={x.payee} />
        <div className="grow"><b>{x.upiId}</b><small>{x.label ? `${x.label} · ` : ''}{x.payee}</small>{x.default ? <Pill tone="mint">Default</Pill> : null}
          {may ? <div className="row wrap">{x.default ? null : <button className="btn sm" disabled={a.busy} onClick={() => void act(() => api<Upis>(`${U}/${x.id}/default`, { method: 'POST' }), `${x.upiId} is the default now.`)}>Make default</button>}
            <button className="btn sm ghost" disabled={a.busy} onClick={() => setOpen(x.id)}>Edit or get QR</button>
            <button className="btn sm ghost" disabled={a.busy} onClick={() => void act(() => api<Upis>(`${U}/${x.id}/remove`, { method: 'POST' }), `${x.upiId} is removed.`, x)}>Remove</button></div> : null}</div>
        <Toggle label={`Use ${x.upiId}`} on={x.on} disabled={!may || a.busy} onClick={() => void act(() => api<Upis>(`${U}/${x.id}`, { method: 'PUT', body: { on: !x.on } }), x.on ? `${x.upiId} is off.` : `${x.upiId} is on.`)} /></>}</li>)}</ul>
      {l.length && !own.on ? <p className="note">Saved, but people can't pay to it yet. <button className="btn sm" onClick={() => go('ways')}>Switch it on in Ways to pay</button></p> : null}
    </Card>
    {l.length ? <OwnTest upis={l} write={write} go={go} /> : null}
    {guarded ? <PayConfig write={write} /> : null}
  </div>;
}

// ---------------------------------------------------------------- ways to pay
function Ways({ upis, modes, ways, own, live, write, go }: P) {
  const { Card, Pill, Toggle } = KIT; const a = useSay(), [got, setGot] = useState<Methods | null>(null), m = got ?? ways.data!, kinds = modes.data!.kinds, picked = new Set(kinds.filter(k => k.mode === 'direct').map(k => k.kind)), all = picked.size === kinds.length;
  const has = upis.data!.items.some(x => x.on), gate = !!live?.gateways.some(g => g.active); const [keys, setKeys] = useState(false);
  const put = (body: Record<string, string>) => api('/admin/money/pay-modes', { method: 'PUT', body: { modes: body, reason: WHY } });
  const flipOwn = () => void a.run(async () => {
    if (own.on) await api(`/admin/features/center/${SWITCH}/switch`, { method: 'PUT', body: { on: false, reason: WHY } });
    else { if (!picked.size) await put(changedModes(kinds, new Set(kinds.map(k => k.kind)))); const r = await api<{ on?: boolean; note?: string }>(`/admin/turn-on/${SWITCH}`, { method: 'PUT' }); if (!r.on) throw new Error(r.note ?? 'It is still off.'); }
    own.reload(); modes.reload();
  }, own.on ? 'Your own UPI ID is off.' : 'Your own UPI ID is on.');
  const choose = (n: Set<string>) => void a.run(async () => { await put(changedModes(kinds, n)); modes.reload(); }, 'Saved.');
  const row = (name: string, note: string, on: boolean, ready: boolean, need: string, flip: () => void, act?: ReactNode) => <li key={name}><div className="grow"><b>{name}</b><small>{note}</small></div><Pill tone={on && ready ? 'mint' : on ? 'amber' : 'gray'}>{on && ready ? 'Works' : on ? need : 'Off'}</Pill>{act}<Toggle label={name} on={on} disabled={!write || a.busy || (!on && !ready && name === 'UPI ID and QR')} onClick={flip} /></li>;
  return <div className="grid">
    {live?.serverLock ? <p className="note">Payments are locked on the server. You can set everything here now; nobody can pay until the lock is opened.</p> : null}
    {a.msg ? <p className="note" role="status">{a.msg}</p> : null}
    <Card title="Straight to you"><ul className="payways">{row('UPI ID and QR', 'People pay to your own UPI ID with any UPI app or your QR code. No payment company and no fee to one. You check each payment with your bank.', own.on, has, 'Add a UPI ID first', flipOwn, has ? null : <button className="btn sm" onClick={() => go('upi')}>Add a UPI ID</button>)}</ul>
      {own.on ? <details className="mt"><summary>What people pay this way: {all ? 'everything' : picked.size ? `${picked.size} of ${kinds.length}` : 'nothing yet'}</summary><div className="upi-kinds"><label><input type="checkbox" checked={all} disabled={!write || a.busy} onChange={() => choose(all ? new Set() : new Set(kinds.map(k => k.kind)))} /> <b>Everything</b></label>
        {kinds.map(k => <label key={k.kind}><input type="checkbox" checked={picked.has(k.kind)} disabled={!write || a.busy} onChange={() => { const n = new Set(picked); if (!n.delete(k.kind)) n.add(k.kind); choose(n); }} /> {k.name}</label>)}</div><p className="small muted">What is not ticked goes through the payment company.</p></details> : null}</Card>
    <Card title="Through a payment company" extra={<Pill tone={gate ? 'mint' : 'gray'}>{gate ? 'Connected' : 'Not connected'}</Pill>}>
      <p className="small muted">Razorpay, Cashfree, PhonePe, Paytm or PayU. The company confirms each payment by itself, and the plan opens at once.</p>
      {gate ? null : <p><button className="btn sm" aria-expanded={keys} onClick={() => setKeys(!keys)}>{keys ? 'Close' : 'Connect a payment company'}</button></p>}
      <ul className="payways">{WAYS.map(w => row(w.name, w.note, wayOn(m, w.key), gate, 'Not connected', () => { const now = wayOn(m, w.key); void a.run(async () => { setGot(await api<Methods>('/admin/money/methods', { method: 'PUT', body: flipWay(m, w.key) })); ways.reload(); }, `${w.name}: ${now ? 'off' : 'on'}.`); }))}</ul>
      <p className="small muted">Debit and credit cards can be set apart with Razorpay and Cashfree. The others show both or none.</p>
      {gate ? <button className="btn sm ghost" aria-expanded={keys} onClick={() => setKeys(!keys)}>{keys ? 'Close' : 'Payment company and keys'}</button> : null}</Card>
    {keys ? <PayReady /> : null}
    {keys ? <PlayPay /> : null}
    <SellerWays key={JSON.stringify(kinds)} write={write} />
    <details className="card"><summary><b>Limits and times</b> <span className="small muted">Smallest and largest payment, how long a payment page stays open. Works without changes.</span></summary><PayLimits /></details>
  </div>;
}

// ---------------------------------------------------------------- the eight plans
const LONG: Record<string, string> = { '1d': '1 day', week: '7 days', month: '30 days', '60d': '60 days', quarter: '3 months', '180d': '180 days', year: '365 days' };
function Plans({ slots, write }: P) {
  const { Card } = KIT; const d = slots.data!;
  return <div className="grid"><p className="small muted">Type a price, tick what the plan opens, switch it on. People who bought a plan keep it until it ends, whatever you change here.</p>
    <div className="plans">{d.plans.map(p => <PlanCard key={p.slot} p={p} all={d.features} write={write} saved={slots.reload} />)}</div>
    <PlanLengths key={JSON.stringify(d.plans.map(p => [p.price, p.active, p.name]))} write={write} /><PlanSeats write={write} /><PlanMoves write={write} /><RuleChanges write={write} />
    {d.others.length ? <Card title="Older plans still on sale"><p className="small muted">{d.others.map(x => x.name).join(', ')}. <a href="#/plans?old=1">Open the older plans</a></p></Card> : null}</div>;
}
function PlanCard({ p, all, write, saved }: { p: Slot; all: Slots['features']; write: boolean; saved: () => void }) {
  const { Pill, Toggle } = KIT; const a = useSay(); const make = () => ({ name: p.name, price: p.price == null ? '' : String(p.price / 100), features: p.features, trialDays: p.trialDays, period: p.period });
  const [f, setF] = useState(make); const key = JSON.stringify(p); useEffect(() => { setF(make()); }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  const paise = toPaise(f.price), dirty = JSON.stringify(f) !== JSON.stringify(make()), can = paise != null && f.name.trim() && (p.all || f.features.length > 0);
  const need = f.price.trim() && paise == null ? 'Type the price in rupees, for example 99' : paise == null ? 'Needs a price' : !p.all && !f.features.length ? 'Tick at least one feature' : '';
  const save = (active: boolean) => void a.run(async () => { await api(`/admin/money/plan-slots/${p.slot}`, { method: 'PUT', body: { name: f.name.trim(), price: paise, features: p.all ? [] : f.features, perks: p.perks, trialDays: f.trialDays, active, ...(p.lengths.length ? { period: f.period } : {}) } }); saved(); }, active === p.active ? 'Saved.' : active ? 'On sale.' : 'Off sale.');
  return <section className="card plan" aria-label={p.name}>
    <header><input className="planname" aria-label="Plan name" value={f.name} maxLength={80} disabled={!write} onChange={e => setF({ ...f, name: e.target.value })} /><Pill tone={p.active ? 'mint' : 'gray'}>{p.active ? 'On sale' : 'Not on sale'}</Pill></header>
    <p className="small muted">{p.what}</p>
    <div className="planprice"><span>₹</span><input inputMode="decimal" aria-label={`Price of ${p.name} in rupees`} placeholder="Price" value={f.price} disabled={!write} onChange={e => setF({ ...f, price: e.target.value })} /><span>for</span>
      {p.lengths.length ? <select aria-label={`Length of ${p.name}`} value={f.period} disabled={!write} onChange={e => setF({ ...f, period: e.target.value })}>{p.lengths.map(x => <option key={x} value={x}>{LONG[x]}</option>)}</select> : <b>{LONG[p.period] ?? p.period}</b>}</div>
    {p.all ? <p className="small"><b>All {p.features.length} features</b>, and new ones by themselves.</p>
      : <details><summary className="small"><b>{f.features.length} of {all.length} features</b>: {f.features.length ? all.filter(x => f.features.includes(x.key)).map(x => x.name).join(', ') : 'none yet, open to tick'}</summary>
        <div className="planfeat">{all.map(x => <label key={x.key}><input type="checkbox" disabled={!write} checked={f.features.includes(x.key)} onChange={() => setF({ ...f, features: f.features.includes(x.key) ? f.features.filter(k => k !== x.key) : [...f.features, x.key] })} /> {x.name}</label>)}</div></details>}
    <div className="small plantrial"><span>Free trial days (0 = none)</span><input aria-label={`Free trial days of ${p.name}`} type="number" min={0} max={30} value={f.trialDays} disabled={!write} onChange={e => setF({ ...f, trialDays: Math.max(0, Math.min(30, Math.round(+e.target.value) || 0)) })} /></div>
    <footer><Toggle label={`${p.name} on sale`} on={p.active} disabled={!write || a.busy || (!p.active && !can)} onClick={() => save(!p.active)} /><span className="small muted">{need || (p.people ? `${p.people} ${p.people === 1 ? 'person has' : 'people have'} it` : p.active ? '' : 'Ready to sell')}</span><button className="btn sm" disabled={!write || a.busy || !dirty || (!!f.price.trim() && paise == null) || (p.active && !can)} onClick={() => save(p.active)}>{a.busy ? 'Saving…' : 'Save'}</button></footer>
    {a.msg ? <p className="small" role="status">{a.msg}</p> : null}
  </section>;
}

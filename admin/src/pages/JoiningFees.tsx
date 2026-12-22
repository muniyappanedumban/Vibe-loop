/* Joining and fees (owner, 17 Dec; .coord/JOIN_API.md): what an account costs to open, for a first and another account and for the creator and brand editions.
   Nothing new is kept here: the switches are the normal switches, the amounts are lines of the ONE price book (a second person says yes), codes are the coupons, the money is in Finance home. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, useSettingsChanged } from '../api';
import { ask } from '../Ask';
import { LISTS, nowWords, placeWords, rupee, toPaise, troubles, type Health, type Kind, type Msg, type Places } from '../joinModel';
import { PayReady } from './PayReady';
import { DailyChecks, PayConfig, PayProblems, PayWays, UtrChecks } from './PayWays';
import { FinanceNext } from './FinanceNext';
import { MoneyPauses } from './RefundRequests';
import { PendingPublish, PriceRules, shown, type Change } from './PriceParts';

type Join = { kinds: Kind[]; missing: { slug: string; title: string; words: string }[]; counts: Record<string, number>; sinceOn: number | null; settings?: Settings };
type Settings = { store: boolean; minors: boolean; refund: { days: number; percent: number; reasons: string } | null; places: Places; placeCounts: 'says' | 'checked' | 'one' };
type Person = { id: string; handle: string; state: string; why: string | null; kind: string; place: string | null; orderId: string | null; at: number; openAt?: number | null };
type Row = { id: string; name: string; starts: string; opens: string[]; ends: string; on: boolean; page: string };
type Base = { features?: Record<string, boolean> } & Record<string, unknown>;
const NAME: Record<Kind['kind'], [string, string]> = { join: ['First account', 'Once, before the home page'], second: ['Another account', 'Once, for each next account of the same person'], creator: ['Creator edition', 'For each period of the level'], brand: ['Brand edition', 'For each period, after a staff yes'] };
const TEXT: Record<string, string> = { 'subscription-policy': 'Plans and fees', 'refund-policy': 'Refund policy', 'creator-agreement': 'Creator agreement', 'brand-agreement': 'Brand collaborator agreement' };
const WHY: Record<string, string> = { old: 'was here before', paid: 'paid', free: 'free', minor: 'under 18', store: 'Play Store version', staff: 'opened by staff', off: 'switch was off' };
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function JoiningFees() {
  const { Card } = KIT; const j = useApi<Join>('/admin/join'); const kinds = useApi<{ items: Row[] }>('/admin/account-kinds');
  const perms = useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? []; const money = perms.includes('finance.read'), joining = perms.includes('joining.write'); const [more, setMore] = useState(/[?&]more=1/.test(location.hash));
  return <div className="grid">
    {money ? <><PayReady /><PayTroubles /><MoneyPauses /><PayWays write={perms.includes('finance')} /><PayConfig write={perms.includes('finance')} /><DailyChecks /><UtrChecks write={perms.includes('finance')} /><PayProblems write={perms.includes('finance')} /><FinanceNext write={perms.includes('finance')} /></> : null}
    <div className="row"><button className="btn" aria-expanded={more} onClick={() => setMore(!more)}>{more ? 'Close more settings' : 'More settings'}</button><span className="muted small">Joining fee, places, times, bills, texts, and what each account gets. Nothing here has to be set.</span></div>
    {more ? <>
    {j.error ? <Card title="Joining and fees"><p className="muted">{j.error}</p><button className="btn sm ghost" onClick={j.reload}>Try again</button></Card> : !j.data ? <p className="loading">Loading…</p> : <><Fees j={j.data} may={perms} reload={() => { j.reload(); kinds.reload(); }} /><People counts={j.data.counts} write={joining} changed={j.reload} />{j.data.settings ? <Rules key={JSON.stringify(j.data.settings)} s={j.data.settings} may={perms.includes('finance') || perms.includes('finance.write')} done={j.reload} /> : null}</>}
    {money ? <><MoneyPauses more /><Bills write={perms.includes('finance') || perms.includes('finance.write')} /></> : null}
    <VerifyWords write={joining} />
    <Card title="What each kind of account gets"><p className="muted small">One person can be several of these at once. The wider right wins, and a stop by staff always wins over everything.</p>
      {kinds.error ? <p className="muted">{kinds.error}</p> : !kinds.data ? <p className="muted">Loading…</p> : <table className="tbl stack"><thead><tr><th>Account</th><th>How it starts</th><th>What it opens</th><th>When it ends</th><th /></tr></thead>
        <tbody>{kinds.data.items.map(x => <tr key={x.id}><td><b>{x.name}</b>{x.on ? null : <div className="small muted">off now</div>}</td><td className="small">{x.starts}</td><td className="small">{x.opens.join(' · ')}</td><td className="small">{x.ends}</td><td><a className="btn sm ghost" href={`#/${x.page}`}>Open</a></td></tr>)}</tbody></table>}</Card></> : null}
  </div>;
}

function Fees({ j, may, reload }: { j: Join; may: string[]; reload: () => void }) {
  const { Card, Pill, Toggle } = KIT; const layers = useApi<{ layers: Record<string, Base> }>('/admin/config/layers'); const book = useApi<{ version: number; drafts: number }>('/admin/prices');
  const [open, setOpen] = useState<string | null>(null), [typed, setTyped] = useState<Record<string, string>>({}), [note, setNote] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); useSettingsChanged(layers.reload);
  const price = may.includes('pricing.write'); const base = layers.data?.layers.base; const all = () => { reload(); layers.reload(); book.reload(); };
  const run = async (f: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(''); try { await f(); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); all(); } };
  const flip = async (key: string, on: boolean, name: string) => { if (!base) return; const r = (await ask(on ? `Switch “${name}” off for everyone? People who wait get in at once. Why?` : `Switch “${name}” on? New accounts are asked for it from then on. Why?`))?.trim(); if (!r || r.length < 3) return;
    await run(() => api(`/admin/config/base?why=${encodeURIComponent(r.slice(0, 300))}`, { method: 'PUT', body: { ...base, features: { ...(base.features ?? {}), [key]: !on } } }), on ? `${name}: off` : `${name}: on`); };
  const draft = (k: Kind, body: object) => run(() => api(`/admin/prices/${k.code}`, { method: 'PUT', body }), 'Saved as a draft. Ask for the second yes below');
  const coupons = base?.features?.joinCoupons === true;
  return <><Card title="What an account costs"><p className="muted small">The joining fee, the verification check, a plan and single tools stay apart: paying for one never buys another. Accounts that were here before the switch went on pay nothing.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    {j.missing.length ? <div className="state" role="note"><b>No fee is taken yet, whatever a switch says.</b> These texts must be ready first:<ul className="small">{j.missing.map(m => <li key={m.slug}>{(m.words || `${m.slug} is not ready`).replace(m.slug, TEXT[m.slug] ?? (m.title || m.slug))}</li>)}</ul><a className="btn sm ghost mb" href="#/legaldesk">Open the legal texts</a></div> : null}
    <table className="tbl stack"><thead><tr><th>For</th><th>Asked for</th><th>Now</th><th>Amount, GST inside</th><th /></tr></thead><tbody>{j.kinds.map(k => { const [name, how] = NAME[k.kind]; const v = typed[k.code] ?? ''; const p = toPaise(v);
      return <tr key={k.kind}><td><b>{name}</b><div className="small muted">{how}</div></td>
        <td><Toggle label={`${name}: paid`} on={k.on} disabled={busy || !base || (!k.on && j.missing.length > 0)} onClick={() => void flip(k.switch, k.on, name)} /></td>
        <td className="small">{nowWords(k)}{k.rules ? <div className="muted">{k.rules === 1 ? '1 price for a place or person' : `${k.rules} prices for places or persons`}</div> : null}{k.draft ? <div><Pill tone="amber">draft: {k.draft.active === false ? 'free' : k.draft.price != null ? rupee(k.draft.price) : 'changed'}</Pill></div> : null}</td>
        <td><div className="row"><input inputMode="decimal" style={{ width: 90 }} aria-label={`${name}, amount in rupees`} placeholder="₹" value={v} onChange={e => setTyped({ ...typed, [k.code]: e.target.value })} disabled={!price} />
          <button className="btn sm" disabled={busy || !price || p === null} onClick={() => { void draft(k, { price: p, active: true }); setTyped({ ...typed, [k.code]: '' }); }}>Save</button>
          {k.active ? <button className="btn sm ghost" disabled={busy || !price} onClick={() => void draft(k, { active: false })}>Make it free</button> : null}
          {k.draft ? <button className="btn sm ghost" disabled={busy || !price} onClick={() => void run(() => api(`/admin/prices/${k.code}/draft`, { method: 'DELETE' }), 'Draft dropped')}>Drop the draft</button> : null}</div></td>
        <td><button className="btn sm ghost" aria-expanded={open === k.code} onClick={() => setOpen(open === k.code ? null : k.code)}>Places and history</button></td></tr>; })}</tbody></table>
    {open ? <div className="mt"><PriceRules key={open} code={open} canWrite={price} onChanged={all} near /><p className="muted small">The nearest one counts: person, PIN code, city, district, state, zone, then the general amount. 0 = free there. The place is what the person tells us once; it is kept with the payment.</p><Past code={open} /></div> : null}
    <div className="row wrap mt"><input aria-label="Why these amounts change" placeholder="Why (kept in the history)" maxLength={300} value={note} onChange={e => setNote(e.target.value)} />
      <button className="btn sm prism" disabled={busy || !price || !book.data?.drafts || note.trim().length < 3} onClick={() => void run(async () => { await api('/admin/prices/publish', { method: 'POST', body: { note: note.trim() } }); setNote(''); }, 'Sent for a second person to approve. Nothing is live yet')}>Ask for the second yes{book.data?.drafts ? ` (${book.data.drafts})` : ''}</button></div>
    <p className="muted small">This sends every waiting draft of the whole price book.</p>
    {book.data ? <PendingPublish key={book.data.version} version={book.data.version} onChanged={all} /> : null}</Card>
    <Card title="Discounts, checks and plans"><div className="frow"><div className="grow"><b>Coupon codes on the joining fee</b><div className="small muted">The codes themselves are made and approved on the Coupons page.</div></div><Toggle label="Coupon codes on the joining fee" on={coupons} disabled={busy || !base} onClick={() => void flip('joinCoupons', coupons, 'Coupon codes on the joining fee')} /></div>
      <p className="small">These have their own pages and are paid apart:</p><div className="row wrap"><a className="btn sm ghost" href="#/coupons">Coupons</a><a className="btn sm ghost" href="#/workpricing">Verification checks and all prices</a><a className="btn sm ghost" href="#/plans">Plans, also for the Ads Manager</a><a className="btn sm ghost" href="#/special">Creator and brand levels</a><a className="btn sm ghost" href="#/finance">Money that came in</a></div></Card></>;
}

const COUNTS: [Settings['placeCounts'], string][] = [['says', 'What the person says counts'], ['checked', 'Staff look at it when it makes the price lower'], ['one', 'One price everywhere']];
const split = (s: string) => [...new Set(s.split(',').map(x => x.trim()).filter(Boolean))];
function Rules({ s, may, done }: { s: Settings; may: boolean; done: () => void }) {
  const { Card, Toggle } = KIT; const [v, setV] = useState<Settings>(s), [typed, setTyped] = useState<Record<string, string>>(Object.fromEntries(LISTS.map(([k]) => [k, s.places[k].join(', ')]))), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const next: Settings = { ...v, places: { ...v.places, ...Object.fromEntries(LISTS.map(([k]) => [k, split(typed[k] ?? '').map(x => k === 'states' || k === 'zones' ? x.toUpperCase() : x)])) } as Places }; const same = JSON.stringify(next) === JSON.stringify(s);
  const save = async () => { const warn = [next.store && !s.store && 'Google may ask for its own billing in the Play Store version.', next.minors && !s.minors && 'Children would be asked for money.'].filter(Boolean).join(' '); const reason = (await ask(`${warn ? `${warn} ` : ''}A second person has to say yes. Why this change?`))?.trim(); if (!reason || reason.length < 5) return;
    setBusy(true); setMsg(''); try { await api('/admin/join/settings', { method: 'PUT', body: { ...next, reason: reason.slice(0, 300) } }); setMsg('Sent for a second person to approve. Nothing changed yet'); done(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Rules of the joining fee">{msg ? <p className="small" role="status">{msg}</p> : null}
    <div className="frow"><div className="grow"><b>Ask for it in the Play Store version</b><div className="small muted">Off is safer: Google may ask for its own billing there, and this app doesn’t have that yet.</div></div><Toggle label="Ask for it in the Play Store version" on={v.store} disabled={!may || busy} onClick={() => setV({ ...v, store: !v.store })} /></div>
    <div className="frow"><div className="grow"><b>Under 18 pay too</b><div className="small muted">Off is safer. On: where a parent has to agree, that is asked first.</div></div><Toggle label="Under 18 pay too" on={v.minors} disabled={!may || busy} onClick={() => setV({ ...v, minors: !v.minors })} /></div>
    <div className="frow"><div className="grow"><b>Show a refund rule before paying</b><div className="small muted">{v.refund ? `Within ${v.refund.days} days, ${v.refund.percent}% comes back.` : 'None: the person sees only what the refund policy says.'}</div></div><Toggle label="Show a refund rule before paying" on={!!v.refund} disabled={!may || busy} onClick={() => setV({ ...v, refund: v.refund ? null : { days: 7, percent: 100, reasons: '' } })} /></div>
    {v.refund ? <div className="row wrap"><label className="small">Days <input type="number" min={1} max={90} value={v.refund.days} onChange={e => setV({ ...v, refund: { ...v.refund!, days: Math.min(90, Math.max(1, Math.round(Number(e.target.value)) || 1)) } })} style={{ width: 70 }} /></label><label className="small">Percent that comes back <input type="number" min={1} max={100} value={v.refund.percent} onChange={e => setV({ ...v, refund: { ...v.refund!, percent: Math.min(100, Math.max(1, Math.round(Number(e.target.value)) || 1)) } })} style={{ width: 70 }} /></label>
      <input aria-label="For which reasons" placeholder="For which reasons (the person reads this)" maxLength={300} value={v.refund.reasons} onChange={e => setV({ ...v, refund: { ...v.refund!, reasons: e.target.value } })} /></div> : null}
    <h4>Where it is asked</h4><p className="small muted">{placeWords(next.places)}</p><label className="small"><input type="checkbox" checked={v.places.all} disabled={!may} onChange={() => setV({ ...v, places: { ...v.places, all: !v.places.all } })} /> Everywhere in India</label>
    {v.places.all ? null : <div className="row wrap">{LISTS.map(([k, l, eg]) => <label key={k} className="small">{l} <input placeholder={eg} value={typed[k] ?? ''} disabled={!may} onChange={e => setTyped({ ...typed, [k]: e.target.value })} /></label>)}</div>}
    <div className="row wrap mt"><label className="small">How the place counts <select value={v.placeCounts} disabled={!may} onChange={e => setV({ ...v, placeCounts: e.target.value as Settings['placeCounts'] })}>{COUNTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <button className="btn sm prism" disabled={!may || busy || same} onClick={() => void save()}>Ask for the second yes</button></div></Card>;
}

type BillSet = { words: string; logo: boolean; kinds: { kind: string; name: string; auto: boolean }[]; photoReady: boolean };
const BILL_PARTS: [string, string, string][] = [['transactions', 'One page with all payments', 'What a person paid, what came back and what is waiting.'], ['billPhoto', 'A bill as a picture', 'Besides the PDF.'], ['billSend', 'Send a bill in Hush', 'The person picks the chat and taps Send.'], ['billHush', 'The bill comes by itself into Hush', 'After the confirmed payment, once, only to who paid. Each person can turn it off.'], ['rajiBills', 'RAJI finds bills', 'Only the person’s own. It sends only after their tap.']];
/** Bills (backend transactions.py, REST_23 Z3): one switch for each part, the words and logo on a bill, which kinds come by themselves, and one bill again. */
function Bills({ write }: { write: boolean }) {
  const { Card, Toggle } = KIT; const r = useApi<BillSet>('/admin/bills'); const layers = useApi<{ layers: Record<string, Base> }>('/admin/config/layers'); useSettingsChanged(layers.reload); const base = layers.data?.layers.base;
  const [words, setWords] = useState<string | null>(null), [order, setOrder] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); const d = r.data;
  const go = async (q: string, f: (why: string) => Promise<unknown>, done: string) => { const reason = (await ask(q))?.trim(); if (!reason || reason.length < 5) return; setBusy(true); setMsg(''); try { await f(reason.slice(0, 300)); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); layers.reload(); } };
  const put = (body: object) => go('Why this change? (kept in the history)', reason => api('/admin/bills', { method: 'PUT', body: { ...body, reason } }), 'Saved successfully.');
  return <Card title="Bills">{msg ? <p className="small" role="status">{msg}</p> : null}
    {BILL_PARTS.map(([k, n, s]) => { const on = base?.features?.[k] === true; return <div key={k} className="frow"><div className="grow"><b>{n}</b><div className="small muted">{s}{k === 'billPhoto' && d && !d.photoReady ? ' The server can’t make pictures yet.' : ''}</div></div>
      <Toggle label={n} on={on} disabled={busy || !base} onClick={() => void go(`Switch “${n}” ${on ? 'off' : 'on'} for everyone? Why?`, reason => api(`/admin/config/base?why=${encodeURIComponent(reason)}`, { method: 'PUT', body: { ...base, features: { ...(base?.features ?? {}), [k]: !on } } }), `${n}: ${on ? 'off' : 'on'}`)} /></div>; })}
    <p className="small muted">Only for some people or places: <a href="#/accessdesk">Access & Credits</a>. A person can always open what they paid for, also when all of this is off.</p>
    {r.error ? <p className="muted small">{r.error}</p> : !d ? <p className="muted">Loading…</p> : <><div className="row wrap"><input aria-label="Words on every bill" placeholder="Words on every bill (optional)" maxLength={200} value={words ?? d.words} disabled={!write} onChange={e => setWords(e.target.value)} /><button className="btn sm" disabled={!write || busy || words === null || words === d.words} onClick={() => void put({ words: words!.trim() })}>Save the words</button>
        <label className="small"><input type="checkbox" checked={d.logo} disabled={!write || busy} onChange={() => void put({ logo: !d.logo })} /> The logo on the bill</label></div>
      <details><summary className="small">Which bills come by themselves into Hush</summary><div className="row wrap">{d.kinds.map(k => <label key={k.kind} className="small"><input type="checkbox" checked={k.auto} disabled={!write || busy} onChange={() => void put({ kinds: { [k.kind]: !k.auto } })} /> {k.name}</label>)}</div></details>
      <div className="row wrap mt"><input aria-label="Number of the payment" placeholder="ord_… (number of the payment)" value={order} onChange={e => setOrder(e.target.value)} /><button className="btn sm ghost" disabled={!write || busy || !/^ord_\w+$/.test(order.trim())} onClick={() => void go('Send this bill once more to who paid? Why?', reason => api(`/admin/bills/${encodeURIComponent(order.trim())}/again`, { method: 'POST', body: { reason } }), 'The bill is in their Hush again')}>Send a bill again</button></div></>}</Card>;
}

/** What needs a look, from the pages that exist (TxMonitor, PayEvents, refunds); nothing is kept or counted twice here. */
function PayTroubles() {
  const { Card, Pill } = KIT; const h = useApi<Health>('/admin/money/health?hours=168'); const e = useApi<{ rows: Msg[] }>('/admin/money/events'); const t = troubles(h.data ?? null, e.data?.rows ?? null, Date.now() - 7 * 86_400_000);
  const rows: [string, number | null, string, string, string][] = [['Waiting for more than an hour', t.stuck, 'Started, and no answer from the gateway yet.', 'txmon', 'Open the payments'], ['Maybe paid twice', t.twice, 'Look at both payments, then give one back.', 'refunds', 'Open refunds'],
    ['Not clear', t.unclear, 'The gateway’s answer and the order don’t agree.', 'txmon', 'Open the payments'], ['Gateway messages refused or failed', t.failed, 'A payment still counts only after the gateway was asked.', 'finance', 'Open the messages']];
  const bad = rows.some(r => (r[1] ?? 0) > 0); const all = rows.every(r => r[1] !== null);
  return <Card title="Payments to look at" extra={<div className="row"><Pill tone={bad ? 'amber' : all ? 'mint' : 'gray'}>{bad ? 'look at these' : all ? 'nothing open' : 'not known'}</Pill> <span className="small muted">last 7 days</span></div>}>
    {h.error || e.error ? <p className="small muted" role="status">{h.error || e.error}</p> : null}
    {rows.map(([n, v, s, page, go]) => <div key={n} className="frow"><div className="grow"><b>{n}</b><div className="small muted">{s}</div></div><b aria-label={`${n}: ${v ?? 'not known'}`}>{v ?? '–'}</b>{v ? <a className="btn sm ghost" href={`#/${page}`}>{go}</a> : null}</div>)}
    {h.data?.look?.length ? <details><summary className="small">The payments</summary><table className="tbl stack small"><thead><tr><th>Payment</th><th>Amount</th><th>When</th><th>What was seen</th></tr></thead><tbody>{h.data.look.map(x => <tr key={x.id}><td className="mono">{x.id}{x.testMode ? <Pill tone="gray">test</Pill> : null}</td><td>{rupee(x.amount)}</td><td>{when(x.at)}</td><td>{x.why}</td></tr>)}</tbody></table></details> : null}
    <div className="row wrap mt">{([['txmon', 'All payments'], ['refunds', 'Refunds'], ['recon', 'Compare with the gateway'], ['approvals', 'Waiting for a second yes'], ['paymethods', 'Ways to pay'], ['supportdesk', 'Who helps with a payment problem'], ['finance', 'Finance home']] as const).map(([p, l]) => <a key={p} className="btn sm ghost" href={`#/${p}`}>{l}</a>)}</div></Card>;
}

function Past({ code }: { code: string }) {
  const r = useApi<Change[]>(`/admin/prices/${code}/history`);
  return <><h4>History</h4>{r.error ? <p className="muted small">{r.error}</p> : !r.data ? <p className="muted small">Loading…</p> : !r.data.length ? <p className="muted small">No changes yet.</p> : <table className="tbl stack small"><thead><tr><th>When</th><th>Before</th><th>After</th><th>Why</th><th>Asked by</th><th>Second yes</th></tr></thead>
    <tbody>{r.data.map(x => <tr key={x.version}><td>{when(x.at)}</td><td>{shown(x.from)}</td><td>{shown(x.to)}</td><td>{x.why}</td><td>{x.askedBy ?? '–'}</td><td>{x.approvedBy}</td></tr>)}</tbody></table>}</>;
}

function People({ counts, write, changed }: { counts: Join['counts']; write: boolean; changed: () => void }) {
  const { Card, Pill, Kpi } = KIT; const [show, setShow] = useState('wait'), [find, setFind] = useState(''), [q, setQ] = useState(''), [after, setAfter] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const r = useApi<{ items: Person[]; next: string | null }>(`/admin/join/people?show=${show}${q ? `&q=${encodeURIComponent(q)}` : ''}${after ? `&after=${encodeURIComponent(after)}` : ''}`);
  const move = async (x: Person, to: 'open' | 'wait') => { const reason = (await ask(to === 'open' ? `Open the account of ${x.handle} without a payment? Why?` : `The fee went back. Should ${x.handle} pay again before going on? Why?`))?.trim(); if (!reason || reason.length < 5) return;
    setBusy(true); try { await api(`/admin/join/people/${encodeURIComponent(x.id)}`, { method: 'POST', body: { to, reason: reason.slice(0, 300) } }); setMsg('Saved successfully.'); r.reload(); changed(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const place = async (x: Person, ok: boolean) => { const reason = (await ask(ok ? `Is ${x.handle} really from ${x.place ?? 'there'}? How do you know?` : 'Why not? They read this.'))?.trim(); if (!reason || reason.length < 5) return;
    setBusy(true); try { await api(`/admin/join/people/${encodeURIComponent(x.id)}/place`, { method: 'POST', body: { ok, reason: reason.slice(0, 300) } }); setMsg('Saved successfully.'); r.reload(); changed(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <><div className="kpis">{([['wait', 'Waiting for payment'], ['paid', 'Opened by payment'], ['free', 'Free'], ['refunded', 'Money went back']] as const).map(([k, l]) => <Kpi key={k} label={l} value={String(counts[k] ?? 0)} />)}</div>
    <Card title="Accounts" extra={<div className="row wrap"><input aria-label="Find a person" placeholder="@ID" value={find} onChange={e => setFind(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { setAfter(''); setQ(find.trim()); } }} /><button className="btn sm ghost" onClick={() => { setAfter(''); setQ(find.trim()); }}>Find</button>
      <select aria-label="Which accounts" value={show} onChange={e => { setAfter(''); setShow(e.target.value); }}><option value="wait">Waiting</option><option value="refunded">Money went back</option><option value="place">Place has to be looked at</option><option value="all">All since it is on</option></select></div>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {r.error ? <p className="muted">{r.error}</p> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nobody here.</p> : <table className="tbl stack"><tbody>{r.data.items.map(x => <tr key={x.id}><td><b>{x.handle}</b><div className="small muted">{x.kind === 'second' ? 'another account' : 'first account'}{x.place ? ` · ${x.place}` : ''}</div></td>
        <td><Pill tone={x.state === 'open' ? 'mint' : x.state === 'wait' ? 'amber' : 'red'}>{x.state === 'open' ? 'open' : x.state === 'wait' ? 'waits' : 'stopped'}</Pill> <span className="small muted">{x.why ? WHY[x.why] ?? x.why : ''}</span></td><td className="small">{when(x.at)}{x.openAt ? <div className="muted">Opened {when(x.openAt)}</div> : null}</td>
        <td>{write && show === 'place' ? <div className="row"><button className="btn sm prism" disabled={busy} onClick={() => void place(x, true)}>The place is right</button><button className="btn sm ghost" disabled={busy} onClick={() => void place(x, false)}>Not right</button></div> : write && x.state === 'wait' ? <button className="btn sm ghost" disabled={busy} onClick={() => void move(x, 'open')}>Open without payment</button> : write && show === 'refunded' && x.state === 'open' ? <button className="btn sm ghost" disabled={busy} onClick={() => void move(x, 'wait')}>Ask to pay again</button> : null}</td></tr>)}</tbody></table>}
      {r.data?.next ? <button className="btn sm ghost" onClick={() => setAfter(r.data!.next!)}>Next</button> : null}{after ? <button className="btn sm ghost" onClick={() => setAfter('')}>Back to the first</button> : null}</Card></>;
}

type VW = { kind: string; name: string; for: string; included: string[] };
/** The words of each verification / opening amount, shown to people on one highlighted card (owner 19 Dec). Amounts stay where they are set. */
function VerifyWords({ write }: { write: boolean }) {
  const { Card } = KIT; const r = useApi<{ items: VW[] }>('/admin/verify-text'); const [edit, setEdit] = useState<Record<string, VW>>({}); const [msg, setMsg] = useState('');
  const save = async (k: string) => { const x = edit[k]; setMsg(''); try { await api('/admin/verify-text', { method: 'PUT', body: { kind: k, name: x.name, for: x.for, included: x.included } }); setMsg('Saved'); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Verification and opening amounts: the words people see"><p className="muted small">For each kind: the name, what it is for and what is included. People see them on one highlighted card next to the amount, and after paying with the date and receipt. Shown only where that payment is switched on.</p>
    {r.error ? <p className="muted">{r.error}</p> : !r.data ? <p className="muted">Loading…</p> : <table className="tbl stack"><thead><tr><th>Kind</th><th>What it is for</th><th>What is included (one per line)</th><th /></tr></thead><tbody>
      {r.data.items.map(x => { const e = edit[x.kind] ?? x; const set = (y: Partial<VW>) => setEdit(m => ({ ...m, [x.kind]: { ...e, ...y } }));
        return <tr key={x.kind}><td><input aria-label={`Name for ${x.kind}`} value={e.name} maxLength={60} disabled={!write} onChange={v => set({ name: v.target.value })} /></td>
          <td><textarea aria-label={`What ${e.name} is for`} value={e.for} maxLength={400} rows={3} disabled={!write} onChange={v => set({ for: v.target.value })} /></td>
          <td><textarea aria-label={`What ${e.name} includes`} value={e.included.join('\n')} rows={3} disabled={!write} onChange={v => set({ included: v.target.value.split('\n').slice(0, 10) })} /></td>
          <td>{write ? <button className="btn sm" disabled={!edit[x.kind]} onClick={() => void save(x.kind)}>Save</button> : null}</td></tr>; })}</tbody></table>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

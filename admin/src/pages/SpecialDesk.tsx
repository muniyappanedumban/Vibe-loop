/* Special accounts (backend/app/special_accounts.py; switch specialAccounts, OFF): one desk for brands, creators, ambassadors and special editions.
   A level is a name with benefits that staff choose; a person gets one from a day to a day. No money moves here. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { ask } from '../Ask';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Needs = { phone: boolean; email: boolean; papers: boolean };
type Level = { id?: string; name: string; about: string; kinds: string[]; tools: string[]; badge: boolean; contact: boolean; open: boolean; on: boolean; needs: Needs; terms: string; people?: number; fee?: '' | 'creator' | 'brand'; feeDays?: number; auto?: boolean };
type Levels = { items: Level[]; tools: string[]; kinds: string[]; on: boolean };
type Goal = { what: 'orders' | 'campaigns'; n: number };
type Edition = { id: string; userId: string; handle: string; name: string; number: string; levelName: string; kind: string; state: string; start: number; end: number; brands: string[]; products: string[]; missing: string[]; evidence: string[]; papersOk: boolean;
  phone: boolean; email: boolean; note: string; words: string; contact: string | null; contactId: string | null; goal: Goal | null; terms: string; yesAt: number | null; pausedUntil: number | null; paidUntil?: number | null; history: { what: string; by: string; at: number; why: string }[] };
type Month = { month: string; orders: number; amount: number; campaigns: number; goal: Goal | null; reached: boolean };
const KIND: Record<string, string> = { brand: 'Brand', creator: 'Creator', ambassador: 'Ambassador', partner: 'Business partner', customer: 'Customer', employee: 'Employee', family: 'Family', college: 'College' };
const STATE: Record<string, [string, string]> = { invited: ['waits for their answer', 'amber'], asked: ['asked for it', 'amber'], proof: ['something is missing', 'amber'], soon: ['starts soon', 'blue'], on: ['on', 'mint'], paused: ['paused', 'red'], ended: ['ended', 'grey'], refused: ['not accepted', 'grey'], no: ['said no', 'grey'], left: ['left', 'grey'] };
const SHOW: [string, string][] = [['asked', 'Asked for it'], ['invited', 'Invited'], ['proof', 'Something is missing'], ['on', 'On'], ['ending', 'Ends within 14 days'], ['soon', 'Starts soon'], ['paused', 'Paused'], ['over', 'Over'], ['all', 'All']];
export const dayMs = (d: string, last = false): number => Date.parse(`${d}T${last ? '23:59:59' : '00:00:00'}+05:30`);
export const toDay = (t: number): string => (t ? new Date(t + 19_800_000).toISOString().slice(0, 10) : '');
export const words = (s: string): string => { const w = s.replace(/_/g, ' '); return w.charAt(0).toUpperCase() + w.slice(1); };
export const listOf = (s: string): string[] => [...new Set(s.split(',').map(x => x.trim()).filter(Boolean))];
const date = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const why = async (q: string) => { const r = (await ask(q))?.trim(); return r && r.length >= 5 ? r.slice(0, 300) : null; };
const EMPTY: Level = { name: '', about: '', kinds: ['brand'], tools: [], badge: false, contact: false, open: false, on: false, needs: { phone: true, email: true, papers: false }, terms: '' };

export function SpecialDesk() {
  const lv = useApi<Levels>('/admin/special/levels'); const { Gate } = KIT;
  return <div className="grid"><p className="muted small">One place for brands, creators, ambassadors and special editions. Nothing starts before the person said yes and proved phone and e-mail. Better income shares and free ad money are not given here.</p> <SwitchHere k={'specialAccounts'} />
    <Gate rs={[lv]}>{() => <><People lv={lv.data!} changed={lv.reload} /><LevelsCard lv={lv.data!} reload={lv.reload} /></>}</Gate></div>;
}

function People({ lv, changed }: { lv: Levels; changed: () => void }) {
  const { Card } = KIT; const first = useUrgentFirst('special'); const [show, setShow] = useState('asked'), [find, setFind] = useState(''), [who, setWho] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const r = useApi<{ items: Edition[] }>(`/admin/special?show=${show}${who ? `&who=${encodeURIComponent(who)}` : ''}`); const on = lv.items.filter(l => l.on);
  const [f, setF] = useState({ who: '', level: '', kind: '', start: '', end: '', brands: '', contact: '', goalWhat: 'orders', goalN: '' }); const level = on.find(l => l.id === f.level);
  const run = async (fn: () => Promise<unknown>, done = 'Saved successfully.') => { if (busy) return false; setBusy(true); try { await fn(); setMsg(done); r.reload(); changed(); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const give = async () => { const reason = await why(`Why does ${f.who} get ${level?.name}? (kept in the audit log)`); if (!reason) return;
    if (await run(() => api('/admin/special', { method: 'POST', body: { who: f.who.trim(), level: f.level, kind: f.kind || level!.kinds[0], end: dayMs(f.end, true), ...(f.start ? { start: dayMs(f.start) } : {}), brands: listOf(f.brands), ...(f.contact.trim() ? { contact: f.contact.trim() } : {}), ...(Number(f.goalN) > 0 ? { goalWhat: f.goalWhat, goalN: Number(f.goalN) } : {}), reason } }), 'Invited. They answer in the app.')) { setF({ ...f, who: '', brands: '' }); setShow('invited'); } };
  return <>
    <Card title="Invite somebody">{msg ? <p className="small" role="status">{msg}</p> : null}
      {!on.length ? <p className="muted">Switch on a level below first.</p> : <><div className="row wrap">
        <label className="small">Person <input placeholder="@ID" value={f.who} onChange={e => setF({ ...f, who: e.target.value })} /></label>
        <label className="small">Level <select value={f.level} onChange={e => setF({ ...f, level: e.target.value, kind: '' })}><option value="">Choose</option>{on.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
        {level ? <label className="small">As <select value={f.kind || level.kinds[0]} onChange={e => setF({ ...f, kind: e.target.value })}>{level.kinds.map(k => <option key={k} value={k}>{KIND[k] ?? k}</option>)}</select></label> : null}
        <label className="small">First day <input type="date" value={f.start} onChange={e => setF({ ...f, start: e.target.value })} /></label>
        <label className="small">Last day <input type="date" value={f.end} onChange={e => setF({ ...f, end: e.target.value })} /></label></div>
      <div className="row wrap mt"><label className="small">Brands <input placeholder="Optional, with commas" value={f.brands} onChange={e => setF({ ...f, brands: e.target.value })} /></label>
        {level?.contact ? <label className="small">Contact person <input placeholder="Staff @ID" value={f.contact} onChange={e => setF({ ...f, contact: e.target.value })} /></label> : null}
        <label className="small">Goal each month <input type="number" min={0} placeholder="Optional" value={f.goalN} onChange={e => setF({ ...f, goalN: e.target.value })} /></label>
        <select aria-label="What the goal counts" value={f.goalWhat} onChange={e => setF({ ...f, goalWhat: e.target.value })}><option value="orders">paid orders</option><option value="campaigns">finished campaigns</option></select>
        <button className="btn sm prism" disabled={busy || !lv.on || f.who.trim().length < 2 || !level || !f.end} onClick={give}>Invite</button></div></>}
    </Card>
    <Card title="People" extra={<div className="row wrap"><input aria-label="Find a person" placeholder="@ID" value={find} onChange={e => setFind(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') setWho(find.trim()); }} /><button className="btn sm ghost" disabled={find.trim() === who} onClick={() => setWho(find.trim())}>Find</button>
      {who ? <button className="btn sm ghost" onClick={() => { setWho(''); setFind(''); }}>Everybody</button> : <select aria-label="Which people" value={show} onChange={e => setShow(e.target.value)}>{SHOW.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>}</div>}>
      {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nobody here.</p> : first(r.data.items, x => x.state === 'asked' && `${x.userId}:${x.id}`).map(x => <Person key={x.id} x={x} busy={busy} run={run} />)}
    </Card></>;
}

function Person({ x, busy, run }: { x: Edition; busy: boolean; run: (fn: () => Promise<unknown>, done?: string) => Promise<boolean> }) {
  const { Pill, CaseFile } = KIT; const [open, setOpen] = useState(false), [end, setEnd] = useState(toDay(x.end)), [days, setDays] = useState('7'), [brands, setBrands] = useState(x.brands.join(', ')), [products, setProducts] = useState(x.products.join(', ')), [contact, setContact] = useState(x.contactId ?? ''), [goal, setGoal] = useState<Goal>(x.goal ?? { what: 'orders', n: 0 });
  const [month, setMonth] = useState(''), [m, setM] = useState<Month | null>(null); const path = `/admin/special/${encodeURIComponent(x.userId)}/${encodeURIComponent(x.id)}`; const s = STATE[x.state] ?? [x.state, 'grey'];
  const act = async (what: string, body: object = {}) => { const reason = await why(`Why?${['refuse', 'suspend', 'end'].includes(what) ? ' The person reads this.' : ' (kept in the audit log)'}`); if (reason) await run(() => api(`${path}/${what}`, { method: 'POST', body: { ...body, reason } })); };
  const numbers = () => run(async () => setM(await api<Month>(`${path}/month${month ? `?month=${month}` : ''}`)), '');
  const runs = ['proof', 'soon', 'on', 'paused'].includes(x.state);
  return <div className="mt"><div className="row wrap"><b>{x.name}</b><span className="muted small">{x.handle} · {x.levelName} · {KIND[x.kind] ?? x.kind} · {x.number}</span><Pill tone={s[1]}>{s[0]}</Pill>{x.end ? <span className="small muted">{date(x.start)} to {date(x.end)}</span> : null}<button className="btn sm ghost" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close' : 'Open'}</button></div>
    {x.state === 'asked' ? <WorkLine q="special" id={`${x.userId}:${x.id}`} at={x.history.filter(h => h.what === 'asked').pop()?.at} label={x.name} /> : null}{x.words ? <p className="small">{x.words}</p> : null}
    {open ? <div className="grid"><p className="small">Phone {x.phone ? 'proved' : 'not proved'} · e-mail {x.email ? 'proved' : 'not proved'}{x.missing.includes('fee') ? ' · waits for the payment' : ''}{x.paidUntil ? ` · paid until ${date(x.paidUntil)}` : ''}{x.missing.includes('papers') ? ' · papers needed' : x.papersOk ? ' · papers accepted' : ''}{x.yesAt ? ` · said yes on ${date(x.yesAt)}` : ''}{x.pausedUntil ? ` · paused until ${date(x.pausedUntil)}` : ''}{x.note ? ` · ${x.note}` : ''}</p>
      {x.evidence.length ? <div className="row wrap">{x.evidence.map((f, i) => <CaseFile key={f} url={`/admin/case-files/special/${encodeURIComponent(x.userId)}/${encodeURIComponent(x.id)}/${f.slice(7)}`} label={`file ${i + 1}`} />)}{!x.papersOk && ['invited', 'asked', 'proof'].includes(x.state) ? <button className="btn sm prism" disabled={busy} onClick={() => act('papers')}>The papers are right</button> : null}</div> : null}
      <div className="row wrap">{x.state === 'asked' ? <><label className="small">Last day <input type="date" value={end} onChange={e => setEnd(e.target.value)} /></label><button className="btn sm prism" disabled={busy || !end} onClick={() => act('allow', { end: dayMs(end, true) })}>Allow</button><button className="btn sm ghost" disabled={busy} onClick={() => act('refuse')}>Refuse</button></> : null}
        {runs || x.state === 'ended' && x.yesAt ? <><label className="small">New last day <input type="date" value={end} onChange={e => setEnd(e.target.value)} /></label><button className="btn sm ghost" disabled={busy || !end || dayMs(end, true) <= x.end} onClick={() => act('renew', { end: dayMs(end, true) })}>Renew</button></> : null}
        {runs && x.state !== 'paused' ? <><label className="small">Days <input type="number" min={1} max={366} value={days} onChange={e => setDays(e.target.value)} /></label><button className="btn sm ghost" disabled={busy || !(Number(days) >= 1)} onClick={() => act('suspend', { days: Number(days) })}>Pause</button></> : null}
        {x.state === 'paused' ? <button className="btn sm ghost" disabled={busy} onClick={() => act('back')}>End the pause</button> : null}
        {runs || x.state === 'invited' ? <button className="btn sm danger" disabled={busy} onClick={() => act('end')}>End it</button> : null}</div>
      {runs || x.state === 'invited' ? <div className="row wrap"><label className="small">Brands <input value={brands} onChange={e => setBrands(e.target.value)} /></label><label className="small">Products <input placeholder="Product IDs; empty = all" value={products} onChange={e => setProducts(e.target.value)} /></label><label className="small">Contact person <input placeholder="Staff @ID" value={contact} onChange={e => setContact(e.target.value)} /></label>
        <label className="small">Goal each month <input type="number" min={0} value={goal.n} onChange={e => setGoal({ ...goal, n: Number(e.target.value) })} /></label><select aria-label="What the goal counts" value={goal.what} onChange={e => setGoal({ ...goal, what: e.target.value as Goal['what'] })}><option value="orders">paid orders</option><option value="campaigns">finished campaigns</option></select>
        <button className="btn sm ghost" disabled={busy} onClick={() => act('change', { brands: listOf(brands), products: listOf(products), contact: contact.trim(), goalWhat: goal.what, goalN: goal.n })}>Save</button></div> : null}
      {x.yesAt ? <div className="row wrap"><label className="small">Month <input type="month" value={month} onChange={e => setMonth(e.target.value)} /></label><button className="btn sm ghost" disabled={busy} onClick={numbers}>Show the numbers</button>
        {m ? <span className="small">{m.month}: {m.orders} paid orders, ₹{(m.amount / 100).toLocaleString('en-IN')}; {m.campaigns} finished campaigns{m.goal ? `; goal ${m.goal.n} ${m.goal.what === 'orders' ? 'orders' : 'campaigns'}, ${m.reached ? 'reached' : 'not reached'}` : ''}</span> : null}</div> : null}
      {x.terms ? <details><summary className="small">The agreement</summary><p className="small" style={{ whiteSpace: 'pre-wrap' }}>{x.terms}</p></details> : null}
      <details><summary className="small">What happened</summary><ul>{x.history.map((h, i) => <li key={i} className="small">{date(h.at)} · {h.what} · {h.by}{h.why ? ` · ${h.why}` : ''}</li>)}</ul></details></div> : null}
  </div>;
}

function LevelsCard({ lv, reload }: { lv: Levels; reload: () => void }) {
  const { Card, Pill } = KIT; const [draft, setDraft] = useState<Level[] | null>(null), [at, setAt] = useState<number | null>(null), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); const xs = draft ?? lv.items;
  const set = (i: number, p: Partial<Level>) => setDraft(xs.map((x, k) => (k === i ? { ...x, ...p } : x))); const flip = (of: string[], k: string) => (of.includes(k) ? of.filter(x => x !== k) : [...of, k]);
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); try { await fn(); setMsg('Saved successfully.'); setDraft(null); setAt(null); reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const save = async () => { const reason = await why('Why this change? (kept in the audit log)'); if (reason) run(() => api('/admin/special/levels', { method: 'PUT', body: { items: xs.map(({ people: _, ...x }) => x), reason } })); };
  const starter = async () => { const reason = await why('Add the seven starter names? They come switched off and without benefits. Why?'); if (reason) run(() => api('/admin/special/levels/starter', { method: 'POST', body: { reason } })); };
  const e = at === null ? null : xs[at];
  return <Card title="Levels" extra={<div className="row wrap"><button className="btn sm ghost" disabled={busy || !!draft} onClick={starter}>Add the seven starter names</button><button className="btn sm ghost" onClick={() => { setDraft([...xs, { ...EMPTY }]); setAt(xs.length); }}>New level</button></div>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}{!xs.length ? <p className="muted">No levels yet.</p> : <table className="tbl stack"><tbody>{xs.map((l, i) => <tr key={l.id ?? `new${i}`}><td><b>{l.name || 'New level'}</b><div className="small muted">{l.kinds.map(k => KIND[k] ?? k).join(', ')}</div></td>
      <td className="small">{[...l.tools.map(words), l.badge && 'Badge', l.contact && 'Contact person'].filter(Boolean).join(' · ') || 'No benefits'}</td><td className="small">{l.people === 1 ? '1 person' : `${l.people ?? 0} people`}</td><td><Pill tone={l.on ? 'mint' : 'grey'}>{l.on ? 'on' : 'off'}</Pill>{l.open ? <Pill tone="blue">open to ask</Pill> : null}</td><td><button className="btn sm ghost" onClick={() => setAt(at === i ? null : i)}>{at === i ? 'Close' : 'Change'}</button></td></tr>)}</tbody></table>}
    {e && at !== null ? <div className="mt"><div className="row wrap"><label className="small">Name <input maxLength={40} value={e.name} onChange={v => set(at, { name: v.target.value })} /></label><label className="small">One line about it <input maxLength={300} value={e.about} onChange={v => set(at, { about: v.target.value })} /></label></div>
      <p className="small"><b>For</b></p><div className="row wrap">{lv.kinds.map(k => <label key={k} className="small"><input type="checkbox" checked={e.kinds.includes(k)} onChange={() => set(at, { kinds: flip(e.kinds, k) })} /> {KIND[k] ?? k}</label>)}</div>
      <p className="small"><b>What it gives</b></p><div className="row wrap">{lv.tools.map(k => <label key={k} className="small"><input type="checkbox" checked={e.tools.includes(k)} onChange={() => set(at, { tools: flip(e.tools, k) })} /> {words(k)}</label>)}
        <label className="small"><input type="checkbox" checked={e.badge} onChange={() => set(at, { badge: !e.badge })} /> A badge with this name</label><label className="small"><input type="checkbox" checked={e.contact} onChange={() => set(at, { contact: !e.contact })} /> A contact person</label></div>
      <p className="small"><b>Needed before it starts</b></p><div className="row wrap">{([['phone', 'Phone by code'], ['email', 'E-mail by code'], ['papers', 'Papers that staff look at']] as const).map(([k, l]) => <label key={k} className="small"><input type="checkbox" checked={e.needs[k]} onChange={() => set(at, { needs: { ...e.needs, [k]: !e.needs[k] } })} /> {l}</label>)}</div>
      <p className="small"><b>What it costs</b></p><div className="row wrap"><select aria-label="What it costs" value={e.fee ?? ''} onChange={v => set(at, { fee: v.target.value as Level['fee'], auto: false })}><option value="">Free</option><option value="creator">The price “Creator edition”</option><option value="brand">The price “Brand edition”</option></select>
        {e.fee ? <label className="small">for each <input type="number" min={1} max={366} value={e.feeDays ?? 30} onChange={v => set(at, { feeDays: Math.min(366, Math.max(1, Number(v.target.value) || 1)) })} /> days</label> : null}
        {e.fee === 'creator' && !e.needs.papers && e.kinds.length === 1 && e.kinds[0] === 'creator' ? <label className="small"><input type="checkbox" checked={!!e.auto} onChange={() => set(at, { auto: !e.auto })} /> Opens when it is paid, without a staff yes</label> : null}<a className="btn sm ghost" href="#/joinfees">The amounts</a></div>
      {e.fee ? <p className="small muted">Staff say yes first, then the person pays. It doesn’t renew by itself. While the switch or the amount is missing it is free.</p> : null}
      <label className="small">What the person agrees to<textarea rows={5} maxLength={8000} value={e.terms} onChange={v => set(at, { terms: v.target.value })} /></label>
      <div className="row wrap"><label className="small"><input type="checkbox" checked={e.on} onChange={() => set(at, { on: !e.on })} /> On</label><label className="small"><input type="checkbox" checked={e.open} onChange={() => set(at, { open: !e.open })} /> People may ask for it themselves</label>{!e.people ? <button className="btn sm ghost" onClick={() => { setDraft(xs.filter((_, k) => k !== at)); setAt(null); }}>Take it out</button> : null}</div>
      <p className="small muted">A change of benefits counts at once for everybody who has this level. Needs and the agreement stay as they were for people who already have it.</p></div> : null}
    {draft ? <div className="row mt"><button className="btn sm prism" disabled={busy || xs.some(x => x.name.trim().length < 2 || !x.kinds.length)} onClick={save}>Save the levels</button><button className="btn sm ghost" onClick={() => { setDraft(null); setAt(null); }}>Undo</button></div> : null}
  </Card>;
}

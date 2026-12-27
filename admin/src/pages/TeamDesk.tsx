/* Our team (backend/app/employees.py; switch employees, OFF): who works for which of our brands, their shifts, leave, expenses and, for finance only, what was paid outside LoopVib.
   Nothing but the question is kept before the person says yes. No salary is paid here. No ranking of people, on purpose. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { ask, sure } from '../Ask';
import { toPaise } from '../enterpriseDesk';
import { rupees, todayIST } from '../financeHome';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { SavedFilterBar } from './SavedFilterBar';
import { FromFile } from './FromFile';

export type Rec = { id: string; kind: string; day: string; state: string; what?: string; start?: string; end?: string; until?: string; halfDay?: boolean; amount?: number; bill?: boolean; answer?: string; report?: string; in?: number; out?: number; basic?: number; extra?: number; less?: number; total?: number; at: number };
type Person = { id: string; userId: string; name: string; handle: string; brand: string; brandName: string; job: string; state: string; number?: string | null; department?: string; branch?: string; place?: string; managerId?: string | null; joined?: string };
type Team = { brands: Record<string, string>; words: string; counts: Record<string, number>; waiting: number; items: Person[]; next: number | null };
type Run = (fn: () => Promise<unknown>, done?: string) => Promise<boolean>;
const STATE: Record<string, [string, string]> = { invited: ['waits for their answer', 'amber'], working: ['works here', 'mint'], paused: ['paused', 'red'], left: ['left', 'grey'], taken_back: ['took their yes back', 'grey'] };
const REC: Record<string, string> = { open: 'open', done: 'done', yes: 'yes', no: 'no' };
const clock = (t?: number) => (t ? new Date(t).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' }) : '');
/** One record in plain words. */
export function says(r: Rec): string {
  if (r.kind === 'day') return `Came ${clock(r.in)}${r.out ? `, went ${clock(r.out)}` : ''}`;
  if (r.kind === 'shift') return `Shift ${r.start} to ${r.end}: ${r.what ?? ''}`;
  if (r.kind === 'leave') return `Leave${r.halfDay ? ' (half a day)' : ''}${r.until && r.until !== r.day ? ` until ${r.until}` : ''}: ${r.what ?? ''}`;
  if (r.kind === 'expense') return `Expense ${rupees(r.amount ?? 0)}: ${r.what ?? ''}`;
  return `${r.kind === 'task' ? 'Task' : 'Note'}: ${r.what ?? ''}${r.report ? ` (they say: ${r.report})` : ''}`;
}
const why = async (q: string) => { const r = (await ask(q))?.trim(); return r && r.length >= 3 ? r.slice(0, 300) : null; };

export function TeamDesk() {
  const p = useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? [];
  return <div className="grid"><p className="muted small">No salary is paid here. Nothing is kept about a person before they say yes in the app, and they can take the yes back at any time.</p>
    {p.includes('staff_people.read') ? <People write={p.includes('staff_people.write')} /> : null}
    {p.includes('finance.write') ? <Pay /> : null}</div>;
}

function useRun(after: () => void): [Run, boolean, string] {
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  return [async (fn, done = 'Saved successfully.') => { if (busy) return false; setBusy(true); try { await fn(); setMsg(done); after(); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } }, busy, msg];
}

function People({ write }: { write: boolean }) {
  const { Card, Gate } = KIT; const first = useUrgentFirst('team'); const asked = new URLSearchParams(location.hash.split('?')[1] ?? '').get('q') ?? '';      /* one person, from the search bar */
  const [brand, setBrand] = useState(''), [state, setState] = useState(''), [find, setFind] = useState(asked), [q, setQ] = useState(asked), [after, setAfter] = useState(0);
  const r = useApi<Team>(`/admin/team?after=${after}${brand ? `&brand=${brand}` : ''}${state ? `&state=${state}` : ''}${q ? `&q=${encodeURIComponent(q)}` : ''}`); const a = useApi<{ items: (Rec & { person: Person; mine: boolean })[] }>('/admin/team-asks');
  const [run, busy, msg] = useRun(() => { r.reload(); a.reload(); }); const [f, setF] = useState({ handle: '', brand: 'loopvib', job: '' });
  const decide = async (id: string, yes: boolean, money: boolean) => { const reason = yes ? '' : await why('Why not? The person reads this.'); if (reason !== null) await run(() => api(`/admin/team/records/${id}/decide`, { method: 'POST', body: { yes, reason } }), !yes ? 'Answered' : money ? 'Agreed. No money was sent.' : 'Agreed'); };
  return <Gate rs={[r]}>{() => { const d = r.data!; const brandOf = (x: string) => Object.entries(d.brands).find(([k, n]) => [k, n.toLowerCase()].includes(x.trim().toLowerCase()))?.[0]; const sum = (s: string) => Object.entries(d.counts).filter(([k]) => k.endsWith(`.${s}`) && (!brand || k.startsWith(`${brand}.`))).reduce((n, [, v]) => n + v, 0);
    return <>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {write ? <Card title="Ask somebody to join"><div className="row wrap">
        <label className="small">Person <input placeholder="@ID" value={f.handle} onChange={e => setF({ ...f, handle: e.target.value })} /></label>
        <label className="small">Brand <select value={f.brand} onChange={e => setF({ ...f, brand: e.target.value })}>{Object.entries(d.brands).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
        <label className="small">Job <input maxLength={80} value={f.job} onChange={e => setF({ ...f, job: e.target.value })} /></label>
        <button className="btn sm prism" disabled={busy || f.handle.trim().length < 2 || f.job.trim().length < 2} onClick={async () => { if (await run(() => api('/admin/team/invite', { method: 'POST', body: { handle: f.handle.trim(), brand: f.brand, job: f.job.trim() } }), 'Asked. They answer in the app.')) setF({ ...f, handle: '', job: '' }); }}>Ask them</button></div>
        <FromFile what="people" verb="Ask" cols={[{ key: 'handle', name: 'Person', must: true, like: '@ravi' }, { key: 'brand', name: 'Brand', must: true, like: Object.values(d.brands)[0] ?? 'LoopVib', bad: v => (brandOf(v) ? null : `Brand is one of: ${Object.values(d.brands).join(', ')}`) }, { key: 'job', name: 'Job', must: true, like: 'Support', bad: v => (v.length < 2 || v.length > 80 ? 'Job has 2 to 80 letters' : null) }]}
          one={v => `${v.handle.replace(/^@/, '')} ${brandOf(v.brand)}`} name={v => `${v.handle}, ${v.job}, ${v.brand}`} note="Each person is asked in the app and says yes or no themselves. No account is made here." send={v => api('/admin/team/invite', { method: 'POST', body: { handle: v.handle, brand: brandOf(v.brand), job: v.job } })} done={r.reload} />
        <details className="mt"><summary className="small">What they read before they say yes</summary><p className="small">{d.words}</p></details></Card> : null}
      <Card title={`Leave and expenses that wait (${d.waiting})`}>{a.error ? <Off r={a} /> : !a.data ? <p className="muted">Loading…</p> : !a.data.items.length ? <p className="muted">Nothing waits.</p> : first(a.data.items, x => x.id).map(x => <div key={x.id} className="mt"><b>{x.person.name}</b> <span className="muted small">{x.person.handle} · {x.person.brandName} · {x.day}</span><p className="small">{says(x)}</p><WorkLine q="team" id={x.id} at={x.at} label={`what ${x.person.name} asked`} />
        <div className="row wrap">{write && x.bill ? <KIT.CaseFile url={`/admin/team/records/${x.id}/bill`} label="bill" /> : null}{x.mine ? <span className="muted small">This is yours: somebody else answers.</span> : write ? <><button className="btn sm prism" disabled={busy} onClick={() => decide(x.id, true, x.kind === 'expense')}>Yes</button><button className="btn sm ghost" disabled={busy} onClick={() => decide(x.id, false, false)}>No</button></> : null}</div></div>)}</Card>
      <Card title="People" extra={<div className="row wrap"><input aria-label="Find a person" placeholder="Name, @ID or number" value={find} onChange={e => setFind(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { setAfter(0); setQ(find.trim()); } }} /><button className="btn sm ghost" disabled={find.trim() === q} onClick={() => { setAfter(0); setQ(find.trim()); }}>Find</button>
        <select aria-label="Brand" value={brand} onChange={e => { setAfter(0); setBrand(e.target.value); }}><option value="">All brands</option>{Object.entries(d.brands).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
        <select aria-label="State" value={state} onChange={e => { setAfter(0); setState(e.target.value); }}><option value="">All</option>{Object.entries(STATE).map(([k, [n]]) => <option key={k} value={k}>{n}</option>)}</select></div>}>
        <SavedFilterBar table="team" f={{ brand: [brand, setBrand], state: [state, setState] }} then={() => setAfter(0)} />
        <p className="muted small">{sum('working')} work here · {sum('invited')} asked · {sum('paused')} paused · {sum('left')} left</p>
        {!d.items.length ? <p className="muted">Nobody here.</p> : d.items.map(x => <One key={x.id} x={x} all={d.items} write={write} busy={busy} run={run} />)}
        <div className="row mt">{after ? <button className="btn sm ghost" onClick={() => setAfter(Math.max(0, after - 50))}>Back</button> : null}{d.next !== null ? <button className="btn sm ghost" onClick={() => setAfter(d.next!)}>More</button> : null}</div></Card></>; }}</Gate>;
}

function One({ x, all, write, busy, run }: { x: Person; all: Person[]; write: boolean; busy: boolean; run: Run }) {
  const { Pill } = KIT; const [open, setOpen] = useState(false); const [rights, setRights] = useState(false); const s = STATE[x.state] ?? [x.state, 'grey'];
  return <div className="mt"><div className="row wrap"><b>{x.name}</b><span className="muted small">{x.handle} · {x.brandName} · {x.job}{x.number ? ` · ${x.number}` : ''}</span><Pill tone={s[1]}>{s[0]}</Pill>
    {['working', 'paused', 'left'].includes(x.state) ? <button className="btn sm ghost" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close' : 'Open'}</button> : null}</div>
    {rights ? <p className="errbox" role="alert">Their admin rights are still on. <a href="#/roles">Open Roles and permissions</a></p> : null}
    {open ? <Detail x={x} all={all} write={write} busy={busy} run={run} onRights={() => setRights(true)} /> : null}</div>;
}

function Detail({ x, all, write, busy, run, onRights }: { x: Person; all: Person[]; write: boolean; busy: boolean; run: Run; onRights: () => void }) {
  const r = useApi<Person & { records: Rec[]; hasContact: boolean }>(`/admin/team/${x.id}`); const path = `/admin/team/${x.id}`; const here = x.state === 'working' || x.state === 'paused';
  const was = { job: x.job, number: x.number ?? '', department: x.department ?? '', branch: x.branch ?? '', place: x.place ?? '', joined: x.joined ?? '', managerId: x.managerId ?? '' }; const [f, setF] = useState(was);
  const [n, setN] = useState({ kind: 'shift', day: todayIST(), what: '', start: '09:00', end: '18:00' }); const [contact, setContact] = useState<{ name: string; phone: string; how: string } | null>(null);
  const changed = Object.fromEntries(Object.entries(f).filter(([k, v]) => v !== was[k as keyof typeof was])); const bosses = all.filter(p => p.brand === x.brand && p.state === 'working' && p.id !== x.id);
  const put = async (body: object) => { const reason = await why('Why? (kept in the audit log)'); if (reason) await run(() => api(path, { method: 'PUT', body: { ...body, reason } })); };
  const left = async () => { const reason = await why(`Is this the last day of ${x.name}? Say why. (kept in the audit log)`); if (reason) await run(async () => { const a = await api<{ stillHasAdminRights: boolean }>(`${path}/left`, { method: 'POST', body: { reason } }); if (a.stillHasAdminRights) onRights(); }, 'Written down'); };
  const see = async () => { const reason = await why('Why do you open the emergency contact? The person reads this.'); if (reason) await run(async () => setContact(await api(`${path}/contact`, { method: 'POST', body: { reason } })), ''); };
  const box = (k: keyof typeof was, label: string, type = 'text') => <label className="small">{label} <input type={type} maxLength={type === 'text' ? 80 : undefined} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>;
  return <div className="grid">{here && write ? <>
    <div className="row wrap">{box('job', 'Job')}{box('number', 'Number')}{box('department', 'Department')}{box('branch', 'Branch')}{box('place', 'Place of work')}{box('joined', 'Joined on', 'date')}
      <label className="small">Manager <select value={f.managerId} onChange={e => setF({ ...f, managerId: e.target.value })}><option value="">Nobody</option>{f.managerId && !bosses.some(b => b.id === f.managerId) ? <option value={f.managerId}>The manager now</option> : null}{bosses.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
      <button className="btn sm ghost" disabled={busy || !Object.keys(changed).length || f.job.trim().length < 2} onClick={() => put(changed)}>Save</button></div>
    <div className="row wrap"><button className="btn sm ghost" disabled={busy} onClick={() => put({ state: x.state === 'working' ? 'paused' : 'working' })}>{x.state === 'working' ? 'Pause' : 'Works again'}</button>
      {r.data?.hasContact && !contact ? <button className="btn sm ghost" disabled={busy} onClick={see}>Emergency contact</button> : null}<button className="btn sm danger" disabled={busy} onClick={left}>Last day</button></div>
    {contact ? <p className="small">{contact.name}{contact.how ? ` (${contact.how})` : ''}: {contact.phone}</p> : null}
    {x.state === 'working' ? <div className="row wrap"><select aria-label="What to add" value={n.kind} onChange={e => setN({ ...n, kind: e.target.value })}><option value="shift">Shift</option><option value="task">Task</option><option value="note">Note</option></select>
      <input type="date" aria-label="Day" value={n.day} onChange={e => setN({ ...n, day: e.target.value })} />{n.kind === 'shift' ? <><input type="time" aria-label="From" value={n.start} onChange={e => setN({ ...n, start: e.target.value })} /><input type="time" aria-label="To" value={n.end} onChange={e => setN({ ...n, end: e.target.value })} /></> : null}
      <input aria-label="What" placeholder="What" maxLength={500} value={n.what} onChange={e => setN({ ...n, what: e.target.value })} />
      <button className="btn sm ghost" disabled={busy || !n.day || n.what.trim().length < 2} onClick={async () => { if (await run(() => api(`${path}/records`, { method: 'POST', body: { kind: n.kind, day: n.day, what: n.what.trim(), ...(n.kind === 'shift' ? { start: n.start, end: n.end } : {}) } }), 'Added. The person reads it.')) { setN({ ...n, what: '' }); r.reload(); } }}>Add</button></div> : null}</> : null}
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.records.length ? <p className="muted small">No records yet.</p> : <table><thead><tr><th>Day</th><th>What</th><th>State</th></tr></thead><tbody>{r.data.records.map(k => <tr key={k.id}><td>{k.day}</td><td>{says(k)}{k.answer ? <div className="muted small">{k.answer}</div> : null}</td><td>{REC[k.state] ?? k.state}</td></tr>)}</tbody></table>}</div>;
}

type PayList = { month: string; noMoney: string; items: (Rec & { name: string; number: string | null; brand: string; employeeId: string })[]; sums: Record<string, { pay: number; expense: number; people: number }> };
function Pay() {
  const { Card } = KIT; const [month, setMonth] = useState(todayIST().slice(0, 7)), [see, setSee] = useState(''); const r = useApi<PayList>(see ? `/admin/team-pay?month=${see}` : null); const t = useApi<Team>('/admin/team?state=working');
  const [run, busy, msg] = useRun(() => { if (see) r.reload(); }); const [f, setF] = useState({ id: '', basic: '', extra: '', less: '', words: '' }); const num = (s: string) => (s.trim() ? toPaise(s) : 0); const b = f.basic.trim() ? toPaise(f.basic) : null, e = num(f.extra), l = num(f.less); const ok = !!f.id && b !== null && e !== null && l !== null && l <= b + e;
  const save = async () => { const who = t.data?.items.find(x => x.id === f.id)?.name; if (!await sure(`Write down ${rupees(b! + e! - l!)} for ${who}, ${month}? No money is sent. A month that is there already is replaced.`)) return; const reason = await why('Why? (kept in the audit log, without the amounts)'); if (!reason) return;
    if (await run(() => api(`/admin/team/${f.id}/pay`, { method: 'POST', body: { month, basic: b, extra: e, less: l, words: f.words.trim(), reason } }), 'Written down. No money was sent.')) { setF({ id: '', basic: '', extra: '', less: '', words: '' }); if (see === month) r.reload(); else setSee(month); } };
  const name = (k: string) => t.data?.brands[k] ?? k;
  return <Card title="Pay records (finance only)"><p className="small"><b>No salary is paid here.</b> Write down what was paid outside LoopVib. Opening a month is kept in the audit log.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    <div className="row wrap"><label className="small">Month <input type="month" max={todayIST().slice(0, 7)} value={month} onChange={x => setMonth(x.target.value)} /></label><button className="btn sm ghost" disabled={!month} onClick={() => setSee(month)}>Open the month</button></div>
    {t.data ? <div className="row wrap mt"><label className="small">Person <select value={f.id} onChange={x => setF({ ...f, id: x.target.value })}><option value="">Choose</option>{t.data.items.map(x => <option key={x.id} value={x.id}>{x.name} ({x.brandName})</option>)}</select></label>
      <label className="small">Basic pay, ₹ <input inputMode="decimal" value={f.basic} onChange={x => setF({ ...f, basic: x.target.value })} /></label><label className="small">Extra, ₹ <input inputMode="decimal" value={f.extra} onChange={x => setF({ ...f, extra: x.target.value })} /></label><label className="small">Taken off, ₹ <input inputMode="decimal" value={f.less} onChange={x => setF({ ...f, less: x.target.value })} /></label>
      <label className="small">Words <input maxLength={300} value={f.words} onChange={x => setF({ ...f, words: x.target.value })} /></label><button className="btn sm prism" disabled={busy || !ok || !month} onClick={save}>Write it down</button></div> : t.error ? <p className="muted small">To write a record you also need the right to see the team.</p> : null}
    {!see ? null : r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nothing is written for this month.</p> : <><table><thead><tr><th>Person</th><th>Brand</th><th>What</th><th className="r">Amount</th></tr></thead><tbody>
      {r.data.items.map(x => <tr key={x.id}><td>{x.name}{x.number ? <div className="muted small">{x.number}</div> : null}</td><td>{name(x.brand)}</td><td>{x.kind === 'pay' ? `Pay${x.extra ? `, extra ${rupees(x.extra)}` : ''}${x.less ? `, taken off ${rupees(x.less)}` : ''}` : 'Agreed expense'}{x.what ? <div className="muted small">{x.what}</div> : null}</td><td className="r num">{rupees(x.kind === 'pay' ? x.total ?? 0 : x.amount ?? 0)}</td></tr>)}
      {Object.entries(r.data.sums).map(([k, v]) => <tr key={k}><td colSpan={3}><b>{name(k)}</b>, {v.people} {v.people === 1 ? 'person' : 'people'}: pay {rupees(v.pay)}, expenses {rupees(v.expense)}</td><td className="r num"><b>{rupees(v.pay + v.expense)}</b></td></tr>)}</tbody></table></>}</Card>;
}

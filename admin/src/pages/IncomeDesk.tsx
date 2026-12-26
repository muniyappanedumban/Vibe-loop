/* Creators' income (owner 16 Dec, module 33): what is still missing, limits, budgets, amounts with versions, views that need a look, one person, the month and the report.
   Each part has its own right, so a person sees only their parts. Every change of an amount, a limit, a budget or a month waits for a second person with the same right. Data: routes_income.py. */
import { PersonBox } from './PersonBox';
import { useState, type ReactNode } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { KINDS, WHO, whoWords, type Choices, amountWords, dayMs, hundredths, indiaMonth, missing, optional, rupees } from '../incomeDesk';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { dueFromDay } from '../workMeta';
import { GroupPick, useGroupWords } from './GroupPick';

type Rules = { dayMax: number | null; monthMax: number | null; first: 'ads' | 'views'; pay: 'views' | 'minutes'; countedTo?: string; sources: { key: string; name: string; switch: string }[] };
type Budget = { name: string; title: string; source: string; total: number; spent: number; from: number | null; to: number | null };
type Rates_ = { items: Rate[]; choices?: Choices };
type Rate = { id: string; source: string; who: string; whoId: string; kind: string; category: string; amount: number; from: number; to: number | null; version: number; reason: string; by: string; approvedBy: string; state: 'now' | 'coming' | 'ended' };
type Ev = { person: string; handle: string | null; source: string; day: string; ref: string; kind: string; words: string; units: number; amount: number };
type Month = { month: string; over: boolean; closed: boolean; total: number; fee: number; people: number; estimated: number; held: number; items: { person: string; handle: string; source: string; units: number; gross: number; fee: number; net: number }[] };
type Person = { handle: string; whyNot: Record<string, string>; yes: Record<string, { on?: boolean }>; sources: ({ key: string; name: string } & Sums)[]; total: Sums; views: { all: number; counted: number; leftOut: { words: string; count: number }[] } | null; limits: { dayMax: number | null; monthMax: number | null; today: number; month: number }; onHold: boolean };
type Sums = { estimated: number; held: number; waiting: number; approved: number; available: number; paid: number };
type Report = { items: { source: string; name: string; units: number; estimated: number; held: number; waiting: number; booked: number }[]; leftOut: { words: string; count: number }[]; owe: { estimated: number; held: number; waiting: number; inTheBooks: number; total: number }; same: { ok: boolean; rows: string[] } };
const when = (ms: number | null) => (ms ? new Date(ms).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' }) : '—');
const name = (list: [string, string][], k: string) => list.find(x => x[0] === k)?.[1] ?? k;

/** Sends once, says what came of it ("Sent for approval" is the usual answer) and loads again. */
function useSend(after: () => void) {
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null);
  const send = async (path: string, method: string, body: unknown) => { if (busy) return false; setBusy(true); setMsg(null); try { await api(path, { method, body }); setMsg('Saved successfully.'); after(); return true; } catch (e) { const x = e as Error; setMsg(x.message); if (x.name === 'ApprovalPending') { after(); return true; } return false; } finally { setBusy(false); } };
  return { busy, msg, send, setMsg };
}
const Say = ({ msg }: { msg: string | null }) => (msg ? <p className="small" role="status">{msg}</p> : null);
function Part<T>({ q, title, children }: { q: { data: T | null; error: string | null; reload: () => void }; title: string; children: (d: T) => ReactNode }) {
  const { Card } = KIT; return <Card title={title}>{q.error ? <><Off r={q} /><button className="btn sm" onClick={q.reload}>Try again</button></> : !q.data ? <p className="muted small" role="status">Loading…</p> : children(q.data)}</Card>;
}
const Text = ({ label, value, set, width, ...p }: { label: string; value: string; set: (s: string) => void; width?: number } & Omit<React.InputHTMLAttributes<HTMLInputElement>, 'value' | 'width'>) => <label><span className="small">{label}</span><input {...p} style={width ? { width } : undefined} value={value} onChange={e => set(e.target.value)} /></label>;
const Pick = ({ label, value, set, options }: { label: string; value: string; set: (s: string) => void; options: [string, string][] }) => <label><span className="small">{label}</span><select value={value} onChange={e => set(e.target.value)}>{options.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>;

function Limits({ rules, rates, budgets }: { rules: { data: Rules | null; error: string | null; reload: () => void }; rates: Rate[] | null; budgets: Budget[] }) {
  const { Pill } = KIT; const s = useSend(rules.reload); const [f, setF] = useState<{ day: string; month: string; first: string; pay: string } | null>(null); const [reason, setReason] = useState('');
  return <Part q={rules} title="Limits and what counts">{r => {
    const v = f ?? { day: r.dayMax ? String(r.dayMax / 100) : '', month: r.monthMax ? String(r.monthMax / 100) : '', first: r.first, pay: r.pay }; const d = optional(v.day), m = optional(v.month); const gaps = rates ? missing(r, rates, budgets) : []; const bad = d === undefined || m === undefined || (d && m ? d > m : false);
    return <>{gaps.length ? <ul className="small" role="note">{gaps.map(x => <li key={x}>{x}</li>)}</ul> : null}<p className="small muted">Views are counted up to {r.countedTo ?? 'no day yet'}. Each way to earn has its own switch:</p><SwitchHere k={r.sources.map(x => x.switch)} />
      <div className="grid2"><Text label="Most for one person in a day, rupees" inputMode="decimal" value={v.day} set={day => setF({ ...v, day })} /><Text label="Most for one person in a month, rupees" inputMode="decimal" value={v.month} set={month => setF({ ...v, month })} />
        <Pick label="Pay by" value={v.pay} set={pay => setF({ ...v, pay })} options={[['views', 'Views'], ['minutes', 'Minutes watched']]} /><Pick label="A view with an ad after it earns" value={v.first} set={first => setF({ ...v, first })} options={[['ads', 'As a share of the ad'], ['views', 'As a view']]} /></div>
      <Text label="Reason (kept in the history)" value={reason} set={setReason} />{bad ? <p className="small" role="alert">Type amounts like 250 or 250.50; a day can’t be more than a month.</p> : null}
      <div className="row"><button className="btn sm prism" disabled={s.busy || bad || reason.trim().length < 5} onClick={async () => { if (await s.send('/admin/income/rules', 'PUT', { dayMax: d, monthMax: m, first: v.first, pay: v.pay, reason })) { setReason(''); setF(null); } }}>Send for approval</button><Pill tone="gray">second person</Pill></div><Say msg={s.msg} /></>;
  }}</Part>;
}

function Budgets({ q, sources }: { q: { data: { items: Budget[] } | null; error: string | null; reload: () => void }; sources: Rules['sources'] }) {
  const { Bar } = KIT; const s = useSend(q.reload); const none = { name: '', title: '', source: 'views', total: '', from: '', to: '', reason: '' }; const [f, setF] = useState(none); const total = hundredths(f.total); const id = f.name.trim() || f.source;
  return <Part q={q} title="Budgets">{r => <>{!r.items.length ? <p className="small muted">No budget yet. When one is used up, earning stops.</p> : r.items.map(b => <div key={b.name} className="frow"><div className="grow"><b>{b.title}</b> <span className="small muted">{b.name}</span><div className="small">{rupees(b.spent)} of {rupees(b.total)}{b.from || b.to ? ` · ${when(b.from)} to ${when(b.to)}` : ''}</div><Bar v={b.spent} max={b.total} /></div>
      <button className="btn sm" onClick={() => setF({ ...none, name: b.name, title: b.title, source: b.source, total: String(b.total / 100) })}>Change</button></div>)}
    <div className="grid2"><Pick label="For" value={f.source} set={source => setF({ ...f, source })} options={sources.map(x => [x.key, x.name])} /><Text label="Short name (only for a campaign)" value={f.name} set={n => setF({ ...f, name: n })} maxLength={40} /><Text label="Title" value={f.title} set={title => setF({ ...f, title })} maxLength={80} /><Text label="Total, rupees" inputMode="decimal" value={f.total} set={x => setF({ ...f, total: x })} />
      <Text label="From (optional)" type="date" value={f.from} set={from => setF({ ...f, from })} /><Text label="Until, not included (optional)" type="date" value={f.to} set={to => setF({ ...f, to })} /></div><Text label="Reason" value={f.reason} set={reason => setF({ ...f, reason })} />
    <button className="btn sm prism" disabled={s.busy || !total || f.title.trim().length < 2 || f.reason.trim().length < 5} onClick={async () => { if (await s.send('/admin/income/budgets', 'PUT', { name: id, title: f.title, source: f.source, total, from: dayMs(f.from), to: dayMs(f.to), reason: f.reason })) setF(none); }}>Send for approval</button><Say msg={s.msg} /></>}</Part>;
}

function Rates({ q, sources }: { q: { data: Rates_ | null; error: string | null; reload: () => void }; sources: Rules['sources'] }) {
  const { Pill } = KIT; const s = useSend(q.reload); const inWords = useGroupWords((q.data?.items ?? []).filter(x => x.who === 'group').map(x => x.whoId)); const none = { source: 'views', who: 'everyone', whoId: '', kind: 'any', category: '', amount: '', from: '', reason: '' }; const [f, setF] = useState(none), [old, setOld] = useState(false), [end, setEnd] = useState<string | null>(null), [why, setWhy] = useState(''); const amount = hundredths(f.amount);
  return <Part q={q} title="Amounts">{r => <><p className="small muted">The closest one counts: a campaign, a person, a level, a plan, a state, then everyone. An amount never begins in the past; for views it begins with the next day in India.</p>
    {r.items.filter(x => old || x.state !== 'ended').map(x => <div key={x.id} className="frow"><div className="grow"><b>{sources.find(y => y.key === x.source)?.name ?? x.source}: {amountWords(x.source, x.amount)}</b> <Pill tone={x.state === 'now' ? 'violet' : 'gray'}>{x.state === 'now' ? 'now' : x.state === 'coming' ? 'coming' : 'ended'}</Pill>
      <div className="small">{name(WHO, x.who)} {x.who === 'group' ? inWords(x.whoId) : whoWords(x.who, x.whoId, r.choices)} · {name(KINDS, x.kind)}{x.category ? ` · ${x.category}` : ''} · version {x.version} · {when(x.from)}{x.to ? ` to ${when(x.to)}` : ''}</div><div className="small muted">{x.reason} · asked by {x.by}, agreed by {x.approvedBy}</div>
      {end === x.id ? <div className="row"><input aria-label="Reason to end it" placeholder="Reason" value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={s.busy || why.trim().length < 5} onClick={async () => { if (await s.send(`/admin/income/rates/${x.id}/end`, 'POST', { reason: why })) { setEnd(null); setWhy(''); } }}>Send for approval</button><button className="btn sm" onClick={() => setEnd(null)}>Back</button></div> : null}</div>
      {x.state !== 'ended' && end !== x.id ? <button className="btn sm" onClick={() => { setEnd(x.id); setWhy(''); }}>End</button> : null}</div>)}
    {!r.items.length ? <p className="small muted">No amount yet. Nothing is earned.</p> : <button className="btn sm" onClick={() => setOld(!old)}>{old ? 'Hide ended ones' : 'Show ended ones'}</button>}
    <div className="grid2"><Pick label="Way to earn" value={f.source} set={source => setF({ ...f, source })} options={sources.filter(x => ['views', 'ads', 'referral'].includes(x.key)).map(x => [x.key, x.name])} /><Text label={f.source === 'ads' ? 'Percent of the ad' : 'Rupees for 1,000'} inputMode="decimal" value={f.amount} set={x => setF({ ...f, amount: x })} />
      <Pick label="For whom" value={f.who} set={who => setF({ ...f, who, whoId: '' })} options={WHO} />{f.who === 'group' ? <div><span className="small">Which group</span><GroupPick value={f.whoId} set={whoId => setF({ ...f, whoId })} /></div> : f.who === 'person' ? <label><span className="small">Which person</span><PersonBox placeholder="Name, @name or ID" value={f.whoId} onChange={e => setF({ ...f, whoId: e.target.value })} /></label>
        : r.choices?.[f.who] ? <Pick label="Which one" value={f.whoId} set={whoId => setF({ ...f, whoId })} options={[['', r.choices[f.who]!.length ? 'Choose' : 'There is none yet'], ...r.choices[f.who]!.map(x => [x.id, x.name] as [string, string])]} />
        : f.who !== 'everyone' ? <Text label="Which one" value={f.whoId} set={whoId => setF({ ...f, whoId })} /> : <span />}
      <Pick label="For what" value={f.kind} set={kind => setF({ ...f, kind })} options={KINDS} /><Text label="Category (optional)" value={f.category} set={category => setF({ ...f, category })} maxLength={30} /><Text label="From (empty: as soon as it is agreed)" type="date" value={f.from} set={from => setF({ ...f, from })} /></div>
    <Text label="Reason" value={f.reason} set={reason => setF({ ...f, reason })} /><button className="btn sm prism" disabled={s.busy || amount === null || f.reason.trim().length < 5 || (f.who !== 'everyone' && !f.whoId.trim())} onClick={async () => { if (await s.send('/admin/income/rates', 'POST', { ...f, amount, from: dayMs(f.from) })) setF(none); }}>Send for approval</button><Say msg={s.msg} /></>}</Part>;
}

function Looks() {
  const [state, setState] = useState('held'), [after, setAfter] = useState(0); const q = useApi<{ items: Ev[]; next: number | null }>(`/admin/income/events?state=${state}&after=${after}`); const s = useSend(q.reload); const [open, setOpen] = useState<string | null>(null), [why, setWhy] = useState(''); const key = (x: Ev) => `${x.person}:${x.source}:${x.day}:${x.ref}:${x.kind}:${x.words}`;
  const first = useUrgentFirst('heldincome'), work = (x: Ev) => key(x).slice(0, 120);      // the server keeps ids of up to 120 signs
  return <Part q={q} title="Views and rewards">{r => <><Pick label="Show" value={state} set={x => { setState(x); setAfter(0); }} options={[['held', 'Waiting for a look'], ['est', 'Estimated'], ['waiting', 'Month closed'], ['booked', 'In the books'], ['out', 'Left out']]} />{!r.items.length ? <p className="small muted">Nothing here.</p> : first(r.items, x => state === 'held' && work(x)).map(x => <div key={key(x)} className="frow"><div className="grow"><b>{x.handle ?? x.person}</b> · {x.day} · {x.units} {x.source === 'views' ? (x.kind === 'watch' ? 'minutes' : 'views') : x.source} · {rupees(x.amount)}<div className="small muted">{x.ref}{x.words ? ` · ${x.words}` : ''}</div>{state === 'held' ? <WorkLine q="heldincome" id={work(x)} at={dueFromDay(x.day)} label={`${x.handle ?? x.person} on ${x.day}`} /> : null}
      {open === key(x) ? <div className="row"><input aria-label="Reason" placeholder="Reason" value={why} onChange={e => setWhy(e.target.value)} />{state === 'held' ? <>{[true, false].map(real => <button key={String(real)} className="btn sm" disabled={s.busy || why.trim().length < 5} onClick={async () => { if (await s.send('/admin/income/free', 'POST', { person: x.person, ref: x.ref, day: x.day, real, reason: why })) setOpen(null); }}>{real ? 'It is real' : 'Not real'}</button>)}</> : <button className="btn sm" disabled={s.busy || why.trim().length < 5} onClick={async () => { if (await s.send('/admin/income/hold', 'POST', { person: x.person, ref: x.ref, reason: why })) setOpen(null); }}>Hold it</button>}<button className="btn sm" onClick={() => setOpen(null)}>Back</button></div> : null}</div>
      {['held', 'est', 'waiting'].includes(state) && open !== key(x) ? <button className="btn sm" onClick={() => { setOpen(key(x)); setWhy(''); }}>{state === 'held' ? 'Decide' : 'Hold'}</button> : null}</div>)}
    <div className="row">{after ? <button className="btn sm" onClick={() => setAfter(Math.max(0, after - 100))}>Before</button> : null}{r.next ? <button className="btn sm" onClick={() => setAfter(r.next!)}>More</button> : null}</div><Say msg={s.msg} /></>}</Part>;
}

function One({ adjust }: { adjust: boolean }) {
  const { Card } = KIT; const [id, setId] = useState(''), [p, setP] = useState<Person | null>(null), [err, setErr] = useState<string | null>(null); const [a, setA] = useState({ amount: '', minus: false, reason: '', ref: '' }); const n = hundredths(a.amount);
  const load = async () => { setErr(null); setP(null); try { setP(await api<Person>(`/admin/income/people/${encodeURIComponent(id.trim())}`)); } catch (e) { setErr((e as Error).message); } }; const s = useSend(load);
  return <Card title="One person"><div className="row"><PersonBox aria-label="Person’s ID" placeholder="Name, @name or ID" value={id} onChange={e => { setId(e.target.value); setP(null); }} /><button className="btn sm" disabled={!id.trim()} onClick={load}>Look</button></div>{err ? <p className="small" role="alert">{err}</p> : null}
    {p ? <><h3>{p.handle}{p.onHold ? ' · payouts on hold' : ''}</h3>{[...p.sources, { key: 'total', name: 'All together', ...p.total }].map(x => <div key={x.key} className="frow"><div className="grow"><b>{x.name}</b><div className="small">Estimated {rupees(x.estimated)} · held {rupees(x.held)} · waiting {rupees(x.waiting)} · approved {rupees(x.approved)} · available {rupees(x.available)} · paid {rupees(x.paid)}</div></div></div>)}
      {p.views ? <p className="small">Views: {p.views.counted} of {p.views.all} counted.{p.views.leftOut.map(x => ` ${x.words}: ${x.count}.`)}</p> : null}<p className="small muted">Today {rupees(p.limits.today)} of {rupees(p.limits.dayMax)} · this month {rupees(p.limits.month)} of {rupees(p.limits.monthMax)}</p>
      {Object.entries(p.whyNot).filter(([, w]) => w).map(([k, w]) => <p key={k} className="small muted">{k}: {w}</p>)}
      {adjust ? <><h3>Change by hand</h3><div className="grid2"><Text label="Rupees" inputMode="decimal" value={a.amount} set={amount => setA({ ...a, amount })} /><Pick label="Way" value={a.minus ? '-' : '+'} set={x => setA({ ...a, minus: x === '-' })} options={[['+', 'Add'], ['-', 'Take away']]} /><Text label="Reason" value={a.reason} set={reason => setA({ ...a, reason })} /><Text label="Reference (optional)" value={a.ref} set={ref => setA({ ...a, ref })} maxLength={60} /></div>
        <button className="btn sm prism" disabled={s.busy || !n || a.reason.trim().length < 5} onClick={async () => { if (await s.send('/admin/income/adjust', 'POST', { person: id.trim(), amount: a.minus ? -n! : n, reason: a.reason, ref: a.ref })) setA({ amount: '', minus: false, reason: '', ref: '' }); }}>Send for approval</button><Say msg={s.msg} /></> : null}</> : null}</Card>;
}

function MonthCard() {
  const [m, setM] = useState(indiaMonth(Date.now(), 1)); const q = useApi<Month>(`/admin/income/month?month=${m}`); const s = useSend(q.reload); const [why, setWhy] = useState('');
  return <Part q={q} title="Close and approve a month">{r => <><Text label="Month" type="month" value={m} set={x => { if (/^\d{4}-\d\d$/.test(x)) setM(x); }} />
    <p>To book: <b>{rupees(r.total)}</b> for {r.people} {r.people === 1 ? 'person' : 'people'}{r.fee ? `, our fee ${rupees(r.fee)}` : ''}. <span className="small muted">Still estimated {rupees(r.estimated)}, held {rupees(r.held)}.</span></p>
    {!r.over ? <p className="small muted">This month isn’t over yet.</p> : <><button className="btn sm" disabled={s.busy} onClick={() => s.send('/admin/income/month/close', 'POST', { month: m })}>{r.closed ? 'Look again for late ones' : 'Close the month'}</button>
      {r.closed && r.items.length ? <><Text label="Reason" value={why} set={setWhy} /><button className="btn sm prism" disabled={s.busy || why.trim().length < 5} onClick={async () => { if (await s.send('/admin/income/month/approve', 'POST', { month: m, total: r.total, reason: why })) setWhy(''); }}>Send {rupees(r.total)} for approval</button><p className="small muted">A second person must agree. Then it is in each creator’s balance once; nothing is sent to a bank here.</p></> : null}</>}
    {r.items.map(x => <div key={x.person + x.source} className="frow"><div className="grow"><b>{x.handle}</b> <span className="small muted">{x.source} · {x.units}</span></div><span>{rupees(x.net)}</span></div>)}<Say msg={s.msg} /></>}</Part>;
}

function Reports() {
  const { Pill } = KIT; const m = indiaMonth(Date.now()); const [f, setF] = useState({ from: `${m}-01`, to: new Date(Date.now() + 19_800_000).toISOString().slice(0, 10) }); const q = useApi<Report>(`/admin/income/reports?from=${f.from}&to=${f.to}`);
  return <Part q={q} title="Report and what we owe">{r => <><div className="row"><Text label="From" type="date" value={f.from} set={from => from && setF({ ...f, from })} /><Text label="To" type="date" value={f.to} set={to => to && setF({ ...f, to })} /></div>
    <p>We owe creators <b>{rupees(r.owe.total)}</b>: in the books {rupees(r.owe.inTheBooks)}, waiting {rupees(r.owe.waiting)}, held {rupees(r.owe.held)}, estimated {rupees(r.owe.estimated)}. <Pill tone={r.same.ok ? 'violet' : 'red'}>{r.same.ok ? 'Rows and books are the same' : 'Rows and books differ'}</Pill></p>
    {r.items.length ? <table><thead><tr><th>Way to earn</th><th>Counted</th><th>Estimated</th><th>Held</th><th>Waiting</th><th>Booked</th></tr></thead><tbody>{r.items.map(x => <tr key={x.source}><td>{x.name}</td><td>{x.units.toLocaleString('en-IN')}</td><td>{rupees(x.estimated)}</td><td>{rupees(x.held)}</td><td>{rupees(x.waiting)}</td><td>{rupees(x.booked)}</td></tr>)}</tbody></table> : <p className="small muted">Nothing was earned in these days.</p>}
    {r.leftOut.length ? <p className="small">Left out: {r.leftOut.map(x => `${x.words} (${x.count.toLocaleString('en-IN')})`).join(', ')}.</p> : null}</>}</Part>;
}

export function IncomeDesk({ may }: { may: (p: string) => boolean }) {
  const rules = useApi<Rules>(may('income_rules.read') ? '/admin/income/rules' : null), budgets = useApi<{ items: Budget[] }>(may('income_rules.read') ? '/admin/income/budgets' : null), rates = useApi<Rates_>(may('income_rates.read') ? '/admin/income/rates' : null);
  const sources = rules.data?.sources ?? [{ key: 'views', name: 'Video views', switch: 'viewIncome' }, { key: 'ads', name: 'Share of ads', switch: 'adShare' }];
  return <>{may('income_rules.read') ? <><Limits rules={rules} rates={rates.data?.items ?? null} budgets={budgets.data?.items ?? []} /><Budgets q={budgets} sources={sources} /></> : null}{may('income_rates.read') ? <Rates q={rates} sources={sources} /> : null}{may('income_fraud.read') ? <Looks /> : null}{may('income_review.read') ? <One adjust={may('income_adjust.write')} /> : null}{may('income_approve.read') ? <MonthCard /> : null}{may('income_reports.read') ? <Reports /> : null}</>;
}

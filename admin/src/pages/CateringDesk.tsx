/* Catering & Events (owner 28 Dec, the last item; switch `catering`, OFF): one tab set inside "Bookings, food and rides", not a new desk. Caterers and event planners
   go through the same tabs with a kind filter. Server: vibeloop5's /admin/catering/* (.coord/CATERING_28DEC.md, C). Approvals of a provider happen on the sellers desk
   (the provider is a store); money rules on the fee-rules desk (cater_* kinds), plans on the plans desk (side catering): this page links there, it never keeps a second copy.
   PDFs are made on the server (bill path, gst_series); here they are only listed and opened. Everything a member of staff presses here asks for a reason, for the audit. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { noted } from '../noted';
import { Quiet, SwitchHere } from '../TurnOn';
import { FEE_RULES_HREF, FOOTER_MOST, JOIN_FEES_HREF, KINDS, LISTS, MODULES, PAPERS, PAPER_RULES_HREF, PLANS_HREF, STATE_WORDS, STEPS, TABS, TIMES_HREF, footerOf, shown, withFooter, withShown, fromHash, kindQs, kindWord, linesOf, monthNow, namesOf, paperWord, providerWord, rs, slabLines, slabsOf, staffingRows, stateWord, stepsFor, sum, when, withStaffing, type Footer, type Kind, type Licences, type Named, type Staffing, type Tab } from '../catering';

type Overview = { providers: Record<string, number>; bookings: Record<string, number>; month: { fees: number; commission: number; subscriptions: number; owed: number }; open: { disputes: number; outside: number; tickets: number } };
type Provider = { id: string; name: string; kind: string; type?: string; state: string; reason?: string | null; owner?: string; phone?: string; pin?: string; areas?: string[]; papers?: { kind: string; state: string }[]; fees?: { kind: string; name: string; state: string; paid: boolean }[]; plan?: { name: string; until: string } | null; site?: string; loopvibSite?: string; at?: number };
type KindsDoc = { [k: string]: Named[] | [number, number | null][] | Staffing | Licences | Footer | undefined; slabs?: [number, number | null][]; staffing?: Staffing; licences?: Licences; footer?: Footer };
const list = (d: KindsDoc, k: string): Named[] | undefined => d[k] as Named[] | undefined;
type Booking = { id: string; kind: string; storeId: string; store?: { name: string }; customer?: { name: string }; event: string; day: string; from?: string; until?: string; guests?: { veg: number; nonveg: number }; state: string; price?: { total: number; fees: number } | null; pay?: { outside?: boolean; said?: { advance?: boolean; final?: boolean }; confirmed?: { advance?: boolean; final?: boolean } }; papers?: Paper[]; at?: number };
type Paper = { kind: string; no: string; at: number | string; v?: number };
type Money = { fees: MoneyRow[]; commission: MoneyRow[]; subscriptions: MoneyRow[]; owed: { storeId: string; store?: string; kind?: string; amount: number }[]; outside: { bid: string; storeId: string; store?: string; amount: number; at: number; state: string }[] };
type MoneyRow = { at?: number; storeId?: string; store?: string; kind?: string; name?: string; amount: number; bid?: string; paid?: boolean };
type Audit = { at: number; who: string; what: string; storeId?: string; bid?: string; old?: unknown; new?: unknown; reason?: string };

const show = (v: unknown): string => v == null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v);

export function CateringDesk() {
  const { Card } = KIT; const [{ tab, kind }, setAt] = useState(() => fromHash(location.hash)); const [msg, setMsg] = useState('');
  useEffect(() => { const h = () => setAt(fromHash(location.hash)); addEventListener('hashchange', h); return () => removeEventListener('hashchange', h); }, []);
  const go = (t: Tab, k: Kind = kind) => { const p = new URLSearchParams(location.hash.split('?')[1] ?? ''); p.set('cat', t); if (k) p.set('ckind', k); else p.delete('ckind'); location.hash = `${location.hash.split('?')[0]}?${p}`; };
  const over = useApi<Overview>(`/admin/catering/overview?x=1${kindQs(kind)}`);      // the first read also says whether the switch is on: off hides the tabs, a fault is said
  if (over.error) return <Quiet r={over} title="Catering & Events" />;
  return <Card title="Catering & Events" extra={<SwitchHere k="catering" />}>
    <p className="small">Caterers and event planners: who applied, what people booked, what LoopVib earned, and every change with its reason. Food, staff and travel money goes from the customer to the provider; only LoopVib’s own fees are counted here.</p>
    <div className="row" style={{ flexWrap: 'wrap', alignItems: 'center' }}>
      <div className="tabs" role="tablist" aria-label="Catering & Events">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => go(k)}>{l}</button>)}</div>
      <label className="small" style={{ marginLeft: 'auto' }}>Kind<br /><select aria-label="Provider kind" value={kind} onChange={e => go(tab, e.target.value as Kind)}>{KINDS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
    </div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {tab === 'overview' ? <OverviewTab r={over} /> : tab === 'providers' ? <Providers kind={kind} /> : tab === 'kinds' ? <Kinds say={setMsg} /> : tab === 'licences' ? <LicencesTab say={setMsg} /> : tab === 'bookings' ? <Bookings kind={kind} say={setMsg} /> : tab === 'money' ? <MoneyTab kind={kind} /> : <AuditTab kind={kind} />}
  </Card>;
}

function OverviewTab({ r }: { r: { data: Overview | null } }) {
  const { Gate, Kpi } = KIT; const d = r.data;
  return <Gate rs={[r as never]}>{() => <>
    <div className="row mt" style={{ flexWrap: 'wrap' }}>
      <Kpi label="LoopVib fees this month" value={rs(d!.month.fees)}  help="Platform fees on both sides and booking fees of this month, to the company account." /><Kpi label="Commission this month" value={rs(d!.month.commission)}  help="Commission rules (fixed, %, guest or value slabs) applied to bookings of this month." /><Kpi label="Subscriptions this month" value={rs(d!.month.subscriptions)}  help="Provider plans paid this month (30, 180 or 365 days)." /><Kpi label="Owed by providers" value={rs(d!.month.owed)} tone={d!.month.owed > 0 ? 'warn' : undefined}  help="LoopVib fees still unpaid by providers, mostly on bookings the customer paid outside." />
    </div>
    <div className="row mt" style={{ flexWrap: 'wrap' }}>
      <Kpi label="Open disputes" value={String(d!.open.disputes)} tone={d!.open.disputes ? 'warn' : undefined}  help="Bookings one side disputed and nobody closed yet." /><Kpi label="Paid outside, to confirm" value={String(d!.open.outside)} tone={d!.open.outside ? 'warn' : undefined}  help="Bookings where the customer says they paid the provider directly; staff confirm with the evidence." /><Kpi label="Open tickets" value={String(d!.open.tickets)}  help="Support tickets about catering or events still open." />
    </div>
    <div className="row mt" style={{ flexWrap: 'wrap', gap: 24 }}>
      <div><h4>Providers</h4>{Object.keys(d!.providers).length ? <dl>{Object.entries(d!.providers).map(([s, n]) => <div key={s} className="row"><dt className="small">{providerWord(s)}</dt><dd style={{ marginLeft: 'auto' }}>{n}</dd></div>)}</dl> : <p className="small">No provider yet.</p>}</div>
      <div><h4>Bookings</h4>{Object.keys(d!.bookings).length ? <dl>{Object.entries(d!.bookings).map(([s, n]) => <div key={s} className="row"><dt className="small">{stateWord(s)}</dt><dd style={{ marginLeft: 'auto' }}>{n}</dd></div>)}</dl> : <p className="small">No booking yet.</p>}</div>
    </div>
    <nav aria-label="Catering rules on other desks" className="row mt" style={{ flexWrap: 'wrap' }}>
      <a className="btn sm ghost" href={FEE_RULES_HREF}>Money rules (cater_*)</a><a className="btn sm ghost" href={PLANS_HREF}>Plans, side catering</a><a className="btn sm ghost" href={JOIN_FEES_HREF}>Registration fees</a><a className="btn sm ghost" href={TIMES_HREF}>Times and deadlines</a>
    </nav>
    <p className="small">Fees, commission, subscriptions and registration fees are rules with dates and history on those desks; nothing is typed here.</p>
  </>}</Gate>;
}

function Providers({ kind }: { kind: Kind }) {
  const { Gate } = KIT; const [state, setState] = useState(''); const [q, setQ] = useState(''); const [sent, setSent] = useState('');
  useEffect(() => { const t = setTimeout(() => setSent(q.trim()), 350); return () => clearTimeout(t); }, [q]);
  const r = useApi<{ rows: Provider[] } | Provider[]>(`/admin/catering/providers?state=${state}&q=${encodeURIComponent(sent)}${kindQs(kind)}`);
  const rows = (d: { rows: Provider[] } | Provider[]) => Array.isArray(d) ? d : d.rows;
  return <>
    <div className="row mt" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }}>
      <label className="small">Name, owner, pin code<br /><input value={q} maxLength={80} onChange={e => setQ(e.target.value)} /></label>
      <label className="small">State<br /><select value={state} onChange={e => setState(e.target.value)}><option value="">All</option>{[['draft', 'Pending'], ['sent', 'Under review'], ['open', 'Approved'], ['refused', 'Rejected'], ['paused', 'Suspended']].map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
    </div>
    <Gate rs={[r]}>{() => { const xs = rows(r.data!); return xs.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Provider</th><th>Kind</th><th>Type</th><th>State</th><th>Papers</th><th>Fees</th><th>Plan</th><th>Website</th><th /></tr></thead><tbody>
      {xs.map(p => <tr key={p.id}><td>{p.name}<br /><span className="small">{p.owner ?? ''}{p.pin ? ` · ${p.pin}` : ''}</span></td><td>{kindWord(p.kind)}</td><td>{p.type ?? ''}</td><td>{providerWord(p.state, p.reason)}{p.reason ? <><br /><span className="small">{p.reason}</span></> : null}</td>
        <td className="small">{(p.papers ?? []).map(x => `${x.kind}: ${x.state}`).join(', ') || 'None'}</td><td className="small">{(p.fees ?? []).map(f => `${f.name}: ${f.paid ? 'paid' : f.state}`).join(', ') || 'None'}</td><td className="small">{p.plan ? `${p.plan.name} until ${p.plan.until}` : 'None'}</td>
        <td className="small">{p.site ? <a href={p.site} target="_blank" rel="noreferrer">Own site</a> : null}{p.site && p.loopvibSite ? ' · ' : ''}{p.loopvibSite ? <a href={p.loopvibSite} target="_blank" rel="noreferrer">LoopVib Site</a> : null}</td>
        <td><a className="btn sm ghost" href={`#/shop?desk=sellers&q=${encodeURIComponent(p.id)}`}>Approve, reject, suspend, ask more</a></td></tr>)}
    </tbody></table></div> : <p className="small">No provider fits.</p>; }}</Gate>
    <p className="small">A provider is a store: its approval, rejection, suspension and "more info needed" happen on the sellers desk, with a reason, as for every store.</p>
  </>;
}

function Kinds({ say }: { say: (m: string) => void }) {
  const { Gate } = KIT; const r = useApi<KindsDoc>('/admin/catering/kinds'); const [draft, setDraft] = useState<KindsDoc | null>(null); const [slabText, setSlabText] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const d = draft ?? r.data; const slabs = slabText ?? slabLines(d?.slabs);
  const save = async () => { if (!d) return; const s = slabsOf(slabs); if (s.problem) { say(s.problem); return; } setBusy(true); say('');
    try { const reason = await noted('Catering kinds: names and lists'); const v = await api<KindsDoc>('/admin/catering/kinds', { method: 'PUT', body: { ...d, slabs: s.slabs, reason } }); setDraft(null); setSlabText(null); r.reload(); say('Saved.'); void v; } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  return <Gate rs={[r]}>{() => <>
    <p className="small mt">Names only: what a provider may pick and what a customer may filter by. Money for any of these is a rule on the fee-rules desk. One name per line; a name already in use keeps its id.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12, alignItems: 'flex-start' }}>
      {LISTS.map(([k, title, line]) => <label key={k} className="small" style={{ minWidth: 220 }}>{title}<br /><textarea rows={6} aria-label={title} value={linesOf(list(d!, k))} placeholder={line} onChange={e => setDraft({ ...d!, [k]: namesOf(e.target.value, list(r.data!, k)) })} /></label>)}
      <label className="small" style={{ minWidth: 160 }}>Guest-count bands<br /><textarea rows={6} aria-label="Guest-count bands" value={slabs} placeholder={'1-25\n26-50\n51-100\n1001-'} onChange={e => setSlabText(e.target.value)} /><br />Bands only; the price of a band is a rule.</label>
    </div>
    <h4>Staffing suggestion</h4><p className="small">For each serving style and role: how many guests one person serves. The system suggests from it; the provider confirms. Empty = no suggestion.</p>
    {list(d!, 'styles')?.length && list(d!, 'roles')?.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Style</th><th>Role</th><th>Guests per one</th></tr></thead><tbody>
      {staffingRows(d!.staffing, list(d!, 'styles'), list(d!, 'roles')).map(([st, ro, n]) => <tr key={st + ro}><td>{st}</td><td>{ro}</td><td><input type="number" min={0} size={5} aria-label={`${st}, ${ro}: guests per one`} value={n} onChange={e => setDraft({ ...d!, staffing: withStaffing(d!.staffing, st, ro, e.target.value) })} /></td></tr>)}
    </tbody></table></div> : <p className="small">Add serving styles and team roles first.</p>}
    <div className="row mt"><button className="btn sm" disabled={busy || (!draft && slabText == null)} onClick={save}>Save</button>{draft || slabText != null ? <button className="btn sm ghost" disabled={busy} onClick={() => { setDraft(null); setSlabText(null); }}>Undo changes</button> : null}</div>
  </>}</Gate>;
}

/** Which paper types each module shows to customers as a badge (never a file or a number), and the footer line under the provider pages of that module. What is asked or needed is the paper rules desk's. */
function LicencesTab({ say }: { say: (m: string) => void }) {
  const { Gate } = KIT; const r = useApi<KindsDoc>('/admin/catering/kinds'); const [draft, setDraft] = useState<KindsDoc | null>(null); const [busy, setBusy] = useState(false); const d = draft ?? r.data;
  const save = async () => { if (!d) return; setBusy(true); say('');
    try { const reason = await noted('Catering licences: what is shown and the footer lines'); await api('/admin/catering/kinds', { method: 'PUT', body: { ...d, reason } }); setDraft(null); r.reload(); say('Saved.'); } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  return <Gate rs={[r]}>{() => <>
    <p className="small mt">A tick means customers see "checked" for that paper type on a provider's page, only once staff checked it and it has not run out. The file and the number are never shown. Which types a module asks for and which are needed: <a href={PAPER_RULES_HREF}>the paper rules desk</a>.</p>
    <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Paper type</th>{MODULES.map(([m, n]) => <th key={m}>{n}</th>)}</tr></thead><tbody>
      {PAPERS.map(([p, n]) => <tr key={p}><td>{n}</td>{MODULES.map(([m]) => <td key={m}><input type="checkbox" aria-label={`${n}: shown in ${m}`} checked={shown(d!.licences, m, p)} onChange={e => setDraft({ ...d!, licences: withShown(d!.licences, m, p, e.target.checked) })} /></td>)}</tr>)}
    </tbody></table></div>
    <h4>Footer line per module</h4><p className="small">One line under the provider pages of a module, for example what the licence badges mean. Off, or empty, shows nothing.</p>
    {MODULES.map(([m, n]) => { const f = footerOf(d!.footer, m); return <div key={m} className="row" style={{ alignItems: 'flex-start', gap: 8 }}><label className="small" style={{ flex: 1 }}>{n}<br /><textarea rows={2} maxLength={FOOTER_MOST} aria-label={`${n} footer line`} value={f.text} onChange={e => setDraft({ ...d!, footer: withFooter(d!.footer, m, { text: e.target.value }) })} /></label>
      <label className="small"><input type="checkbox" checked={f.on} disabled={!f.text.trim()} onChange={e => setDraft({ ...d!, footer: withFooter(d!.footer, m, { on: e.target.checked }) })} /> Shown</label></div>; })}
    <div className="row mt"><button className="btn sm" disabled={busy || !draft} onClick={save}>Save</button>{draft ? <button className="btn sm ghost" disabled={busy} onClick={() => setDraft(null)}>Undo changes</button> : null}</div>
  </>}</Gate>;
}

function Bookings({ kind, say }: { kind: Kind; say: (m: string) => void }) {
  const { Gate } = KIT; const [f, setF] = useState({ state: '', q: '', storeId: '', from: '', until: '' }); const [sent, setSent] = useState(f); const [open, setOpen] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const qs = new URLSearchParams(Object.entries(sent).filter(([, v]) => v)).toString();
  const r = useApi<{ rows: Booking[] } | Booking[]>(`/admin/catering/bookings?${qs}${kindQs(kind)}`);
  const rows = (d: { rows: Booking[] } | Booking[]) => Array.isArray(d) ? d : d.rows;
  const step = async (b: Booking, s: string) => { const w = STEPS.find(x => x[0] === s)!; setBusy(true); say('');
    try { const note = await noted(`${w[1]}: booking ${b.id} (${b.store?.name ?? b.storeId})`); await api(`/admin/catering/bookings/${encodeURIComponent(b.id)}/${s}`, { method: 'POST', body: { note, reason: note } }); r.reload(); say(`${w[1]}: done.`); } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  const set = (k: keyof typeof f, v: string) => setF(x => ({ ...x, [k]: v }));
  return <>
    <form className="row mt" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); setSent(f); }}>
      <label className="small">Customer, provider, event<br /><input value={f.q} maxLength={80} onChange={e => set('q', e.target.value)} /></label>
      <label className="small">State<br /><select value={f.state} onChange={e => set('state', e.target.value)}><option value="">All</option>{Object.entries(STATE_WORDS).map(([s, w]) => <option key={s} value={s}>{w}</option>)}</select></label>
      <label className="small">Provider ID<br /><input value={f.storeId} size={10} maxLength={40} onChange={e => set('storeId', e.target.value)} /></label>
      <label className="small">Event from<br /><input type="date" value={f.from} onChange={e => set('from', e.target.value)} /></label><label className="small">Until<br /><input type="date" value={f.until} onChange={e => set('until', e.target.value)} /></label>
      <button className="btn sm">Search</button>
    </form>
    <Gate rs={[r]}>{() => { const xs = rows(r.data!); return xs.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Booking</th><th>Kind</th><th>Event</th><th>Day</th><th>Guests</th><th>Customer</th><th>Provider</th><th>State</th><th>To provider</th><th>LoopVib fees</th><th>Payment</th><th /></tr></thead><tbody>
      {xs.map(b => <tr key={b.id}><td><button className="btn sm ghost" aria-label={`Open booking ${b.id}`} onClick={() => setOpen(open === b.id ? null : b.id)}>{b.id}</button></td><td>{kindWord(b.kind)}</td><td>{b.event}</td><td>{b.day}{b.from ? ` ${b.from}–${b.until ?? ''}` : ''}</td><td>{b.guests ? `${b.guests.veg + b.guests.nonveg} (${b.guests.veg} veg)` : ''}</td>
        <td>{b.customer?.name ?? ''}</td><td>{b.store?.name ?? b.storeId}</td><td>{stateWord(b.state)}</td><td>{b.price ? rs(b.price.total) : 'No quote yet'}</td><td>{b.price ? rs(b.price.fees) : ''}</td>
        <td className="small">{b.pay?.outside ? 'Paid outside' : 'LoopVib payments'}{b.pay?.said?.advance ? `; advance ${b.pay.confirmed?.advance ? 'confirmed' : 'said'}` : ''}{b.pay?.said?.final ? `; final ${b.pay.confirmed?.final ? 'confirmed' : 'said'}` : ''}</td>
        <td><div className="row" style={{ flexWrap: 'wrap' }}>{stepsFor(b.state, !!b.pay?.outside).map(s => { const w = STEPS.find(x => x[0] === s)!; return <button key={s} className="btn sm ghost" title={w[2]} disabled={busy} onClick={() => step(b, s)}>{w[1]}</button>; })}</div></td></tr>)}
    </tbody></table></div> : <p className="small">No booking fits.</p>; }}</Gate>
    {open ? <Papers bid={open} say={say} /> : null}
    <p className="small">Every press asks for a reason and lands in the audit. Money moves only through the payments desk; "Mark refunded" is for after it shows the money went back.</p>
  </>;
}

/** The PDFs of one booking, made on the server and never changed once made: listed and opened here. */
function Papers({ bid, say }: { bid: string; say: (m: string) => void }) {
  const { Card, Gate } = KIT; const r = useApi<Paper[] | { papers: Paper[] }>(`/catering/bookings/${encodeURIComponent(bid)}/papers`);
  const open = async (p: Paper) => { say(''); try { await downloadCsv(`/catering/bookings/${encodeURIComponent(bid)}/papers/${encodeURIComponent(p.kind)}.pdf`, `${p.kind}-${p.no}.pdf`); } catch (e) { say((e as Error).message); } };
  return <Card title={`Papers of booking ${bid}`}><Gate rs={[r]}>{() => { const xs = Array.isArray(r.data) ? r.data : r.data!.papers; return xs.length ? <table className="table"><thead><tr><th>Paper</th><th>Number</th><th>Made</th><th /></tr></thead><tbody>
    {xs.map(p => <tr key={p.kind + p.no}><td>{paperWord(p.kind)}{p.v && p.v > 1 ? ` (version ${p.v})` : ''}</td><td>{p.no}</td><td>{when(p.at)}</td><td><button className="btn sm ghost" onClick={() => open(p)}>Open PDF</button></td></tr>)}
  </tbody></table> : <p className="small">No paper yet. The quotation comes with the first quote, the confirmation when the booking is confirmed.</p>; }}</Gate></Card>;
}

function MoneyTab({ kind }: { kind: Kind }) {
  const { Gate, Kpi } = KIT; const [month, setMonth] = useState(monthNow()); const r = useApi<Money>(`/admin/catering/money?month=${month}${kindQs(kind)}`);
  const table = (title: string, xs: MoneyRow[] | undefined, none: string) => <><h4>{title} · {rs(sum(xs))}</h4>{xs?.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>When</th><th>Provider</th><th>What</th><th>Booking</th><th>Amount</th><th>Paid</th></tr></thead><tbody>
    {xs.map((x, i) => <tr key={i}><td>{when(x.at)}</td><td>{x.store ?? x.storeId ?? ''}</td><td>{x.name ?? x.kind ?? ''}</td><td>{x.bid ?? ''}</td><td>{rs(x.amount)}</td><td>{x.paid == null ? '' : x.paid ? 'Yes' : 'Owed'}</td></tr>)}</tbody></table></div> : <p className="small">{none}</p>}</>;
  return <>
    <label className="small mt">Month<br /><input type="month" value={month} onChange={e => setMonth(e.target.value || monthNow())} /></label>
    <Gate rs={[r]}>{() => { const d = r.data!; return <>
      <div className="row mt" style={{ flexWrap: 'wrap' }}><Kpi label="Platform and booking fees" value={rs(sum(d.fees))}  help="Platform fees on both sides and booking fees, this month." /><Kpi label="Commission" value={rs(sum(d.commission))}  help="Commission on bookings of this month." /><Kpi label="Subscriptions" value={rs(sum(d.subscriptions))}  help="Provider plan payments of this month." /><Kpi label="Owed by providers" value={rs(sum(d.owed))} tone={sum(d.owed) > 0 ? 'warn' : undefined}  help="LoopVib fees still unpaid by providers, mostly on bookings the customer paid outside." /></div>
      <p className="small">Only LoopVib’s own income is here, to the company account. Food, staff, travel and equipment money went from the customer to the provider and is not LoopVib’s.</p>
      {table('Platform and booking fees', d.fees, 'No fee this month.')}{table('Commission', d.commission, 'No commission this month.')}{table('Subscriptions', d.subscriptions, 'No subscription payment this month.')}
      <h4>Owed by providers · {rs(sum(d.owed))}</h4>{d.owed.length ? <table className="table"><thead><tr><th>Provider</th><th>What</th><th>Amount</th></tr></thead><tbody>{d.owed.map((x, i) => <tr key={i}><td>{x.store ?? x.storeId}</td><td>{x.kind ?? 'Fees on bookings paid outside'}</td><td>{rs(x.amount)}</td></tr>)}</tbody></table> : <p className="small">Nobody owes anything.</p>}
      <h4>Paid outside LoopVib</h4><p className="small">The customer paid the provider directly, as the admin allowed. Confirmed on the Bookings tab with evidence; LoopVib’s fee is tracked above as owed until the provider pays it.</p>
      {d.outside.length ? <table className="table"><thead><tr><th>Booking</th><th>Provider</th><th>Amount</th><th>When</th><th>State</th></tr></thead><tbody>{d.outside.map(x => <tr key={x.bid}><td>{x.bid}</td><td>{x.store ?? x.storeId}</td><td>{rs(x.amount)}</td><td>{when(x.at)}</td><td>{stateWord(x.state)}</td></tr>)}</tbody></table> : <p className="small">None this month.</p>}
    </>; }}</Gate>
  </>;
}

function AuditTab({ kind }: { kind: Kind }) {
  const { Gate } = KIT; const [f, setF] = useState({ storeId: '', bid: '' }); const [sent, setSent] = useState(f); const [skip, setSkip] = useState(0);
  const r = useApi<Audit[] | { rows: Audit[]; next?: number | null }>(`/admin/catering/audit?storeId=${encodeURIComponent(sent.storeId)}&bid=${encodeURIComponent(sent.bid)}&skip=${skip}${kindQs(kind)}`);
  return <>
    <form className="row mt" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); setSent(f); setSkip(0); }}>
      <label className="small">Provider ID<br /><input value={f.storeId} size={10} maxLength={40} onChange={e => setF({ ...f, storeId: e.target.value })} /></label><label className="small">Booking ID<br /><input value={f.bid} size={10} maxLength={40} onChange={e => setF({ ...f, bid: e.target.value })} /></label><button className="btn sm">Show</button>
    </form>
    <Gate rs={[r]}>{() => { const xs = Array.isArray(r.data) ? r.data : r.data!.rows; const next = Array.isArray(r.data) ? (xs.length >= 50 ? skip + 50 : null) : r.data!.next ?? null; return <>
      {xs.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>When</th><th>Who</th><th>What</th><th>Provider</th><th>Booking</th><th>Was</th><th>Became</th><th>Reason</th></tr></thead><tbody>
        {xs.map((a, i) => <tr key={i}><td>{when(a.at)}</td><td>{a.who}</td><td>{a.what}</td><td className="small">{a.storeId ?? ''}</td><td className="small">{a.bid ?? ''}</td><td className="small">{show(a.old)}</td><td className="small">{show(a.new)}</td><td className="small">{a.reason ?? ''}</td></tr>)}
      </tbody></table></div> : <p className="small">Nothing was changed yet.</p>}
      <div className="row mt">{skip ? <button className="btn sm ghost" onClick={() => setSkip(Math.max(0, skip - 50))}>Before</button> : null}{next != null ? <button className="btn sm ghost" onClick={() => setSkip(next)}>More</button> : null}</div>
    </>; }}</Gate>
    <p className="small">Who, when, old, new and the reason, for every change to a provider, a kind list, a booking or a rule of this part. The same rows stand in the whole audit log.</p>
  </>;
}

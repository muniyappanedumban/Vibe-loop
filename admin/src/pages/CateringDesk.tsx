/* Catering & Events (owner 28 Dec, the last item; switch `catering`, OFF): one tab set inside "Bookings, food and rides", not a new desk. Caterers and event planners
   go through the same tabs with a kind filter. Server: vibeloop5's backend/app/catering_routes.py (/admin/catering/*). Approvals of a provider happen on the sellers desk
   (the provider is a store); money rules on the fee-rules desk (cater_* kinds), plans on the plans desk (side catering): this page links there, it never keeps a second copy.
   PDFs are made on the server (bill path, gst_series); here they are only listed and opened. Everything a member of staff presses here carries a note, which is the reason in the audit. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { noted } from '../noted';
import { Quiet, SwitchHere } from '../TurnOn';
import { FEE_RULES_HREF, FOOTER_MOST, JOIN_FEES_HREF, KINDS, LISTS, MODULES, PAPERS, PAPER_RULES_HREF, PLANS_HREF, STATE_WORDS, STEPS, TABS, TIMES_HREF, dayMs, footerOf, fromHash, kindQs, kindWord, linesOf, monthNow, nameIn, namesOf, paperWord, payWords, providerWord, rs, shown, slabLines, slabsOf, staffingRows, stateWord, stepsFor, storePaper, sum, when, withFooter, withShown, withStaffing, type Dict, type Footer, type Kind, type Licences, type Staffing, type Tab } from '../catering';

type Overview = { on: boolean; parts: Record<string, boolean>; providers: Record<string, number>; bookings: Record<string, number>; month: { fees: number; commission: number; subscriptions: number; owed: number }; open: { disputes: number; outside: number; refunds: number } };
type Provider = { id: string; kind: string; name: string; owner: string; state: string; reason: string | null; type?: string; town?: string; district?: string; stateCode?: string; events: string[]; cuisines: string[]; team: number; menus: number; items: number; papers: { paper: string; name?: string; how?: string; state?: string }[]; fees: { kind: string; name: string; state: string; paid: boolean }[]; plan: { id: string; until: number } | null; site?: string | null; loopvibSite?: string | null; gstin?: string | null; at: number };
type KindsDoc = { [k: string]: Dict | string[] | [number, number | null][] | Staffing | Licences | Footer | undefined; slabs?: [number, number | null][]; staffing?: Staffing; licences?: Licences; footer?: Footer; events?: Dict; styles?: Dict; roles?: Dict };
type Pay = { said?: Record<string, unknown> | null; confirmed?: Record<string, unknown> | null; outsideOk?: boolean | null } | null;
type Paper = { kind: string; no: string; at: number; v?: number };
type Booking = { id: string; kind: string; store: { id: string; name: string }; customer: string; what: string; from: number; until: number; guests?: { veg: number; nonveg: number } | null; state: string; says?: string; total?: number | null; fees?: number | null; owed?: number | null; pay: Pay; refund?: { back: number; keeps: number; paidAt?: number } | null; dispute?: { closedAt?: number } | null; quotes: number; papers: Paper[]; madeAt: number };
type MoneyRow = { bid: string; storeId: string; key: string; name: string; amount: number; tax: number; at: number };
type Money = { fees: MoneyRow[]; commission: MoneyRow[]; subscriptions: { storeId: string; planId: string; from: number; until: number; state: string }[]; owed: { storeId: string; amount: number }[]; outside: { bid: string; storeId: string; said: Record<string, unknown>; confirmed: Record<string, unknown>; ok: boolean | null; owed: number }[]; sums: { fees: number; commission: number; owed: number } };
type Audit = { at: number; who: string; what: string; storeId: string | null; bid: string | null; old: string | null; new: string | null; reason: string | null };

export function CateringDesk() {
  const { Card } = KIT; const [{ tab, kind }, setAt] = useState(() => fromHash(location.hash)); const [msg, setMsg] = useState('');
  useEffect(() => { const h = () => setAt(fromHash(location.hash)); addEventListener('hashchange', h); return () => removeEventListener('hashchange', h); }, []);
  const go = (t: Tab, k: Kind = kind) => { const p = new URLSearchParams(location.hash.split('?')[1] ?? ''); p.set('cat', t); if (k) p.set('ckind', k); else p.delete('ckind'); location.hash = `${location.hash.split('?')[0]}?${p}`; };
  const over = useApi<Overview>('/admin/catering/overview');      // answers while the switch is off too (on: false); a fault or a missing right is said
  if (over.error) return <Quiet r={over} title="Catering & Events" />;
  const on = over.data?.on !== false;
  return <Card title="Catering & Events" extra={<SwitchHere k="catering" />}>
    <p className="small">Caterers and event planners: who applied, what people booked, what LoopVib earned, and every change with its reason. Food, staff and travel money goes from the customer to the provider; only LoopVib’s own fees are counted here.</p>
    {over.data && !on ? <p className="small" role="status">Catering & Events is off: nobody sees it in the app, and the tabs open once it is on. Kinds, licences and the money rules can be prepared on their desks meanwhile.</p> : null}
    {on ? <><div className="row" style={{ flexWrap: 'wrap', alignItems: 'center' }}>
      <div className="tabs" role="tablist" aria-label="Catering & Events">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => go(k)}>{l}</button>)}</div>
      <label className="small" style={{ marginLeft: 'auto' }}>Kind<br /><select aria-label="Provider kind" value={kind} onChange={e => go(tab, e.target.value as Kind)}>{KINDS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
    </div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {tab === 'overview' ? <OverviewTab r={over} /> : tab === 'providers' ? <Providers kind={kind} /> : tab === 'kinds' ? <Kinds say={setMsg} /> : tab === 'licences' ? <LicencesTab say={setMsg} /> : tab === 'bookings' ? <Bookings kind={kind} say={setMsg} /> : tab === 'money' ? <MoneyTab kind={kind} /> : <AuditTab />}</> : null}
  </Card>;
}

function OverviewTab({ r }: { r: { data: Overview | null; error: string | null; reload: () => void } }) {
  const { Gate, Kpi } = KIT; const d = r.data;
  return <Gate rs={[r as never]}>{() => <>
    <div className="row mt" style={{ flexWrap: 'wrap' }}>
      <Kpi label="LoopVib fees this month" value={rs(d!.month.fees)} help="Platform fees on both sides and booking fees of bookings completed this month, to the company account." /><Kpi label="Commission this month" value={rs(d!.month.commission)} help="Commission owed by providers on bookings completed this month (fixed, %, guest or value slabs)." /><Kpi label="Subscriptions this month" value={rs(d!.month.subscriptions)} help="Provider plans paid this month (30, 180 or 365 days)." /><Kpi label="Owed by providers" value={rs(d!.month.owed)} tone={d!.month.owed > 0 ? 'warn' : undefined} help="LoopVib fees still unpaid by providers, mostly on bookings the customer paid outside." />
    </div>
    <div className="row mt" style={{ flexWrap: 'wrap' }}>
      <Kpi label="Open disputes" value={String(d!.open.disputes)} tone={d!.open.disputes ? 'warn' : undefined} help="Bookings one side disputed and nobody closed yet." /><Kpi label="Paid outside, to confirm" value={String(d!.open.outside)} tone={d!.open.outside ? 'warn' : undefined} help="Bookings where the customer says they paid the provider directly; staff confirm with the evidence on the Bookings tab." /><Kpi label="Refunds pending" value={String(d!.open.refunds)} tone={d!.open.refunds ? 'warn' : undefined} help="Bookings on refund pending: the payments desk sends the money back, then staff mark it refunded." />
    </div>
    <p className="small">Parts: {Object.entries(d!.parts).map(([k, v]) => `${k} ${v ? 'on' : 'off'}`).join(' · ')}</p>
    <div className="row mt" style={{ flexWrap: 'wrap', gap: 24 }}>
      <div><h4>Providers</h4>{Object.keys(d!.providers).length ? <dl>{Object.entries(d!.providers).map(([s, n]) => <div key={s} className="row"><dt className="small">{providerWord(s)}</dt><dd style={{ marginLeft: 'auto' }}>{n}</dd></div>)}</dl> : <p className="small">No provider yet.</p>}</div>
      <div><h4>Bookings</h4>{Object.keys(d!.bookings).length ? <dl>{Object.entries(d!.bookings).map(([s, n]) => <div key={s} className="row"><dt className="small">{stateWord(s)}</dt><dd style={{ marginLeft: 'auto' }}>{n}</dd></div>)}</dl> : <p className="small">No booking yet.</p>}</div>
    </div>
    <nav aria-label="Catering rules on other desks" className="row mt" style={{ flexWrap: 'wrap' }}>
      <a className="btn sm ghost" href={FEE_RULES_HREF}>Money rules (cater_*)</a><a className="btn sm ghost" href={PLANS_HREF}>Plans, side catering</a><a className="btn sm ghost" href={JOIN_FEES_HREF}>Registration fees</a><a className="btn sm ghost" href={TIMES_HREF}>Times and deadlines</a><a className="btn sm ghost" href={PAPER_RULES_HREF}>Papers asked and needed</a>
    </nav>
    <p className="small">Fees, commission, subscriptions and registration fees are rules with dates and history on those desks; nothing is typed here.</p>
  </>}</Gate>;
}

function Providers({ kind }: { kind: Kind }) {
  const { Gate } = KIT; const [state, setState] = useState(''); const [q, setQ] = useState(''); const [sent, setSent] = useState(''); const [skip, setSkip] = useState(0);
  useEffect(() => { const t = setTimeout(() => { setSent(q.trim()); setSkip(0); }, 350); return () => clearTimeout(t); }, [q]);
  const r = useApi<{ rows: Provider[]; total: number }>(`/admin/catering/providers?state=${state}&q=${encodeURIComponent(sent)}&skip=${skip}${kindQs(kind)}`);
  return <>
    <div className="row mt" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }}>
      <label className="small">Name, town, district<br /><input value={q} maxLength={60} onChange={e => setQ(e.target.value)} /></label>
      <label className="small">State<br /><select value={state} onChange={e => { setState(e.target.value); setSkip(0); }}><option value="">All</option>{[['draft', 'Pending'], ['sent', 'Under review'], ['open', 'Approved'], ['refused', 'Rejected'], ['paused', 'Suspended']].map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
    </div>
    <Gate rs={[r]}>{() => { const d = r.data!; return <>{d.rows.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Provider</th><th>Kind</th><th>Type</th><th>State</th><th>Offer</th><th>Papers</th><th>Plan</th><th>Website</th><th /></tr></thead><tbody>
      {d.rows.map(p => <tr key={p.id}><td>{p.name}<br /><span className="small">{[p.town, p.district, p.stateCode].filter(Boolean).join(', ')}{p.gstin ? ' · GST given' : ''}</span></td><td>{kindWord(p.kind)}</td><td>{p.type ?? ''}</td><td>{providerWord(p.state, p.reason)}{p.reason ? <><br /><span className="small">{p.reason}</span></> : null}</td>
        <td className="small">{p.menus} menus · {p.items} items · {p.team} people · {p.events.length} event types</td><td className="small">{p.papers.length ? p.papers.map(storePaper).join('; ') : 'None asked'}</td><td className="small">{p.plan ? `${p.plan.id} until ${when(p.plan.until)}` : 'None'}</td>
        <td className="small">{p.site ? <a href={p.site} target="_blank" rel="noreferrer">Own site</a> : null}{p.site && p.loopvibSite ? ' · ' : ''}{p.loopvibSite ? <a href={p.loopvibSite} target="_blank" rel="noreferrer">LoopVib Site</a> : null}</td>
        <td><a className="btn sm ghost" href={`#/shop?desk=sellers&q=${encodeURIComponent(p.name)}`}>Approve, reject, suspend, ask more</a></td></tr>)}
    </tbody></table></div> : <p className="small">No provider fits.</p>}
    <div className="row mt"><span className="small">{d.total} in all</span>{skip ? <button className="btn sm ghost" onClick={() => setSkip(Math.max(0, skip - 50))}>Before</button> : null}{skip + 50 < d.total ? <button className="btn sm ghost" onClick={() => setSkip(skip + 50)}>More</button> : null}</div></>; }}</Gate>
    <p className="small">A provider is a store: its approval, rejection, suspension and "more info needed" happen on the sellers desk, with a reason, as for every store.</p>
  </>;
}

/** The kinds document comes as {kinds}; a save sends only the lists that changed, and the server refuses anything it does not know. */
function useKinds() {
  const r = useApi<{ kinds: KindsDoc }>('/admin/catering/kinds'); const [draft, setDraft] = useState<Partial<KindsDoc>>({}); const [busy, setBusy] = useState(false);
  const d: KindsDoc | null = r.data ? { ...r.data.kinds, ...draft } : null; const dirty = Object.keys(draft).length > 0;
  const save = async (what: string, say: (m: string) => void, extra: Partial<KindsDoc> = {}) => { setBusy(true); say('');
    try { const body = { ...draft, ...extra }; const reason = await noted(what); await api('/admin/catering/kinds', { method: 'PUT', body: { kinds: body, reason } }); setDraft({}); r.reload(); say('Saved.'); } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  return { r, d, draft, setDraft, dirty, busy, save, undo: () => setDraft({}) };
}

function Kinds({ say }: { say: (m: string) => void }) {
  const { Gate } = KIT; const k = useKinds(); const [slabText, setSlabText] = useState<string | null>(null); const d = k.d;
  const save = () => { const s = slabText == null ? null : slabsOf(slabText); if (s?.problem) { say(s.problem); return; } k.save('Catering kinds: names and lists', say, s ? { slabs: s.slabs } : {}).then(() => setSlabText(null)); };
  return <Gate rs={[k.r]}>{() => <>
    <p className="small mt">Names only: what a provider may pick and what a customer may filter by. Money for any of these is a rule on the fee-rules desk. One name per line; a name already in use keeps its id, a new name gets one.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12, alignItems: 'flex-start' }}>
      {LISTS.map(([key, title, line, form]) => <label key={key} className="small" style={{ minWidth: 220 }}>{title}<br /><textarea rows={6} aria-label={title} value={linesOf(d![key] as Dict | string[] | undefined)} placeholder={line} onChange={e => k.setDraft({ ...k.draft, [key]: namesOf(e.target.value, k.r.data!.kinds[key] as Dict | string[] | undefined, form) })} /></label>)}
      <label className="small" style={{ minWidth: 160 }}>Guest-count bands<br /><textarea rows={6} aria-label="Guest-count bands" value={slabText ?? slabLines(d!.slabs)} placeholder={'1-25\n26-50\n51-100\n1001-'} onChange={e => setSlabText(e.target.value)} /><br />Bands only; the price of a band is a rule.</label>
    </div>
    <h4>Staffing suggestion</h4><p className="small">For each serving style and role: how many guests one person serves. The system suggests from it; the provider confirms. Empty = no suggestion.</p>
    {Object.keys(d!.styles ?? {}).length && Object.keys(d!.roles ?? {}).length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Style</th><th>Role</th><th>Guests per one</th></tr></thead><tbody>
      {staffingRows(d!.staffing, d!.styles, d!.roles).map(([st, ro, n]) => <tr key={st + ro}><td>{nameIn(d!.styles, st)}</td><td>{nameIn(d!.roles, ro)}</td><td><input type="number" min={0} max={10000} size={5} aria-label={`${nameIn(d!.styles, st)}, ${nameIn(d!.roles, ro)}: guests per one`} value={n} onChange={e => k.setDraft({ ...k.draft, staffing: withStaffing(d!.staffing, st, ro, e.target.value) })} /></td></tr>)}
    </tbody></table></div> : <p className="small">Add serving styles and team roles first.</p>}
    <div className="row mt"><button className="btn sm" disabled={k.busy || (!k.dirty && slabText == null)} onClick={save}>Save</button>{k.dirty || slabText != null ? <button className="btn sm ghost" disabled={k.busy} onClick={() => { k.undo(); setSlabText(null); }}>Undo changes</button> : null}</div>
  </>}</Gate>;
}

/** Which paper types each module shows to customers as a checked badge (never a file or a number), and the footer line under the provider pages of that module. What is asked or needed is the paper rules desk's. */
function LicencesTab({ say }: { say: (m: string) => void }) {
  const { Gate } = KIT; const k = useKinds(); const d = k.d;
  return <Gate rs={[k.r]}>{() => <>
    <p className="small mt">A tick means customers see "checked" for that paper type on a provider's page, only once staff checked it and it has not run out. The file and the number are never shown. Which types a module asks for and which are needed: <a href={PAPER_RULES_HREF}>the paper rules desk</a>.</p>
    <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Paper type</th>{MODULES.map(([m, n]) => <th key={m}>{n}</th>)}</tr></thead><tbody>
      {PAPERS.map(([p, n]) => <tr key={p}><td>{n}</td>{MODULES.map(([m]) => <td key={m}><input type="checkbox" aria-label={`${n}: shown in ${m}`} checked={shown(d!.licences, m, p)} onChange={e => k.setDraft({ ...k.draft, licences: withShown(d!.licences, m, p, e.target.checked) })} /></td>)}</tr>)}
    </tbody></table></div>
    <h4>Footer line per module</h4><p className="small">One line under the provider pages of a module, for example what the licence badges mean. Off, or empty, shows nothing.</p>
    {MODULES.map(([m, n]) => { const f = footerOf(d!.footer, m); return <div key={m} className="row" style={{ alignItems: 'flex-start', gap: 8 }}><label className="small" style={{ flex: 1 }}>{n}<br /><textarea rows={2} maxLength={FOOTER_MOST} aria-label={`${n} footer line`} value={f.text} onChange={e => k.setDraft({ ...k.draft, footer: withFooter(d!.footer, m, { text: e.target.value }) })} /></label>
      <label className="small"><input type="checkbox" checked={f.on} disabled={!f.text.trim()} onChange={e => k.setDraft({ ...k.draft, footer: withFooter(d!.footer, m, { on: e.target.checked }) })} /> Shown</label></div>; })}
    <div className="row mt"><button className="btn sm" disabled={k.busy || !k.dirty} onClick={() => k.save('Catering licences: what is shown and the footer lines', say)}>Save</button>{k.dirty ? <button className="btn sm ghost" disabled={k.busy} onClick={k.undo}>Undo changes</button> : null}</div>
  </>}</Gate>;
}

function Bookings({ kind, say }: { kind: Kind; say: (m: string) => void }) {
  const { Gate } = KIT; const [f, setF] = useState({ state: '', q: '', storeId: '', from: '', until: '' }); const [sent, setSent] = useState(f); const [skip, setSkip] = useState(0); const [open, setOpen] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const qs = new URLSearchParams({ state: sent.state, q: sent.q, storeId: sent.storeId, skip: String(skip), ...(dayMs(sent.from) ? { from: String(dayMs(sent.from)) } : {}), ...(dayMs(sent.until, true) ? { until: String(dayMs(sent.until, true)) } : {}) }).toString();
  const r = useApi<{ rows: Booking[]; total: number }>(`/admin/catering/bookings?${qs}${kindQs(kind)}`);
  const step = async (b: Booking, s: string) => { const w = STEPS.find(x => x[0] === s)!; setBusy(true); say('');
    try { const note = await noted(`${w[1]}: booking ${b.id} (${b.store.name})`); await api(`/admin/catering/bookings/${encodeURIComponent(b.id)}/${s}`, { method: 'POST', body: { note } }); r.reload(); say(`${w[1]}: done.`); } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  const set = (k: keyof typeof f, v: string) => setF(x => ({ ...x, [k]: v }));
  return <>
    <form className="row mt" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); setSent(f); setSkip(0); }}>
      <label className="small">Event or booking number<br /><input value={f.q} maxLength={60} onChange={e => set('q', e.target.value)} /></label>
      <label className="small">State<br /><select value={f.state} onChange={e => set('state', e.target.value)}><option value="">All</option>{Object.entries(STATE_WORDS).map(([s, w]) => <option key={s} value={s}>{w}</option>)}</select></label>
      <label className="small">Provider ID<br /><input value={f.storeId} size={10} maxLength={40} onChange={e => set('storeId', e.target.value)} /></label>
      <label className="small">Event from<br /><input type="date" value={f.from} onChange={e => set('from', e.target.value)} /></label><label className="small">Until<br /><input type="date" value={f.until} onChange={e => set('until', e.target.value)} /></label>
      <button className="btn sm">Search</button>
    </form>
    <Gate rs={[r]}>{() => { const d = r.data!; return <>{d.rows.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Booking</th><th>Kind</th><th>Event</th><th>When</th><th>Guests</th><th>Provider</th><th>State</th><th>To provider</th><th>LoopVib fees</th><th>Owed</th><th>Payment</th><th /></tr></thead><tbody>
      {d.rows.map(b => <tr key={b.id}><td><button className="btn sm ghost" aria-label={`Papers of booking ${b.id}`} onClick={() => setOpen(open === b.id ? null : b.id)}>{b.id}</button><br /><span className="small">{b.quotes} quotes · {b.papers.length} papers</span></td><td>{kindWord(b.kind)}</td><td>{b.what}</td><td className="small">{when(b.from)}<br />to {when(b.until)}</td><td>{b.guests ? `${b.guests.veg + b.guests.nonveg} (${b.guests.veg} veg)` : ''}</td>
        <td>{b.store.name}</td><td>{stateWord(b.state, b.says)}</td><td>{b.total != null ? rs(b.total) : 'No quote yet'}</td><td>{b.fees != null ? rs(b.fees) : ''}</td><td>{b.owed ? rs(b.owed) : ''}</td>
        <td className="small">{payWords(b.pay)}{b.refund ? `; refund ${rs(b.refund.back)}${b.refund.paidAt ? ' sent' : ' due'}` : ''}</td>
        <td><div className="row" style={{ flexWrap: 'wrap' }}>{stepsFor(b.state, !!b.pay?.said && b.pay.outsideOk == null).map(s => { const w = STEPS.find(x => x[0] === s)!; return <button key={s} className="btn sm ghost" title={w[2]} disabled={busy} onClick={() => step(b, s)}>{w[1]}</button>; })}</div></td></tr>)}
    </tbody></table></div> : <p className="small">No booking fits.</p>}
    <div className="row mt"><span className="small">{d.total} in all</span>{skip ? <button className="btn sm ghost" onClick={() => setSkip(Math.max(0, skip - 50))}>Before</button> : null}{skip + 50 < d.total ? <button className="btn sm ghost" onClick={() => setSkip(skip + 50)}>More</button> : null}</div>
    {open ? <Papers b={d.rows.find(x => x.id === open)} say={say} /> : null}</>; }}</Gate>
    <p className="small">Every press asks for a note, which is the reason in the audit. Money moves only through the payments desk; "Mark refunded" is for after it shows the money went back.</p>
  </>;
}

/** The PDFs of one booking, made on the server and never changed once made: listed from the booking row and opened here. */
function Papers({ b, say }: { b: Booking | undefined; say: (m: string) => void }) {
  const { Card } = KIT; if (!b) return null;
  const open = async (p: Paper) => { say(''); try { await downloadCsv(`/admin/catering/bookings/${encodeURIComponent(b.id)}/papers/${encodeURIComponent(p.kind)}.pdf${p.v ? `?v=${p.v}` : ''}`, `${p.kind}-${p.no}.pdf`); } catch (e) { say((e as Error).message); } };
  return <Card title={`Papers of booking ${b.id}`}>{b.papers.length ? <table className="table"><thead><tr><th>Paper</th><th>Number</th><th>Made</th><th /></tr></thead><tbody>
    {b.papers.map(p => <tr key={p.kind + p.no}><td>{paperWord(p.kind)}{p.v && p.v > 1 ? ` (version ${p.v})` : ''}</td><td>{p.no}</td><td>{when(p.at)}</td><td><button className="btn sm ghost" onClick={() => open(p)}>Open PDF</button></td></tr>)}
  </tbody></table> : <p className="small">No paper yet. The quotation comes with the first quote, the confirmation when the booking is confirmed.</p>}</Card>;
}

function MoneyTab({ kind }: { kind: Kind }) {
  const { Gate, Kpi } = KIT; const [month, setMonth] = useState(monthNow()); const r = useApi<Money>(`/admin/catering/money?month=${month}${kindQs(kind)}`);
  const table = (title: string, xs: MoneyRow[], none: string) => <><h4>{title} · {rs(sum(xs))}</h4>{xs.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Completed</th><th>Provider</th><th>What</th><th>Booking</th><th>Amount</th><th>Tax in it</th></tr></thead><tbody>
    {xs.map((x, i) => <tr key={i}><td>{when(x.at)}</td><td className="small">{x.storeId}</td><td>{x.name}</td><td className="small">{x.bid}</td><td>{rs(x.amount)}</td><td>{rs(x.tax)}</td></tr>)}</tbody></table></div> : <p className="small">{none}</p>}</>;
  return <>
    <label className="small mt">Month<br /><input type="month" value={month} onChange={e => setMonth(e.target.value || monthNow())} /></label>
    <Gate rs={[r]}>{() => { const d = r.data!; return <>
      <div className="row mt" style={{ flexWrap: 'wrap' }}><Kpi label="Platform and booking fees" value={rs(d.sums.fees)} help="Lines the customer paid to LoopVib on bookings completed this month." /><Kpi label="Commission" value={rs(d.sums.commission)} help="Lines the provider owes LoopVib on bookings completed this month." /><Kpi label="Plans started" value={String(d.subscriptions.length)} help="Provider plans (side catering) that began this month." /><Kpi label="Owed by providers" value={rs(d.sums.owed)} tone={d.sums.owed > 0 ? 'warn' : undefined} help="Commission not yet settled on completed bookings, all months." /></div>
      <p className="small">Only LoopVib’s own income is here, to the company account. Food, staff, travel and equipment money went from the customer to the provider and is not LoopVib’s.</p>
      {table('Platform and booking fees', d.fees, 'No fee this month.')}{table('Commission', d.commission, 'No commission this month.')}
      <h4>Plans started this month</h4>{d.subscriptions.length ? <table className="table"><thead><tr><th>Provider</th><th>Plan</th><th>From</th><th>Until</th><th>State</th></tr></thead><tbody>{d.subscriptions.map((x, i) => <tr key={i}><td className="small">{x.storeId}</td><td>{x.planId}</td><td>{when(x.from)}</td><td>{when(x.until)}</td><td>{x.state}</td></tr>)}</tbody></table> : <p className="small">None this month. Plans and their prices: <a href={PLANS_HREF}>the plans desk</a>.</p>}
      <h4>Owed by providers · {rs(d.sums.owed)}</h4>{d.owed.length ? <table className="table"><thead><tr><th>Provider</th><th>Amount</th></tr></thead><tbody>{d.owed.map(x => <tr key={x.storeId}><td className="small">{x.storeId}</td><td>{rs(x.amount)}</td></tr>)}</tbody></table> : <p className="small">Nobody owes anything.</p>}
      <h4>Paid outside LoopVib</h4><p className="small">The customer says they paid the provider directly, as the admin allowed. Confirmed on the Bookings tab with evidence; LoopVib’s fee is tracked above as owed until the provider pays it.</p>
      {d.outside.length ? <table className="table"><thead><tr><th>Booking</th><th>Provider</th><th>Said</th><th>Confirmed by the provider</th><th>Staff</th><th>Owed to LoopVib</th></tr></thead><tbody>{d.outside.map(x => <tr key={x.bid}><td className="small">{x.bid}</td><td className="small">{x.storeId}</td><td>{Object.keys(x.said).join(', ')}</td><td>{Object.keys(x.confirmed).join(', ') || 'Not yet'}</td><td>{x.ok === true ? 'Accepted' : x.ok === false ? 'Not accepted' : 'To check'}</td><td>{rs(x.owed)}</td></tr>)}</tbody></table> : <p className="small">None this month.</p>}
    </>; }}</Gate>
  </>;
}

function AuditTab() {
  const { Gate } = KIT; const [f, setF] = useState({ storeId: '', bid: '' }); const [sent, setSent] = useState(f); const [skip, setSkip] = useState(0);
  const r = useApi<{ rows: Audit[]; total: number }>(`/admin/catering/audit?storeId=${encodeURIComponent(sent.storeId)}&bid=${encodeURIComponent(sent.bid)}&skip=${skip}`);
  return <>
    <form className="row mt" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); setSent(f); setSkip(0); }}>
      <label className="small">Provider ID<br /><input value={f.storeId} size={10} maxLength={40} onChange={e => setF({ ...f, storeId: e.target.value })} /></label><label className="small">Booking ID<br /><input value={f.bid} size={10} maxLength={40} onChange={e => setF({ ...f, bid: e.target.value })} /></label><button className="btn sm">Show</button>
    </form>
    <Gate rs={[r]}>{() => { const d = r.data!; return <>
      {d.rows.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>When</th><th>Who</th><th>What</th><th>Provider</th><th>Booking</th><th>Was</th><th>Became</th><th>Reason</th></tr></thead><tbody>
        {d.rows.map((a, i) => <tr key={i}><td>{when(a.at)}</td><td>{a.who}</td><td>{a.what}</td><td className="small">{a.storeId ?? ''}</td><td className="small">{a.bid ?? ''}</td><td className="small">{a.old ?? ''}</td><td className="small">{a.new ?? ''}</td><td className="small">{a.reason ?? ''}</td></tr>)}
      </tbody></table></div> : <p className="small">Nothing was changed yet.</p>}
      <div className="row mt"><span className="small">{d.total} in all</span>{skip ? <button className="btn sm ghost" onClick={() => setSkip(Math.max(0, skip - 100))}>Before</button> : null}{skip + 100 < d.total ? <button className="btn sm ghost" onClick={() => setSkip(skip + 100)}>More</button> : null}</div>
    </>; }}</Gate>
    <p className="small">Who, when, old, new and the reason, for every change to a provider, a kind list, a booking or a rule of this part. The same rows stand in the whole audit log.</p>
  </>;
}

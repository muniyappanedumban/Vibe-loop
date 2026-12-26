/* LoopVib for Enterprise: the staff desk (owner approved 13 Dec). Requests from businesses, the companies that were opened, and the
   starting templates by business type. Server: /admin/ent/* (backend/app/enterprise_admin.py), permission marketing; spending limits
   need finance. Everything answers 404 while the `enterprise` switch is off, and this page then says so. Each change asks for a reason. */
import { CompanySignIn } from './EnterpriseSso';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { Off } from '../TurnOn';
import { ask, sure } from '../Ask';
import { Prices } from './EnterprisePrices';
import { keptName, TYPES, LIMIT_NAMES, featureName, limitsPatch, reasonOk, rupees, stateActions, statusWords, type EntCompany, type EntRequest, type EntTemplate } from '../enterpriseDesk';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const failed = (e: unknown) => (e instanceof Error ? e.message : 'the server refused');
type Say = (m: string) => void;

function Requests({ say }: { say: Say }) {
  const { Card, Pill } = KIT; const first = useUrgentFirst('companies'); const [status, setStatus] = useState('new');
  const q = useApi<{ items: EntRequest[]; waiting: number }>(`/admin/ent/requests?status=${status}`); const [busy, setBusy] = useState(false);
  const decide = async (r: EntRequest, decision: 'approve' | 'more' | 'reject', template = '') => {
    if (decision === 'approve' && !await sure(`Open a company panel for ${r.companyName}? Its limits start from the ${template || r.type} template and nothing can be spent until finance sets a spending limit.`)) return;
    const typed = await ask(decision === 'approve' ? 'Note for the audit log (optional)' : decision === 'more' ? 'What is missing? The business sees this.' : 'Why not? The business sees this.');
    if (typed === null || typed === undefined) { say('Cancelled: nothing was changed.'); return; }      // Cancel never approves
    const note = typed.trim();
    if (decision !== 'approve' && !reasonOk(note)) { say('Not sent: write at least 3 characters.'); return; }
    setBusy(true);
    try { await api(`/admin/ent/requests/${encodeURIComponent(r.id)}`, { method: 'POST', body: { decision, note, template } }); say(`${r.companyName}: ${decision === 'approve' ? 'company panel opened' : decision === 'more' ? 'asked for more' : 'not approved'}.`); q.reload(); }
    catch (e) { say(`${r.companyName} was not changed: ${failed(e)}`); } finally { setBusy(false); }
  };
  return <Card title={`Requests${q.data ? ` · ${q.data.waiting} waiting` : ''}`} extra={<div className="tabs">{[['new', 'New'], ['more', 'Asked for more'], ['approved', 'Approved'], ['rejected', 'Not approved'], ['all', 'All']].map(([k, l]) => <button key={k} className={status === k ? 'on' : ''} aria-pressed={status === k} onClick={() => setStatus(k)}>{l}</button>)}</div>}>
    {q.error ? <Off r={q} /> : !q.data ? <p className="muted">Loading…</p> : !q.data.items.length ? <p className="muted">No requests here.</p> :
      <table><thead><tr><th>Company</th><th>Type</th><th>Brands</th><th>Branches</th><th>What they need</th><th>Asked</th><th>Status</th><th /></tr></thead><tbody>
        {first(q.data.items, r => r.status === 'new' && r.id).map(r => <tr key={r.id}>
          <td><b>{r.companyName}</b>{keptName(r) ? <small>Existing business: {keptName(r)}. The panel keeps this name.</small> : null}<small>{r.handle ? `@${r.handle.replace(/^@/, '')} · ` : ''}{r.email}{r.gstin ? ` · GSTIN ${r.gstin}` : ''}</small>{r.status === 'new' ? <WorkLine q="companies" id={r.id} at={r.at} label={r.companyName} /> : null}</td>
          <td>{codeWord(r.type)}</td><td>{r.brands}</td><td>{r.branches}</td><td style={{ maxWidth: 280, overflowWrap: 'anywhere' }}>{r.need}{r.note ? <small>Staff note: {r.note}</small> : null}</td><td>{when(r.at)}</td>
          <td><Pill tone={r.status === 'rejected' ? 'red' : r.status === 'approved' ? 'mint' : 'gray'}>{r.status === 'more' ? 'asked for more' : r.status === 'rejected' ? 'not approved' : r.status}</Pill></td>
          <td>{r.status === 'new' || r.status === 'more' ? <span className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
            <select aria-label={`Template for ${r.companyName}`} defaultValue={r.type} id={`tpl-${r.id}`}>{TYPES.map(([k, l]) => <option key={k} value={k}>{l} template</option>)}</select>
            <button className="btn sm" disabled={busy} onClick={() => decide(r, 'approve', (document.getElementById(`tpl-${r.id}`) as HTMLSelectElement | null)?.value ?? '')}>Approve</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => decide(r, 'more')}>Ask for more</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => decide(r, 'reject')}>Don't approve</button></span> : null}</td>
        </tr>)}</tbody></table>}
  </Card>;
}

function CompanyCard({ id, say, onChange }: { id: string; say: Say; onChange: () => void }) {
  const { Card, Pill, Toggle } = KIT; const q = useApi<EntCompany>(`/admin/ent/companies/${encodeURIComponent(id)}`);
  const act = useApi<{ items: { id: string; who: string; action: string; target: string; note: string; at: number }[] }>(`/admin/ent/companies/${encodeURIComponent(id)}/activity`);
  const [typed, setTyped] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false);
  if (q.error) return <Card title="Company"><Off r={q} /></Card>;
  const c = q.data; if (!c) return <Card title="Company"><p className="muted">Loading…</p></Card>;
  const closed = c.status === 'closed';
  const send = async (what: string, path: string, method: 'PUT' | 'POST', body: Record<string, unknown>) => {
    const reason = (await ask(`Reason for ${what} (kept in the company's activity)`) ?? '').trim();
    if (!reasonOk(reason)) { say('Not changed: a reason of at least 3 characters is needed.'); return; }
    setBusy(true);
    try { const r = await api<{ approvalRequired?: boolean }>(path, { method, body: { ...body, reason } }); say(r?.approvalRequired ? `${c.name}: the change waits for a second person to approve it.` : `${c.name}: saved.`); setTyped({}); q.reload(); act.reload(); onChange(); }
    catch (e) { if (e instanceof ApprovalPending) { say(`${c.name}: the change waits for a second person to approve it in Approvals.`); setTyped({}); act.reload(); } else say(`${c.name} was not changed: ${failed(e)}`); } finally { setBusy(false); }
  };
  const base = `/admin/ent/companies/${encodeURIComponent(c.id)}`;
  const saveLimits = () => { const p = limitsPatch(c.limits, typed); if (typeof p === 'string') { say(p); return; } if (!p) { say('Nothing was changed.'); return; } void send('changing the limits', base, 'PUT', { limits: p }); };
  return <Card title={c.name || c.id} extra={<Pill tone={c.status === 'on' ? 'mint' : c.status === 'frozen' ? 'gray' : 'red'}>{statusWords(c.status)}</Pill>}>
    <p className="muted">{codeWord(c.type)} · {c.branches} branches · opened {when(c.at)}{c.businessStatus ? ` · business account ${c.businessStatus}` : ''}</p>
    <h3 className="zmh">What this company may use</h3>
    <p className="muted small">A part works only when it is on here and its switch for everyone is on too.</p>
    {Object.keys(c.features).map(k => <div key={k} className="frow"><div className="grow"><b>{featureName(k)}</b></div>
      <Toggle label={`${featureName(k)} for ${c.name}`} disabled={busy || closed} on={c.features[k]} onClick={() => send(`turning ${featureName(k)} ${c.features[k] ? 'off' : 'on'}`, base, 'PUT', { features: { [k]: !c.features[k] } })} /></div>)}
    <h3 className="zmh">Limits</h3>
    <p className="muted small">Spending limits are set by finance staff, and a higher limit may wait for a second person. A monthly spend of ₹0 means nothing may be spent. "Second person approves above ₹0" means every spend needs a second person.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>{LIMIT_NAMES.map(([k, label, money]) => <label key={k} className="small">{label}<small>Now {money ? rupees(c.limits[k]) : c.limits[k]}</small>
      <input inputMode={money ? 'decimal' : 'numeric'} disabled={closed} value={typed[k] ?? ''} placeholder="New value" style={{ width: 150 }} onChange={e => setTyped({ ...typed, [k]: e.target.value })} /></label>)}</div>
    <div className="row" style={{ gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
      <button className="btn sm" disabled={busy || closed} onClick={saveLimits}>Save limits</button>
      {stateActions(c.status).map(([k, l]) => <button key={k} className="btn sm ghost" disabled={busy} onClick={async () => { if (k !== 'resume' && !await sure(k === 'close' ? `Close ${c.name} for good? This cannot be opened again. Do it only after the final invoice and the data export.` : `Freeze ${c.name}? Its people cannot use the company panel until it is resumed.`)) return; void send(k === 'freeze' ? 'freezing' : k === 'resume' ? 'resuming' : 'closing', `${base}/${k}`, 'POST', {}); }}>{l}</button>)}
    </div>
    <h3 className="zmh">Activity</h3>
    {act.error ? <Off r={act} /> : !act.data?.items.length ? <p className="muted">Nothing yet.</p> :
      <table><thead><tr><th>When</th><th>Who</th><th>What</th><th>Note</th></tr></thead><tbody>{act.data.items.slice(0, 30).map(a => <tr key={a.id}><td>{when(a.at)}</td><td>{a.who}</td><td>{a.action}{a.target ? ` · ${a.target}` : ''}</td><td style={{ overflowWrap: 'anywhere' }}>{a.note}</td></tr>)}</tbody></table>}
  </Card>;
}

function Companies({ say }: { say: Say }) {
  const { Card, Pill } = KIT; const [text, setText] = useState(''); const [find, setFind] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const q = useApi<{ items: EntCompany[] }>(`/admin/ent/companies?q=${encodeURIComponent(find)}`);
  return <>
    <Card title="Companies" extra={<form className="row" style={{ gap: 6 }} onSubmit={e => { e.preventDefault(); setFind(text.trim()); }}><input aria-label="Company name" placeholder="Company name" value={text} maxLength={60} onChange={e => setText(e.target.value)} /><button className="btn sm ghost">Find</button></form>}>
      {q.error ? <Off r={q} /> : !q.data ? <p className="muted">Loading…</p> : !q.data.items.length ? <p className="muted">{find ? 'No company with that name.' : 'No company has been opened yet. Approve a request to open one.'}</p> :
        <table><thead><tr><th>Company</th><th>Type</th><th>Branches</th><th>Spend each month</th><th>Status</th><th /></tr></thead><tbody>
          {q.data.items.map(c => <tr key={c.id}><td><b>{c.name || c.id}</b></td><td>{codeWord(c.type)}</td><td>{c.branches}</td><td>{rupees(c.limits.monthlySpend)}</td>
            <td><Pill tone={c.status === 'on' ? 'mint' : c.status === 'frozen' ? 'gray' : 'red'}>{statusWords(c.status)}</Pill></td>
            <td><button className="btn sm ghost" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? null : c.id)}>{open === c.id ? 'Close' : 'Open'}</button></td></tr>)}</tbody></table>}
    </Card>
    {open ? <CompanyCard key={open} id={open} say={say} onChange={q.reload} /> : null}
  </>;
}

/** The server refuses these two in a template (400): a new company always starts at 0. */
const SPEND = ['monthlySpend', 'approvalAbove'];

function TemplateEdit({ type, name, t, all, say, done }: { type: string; name: string; t: EntTemplate; all: string[]; say: Say; done: () => void }) {
  const [feats, setFeats] = useState<string[]>(t.features); const [km, setKm] = useState(String(t.radiusM / 1000)); const [typed, setTyped] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false);
  const save = async () => {
    const p = limitsPatch(t.limits, typed); if (typeof p === 'string') { say(p); return; }
    const radiusM = Math.round(Number(km) * 1000); if (!/^\d{1,3}(\.\d{1,3})?$/.test(km.trim()) || radiusM > 100000) { say('Radius: write kilometres from 0 to 100.'); return; }
    const reason = (await ask(`Reason for changing the ${name} template (kept in the audit log)`) ?? '').trim();
    if (!reasonOk(reason)) { say('Not changed: a reason of at least 3 characters is needed.'); return; }
    setBusy(true);
    try { await api(`/admin/ent/templates/${type}`, { method: 'PUT', body: { features: feats, radiusM, limits: Object.fromEntries(Object.entries({ ...t.limits, ...(p ?? {}) }).filter(([k]) => !SPEND.includes(k))), reason } }); say(`${name} template saved. It applies to companies opened from now on.`); done(); }
    catch (e) { say(`The ${name} template was not changed: ${failed(e)}`); } finally { setBusy(false); }
  };
  return <div className="reviewbox">
    <b>{name} template</b>
    <div className="row" style={{ flexWrap: 'wrap', gap: 10, marginTop: 8 }}>{all.map(k => <label key={k} className="small"><input type="checkbox" checked={feats.includes(k)} onChange={e => setFeats(e.target.checked ? [...feats, k] : feats.filter(x => x !== k))} /> {featureName(k)}</label>)}</div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12, marginTop: 8 }}>
      <label className="small">Radius (km)<input inputMode="decimal" value={km} style={{ width: 110 }} onChange={e => setKm(e.target.value)} /></label>
      {LIMIT_NAMES.filter(([k]) => !SPEND.includes(k)).map(([k, label, money]) => <label key={k} className="small">{label}<small>Now {money ? rupees(t.limits[k]) : t.limits[k]}</small><input inputMode={money ? 'decimal' : 'numeric'} placeholder="New value" value={typed[k] ?? ''} style={{ width: 150 }} onChange={e => setTyped({ ...typed, [k]: e.target.value })} /></label>)}</div>
    <p className="muted small">Spending limits are not part of a template. Every new company starts at ₹0 and finance staff set them on the company.</p>
    <div className="row" style={{ gap: 8, marginTop: 10 }}><button className="btn sm" disabled={busy} onClick={save}>Save template</button><button className="btn sm ghost" onClick={done}>Cancel</button></div>
  </div>;
}

/** Enterprise help pages are ordinary Help Centre articles in the "LoopVib for Enterprise" category: staff edit them and turn each one on or off in Help Centre. */
function HelpPages({ say }: { say: Say }) {
  const { Card } = KIT; const [busy, setBusy] = useState(false);
  const add = async () => {
    if (!await sure('Add the starter Enterprise help pages? Pages that already exist are left as they are.')) return;
    setBusy(true);
    try { const r = await api<{ pages: string[]; shown: boolean }>('/admin/ent/help/starter', { method: 'POST' }); say(`${r.pages.length ? `${r.pages.length} help pages added.` : 'No pages were added: they are all there already.'} ${r.shown ? 'People can read them now.' : 'People cannot read them yet: the "entHelp" switch is off.'}`); }
    catch (e) { say(`The help pages were not added: ${failed(e)}`); } finally { setBusy(false); }
  };
  return <Card title="Help pages">
    <p className="muted small">Step-by-step pages for companies: asking for a panel, branches, adding many branches from a file, people, limits, and a frozen company. They are shown to people only while the "entHelp" switch is on.</p>
    <p className="muted small">To change a page or turn one page off, open Help Centre and choose the category "LoopVib for Enterprise". This needs the content permission.</p>
    <div className="row" style={{ gap: 8, marginTop: 10 }}><button className="btn sm" disabled={busy} onClick={add}>Add starter help pages</button></div>
  </Card>;
}

function Templates({ say }: { say: Say }) {
  const { Card } = KIT; const q = useApi<{ items: Record<string, EntTemplate>; features: string[] }>('/admin/ent/templates'); const [edit, setEdit] = useState<string | null>(null);
  return <Card title="Starting templates">
    <p className="muted">What a new company gets when its request is approved, by business type. Staff can change each company afterwards. Changing a template does not change companies that are already open.</p>
    {q.error ? <Off r={q} /> : !q.data ? <p className="muted">Loading…</p> : <>
      <table><thead><tr><th>Type</th><th>Turned on</th><th>Radius</th><th>Brands</th><th>Branches</th><th>People</th><th>Spend each month</th><th /></tr></thead><tbody>
        {TYPES.filter(([k]) => q.data!.items[k]).map(([k, l]) => { const t = q.data!.items[k]; return <tr key={k}><td><b>{l}</b></td><td style={{ maxWidth: 320 }}>{t.features.map(featureName).join(', ')}</td><td>{(t.radiusM / 1000).toLocaleString('en-IN')} km</td><td>{t.limits.brands}</td><td>{t.limits.branches}</td><td>{t.limits.people}</td><td>{rupees(t.limits.monthlySpend)}</td>
          <td><button className="btn sm ghost" onClick={() => setEdit(edit === k ? null : k)}>{edit === k ? 'Close' : 'Change'}</button></td></tr>; })}</tbody></table>
      {edit && q.data.items[edit] ? <TemplateEdit key={edit} type={edit} name={TYPES.find(x => x[0] === edit)![1]} t={q.data.items[edit]} all={q.data.features} say={say} done={() => { setEdit(null); q.reload(); }} /> : null}</>}
  </Card>;
}

export function Enterprise() {
  const { Card } = KIT; const [tab, setTab] = useState<'requests' | 'companies' | 'templates' | 'prices' | 'sso' | 'help'>('requests'); const [msg, setMsg] = useState<string | null>(null);
  const probe = useApi<unknown>('/admin/ent/templates');
  if (probe.error) return <Card title="LoopVib for Enterprise"><Off r={probe} title="LoopVib for Enterprise" /></Card>;
  return <>
    <div className="tabs" role="tablist" aria-label="Enterprise">{([['requests', 'Requests'], ['companies', 'Companies'], ['templates', 'Templates'], ['prices', 'Prices'], ['sso', 'Company sign-in'], ['help', 'Help pages']] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>
    {msg ? <p className="muted" role="status">{msg}</p> : null}
    {tab === 'requests' ? <Requests say={setMsg} /> : tab === 'companies' ? <Companies say={setMsg} /> : tab === 'templates' ? <Templates say={setMsg} /> : tab === 'prices' ? <Prices say={setMsg} /> : tab === 'sso' ? <CompanySignIn say={setMsg} /> : <HelpPages say={setMsg} />}
  </>;
}

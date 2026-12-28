/* EM-07 Vibe Desk (support perm): support-ticket queue by department, conversation with internal notes, canned replies
   in the user's language, status / priority / department, merge and link, departments + routing rules, and reports
   (per agent, CSAT, low ratings, pending by department). Backed by /admin/support/* (support_desk.py). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { Off } from '../TurnOn';
import { SupportProblems } from './SupportProblems';
import { Bills } from './PersonBilling';
import { due, ruleLine, rulesProblem, STEPS, WHEN_WORDS, DO_WORDS, type AgeRule, type Sla } from '../supportDue';
import { codeWord } from '../plainWords';
import { SavedFilterBar } from './SavedFilterBar';
import { Fresh } from '../Fresh';
import { PageActions } from '../PageHead';
import { KindReport, KindTimes, TicketAbout, type KindParts } from './SupportKinds';

type Row = { tags?: string[]; personFirst?: boolean; id: string; ticket: string; status: string; priority: string; category: string; module: string | null; subject: string | null;
  department: string | null; assignee: string | null; possibleDuplicateOf: string | null; updatedAt: number; sla?: Sla };
type Msg = { at: number; from: string; by: string | null; text: string; internal?: boolean };
type Ticket = Row & KindParts & { evidence?: string[];  reporter?: { id: string } | null; details: string; conversation: Msg[]; related: string[]; live?: boolean; mergedInto: string | null; rating: { stars: number; note: string } | null; campaign?: { id: string; name: string; what: string; status: string; free: boolean } };
type Dept = { id: string; name: string };
type Rule = { tags?: string[]; priority?: string | null; on?: boolean; department: string | null; category?: string | null; module?: string | null; keyword?: string | null };
type Report = { file?: boolean; onlyNewest?: number | null; tickets: number; pendingByDepartment: Record<string, number>; csat: { ratings: number; average: number | null; distribution: Record<string, number> };
  lowRatings: { id: string; ticket: string; stars: number; note: string; subject: string | null }[];
  agents: { agent: string; tickets: number; resolved: number; avgFirstResponseMs: number | null; avgResolutionMs: number | null; avgRating: number | null }[] };
const WORDS: Record<string, string> = { open: 'New', assigned: 'Assigned', reviewing: 'In progress', waiting: 'Waiting for the member', internal: 'Waiting for our team', escalated: 'Escalated', actioned: 'Resolved', closed: 'Closed', reopened: 'Reopened' };
const STATUSES = Object.keys(WORDS);
const hrs = (ms: number | null) => ms == null ? '—' : `${Math.round(ms / 360000) / 10} h`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function SupportDesk() {
  const { Card } = KIT;
  const [tab, setTab] = useState<'queue' | 'problems' | 'setup' | 'reports'>('queue'); const [msg, setMsg] = useState<string | null>(null);
  const go = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { try { await fn(); setMsg(ok); after?.(); } catch (e) { setMsg((e as Error).message); } };
  return <div className="grid">
    <Card title="Vibe Desk" extra={<div className="row">{(['queue', 'problems', 'setup', 'reports'] as const).map(t =>
      <button key={t} className={'btn sm ' + (tab === t ? 'prism' : 'ghost')} aria-pressed={tab === t} onClick={() => setTab(t)}>{{ queue: 'Tickets', problems: 'Repeated problems', setup: 'Departments & routing', reports: 'Reports' }[t]}</button>)}</div>}>
      <p className="note">Support tickets share one system with Speak Up. A ticket holds only what the person sent — never their chats.</p>
      {msg && <p className="small" role="status">{msg}</p>}
    </Card>
    {tab === 'queue' && <Queue go={go} />}{tab === 'problems' && <SupportProblems />}{tab === 'setup' && <><Setup go={go} /><KindTimes go={go} /><AgeRules go={go} /></>}{tab === 'reports' && <><Reports /><KindReport /></>}
  </div>;
}
type Go = (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>;

function Queue({ go }: { go: Go }) {
  const { Card, Gate, Pill } = KIT;
  const [dept, setDept] = useState(''); const [status, setStatus] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const depts = useApi<Dept[]>('/admin/support/departments');
  const q = useApi<Row[]>(`/admin/support/queue?${dept ? `department=${dept}&` : ''}${status ? `status=${status}` : ''}`);
  return <>
    <Card title="Queue" extra={<div className="row">
      <select aria-label="Department" value={dept} onChange={e => setDept(e.target.value)}><option value="">All departments</option>{depts.data?.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
      <select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}><option value="">All open</option>{STATUSES.map(s => <option key={s} value={s}>{WORDS[s]}</option>)}</select></div>}>
      <SavedFilterBar table="support" f={{ dept: [dept, setDept], status: [status, setStatus] }} />
      <Gate rs={[q]}>{() => q.data!.length === 0 ? <p className="muted">No tickets.</p> : <table className="tbl"><thead><tr><th>Ticket</th><th>Subject</th><th>Dept</th><th>Status</th><th>Due</th><th>Assignee</th></tr></thead><tbody>
        {q.data!.map(t => <tr key={t.id} tabIndex={0} onKeyDown={e => { if (e.key === 'Enter') setOpen(t.id); }} onClick={() => setOpen(t.id)} style={{ cursor: 'pointer' }}>
          <td>{t.ticket}<div className="muted small">{codeWord(t.module)} · {codeWord(t.category)}</div></td>
          <td>{t.personFirst ? <div><Pill tone="red">Person first</Pill></div> : null}{t.subject}{t.tags?.length ? <div className="muted small">{t.tags.join(' · ')}</div> : null}{t.possibleDuplicateOf && <div><Pill tone="amber">maybe duplicate of {t.possibleDuplicateOf}</Pill></div>}</td>
          <td>{t.department ?? '—'}</td><td><Pill tone={t.priority === 'high' || t.priority === 'urgent' ? 'red' : 'gray'}>{WORDS[t.status] ?? t.status}</Pill></td><td>{(d => d.text ? <Pill tone={d.late ? 'red' : 'gray'}>{d.text}</Pill> : null)(due(t.sla, Date.now()))}</td><td>{t.assignee ?? 'Nobody'}</td></tr>)}
      </tbody></table>}</Gate>
    </Card>
    {open && <TicketView key={open} id={open} depts={depts.data ?? []} go={go} reload={q.reload} />}
  </>;
}

function TicketView({ id, depts, go, reload }: { id: string; depts: Dept[]; go: Go; reload: () => void }) {
  const { Card, Gate, Pill } = KIT;
  const full = useApi<Ticket>(`/admin/support/tickets/${id}/view`);
  const live = full.data?.live === true, refresh = full.reload;      // EM-06-025 live chat: the person's answers appear by themselves (features.liveSupport, OFF)
  useEffect(() => { if (!live) return; const t = setInterval(() => { if (!document.hidden) refresh(); }, 8000); return () => clearInterval(t); }, [live, refresh]);
  const canned = useApi<{ id: string; title: string; texts?: Record<string, string> }[]>('/admin/speakup/canned');
  const [text, setText] = useState(''); const [internal, setInternal] = useState(false); const [wait, setWait] = useState(false);
  const [cid, setCid] = useState(''); const [lang, setLang] = useState('en'); const [into, setInto] = useState(''); const [who, setWho] = useState('');
  const assign = (handle: string | null) => go(() => api(`/admin/speakup/${id}/assign`, { method: 'POST', body: { handle } }), handle ? `Assigned to ${handle}` : 'Nobody is assigned now', () => { setWho(''); after(); });
  const after = () => { full.reload(); reload(); };
  const [sending, setSending] = useState(false);
  const reply = async () => { setSending(true); await go(() => api(`/admin/support/tickets/${id}/reply`, { method: 'POST', body: cid ? { cannedId: cid, lang, internal, waitForUser: wait } : { text, internal, waitForUser: wait } }),
    internal ? 'Note added' : 'Reply sent', () => { setText(''); setCid(''); after(); }); setSending(false); };
  const set = (body: object) => go(() => api(`/admin/support/tickets/${id}/set`, { method: 'POST', body }), 'Saved successfully.', after);
  return <Gate rs={[full]}>{() => { const x = full.data!; return <Card title={`${x.ticket} · ${x.subject ?? ''}`}>
    <TicketAbout x={x} onKind={k => go(() => api(`/admin/support/tickets/${id}/kind`, { method: 'POST', body: { kind: k } }), 'Saved successfully.', after)} />
    <p>{x.details}</p>
    {x.campaign ? <p className="note">About the ad “{x.campaign.name}” ({x.campaign.free ? 'free ad' : 'paid ad'}, {x.campaign.status} when they asked). ID {x.campaign.id}. <a className="link" href="#/campaigns">Ads and review</a>{x.campaign.what === 'refund' ? <> · <a className="link" href="#/refunds">Refunds</a></> : null}</p> : null}
    {x.mergedInto && <p className="note">Merged into {x.mergedInto}.</p>}
    {x.rating && <p className="note">Rated {x.rating.stars}/5{x.rating.note ? ` — “${x.rating.note}”` : ''}</p>}
    <div className="row wrap">
      <select aria-label="Status" value={x.status} onChange={e => set({ status: e.target.value })}>{STATUSES.map(s => <option key={s} value={s}>{WORDS[s]}</option>)}</select>
      <select aria-label="Priority" value={x.priority} onChange={e => set({ priority: e.target.value })}>{['urgent', 'high', 'normal'].map(s => <option key={s} value={s}>{codeWord(s)}</option>)}</select>
      <select aria-label="Department" value={x.department ?? ''} onChange={e => set({ department: e.target.value })}><option value="">No department</option>{depts.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
    </div>
    <div className="row wrap mt">
      <span className="small">Assigned to <b>{x.assignee ?? 'nobody'}</b></span>
      <input aria-label="Staff handle" placeholder="@staff handle" value={who} onChange={e => setWho(e.target.value)} />
      <button className="btn sm" disabled={who.trim().length < 2} onClick={() => assign(who.trim())}>Assign</button>
      {x.assignee ? <button className="btn sm ghost" onClick={() => assign(null)}>Unassign</button> : null}
      {(d => d.text ? <Pill tone={d.late ? 'red' : 'gray'}>{d.text}</Pill> : null)(due(x.sla, Date.now()))}
    </div>
    {x.reporter ? <TicketBills id={x.reporter.id} /> : null}
    <h6 className="dsec">Conversation{x.live ? ' · live, the person may be reading now' : ''}</h6>
    {x.conversation.length === 0 ? <p className="muted small">No messages yet.</p> : x.conversation.map((m, i) =>
      <div key={i} className={m.internal ? 'note' : ''}><b className="small">{m.from === 'user' ? 'Member' : m.from === 'raji' ? 'RAJI (automatic, from the help pages)' : m.by ?? 'Staff'}{m.internal ? ' · internal' : ''}</b> <span className="muted small">{when(m.at)}</span><div>{m.text}</div></div>)}
    <div className="row wrap mt">
      <select aria-label="Reply template" value={cid} onChange={e => setCid(e.target.value)}><option value="">Write a reply…</option>{canned.data?.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}</select>
      {cid && <select aria-label="Language" value={lang} onChange={e => setLang(e.target.value)}>{['en', ...Object.keys(canned.data?.find(c => c.id === cid)?.texts ?? {})].map(l => <option key={l} value={l}>{codeWord(l)}</option>)}</select>}
      {!cid && <textarea aria-label="Reply" value={text} onChange={e => setText(e.target.value)} rows={3} style={{ minWidth: 320 }} />}
      <label className="row"><input type="checkbox" checked={internal} onChange={e => setInternal(e.target.checked)} />Internal note</label>
      <label className="row"><input type="checkbox" checked={wait} disabled={internal} onChange={e => setWait(e.target.checked)} />Wait for member</label>
      <button className="btn prism" disabled={sending || (!cid && !text.trim())} onClick={reply}>{internal ? 'Add note' : 'Send'}</button>
    </div>
    <div className="row wrap mt"><input aria-label="Other ticket id" placeholder="Other ticket id" value={into} onChange={e => setInto(e.target.value)} />
      <button className="btn sm ghost" disabled={!into} onClick={() => go(() => api(`/admin/support/tickets/${id}/merge`, { method: 'POST', body: { into } }), 'Merged', after)}>Merge into it</button>
      <button className="btn sm ghost" disabled={!into} onClick={() => go(() => api(`/admin/support/tickets/${id}/link`, { method: 'POST', body: { other: into } }), 'Linked', after)}>Link as related</button>
      {x.related.length > 0 && <span className="muted small">Related: {x.related.join(', ')}</span>}</div>
  </Card>; }}</Gate>;
}

/** The person's plan, orders and receipts beside the ticket: the same card as Person billing, opened only when asked for, because each look is recorded. */
function TicketBills({ id }: { id: string }) {
  const [open, setOpen] = useState(false); const [msg, setMsg] = useState('');
  return <div className="mt"><button className="btn sm ghost" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Hide plan and invoices' : 'Plan and invoices'}</button>
    {msg ? <p className="small" role="status">{msg}</p> : null}{open ? <div className="grid mt" style={{ gap: 12 }}><Bills id={id} say={setMsg} /></div> : null}</div>;
}

function Setup({ go }: { go: Go }) {
  const { Card, Gate } = KIT;
  const d = useApi<Dept[]>('/admin/support/departments'); const r = useApi<Rule[]>('/admin/support/routing');
  const [dText, setD] = useState<string | null>(null); const [rText, setR] = useState<string | null>(null);
  return <Gate rs={[d, r]}>{() => <>
    <Card title="Departments"><p className="note">One per line: <code>id, Name</code></p>
      <textarea rows={6} style={{ width: '100%' }} aria-label="Departments" value={dText ?? d.data!.map(x => `${x.id}, ${x.name}`).join('\n')} onChange={e => setD(e.target.value)} />
      <button className="btn prism" disabled={dText === null} onClick={() => go(() => api('/admin/support/departments', { method: 'PUT', body: (dText ?? '').split('\n').filter(l => l.trim()).map(l => { const [id, ...n] = l.split(','); return { id: id.trim(), name: n.join(',').trim() }; }) }), 'Saved successfully.', () => { setD(null); d.reload(); })}>Save</button></Card>
    <Card title="Routing rules"><p className="note">One per line: <code>department, category?, module?, keyword?, priority?, tags?</code>. The first match picks the department. Leave a part empty to match anything. Priority can only be <code>high</code>; separate tags with spaces. A # in front switches a rule off. Priority and tags work only while the switch “supportRules” is on. Then tickets that sound like danger skip all rules and come first, for a person.</p>
      <textarea rows={6} style={{ width: '100%' }} aria-label="Rules" value={rText ?? r.data!.map(x => [(x.on === false ? '#' : '') + (x.department ?? ''), x.category ?? '', x.module ?? '', x.keyword ?? '', x.priority ?? '', (x.tags ?? []).join(' ')].join(', ').replace(/[, ]+$/, '')).join('\n')} onChange={e => setR(e.target.value)} />
      <button className="btn prism" disabled={rText === null} onClick={() => go(() => api('/admin/support/routing', { method: 'PUT', body: (rText ?? '').split('\n').filter(l => l.trim()).map(l => { const off = l.trim().startsWith('#'); const [department, category, module, keyword, priority, tags] = l.trim().replace(/^#/, '').split(',').map(s => s.trim()); return { department: department || null, category: category || null, module: module || null, keyword: keyword || null, priority: priority || null, tags: (tags ?? '').split(/\s+/).filter(Boolean), on: !off }; }) }), 'Saved successfully.', () => { setR(null); r.reload(); })}>Save</button></Card>
  </>}</Gate>;
}

function AgeRules({ go }: { go: Go }) {
  const { Card, Toggle } = KIT;
  const q = useApi<AgeRule[]>('/admin/support/age-rules'); const [rs, setRs] = useState<AgeRule[] | null>(null); const [ran, setRan] = useState<string | null>(null);
  useEffect(() => { if (q.data) setRs(q.data); }, [q.data]);
  if (q.error) return <Card title="Rules by age"><Off r={q} /></Card>;
  if (!rs) return null;
  const upd = (i: number, p: Partial<AgeRule>) => setRs(rs.map((r, j) => j === i ? { ...r, ...p, ...(p.when ? { do: STEPS[p.when][0] } : {}) } : r));
  const bad = rulesProblem(rs); const dirty = JSON.stringify(rs) !== JSON.stringify(q.data);
  const add = () => { let n = rs.length + 1; while (rs.some(r => r.id === 'rule' + n)) n++; setRs([...rs, { id: 'rule' + n, when: 'unanswered', afterHours: 24, do: 'raise', on: true }]); };
  return <Card title="Rules by age">
    <p className="muted">Applied every 5 minutes to support tickets only. A rule changes a ticket once. Closing tells the person, who can reopen it.</p>
    {rs.length === 0 ? <p className="muted">No rules yet.</p> : rs.map((r, i) => <div key={i} className="frow">
      <div className="grow"><b>{ruleLine(r)}</b>
        <div className="row wrap">
          <select aria-label="When" value={r.when} onChange={e => upd(i, { when: e.target.value as AgeRule['when'] })}>{(Object.keys(WHEN_WORDS) as AgeRule['when'][]).map(k => <option key={k} value={k}>{WHEN_WORDS[k]}</option>)}</select>
          <label className="row">after <input aria-label="Hours" type="number" min={1} max={720} value={r.afterHours} style={{ width: 80 }} onChange={e => upd(i, { afterHours: Math.round(Number(e.target.value)) })} /> hours</label>
          <select aria-label="Then" value={r.do} onChange={e => upd(i, { do: e.target.value as AgeRule['do'] })}>{STEPS[r.when].map(k => <option key={k} value={k}>{DO_WORDS[k]}</option>)}</select>
          <button className="btn sm ghost" onClick={() => setRs(rs.filter((_, j) => j !== i))}>Remove</button>
        </div></div>
      <Toggle label={`Rule ${r.id}`} on={r.on} onClick={() => upd(i, { on: !r.on })} />
    </div>)}
    {bad ? <p className="muted" role="alert">{bad}</p> : null}
    <div className="row wrap mt">
      <button className="btn sm" disabled={rs.length >= 10} onClick={add}>Add a rule</button>
      <button className="btn sm prism" disabled={!dirty || !!bad} onClick={() => go(() => api('/admin/support/age-rules', { method: 'PUT', body: rs }), 'Saved successfully.', q.reload)}>Save rules</button>
      <button className="btn sm ghost" disabled={dirty} onClick={() => go(async () => { const d = await api<Record<string, number>>('/admin/support/age-rules/run', { method: 'POST' }); setRan(`Applied now: ${d.raised} raised, ${d.escalated} escalated, ${d.closed} closed.`); }, 'Rules applied')}>Apply now</button>
    </div>
    {ran ? <p className="muted" role="status">{ran}</p> : null}
  </Card>;
}
function Reports() {
  const { Card, Gate, Kpi } = KIT; const [err, setErr] = useState('');
  const [days, setDays] = useState(30); const r = useApi<Report>(`/admin/support/reports?days=${days}`);
  return <Gate rs={[r]}>{() => { const x = r.data!; return <>
    <Card title="Overview" extra={<div className="row"><Fresh r={r} /><select aria-label="Period" value={days} onChange={e => setDays(+e.target.value)}>{[7, 30, 90].map(d => <option key={d} value={d}>Last {d} days</option>)}</select>
      {x.file ? <PageActions><button className="btn sm ghost" onClick={() => { setErr(''); downloadCsv(`/admin/support/reports.csv?days=${days}`, `loopvib-support-${days}-days.csv`).catch(e => setErr((e as Error).message)); }}>Download</button></PageActions> : null}</div>}>
      {err ? <p className="small" role="alert">{err}</p> : null}
      {x.onlyNewest ? <p className="small" role="status">There are more tickets in this period. Only the newest {x.onlyNewest} are counted: choose a shorter period for complete numbers.</p> : null}
      <div className="kpis"><Kpi label="Tickets" value={String(x.tickets)} /><Kpi label="Satisfaction" value={x.csat.average == null ? '—' : `${x.csat.average}/5`} sub={`${x.csat.ratings} ratings`} />
        {Object.entries(x.pendingByDepartment).map(([k, n]) => <Kpi key={k} label={`Pending · ${k}`} value={String(n)} />)}</div>
      <p className="small muted">Ratings: {Object.entries(x.csat.distribution).map(([s, n]) => `${s} stars: ${n}`).join(' · ')}</p></Card>
    <Card title="Agents"><table className="tbl"><thead><tr><th>Agent</th><th>Tickets</th><th>Resolved</th><th>First response</th><th>Resolution</th><th>Rating</th></tr></thead><tbody>
      {x.agents.map(g => <tr key={g.agent}><td>{g.agent}</td><td>{g.tickets}</td><td>{g.resolved}</td><td>{hrs(g.avgFirstResponseMs)}</td><td>{hrs(g.avgResolutionMs)}</td><td>{g.avgRating ?? '—'}</td></tr>)}
    </tbody></table></Card>
    <Card title="Low ratings (1–2 stars)">{x.lowRatings.length === 0 ? <p className="muted">None.</p> : <ul>{x.lowRatings.map(l => <li key={l.id}>{l.ticket} · {l.stars} stars · {l.subject}{l.note ? ` — “${l.note}”` : ''}</li>)}</ul>}</Card>
  </>; }}</Gate>;
}

/* Staff views over read-only APIs (no new server logic here):
   Compliance (EM-02-029, /admin/compliance/overview) · Vibe Pulse (EM-22, /admin/pulse/overview) ·
   Creator desk (EM-02-019, /admin/creators) · Hood management (EM-02-020, /admin/towns/{id} + rules/remove/transfer).
   Each tab handles loading / error / empty through Gate; actions confirm and ask for a reason. */
import { noted } from '../noted';
import { HoodSponsors } from './OldWishes';
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { Fresh } from '../Fresh';

const pct = (x: number | null | undefined) => x == null ? '—' : `${Math.round(x * 1000) / 10}%`;
const ms = (x: number | null | undefined) => x == null ? '—' : x < 60_000 ? `${Math.round(x / 100) / 10} s` : `${Math.round(x / 360_000) / 10} h`;

export function CompliancePage() {
  const { Card, Gate, Pill } = KIT;
  const r = useApi<any>('/admin/compliance/overview');
  return <Gate rs={[r]}>{() => { const d = r.data; return <div className="grid">
    <OwnerSetup />
    <Card title="Needs attention">{d.attention.length ? <ul>{d.attention.map((x: string) => <li key={x}>{x}</li>)}</ul> : <p className="muted">Nothing outstanding.</p>}</Card>
    <Card title="Privacy (DPDP)"><p>{d.privacy.pending} pending data requests · <b>{d.privacy.overdue}</b> older than 30 days · last retention run {d.privacy.retentionLastRun ?? 'never'}</p><p className="note">{d.privacy.act}</p></Card>
    <Card title="Grievances (IT Rules 2021)"><p>{d.grievance.open} open · ack overdue {d.grievance.ackOverdue} · resolve overdue {d.grievance.resolveOverdue} · officer page {d.grievance.officerPublished ? <Pill tone="mint">published</Pill> : <Pill tone="red">not published</Pill>}</p><p className="note">{d.grievance.act}</p></Card>
    <Card title="Consent"><table className="tbl"><tbody>{Object.entries(d.consent.documents).map(([k, v]: any) => <tr key={k}><td>{k}</td><td>v{v.version}</td><td>{v.accepted} accepted</td></tr>)}</tbody></table></Card>
    <Card title="Money"><p>{d.money.lastRecon ? <>Last reconciliation: {d.money.lastRecon.errors ?? 0} errors · journal {d.money.lastRecon.journalBalanced ? 'balanced' : 'NOT balanced'}</> : 'No reconciliation run yet'} · GST {d.money.gstOn ? 'on' : 'off'}</p></Card>
    <Card title="Security"><p>{d.security.staffWith2fa}/{d.security.staff} staff with two-factor · staff MFA required {d.security.staffMfaRequired ? 'yes' : 'no'} · step-up {d.security.stepUp ? 'on' : 'off'}</p></Card>
    <LegalRulesCard />
    <AutoJobs />
    <Card title="Legal pages"><table className="tbl"><tbody>{Object.entries(d.legal).filter(([k]) => k !== 'act').map(([k, v]: any) => <tr key={k}><td>{k}</td><td>{v.published ? <Pill tone="mint">published</Pill> : v.exists ? <Pill tone="amber">draft</Pill> : <Pill tone="red">missing</Pill>}</td></tr>)}</tbody></table><p className="note">{d.legal.act}</p></Card>
  </div>; }}</Gate>;
}

// Owner decision 39: the six legal rules and the legal approval register (server switch legalRules, OFF by default).
function LegalRulesCard() {
  const { Card, Gate } = KIT;
  const r = useApi<{ on: boolean; rules: Record<string, boolean>; notes: Record<string, string> }>('/admin/legal/rules');
  const reg = useApi<any[]>('/admin/legal/approvals');
  const [msg, setMsg] = useState('');
  const flip = async (k: string, v: boolean) => {
    const reason = v ? '' : (await ask(`Why turn off "${k}"? (10+ characters)`)) ?? '';
    if (!v && reason.trim().length < 10) return;
    try { await api('/admin/legal/rules', { method: 'PUT', body: { rules: { [k]: v }, reason } }); setMsg('Saved successfully.'); r.reload?.(); }
    catch (e: any) { setMsg(String(e?.message ?? e)); }
  };
  const add = async () => {
    const item = await ask('Item (module or rule key)'); if (!item) return;
    const counsel = await ask('Counsel name'); if (!counsel) return;
    const decision = await ask('Decision: approved, rejected or pending'); if (!decision) return;
    try { await api('/admin/legal/approvals', { method: 'POST', body: { item, counsel, decision: decision.trim().toLowerCase() } }); setMsg('Added.'); reg.reload?.(); }
    catch (e: any) { setMsg(String(e?.message ?? e)); }
  };
  return <Card title="Legal rules"> <SwitchHere k={'legalRules'} />
    <Gate rs={[r]}>{() => <table className="tbl"><tbody>{Object.entries(r.data!.rules).map(([k, v]) => <tr key={k}>
      <td>{r.data!.notes[k]}</td>
      <td style={{ textAlign: 'right' }}><label><input type="checkbox" checked={v} disabled={!r.data!.on} onChange={e => flip(k, e.target.checked)} aria-label={k} /> {v ? 'on' : 'off'}</label></td></tr>)}</tbody></table>}</Gate>
    <h4>Legal approval register</h4>
    <Gate rs={[reg]}>{() => reg.data!.length ? <table className="tbl"><thead><tr><th>Item</th><th>Decision</th><th>Counsel</th><th>When</th></tr></thead><tbody>
      {reg.data!.map((e, i) => <tr key={i}><td>{e.item}</td><td>{e.decision}</td><td>{e.counsel}</td><td>{new Date(e.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</td></tr>)}</tbody></table> : <p className="muted">No entries yet.</p>}</Gate>
    <button className="btn sm" disabled={!r.data?.on} onClick={add}>Add register entry</button>{msg && <p className="note">{msg}</p>}
  </Card>;
}

/* Owner #18-23: what only the owner can enter, set or not set (GET /admin/owner-setup). Read-only; no value is ever shown. */
export function OwnerSetup() {
  const { Card, Gate, Pill } = KIT; const r = useApi<{ items: { key: string; title: string; done: boolean; where: string; outside: string; note: string }[]; done: number; total: number }>('/admin/owner-setup');
  return <Card title="Owner setup"><Gate rs={[r]}>{() => <><p className="small muted">{r.data!.done} of {r.data!.total} entered. Only you can enter these. Keys are typed in Plugs and kept encrypted; nothing here shows a value.</p>
    <table className="tbl"><tbody>{r.data!.items.map(x => <tr key={x.key}><td><b>{x.title}</b><div className="small muted">{x.note}</div>{x.outside ? <div className="small muted">{x.outside}</div> : null}</td>
      <td>{x.where === 'Outside the admin panel' ? <Pill tone="amber">by hand</Pill> : x.done ? <Pill tone="mint">entered</Pill> : <Pill tone="red">missing</Pill>}</td><td className="small">{x.where}</td></tr>)}</tbody></table></>}</Gate></Card>;
}

export function PulsePage() {
  const { Card, Gate, Kpi } = KIT;
  const [days, setDays] = useState(7); const r = useApi<any>(`/admin/pulse/overview?days=${days}`);
  return <Gate rs={[r]}>{() => { const d = r.data; return <div className="grid">
    <Card title="Vibe Pulse" extra={<div className="row"><Fresh r={r} /><select aria-label="Days" value={days} onChange={e => setDays(+e.target.value)}>{[1, 7, 30, 90].map(x => <option key={x} value={x}>Last {x} day{x > 1 ? 's' : ''}</option>)}</select></div>}>
      <div className="kpis"><Kpi label="Active today" value={String(d.people.activeToday)} sub={`${d.people.activeInWindow} in window`} />
        <Kpi label="Hush messagers" value={String(d.modules.hushMessagers)} /><Kpi label="Glow posters" value={String(d.modules.glowPosters)} />
        <Kpi label="Crash-free" value={pct(d.app.crashFreeShare)} sub={`${d.app.sessions} sessions`} /></div></Card>
    <Card title="Delivery"><table className="tbl"><tbody>
      <tr><td>Messages</td><td>{d.messaging.sent} sent · delivered {pct(d.messaging.deliveredShare)} · p50 {ms(d.messaging.deliveryMsP50)} · p95 {ms(d.messaging.deliveryMsP95)}</td></tr>
      <tr><td>Calls</td><td>{d.calls.started} started · answered {pct(d.calls.answeredShare)} · {ms(d.calls.answerMsP50)} to answer</td></tr>
      <tr><td>Push</td><td>sent {d.push.sent ?? 0} · failed {d.push.failed ?? 0} · skipped {d.push.skipped ?? 0} · success {pct(d.push.successRate)}</td></tr>
      <tr><td>Support</td><td>{d.support.opened} opened · first reply {ms(d.support.firstResponseMsP50)} · resolved {ms(d.support.resolutionMsP50)}</td></tr>
      <tr><td>Playback</td><td>start {d.app.playbackStartMsAvg ?? '—'} ms · rebuffers/play {d.app.rebuffersPerPlay ?? '—'}</td></tr>
      <tr><td>Database</td><td>probe {d.database.probeMs} ms · {d.database.connections ?? '—'} connections</td></tr>
      <tr><td>Storage</td><td>{Math.round(d.storage.bytes / 1e6)} MB</td></tr></tbody></table></Card>
    <Card title="App versions">{d.app.versions.length ? <table className="tbl"><tbody>{d.app.versions.map((v: any) => <tr key={v.platform + v.version}><td>{v.platform}</td><td>{v.version}</td><td>{v.sessions}</td></tr>)}</tbody></table> : <p className="muted">No telemetry yet.</p>}</Card>
    <Card title="Active by state"><p className="small">{Object.entries(d.people.byState).map(([k, v]) => `${k} ${v}`).join(' · ') || '—'}</p><p className="note">{d.notes.privacy} {d.notes.notMeasuredHere}</p></Card>
  </div>; }}</Gate>;
}

export function CreatorDeskPage() {
  const { Card, Gate, Pill } = KIT;
  const [q, setQ] = useState(''); const [sort, setSort] = useState('followers'); const [open, setOpen] = useState<string | null>(null);
  const list = useApi<any[]>(`/admin/creators?sort=${sort}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
  const one = useApi<any>(open ? `/admin/creators/${open}` : null);
  return <div className="grid">
    <Card title="Creators" extra={<div className="row"><input aria-label="Search" placeholder="Search" value={q} onChange={e => setQ(e.target.value)} />
      <select aria-label="Sort by" value={sort} onChange={e => setSort(e.target.value)}><option value="followers">Most followers</option><option value="recent">Most active</option><option value="reports">Most reported</option></select></div>}>
      <Gate rs={[list]}>{() => <table className="tbl"><thead><tr><th>Creator</th><th>Followers</th><th>Posts 30d</th><th>Open reports</th><th>Earn</th></tr></thead><tbody>
        {list.data!.map(c => <tr key={c.id} tabIndex={0} aria-label={`Open ${c.handle}`} onKeyDown={e => { if (e.key === 'Enter') setOpen(c.id); }} onClick={() => setOpen(c.id)} style={{ cursor: 'pointer' }}><td>{c.handle} {c.verified && <Pill tone="blue">verified</Pill>} {c.suspended && <Pill tone="red">suspended</Pill>}</td>
          <td>{c.followers}</td><td>{c.posts30d}</td><td>{c.openReports}</td><td>{c.monetization ?? '—'}</td></tr>)}</tbody></table>}</Gate></Card>
    {open && <Gate rs={[one]}>{() => { const d = one.data; return <Card title={d.profile.handle}>
      <p>{d.audience.followers} followers · {d.content.posts} posts ({d.content.posts30d} in 30 days, {d.content.removed} removed) · {d.content.reactions30d} reactions in 30 days</p>
      <p>Earn: {d.earn.monetization ?? 'not applied'} · {d.earn.activeTiers} tiers · {d.earn.activeMembers} members</p>
      {d.money ? <p>Balances: {Object.entries(d.money.balances as Record<string, unknown>).map(([k, v]) => `${k} ${typeof v === 'number' ? '₹' + (v / 100).toLocaleString('en-IN') : String(v)}`).join(', ') || 'none'} · payout hold {d.money.payoutHold ? d.money.payoutHold.reason : 'none'} · {d.money.pendingPayouts} pending payouts</p> : <p className="muted">Money needs finance access.</p>}
      <p>Safety: {d.safety.openReports} open reports ({d.safety.reportsAllTime} all time)</p>
      <p className="note">Act in: {Object.values(d.actions).join(' · ')}</p></Card>; }}</Gate>}
    <BrandCampaigns />
  </div>;
}

export function HoodDeskPage() {
  const { Card, Gate } = KIT;
  const [tid, setTid] = useState(''); const [id, setId] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const d = useApi<any>(id ? `/admin/towns/${id}` : null);
  const act = async (path: string, body: object, ok: string) => { try { await api(path, { method: path.endsWith('/rules') ? 'PUT' : 'POST', body }); setMsg(ok); d.reload(); } catch (e) { setMsg((e as Error).message); } };
  const reason = async (what: string) => { const r = await ask(`Reason to ${what} (shown to the people affected)`); return r && r.trim().length >= 5 ? r.trim() : null; };
  return <div className="grid">
    <Card title="Hood management" extra={<div className="row"><input aria-label="Hood id (from Hush & Hoods)" placeholder="Hood id (from Hush & Hoods)" value={tid} onChange={e => setTid(e.target.value)} /><button className="btn sm prism" disabled={!tid.trim()} onClick={() => setId(tid.trim())}>Open</button></div>}>
      <p className="note">Staff never see Hood messages here — only what reports contain.</p>{msg && <p className="small" role="status">{msg}</p>}</Card>
    <HoodSponsors />
    {id && <Gate rs={[d]}>{() => { const h = d.data; return <Card title={h.name}>
      <p>Owner {h.owner.handle} · {h.members} members · {h.pendingJoinRequests} waiting to join · {h.openReports} open reports {h.suspended ? '· SUSPENDED' : ''}</p>
      <p>Admins: {h.moderators.join(', ') || '—'}</p>
      <h6 className="dsec">House rules</h6><pre className="small" style={{ whiteSpace: 'pre-wrap' }}>{h.rules || '—'}</pre>
      <div className="row wrap">
        <button className="btn sm ghost" onClick={async () => { const rules = await ask('New house rules', h.rules || ''); const r = rules !== null && await reason('change the rules'); if (r) act(`/admin/towns/${id}/rules`, { rules, reason: r }, 'Rules updated'); }}>Edit rules</button>
        <button className="btn sm ghost" onClick={async () => { const uid = await ask('User id to remove'); const r = uid && await reason('remove this member'); if (r) act(`/admin/towns/${id}/members/${uid}/remove`, { reason: r }, 'Member removed'); }}>Remove member</button>
        <button className="btn sm danger" onClick={async () => { const uid = await ask('User id of the new owner (must be a member)'); const r = uid && await reason('transfer ownership'); if (r) act(`/admin/towns/${id}/transfer`, { userId: uid, reason: r }, 'Ownership transferred'); }}>Transfer ownership</button>
      </div>
      <h6 className="dsec">Reports</h6>{h.reports.length ? <ul>{h.reports.map((x: any) => <li key={x.code}>{x.code} · {codeWord(x.category)} · {codeWord(x.status)}</li>)}</ul> : <p className="muted">None.</p>}
      <h6 className="dsec">Staff actions</h6>{h.staffActions.length ? <ul>{h.staffActions.map((x: any, i: number) => <li key={i}>{x.action} by {x.by}</li>)}</ul> : <p className="muted">None.</p>}
    </Card>; }}</Gate>}
  </div>;
}

type Job = { id: string; name: string; does: string; kept: string | null; on: boolean; canRun: boolean; everySec: number | null; lastAt: number | null; late: boolean; fails: number; fault: string | null; faultAt: number | null };
const at = (x: number | null) => x ? new Date(x).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '—';
/** Every automatic job in one list (backend/app/job_control.py; switch jobsDesk, OFF). What protects people, the law or money can't be switched off. */
function AutoJobs() {
  const { Card, Gate, Pill } = KIT; const r = useApi<{ on: boolean; items: Job[] }>('/admin/auto-jobs'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const act = async (j: Job, what: 'on' | 'off' | 'run') => { const reason = await (what === 'run' ? ask : noted)(`${what === 'run' ? 'Run now' : what === 'on' ? 'Switch on' : 'Switch off'}: ${j.name}. Why? (kept in the audit log)`); if (!reason || reason.trim().length < 3) return; const b = reason.trim().slice(0, 300);
    setBusy(true); try { await (what === 'run' ? api(`/admin/auto-jobs/${j.id}/run`, { method: 'POST', body: { reason: b } }) : api(`/admin/auto-jobs/${j.id}`, { method: 'PUT', body: { on: what === 'on', reason: b } })); setMsg(what === 'run' ? `${j.name}: starts within 10 seconds` : 'Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Automatic jobs"> <SwitchHere k={'jobsDesk'} /><Gate rs={[r]}>{() => <>
    <p className="small muted">A job that is off keeps its work and goes on when you switch it on again.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl stack"><thead><tr><th>Job</th><th>Last sign of life</th><th>Last fault</th><th>State</th><th /></tr></thead><tbody>{r.data!.items.map(j => <tr key={j.id}>
      <td><b>{j.name}</b><div className="small muted">{j.does}</div></td><td>{at(j.lastAt)}</td><td className="small">{j.fault ? `${at(j.faultAt)} · ${j.fault}` : '—'}</td>
      <td>{!j.on ? <Pill tone="amber">off</Pill> : j.late ? <Pill tone="red">late</Pill> : j.fails ? <Pill tone="amber">{j.fails} faults in a row</Pill> : <Pill tone="mint">on</Pill>}{j.kept ? <div className="small muted">Always on. {j.kept}</div> : null}</td>
      <td><div className="row" style={{ gap: 4 }}>{j.canRun && j.on ? <button className="btn sm ghost" disabled={busy || !r.data!.on} onClick={() => act(j, 'run')}>Run now</button> : null}
        {j.kept ? null : <button className="btn sm ghost" disabled={busy || !r.data!.on} onClick={() => act(j, j.on ? 'off' : 'on')}>{j.on ? 'Switch off' : 'Switch on'}</button>}</div></td></tr>)}</tbody></table></>}</Gate></Card>;
}

type Campaign = { id: string; title: string; body: string; deliverable: string; fee: number; slots: number; taken: number; deadline: number; status: string; business: string | null; reviewNote?: string; at?: number };
type Limit = { least: number; most: number; name: string };
type CampaignRules = { review: boolean; maxOpen: number; ratingDays: number; numbers?: Partial<Record<'maxOpen' | 'ratingDays', Limit>> };
/** Campaigns that brands offer to creators (backend/app/marketplace.py; switches partnerships and brandCampaigns, OFF). A dispute is an ordinary ticket in Support. */
type Who = { id: string; handle: string | null; name: string };
type AgencyLink = { creator: Who; agency: Who; status: string; can: string[]; at: number | null; live: boolean };
/** The Brand Manager's own page (right campaigns.read): the campaigns brands offer to creators, and the agency links between creators (backend/app/creator_team.py). */
export function CampaignDeskPage() {
  return <div className="grid"><BrandCampaigns /><AgencyLinks /></div>;
}

/** Who looks after whose account as an agency: a plain list, a search box, and a way to end one link with a reason that both sides read. */
function AgencyLinks() {
  const { Card, Gate, Pill } = KIT; const [q, setQ] = useState(''); const [msg, setMsg] = useState('');
  const r = useApi<{ items: AgencyLink[]; total: number }>(`/admin/agency-links${q ? `?q=${encodeURIComponent(q)}` : ''}`);
  const end = async (x: AgencyLink) => { const reason = await ask(`End the link between ${x.creator.handle ?? x.creator.name} and ${x.agency.handle ?? x.agency.name}? Why? Both of them read this.`); if (!reason || reason.trim().length < 5) return;
    try { await api(`/admin/agency-links/${x.creator.id}/${x.agency.id}/end`, { method: 'POST', body: { reason: reason.trim().slice(0, 300) } }); setMsg('The link is ended. Both were told.'); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Agency links" extra={<input aria-label="Search agency links" placeholder="Handle or name" value={q} onChange={e => setQ(e.target.value)} />}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => r.data!.items.length ? <table className="tbl stack"><thead><tr><th>Creator</th><th>Agency</th><th>May</th><th>State</th><th></th></tr></thead><tbody>
      {r.data!.items.map(x => <tr key={`${x.creator.id}:${x.agency.id}`}><td>{x.creator.handle ?? x.creator.name}</td><td>{x.agency.handle ?? x.agency.name}</td><td className="small">{x.can.length ? x.can.map(codeWord).join(', ') : '—'}</td>
        <td>{x.status === 'invited' ? <Pill tone="gray">invited</Pill> : x.live ? <Pill tone="blue">working</Pill> : <Pill tone="red">paused</Pill>}</td><td><button className="ghost" onClick={() => end(x)}>End link</button></td></tr>)}</tbody></table>
      : <p className="mute">No agency looks after a creator{q ? ' with that name' : ''}. Creators add one under Creator team in the app when the agency switch is on.</p>}</Gate></Card>;
}

function BrandCampaigns() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('briefs'); const [status, setStatus] = useState(''); const [f, setF] = useState<CampaignRules | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const r = useApi<Campaign[]>(`/admin/briefs${status ? `?status=${status}` : ''}`); const rules = useApi<CampaignRules>('/admin/briefs/settings'); const v = f ?? rules.data;
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); try { await fn(); setMsg('Saved successfully.'); setF(null); r.reload(); rules.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const act = async (c: Campaign, what: 'allow' | 'refuse' | 'remove') => { const reason = await ask(`${what === 'allow' ? 'Allow' : what === 'refuse' ? 'Refuse' : 'Remove'} “${c.title}”. Why?${what === 'allow' ? ' (kept in the audit log)' : ' The brand reads this.'}`); if (!reason || reason.trim().length < 5) return;
    run(() => api(`/admin/briefs/${c.id}/${what}`, { method: 'POST', body: { reason: reason.trim().slice(0, 300) } })); };
  const saveRules = async () => { const reason = await ask('Why this change? (kept in the audit log)'); if (!v || !reason || reason.trim().length < 5) return;
    run(() => api('/admin/briefs/settings', { method: 'PUT', body: { review: v.review, maxOpen: v.maxOpen, ratingDays: v.ratingDays, reason: reason.trim().slice(0, 300) } })); };
  return <Card title="Campaigns for creators" extra={<select aria-label="Which campaigns" value={status} onChange={e => setStatus(e.target.value)}><option value="">All</option><option value="review">Waiting for a check</option><option value="open">Open</option><option value="draft">Drafts</option><option value="closed">Closed</option><option value="cancelled">Cancelled</option><option value="removed">Removed</option></select>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {v ? <div className="row wrap"><label className="small"><input type="checkbox" checked={v.review} onChange={e => setF({ ...v, review: e.target.checked })} /> Staff look at a campaign before it opens</label>
      <label className="small">Most open at once for a brand <input type="number" min={v.numbers?.maxOpen?.least ?? 1} max={v.numbers?.maxOpen?.most} value={v.maxOpen} onChange={e => setF({ ...v, maxOpen: +e.target.value })} /></label>
      <label className="small">Days until one rating alone shows <input type="number" min={v.numbers?.ratingDays?.least ?? 1} max={v.numbers?.ratingDays?.most} value={v.ratingDays} onChange={e => setF({ ...v, ratingDays: +e.target.value })} /></label>
      <button className="btn sm prism" disabled={busy || !f} onClick={saveRules}>Save</button></div> : null}
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.length ? <p className="muted">No campaign{status ? ' in this state' : ' yet'}. Brands make them in the app when the campaigns switch is on; the ones that need a look come here first.</p> :
      <table className="tbl stack"><tbody>{first(r.data, c => c.status === 'review' && c.id).map(c => <tr key={c.id}><td><b>{c.title}</b>{c.status === 'review' ? <WorkLine q="briefs" id={c.id} at={c.at} label={c.title} /> : null}<div className="small muted">{c.business ?? '—'} · {c.deliverable} · ₹{(c.fee / 100).toLocaleString('en-IN')} for each creator · {c.taken} of {c.slots} places taken · apply until {at(c.deadline)}</div><div className="small">{c.body}</div>{c.reviewNote ? <div className="small muted">{c.reviewNote}</div> : null}</td>
        <td><Pill tone={c.status === 'open' ? 'mint' : c.status === 'review' ? 'amber' : 'grey'}>{c.status === 'review' ? 'waiting' : c.status}</Pill></td>
        <td><div className="row" style={{ gap: 4 }}>{c.status === 'review' ? <><button className="btn sm prism" disabled={busy} onClick={() => act(c, 'allow')}>Allow</button><button className="btn sm ghost" disabled={busy} onClick={() => act(c, 'refuse')}>Refuse</button></> : null}
          {c.status === 'open' || c.status === 'closed' ? <button className="btn sm ghost" disabled={busy} onClick={() => act(c, 'remove')}>Remove</button> : null}</div></td></tr>)}</tbody></table>}
  </Card>;
}

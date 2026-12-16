/* Staff views over read-only APIs (no new server logic here):
   Compliance (EM-02-029, /admin/compliance/overview) · Vibe Pulse (EM-22, /admin/pulse/overview) ·
   Creator desk (EM-02-019, /admin/creators) · Hood management (EM-02-020, /admin/towns/{id} + rules/remove/transfer).
   Each tab handles loading / error / empty through Gate; actions confirm and ask for a reason. */
import { HoodSponsors } from './OldWishes';
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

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
    <Card title="Legal pages"><table className="tbl"><tbody>{Object.entries(d.legal).filter(([k]) => k !== 'act').map(([k, v]: any) => <tr key={k}><td>{k}</td><td>{v.published ? <Pill tone="mint">published</Pill> : v.exists ? <Pill tone="amber">draft</Pill> : <Pill tone="red">missing</Pill>}</td></tr>)}</tbody></table><p className="note">{d.legal.act}</p></Card>
  </div>; }}</Gate>;
}

// Owner decision 39: the six legal rules and the legal approval register (server switch legalRules, OFF by default).
function LegalRulesCard() {
  const { Card, Gate, Pill } = KIT;
  const r = useApi<{ on: boolean; rules: Record<string, boolean>; notes: Record<string, string> }>('/admin/legal/rules');
  const reg = useApi<any[]>('/admin/legal/approvals');
  const [msg, setMsg] = useState('');
  const flip = async (k: string, v: boolean) => {
    const reason = v ? '' : (await ask(`Why turn off "${k}"? (10+ characters)`)) ?? '';
    if (!v && reason.trim().length < 10) return;
    try { await api('/admin/legal/rules', { method: 'PUT', body: { rules: { [k]: v }, reason } }); setMsg('Saved.'); r.reload?.(); }
    catch (e: any) { setMsg(String(e?.message ?? e)); }
  };
  const add = async () => {
    const item = await ask('Item (module or rule key)'); if (!item) return;
    const counsel = await ask('Counsel name'); if (!counsel) return;
    const decision = await ask('Decision: approved, rejected or pending'); if (!decision) return;
    try { await api('/admin/legal/approvals', { method: 'POST', body: { item, counsel, decision: decision.trim().toLowerCase() } }); setMsg('Added.'); reg.reload?.(); }
    catch (e: any) { setMsg(String(e?.message ?? e)); }
  };
  return <Card title="Legal rules" extra={r.data && <Pill tone={r.data.on ? 'mint' : 'grey'}>{r.data.on ? 'switch on' : 'switch off (legalRules)'}</Pill>}>
    <Gate rs={[r]}>{() => <table className="tbl"><tbody>{Object.entries(r.data!.rules).map(([k, v]) => <tr key={k}>
      <td>{r.data!.notes[k]}</td>
      <td style={{ textAlign: 'right' }}><label><input type="checkbox" checked={v} disabled={!r.data!.on} onChange={e => flip(k, e.target.checked)} aria-label={k} /> {v ? 'on' : 'off'}</label></td></tr>)}</tbody></table>}</Gate>
    <h4>Legal approval register</h4>
    <Gate rs={[reg]}>{() => reg.data!.length ? <table className="tbl"><thead><tr><th>Item</th><th>Decision</th><th>Counsel</th><th>When</th></tr></thead><tbody>
      {reg.data!.map((e, i) => <tr key={i}><td>{e.item}</td><td>{e.decision}</td><td>{e.counsel}</td><td>{new Date(e.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</td></tr>)}</tbody></table> : <p className="muted">No entries yet.</p>}</Gate>
    <button disabled={!r.data?.on} onClick={add}>Add register entry</button>{msg && <p className="note">{msg}</p>}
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
    <Card title="Vibe Pulse" extra={<select value={days} onChange={e => setDays(+e.target.value)}>{[1, 7, 30, 90].map(x => <option key={x} value={x}>Last {x} day{x > 1 ? 's' : ''}</option>)}</select>}>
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
    <Card title="Creators" extra={<div className="row"><input placeholder="Search" value={q} onChange={e => setQ(e.target.value)} />
      <select value={sort} onChange={e => setSort(e.target.value)}><option value="followers">Most followers</option><option value="recent">Most active</option><option value="reports">Most reported</option></select></div>}>
      <Gate rs={[list]}>{() => <table className="tbl"><thead><tr><th>Creator</th><th>Followers</th><th>Posts 30d</th><th>Open reports</th><th>Earn</th></tr></thead><tbody>
        {list.data!.map(c => <tr key={c.id} onClick={() => setOpen(c.id)} style={{ cursor: 'pointer' }}><td>{c.handle} {c.verified && <Pill tone="blue">verified</Pill>} {c.suspended && <Pill tone="red">suspended</Pill>}</td>
          <td>{c.followers}</td><td>{c.posts30d}</td><td>{c.openReports}</td><td>{c.monetization ?? '—'}</td></tr>)}</tbody></table>}</Gate></Card>
    {open && <Gate rs={[one]}>{() => { const d = one.data; return <Card title={d.profile.handle}>
      <p>{d.audience.followers} followers · {d.content.posts} posts ({d.content.posts30d} in 30 days, {d.content.removed} removed) · {d.content.reactions30d} reactions in 30 days</p>
      <p>Earn: {d.earn.monetization ?? 'not applied'} · {d.earn.activeTiers} tiers · {d.earn.activeMembers} members</p>
      {d.money ? <p>Balances: {Object.entries(d.money.balances as Record<string, unknown>).map(([k, v]) => `${k} ${typeof v === 'number' ? '₹' + (v / 100).toLocaleString('en-IN') : String(v)}`).join(', ') || 'none'} · payout hold {d.money.payoutHold ? d.money.payoutHold.reason : 'none'} · {d.money.pendingPayouts} pending payouts</p> : <p className="muted">Money needs finance access.</p>}
      <p>Safety: {d.safety.openReports} open reports ({d.safety.reportsAllTime} all time)</p>
      <p className="note">Act in: {Object.values(d.actions).join(' · ')}</p></Card>; }}</Gate>}
  </div>;
}

export function HoodDeskPage() {
  const { Card, Gate } = KIT;
  const [tid, setTid] = useState(''); const [id, setId] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const d = useApi<any>(id ? `/admin/towns/${id}` : null);
  const act = async (path: string, body: object, ok: string) => { try { await api(path, { method: path.endsWith('/rules') ? 'PUT' : 'POST', body }); setMsg(ok); d.reload(); } catch (e) { setMsg((e as Error).message); } };
  const reason = async (what: string) => { const r = await ask(`Reason to ${what} (shown to the people affected)`); return r && r.trim().length >= 5 ? r.trim() : null; };
  return <div className="grid">
    <Card title="Hood management" extra={<div className="row"><input placeholder="Hood id (from Hush & Hoods)" value={tid} onChange={e => setTid(e.target.value)} /><button className="btn sm prism" disabled={!tid.trim()} onClick={() => setId(tid.trim())}>Open</button></div>}>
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
      <h6 className="dsec">Reports</h6>{h.reports.length ? <ul>{h.reports.map((x: any) => <li key={x.code}>{x.code} · {x.category} · {x.status}</li>)}</ul> : <p className="muted">None.</p>}
      <h6 className="dsec">Staff actions</h6>{h.staffActions.length ? <ul>{h.staffActions.map((x: any, i: number) => <li key={i}>{x.action} by {x.by}</li>)}</ul> : <p className="muted">None.</p>}
    </Card>; }}</Gate>}
  </div>;
}

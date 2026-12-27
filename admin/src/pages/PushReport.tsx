/* Delivery report of notices on phones (GET /admin/push/report, counts only) and of one campaign (GET /admin/campaigns/{id}/delivery). Sending again: Open Work, "Messages that could not be delivered". */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { codeWord } from '../plainWords';

type Count = { waiting: number; delivered: number; failed: number; skipped: number; held: number };
type Why = { why: string; count: number };
type Report = { kinds: ({ kind: string; group: string } & Count)[]; byDay: ({ at: number } & Count)[]; reasons: (Why & { state: string })[]; tries: { open: number; arrived: number; givenUp: number } };
export const COLS: [keyof Count, string][] = [['delivered', 'Arrived'], ['waiting', 'Sent, no answer yet'], ['failed', 'Did not arrive'], ['skipped', 'Not sent'], ['held', 'Held back']];
/** Of what went out: how much arrived. Null while nothing has an answer, so it is never shown as 0%. */
export const share = (r: Pick<Count, 'delivered' | 'failed'>): number | null => { const n = r.delivered + r.failed; return n ? Math.round((r.delivered / n) * 100) : null; };
const n0 = (n: number) => n.toLocaleString('en-IN');
const day = (at: number) => new Date(at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', weekday: 'short' });

export function Reasons({ rows }: { rows: Why[] }) {
  return rows.length ? <ul className="steps">{rows.map(r => <li key={r.why}>{r.why}: <b>{n0(r.count)}</b></li>)}</ul> : <p className="muted small">Nothing was held back or lost.</p>;
}
function Lines({ name, rows }: { name: string; rows: ({ name: string } & Count)[] }) {
  return <table><thead><tr><th>{name}</th>{COLS.map(([k, w]) => <th key={k} className="r">{w}</th>)}<th className="r">Arrived of sent</th></tr></thead>
    <tbody>{rows.map(r => <tr key={r.name}><td>{r.name}</td>{COLS.map(([k]) => <td key={k} className="r">{n0(r[k])}</td>)}<td className="r">{share(r) == null ? '—' : `${share(r)}%`}</td></tr>)}</tbody></table>;
}

export function PushReport() {
  const { Card } = KIT; const [days, setDays] = useState(7); const [by, setBy] = useState<'kind' | 'day'>('kind'); const r = useApi<Report>(`/admin/push/report?days=${days}`); const d = r.data;
  const failed = d?.reasons.filter(x => x.state === 'failed') ?? [], held = d?.reasons.filter(x => x.state !== 'failed') ?? [];
  return <Card title="Delivery report" extra={<div className="row">
    <select aria-label="Time" value={days} onChange={e => setDays(Number(e.target.value))}>{[[1, 'Today'], [7, 'Last 7 days'], [30, 'Last 30 days']].map(([n, w]) => <option key={n} value={n}>{w}</option>)}</select>
    <select aria-label="Show by" value={by} onChange={e => setBy(e.target.value as 'kind' | 'day')}><option value="kind">By kind</option><option value="day">By day</option></select></div>}>
    <p className="muted small">“Arrived” means the phone got it, not that somebody read it. A notice that was tried again counts once for each try.</p>
    {r.error ? <p className="error" role="alert">{r.error} <button className="btn sm ghost" onClick={r.reload}>Try again</button></p> : !d ? <p className="muted">Loading…</p> : !d.kinds.length ? <p className="empty">No notices in this time.</p> : <>
      {by === 'kind' ? <Lines name="Kind" rows={d.kinds.map(k => ({ ...k, name: codeWord(k.kind) }))} /> : <Lines name="Day" rows={[...d.byDay].reverse().map(x => ({ ...x, name: day(x.at) }))} />}
      <div className="grid g2"><div><h3>Why some did not arrive</h3><Reasons rows={failed} /></div><div><h3>Why some were not sent</h3><Reasons rows={held} /></div></div></>}
    {d ? <p className="small">Tried again by themselves: <b>{n0(d.tries.open)}</b> waiting, <b>{n0(d.tries.arrived)}</b> arrived later, <b>{n0(d.tries.givenUp)}</b> given up. <a href="#/openwork">See and send them again</a></p> : null}
  </Card>;
}

type Camp = { targeted: number; inApp: { created: number; opened: number }; push: null | { peopleWithDevice: number; devices: number; accepted: number; confirmedDelivered: number; failed: number; skipped: number; heldBack: number; reasons: Why[] } };
/** One campaign: in the app and on phones. Asked only when a person opens it. */
export function CampaignReport({ id }: { id: string }) {
  const r = useApi<Camp>(`/admin/campaigns/${encodeURIComponent(id)}/delivery`); const d = r.data;
  if (r.error) return <p className="error small" role="alert">{r.error}</p>; if (!d) return <p className="muted small">Loading…</p>;
  return <div className="small"><p>In the app: <b>{n0(d.inApp.created)}</b> people got it, <b>{n0(d.inApp.opened)}</b> opened it.</p>
    {d.push ? <><p>On phones: <b>{n0(d.push.confirmedDelivered)}</b> arrived, <b>{n0(Math.max(0, d.push.accepted - d.push.confirmedDelivered))}</b> sent without an answer yet, <b>{n0(d.push.failed)}</b> did not arrive, <b>{n0(d.push.skipped + d.push.heldBack)}</b> not sent. {n0(d.push.peopleWithDevice)} of these people have a phone signed in.</p><Reasons rows={d.push.reasons} /></> : <p>It was sent only in the app, not to phones.</p>}</div>;
}

/* What waits for a second person before it reaches many people, for staff without the finance pages. Shown only while something waits. GET /admin/approvals/content */
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask, sure } from '../Ask';
import { useRun } from './SmallCards';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Req = { id: string; summary: string; requestedBy: string; at: number; mine: boolean; payload: { title?: string; body?: string; b?: { title?: string; body?: string }; x?: { title?: string; body?: string }; items?: { title: string; body?: string; url: string }[] } };
const text = ({ payload: p }: Req) => p.items ? p.items.map(i => `${i.title}: ${i.body || i.url}`).join(' · ') : p.body ?? p.b?.body ?? p.x?.body ?? '';

export function ContentApprovals() {
  const { Card } = KIT; const first = useUrgentFirst('publish'); const r = useApi<Req[]>('/admin/approvals/content'); const { busy, run, said } = useRun(r.reload);
  const send = (id: string, what: string, body?: object) => api<{ status?: string; result?: { error?: string } }>(`/admin/approvals/requests/${id}/${what}`, { method: 'POST', body });
  const yes = (q: Req) => run(async () => { if (!await sure(`Publish this now? ${q.summary}`)) return; const d = await send(q.id, 'approve', {}); if (d.status !== 'executed') throw new Error(d.result?.error ?? 'It was not published. Look at Approvals.'); return 'Published'; });
  const no = (q: Req) => run(async () => { const note = (await ask('Why not?'))?.trim(); if (!note) return; await send(q.id, 'reject', { note }); return 'Refused'; });
  if (!r.data?.length && !said) return null;
  return <Card title="Waiting for a second person">{said}<table className="stack"><tbody>{first(r.data ?? [], q => q.id).map(q => <tr key={q.id}>
    <td><b>{q.summary}</b>{text(q) ? <div className="small">{text(q)}</div> : null}<div className="small muted">{q.requestedBy}, {new Date(q.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</div><WorkLine q="publish" id={q.id} at={q.at} label={q.summary} /></td>
    <td className="r"><div className="row end">{q.mine ? <button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { await send(q.id, 'cancel'); return 'Taken back'; })}>Take back</button>
      : <><button className="btn sm ghost" disabled={busy} onClick={() => no(q)}>Refuse</button><button className="btn sm prism" disabled={busy} onClick={() => yes(q)}>Publish</button></>}</div></td></tr>)}</tbody></table></Card>;
}

/* UX 49 + 59: age, priority, owner and due date as four table cells, the same on every staff work queue. Feedback adds a triage state.
   Server: GET/PUT /admin/work-meta/{queue}; without the right to look, the cells are left out and the queue works as before. */
import { useState } from 'react';
import { api, useApi } from '../api';
import { PRIORITY, STATE, ageText, dayOf, dueFromDay, dueLine, type Meta } from '../workMeta';

export type WorkMeta = { meta: Record<string, Meta>; ok: boolean; set: (id: string, body: object) => Promise<void>; msg: string; states: boolean };
export function useWorkMeta(queue: string, states = false): WorkMeta {
  const r = useApi<Record<string, Meta>>(`/admin/work-meta/${queue}`); const [msg, setMsg] = useState('');
  const set = async (id: string, body: object) => { setMsg(''); try { await api(`/admin/work-meta/${queue}/${encodeURIComponent(id)}`, { method: 'PUT', body }); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return { meta: r.data ?? {}, ok: !!r.data, set, msg, states };
}
export function MetaHead({ wm }: { wm: WorkMeta }) {
  return wm.ok ? <>{wm.states ? <th>State</th> : null}<th>Waiting</th><th>Priority</th><th>Owner</th><th>Due</th></> : null;
}
export function MetaCells({ wm, id, at, label }: { wm: WorkMeta; id: string; at?: number | null; label: string }) {
  if (!wm.ok) return null;
  const m = wm.meta[id] ?? {}; const now = Date.now(); const d = dueLine(m.dueAt, now);
  return <>
    {wm.states ? <td><select aria-label={`State of ${label}`} value={m.state ?? 'new'} onChange={e => void wm.set(id, { state: e.target.value })}>{STATE.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td> : null}
    <td className="small" style={{ whiteSpace: 'nowrap' }}>{ageText(at, now)}</td>
    <td><select aria-label={`Priority of ${label}`} value={m.priority ?? 'normal'} onChange={e => void wm.set(id, { priority: e.target.value })}>{PRIORITY.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td>
    <td className="small">{m.owner ? <>{m.owner} <button className="linkbtn" onClick={() => void wm.set(id, { owner: '' })} aria-label={`Let go of ${label}`}>let go</button></> : <button className="btn sm ghost" onClick={() => void wm.set(id, { owner: 'me' })} aria-label={`Take ${label}`}>Take it</button>}</td>
    <td className="small"><input type="date" aria-label={`Due date of ${label}`} value={dayOf(m.dueAt)} onChange={e => void wm.set(id, e.target.value ? { dueAt: dueFromDay(e.target.value) } : { clearDue: true })} />
      {d.text ? <div className={d.late ? 'red' : 'muted'}>{d.text}</div> : null}</td>
  </>;
}

/* UX 49 + 59: age, priority, owner and due date, the same on every staff work queue: as four table cells (MetaCells) or as one line under the item
   (WorkLine). Feedback adds a triage state. Server: GET/PUT /admin/work-meta/{queue}, backend/app/work_meta.py has the list of queues; without the right to
   look, the cells are left out and the queue works as before. */
import { useCallback, useEffect, useState, useSyncExternalStore } from 'react';
import { api, getUser, useApi } from '../api';
import { PRIORITY, STATE, ageText, dayOf, dueFromDay, dueLine, lineParts, urgentFirst, type Meta } from '../workMeta';

/* The notes of a queue are read once and shared by all its lines, for the person who is signed in. */
type Notes = { data: Record<string, Meta> | null; at: number; going: Promise<void> | null; subs: Set<() => void> };
const kept = new Map<string, Notes>();
const notesOf = (q: string): Notes => { const k = `${getUser()?.id ?? ''}:${q}`; let n = kept.get(k); if (!n) { n = { data: null, at: 0, going: null, subs: new Set() }; kept.set(k, n); } return n; };
function load(n: Notes, q: string, now = false): Promise<void> {
  if (n.going) return now ? n.going.then(() => load(n, q, true)) : n.going;      // after a change: never an answer that was asked for before it
  if (!q || !now && Date.now() - n.at < 15_000) return Promise.resolve();
  n.going = api<Record<string, Meta>>(`/admin/work-meta/${q}`).then(d => { n.data = d; }, () => { n.data = null; }).finally(() => { n.at = Date.now(); n.going = null; n.subs.forEach(f => f()); });
  return n.going;
}
function useNotes(q: string): [Notes, Record<string, Meta> | null] {
  const n = notesOf(q); const data = useSyncExternalStore(useCallback(f => { n.subs.add(f); return () => { n.subs.delete(f); }; }, [n]), () => n.data);
  useEffect(() => { void load(n, q); }, [n, q]);
  return [n, data];
}
/** For the list around the lines: what staff marked urgent or due comes first, the rest stays in the page's own order. `id` gives false for an item
    that is decided: its old marks don't move it. An empty `q`: a list where nothing waits. */
export function useUrgentFirst(q: string): <T>(items: T[], id: (t: T) => string | false) => T[] {
  const [, data] = useNotes(q);
  return (items, id) => (data ? urgentFirst(items, t => data[id(t) || '']) : items);
}
/** One line under an item that waits: how long, how urgent, who has it, when it is due. `label` names the item for a screen reader. */
export function WorkLine({ q, id, at, label, taken = false }: { q: string; id: string; at?: number | null; label: string; /** the page has its own "Take it" */ taken?: boolean }) {
  const [n, data] = useNotes(q); const [open, setOpen] = useState(false); const [msg, setMsg] = useState('');
  const m = data?.[id] ?? {}; const l = lineParts(m, at, Date.now());
  const set = async (body: object) => { setMsg(''); try { await api(`/admin/work-meta/${q}/${encodeURIComponent(id)}`, { method: 'PUT', body }); await load(n, q, true); } catch (e) { setMsg((e as Error).message); } };
  if (!data && !l.wait) return null;
  return <div className="workline">
    {l.wait ? <span>{l.wait}</span> : null}{l.priority ? <span className={'pill ' + l.tone}>{l.priority}</span> : null}{l.owner && !taken ? <span>{l.owner}</span> : null}{l.due ? <span className={l.late ? 'late' : ''}>{l.due}</span> : null}
    {data ? <>{taken ? null : m.owner ? <button type="button" className="linkbtn" aria-label={`Let go of ${label}`} onClick={() => void set({ owner: '' })}>Let go</button> : <button type="button" className="linkbtn" aria-label={`Take ${label}`} onClick={() => void set({ owner: 'me' })}>Take it</button>}
      <button type="button" className="linkbtn" aria-expanded={open} aria-label={`Priority and due date of ${label}`} onClick={() => setOpen(!open)}>{open ? 'Close' : 'Priority and date'}</button></> : null}
    {open && data ? <><select aria-label={`Priority of ${label}`} value={m.priority ?? 'normal'} onChange={e => void set({ priority: e.target.value })}>{PRIORITY.map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select>
      <input type="date" aria-label={`Due date of ${label}`} value={dayOf(m.dueAt)} onChange={e => void set(e.target.value ? { dueAt: dueFromDay(e.target.value) } : { clearDue: true })} /></> : null}
    {msg ? <span className="late" role="status">{msg}</span> : null}
  </div>;
}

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

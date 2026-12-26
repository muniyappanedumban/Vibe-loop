/* One bar for many rows (switch adminBulk, OFF: no boxes and no bar). A list keeps its own table and adds: const pick = useChosen(ids); <PickAll p={pick} /> in the heading,
   <Pick p={pick} id name /> in each row, <BulkBar p={pick} rows acts done /> under the table. The window with the list, the count and "Retry failed only" is BulkPanel. */
import { useContext, useState } from 'react';
import { ask } from '../Ask';
import { flipAll, flipOne, still } from '../bulkPick';
import { oneByOne, type BulkAnswer } from '../bulkRun';
import { PermCtx } from '../permCtx';
import { reasonOk } from '../simplePlaces';
import { BulkPanel, type BulkRow } from './BulkPanel';

export type Picked = { on: boolean; ids: string[]; all: string[]; set: (ids: string[]) => void; /** all that match the filter, also on other pages */ more?: () => Promise<{ ids: string[]; cut: boolean }>; far: boolean; setFar: (ids: string[] | null) => void };
/** `more` and `of` (the filter as a text): then all that match can be chosen too. Another filter forgets them. */
export function useChosen(shown: string[], may = true, more?: Picked['more'], of = ''): Picked {
  const on = useContext(PermCtx)?.tools?.bulk === true && may; const [ids, set] = useState<string[]>([]); const [far, put] = useState<{ of: string; ids: string[] } | null>(null); const mine = far?.of === of ? far.ids : null, all = mine ? [...new Set([...mine, ...shown])] : shown;
  return { on, all, ids: on ? still(ids, all) : [], set, more, far: !!mine, setFar: x => { put(x ? { of, ids: x } : null); set(x ?? []); } };
}
export const PickAll = ({ p }: { p: Picked }) => p.on ? <th><input type="checkbox" aria-label="Choose all on this page" checked={p.all.length > 0 && p.ids.length === p.all.length} ref={x => { if (x) x.indeterminate = p.ids.length > 0 && p.ids.length < p.all.length; }} onChange={() => p.set(flipAll(p.ids, p.all))} /></th> : null;
/** `free`: a row that can't be chosen (an empty "New" line) keeps its place in the table. */
export const PickBox = ({ p, id, name }: { p: Picked; id: string; name: string }) => <input type="checkbox" aria-label={`Choose ${name}`} checked={p.ids.includes(id)} onChange={() => p.set(flipOne(p.ids, id))} />;
export const Pick = ({ p, id, name, free }: { p: Picked; id: string; name: string; free?: boolean }) => p.on ? <td>{free ? null : <PickBox p={p} id={id} name={name} />}</td> : null;

export type BulkAct = { key: string; name: string; danger?: boolean; /** the address takes no reason, so none is asked: the window asks once more by itself */ plain?: boolean; /** said in the window, for example whether it can be brought back */ note?: string; /** why this row can't */ no?: (id: string) => string | null;
  /** one row after another */ each?: (id: string, reason: string) => Promise<unknown>; /** or all in one call */ many?: (ids: string[], reason: string) => Promise<BulkAnswer>;
  /** puts one back as it was before; the page still shows the old state then */ undo?: (id: string, reason: string) => Promise<unknown> };
export function BulkBar({ p, name, acts, done, children }: { p: Picked; name: (id: string) => string; acts: BulkAct[]; done: () => void; children?: React.ReactNode }) {
  const [now, setNow] = useState<{ act: BulkAct; ids: string[]; reason: string } | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const wide = async () => { setBusy(true); setMsg(''); try { const r = await p.more!(); p.setFar(r.ids); if (r.cut) setMsg(`More than ${r.ids.length} match. The first ${r.ids.length} are chosen; do the rest after these.`); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!p.on || (!p.all.length && !now)) return null;
  const start = async (act: BulkAct) => { setMsg(''); const ids = p.ids; if (act.plain) { setNow({ act, ids, reason: '' }); return; } const reason = await ask(`${act.name}: ${ids.length}.\nWhy? (5 characters or more; kept in the history)`); if (reason === null) return;
    if (!reasonOk(reason)) { setMsg('Not done: write a reason of 5 characters or more.'); return; } setNow({ act, ids, reason: reason.trim() }); };
  const rows: BulkRow[] = now ? now.ids.map(id => ({ id, label: name(id), no: now.act.no?.(id) ?? null })) : [];
  return <div className="row mt" role="group" aria-label="Many rows at once" style={{ flexWrap: 'wrap' }}>
    <button className="btn sm ghost" disabled={!p.all.length} onClick={() => p.set(flipAll(p.ids, p.all))}>{p.ids.length && p.ids.length === p.all.length ? 'Choose none' : `Choose all ${p.all.length}${p.far ? '' : ' shown'}`}</button>
    {p.more ? p.far ? <button className="btn sm ghost" onClick={() => p.setFar(null)}>Only this page</button> : <button className="btn sm ghost" disabled={busy} onClick={() => void wide()}>{busy ? 'Looking…' : 'Choose all that match'}</button> : null}
    <span className="small" role="status">{p.ids.length} chosen</span>
    {p.ids.length ? acts.map(a => <button key={a.key} className={a.danger ? 'btn sm danger' : 'btn sm'} onClick={() => void start(a)}>{a.name}</button>) : null}{children}
    {msg ? <span className="small" role="alert">{msg}</span> : null}
    {now ? <BulkPanel verb={`${now.act.name}:`} rows={rows} note={now.act.note ?? (now.act.danger ? 'This can’t be brought back here.' : now.act.plain ? undefined : 'Each change is one line in the history, with your reason.')}
      send={ids => now.act.many ? now.act.many(ids, now.reason) : oneByOne(ids, id => now.act.each!(id, now.reason))} undo={now.act.undo ? ids => oneByOne(ids, id => now.act.undo!(id, `Undo: ${now.reason}`.slice(0, 300))) : undefined} onClose={changed => { setNow(null); if (changed) { p.setFar(null); done(); } }} /> : null}</div>;
}

/** The same around any table, also deep inside a page: <Many ids name acts done>{p => <table>…</table>}</Many>. While the switch is off only the table is there. */
export function Many({ ids, may, children, extra, ...bar }: { ids: string[]; may?: boolean; /** a box beside the buttons, for example how much */ extra?: React.ReactNode; name: (id: string) => string; acts: BulkAct[]; done: () => void; children: (p: Picked) => React.ReactNode }) {
  const p = useChosen(ids, may); return <>{children(p)}<BulkBar p={p} {...bar}>{p.ids.length ? extra : null}</BulkBar></>;
}

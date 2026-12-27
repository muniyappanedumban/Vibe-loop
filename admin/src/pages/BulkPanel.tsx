/* UX 50: one way to run an action on many rows. First a window lists every row that will change, and the ones that can't with the reason (nothing is sent yet); after
   it ran, the ones that failed are listed with the reason, with "Retry failed only". Used wherever the admin changes many things at once. */
import { useState } from 'react';
import { Dialog } from '../Dialog';
import { Icon } from '../icons';
import { errorFile, merge, outcome, type BulkAnswer, type BulkOutcome } from '../bulkRun';

export type BulkRow = { id: string; label: string; /** what happens to it, or what to know about it */ note?: string; /** why it can't be changed: it is listed, never sent */ no?: string | null };
type Props = { verb: string; rows: BulkRow[]; send: (ids: string[]) => Promise<BulkAnswer>; onClose: (changed: boolean) => void; /** one more thing to know before it runs */ note?: string; /** puts the ones that were done back as they were; only where nothing is lost */ undo?: (ids: string[]) => Promise<BulkAnswer> };
/** Changed now, not only asked for. */
const live = (r: BulkOutcome) => r.done.filter(x => !r.asked?.includes(x));
export function BulkPanel({ verb, rows, send, onClose, note, undo }: Props) {
  const [busy, setBusy] = useState(false); const [res, setRes] = useState<BulkOutcome | null>(null); const [err, setErr] = useState(''); const [waits, setWaits] = useState(''); const [back, setBack] = useState<BulkOutcome | null>(null);
  const yes = rows.filter(r => !r.no), out = rows.filter(r => r.no); const name = (id: string) => rows.find(r => r.id === id)?.label ?? id; const over = !!res || !!waits;
  const go = async (ids: string[]) => { setBusy(true); setErr('');
    try { const a = await send(ids); if (a.waits) return setWaits(a.waits); const o = outcome(ids, a); setRes(r => (r ? merge(r, o) : o)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  const putBack = async () => { if (!undo || !res) return; setBusy(true); setErr(''); try { const mine = live(res); setBack(outcome(mine, await undo(mine))); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  const file = (bad: BulkOutcome['failed']) => { const u = URL.createObjectURL(new Blob([errorFile(bad.map(x => ({ ...x, name: name(x.id) })))], { type: 'text/csv;charset=utf-8' })); const a = document.createElement('a'); a.href = u; a.download = 'not-changed.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); };
  return <Dialog backClassName="drawer-wrap" className="drawer" label={`${verb}: ${yes.length}`} onClose={() => onClose(over)}>
    <header className="drawer-h"><b>{verb} · {yes.length}</b><button className="iconbtn sm" aria-label="Close" onClick={() => onClose(over)}><Icon name="x" size={14} /></button></header>
    {err ? <div className="errbox" role="alert">{err}</div> : null}
    {waits ? <div role="status"><p>{waits}</p><button className="btn sm ghost" onClick={() => onClose(true)}>Close</button></div> : !res ? <>
      <p className="small">{yes.length ? `Nothing is sent yet. ${yes.length === 1 ? 'This one' : `These ${yes.length}`} will change:` : 'None of these can be changed.'}</p>
      {yes.length ? <ul className="bulklist">{yes.map(r => <li key={r.id}>{r.label}{r.note ? <span className="muted">: {r.note}</span> : null}</li>)}</ul> : null}
      {out.length ? <><p className="small"><b>{out.length} can’t be changed:</b></p><ul className="bulklist">{out.map(r => <li key={r.id}>{r.label}<span className="muted">: {r.no}</span></li>)}</ul></> : null}
      {note ? <p className="small muted">{note}</p> : null}
      <div className="row mt">{yes.length ? <button className="btn sm prism" disabled={busy} onClick={() => void go(yes.map(r => r.id))}>{busy ? 'Working…' : `${verb} ${yes.length}`}</button> : null}
        <button className="btn sm ghost" disabled={busy} onClick={() => onClose(false)}>Cancel</button></div>
    </> : <div role="status">
      <p>{res.asked ? <><b>{res.asked.length} sent to a second person</b>, who decides in Approvals{live(res).length ? ', ' : ''}</> : null}{!res.asked || live(res).length ? <b>{live(res).length} done</b> : null}{res.failed.length ? <>, <b className="red">{res.failed.length} not changed</b></> : null}.</p>
      {res.failed.length ? <><table className="tbl"><thead><tr><th>Not changed</th><th>Why</th></tr></thead><tbody>{res.failed.map(f => <tr key={f.id}><td>{name(f.id)}</td><td className="small">{f.reason}</td></tr>)}</tbody></table>
        <div className="row mt"><button className="btn sm" disabled={busy} onClick={() => void go(res.failed.map(f => f.id))}>{busy ? 'Working…' : `Retry failed only (${res.failed.length})`}</button> <button className="btn sm ghost" onClick={() => file(res.failed)}>Save this list as a file</button></div></> : null}
      {back ? <p><b>{back.done.length} put back</b>{back.failed.length ? <>, <b className="red">{back.failed.length} not put back</b>: {back.failed.map(x => `${name(x.id)} (${x.reason})`).join(', ')}</> : null}.</p> : undo && live(res).length ? <div className="row mt"><button className="btn sm ghost" disabled={busy} onClick={() => void putBack()}>Undo: put the {res.done.length} back as they were</button></div> : null}
      <div className="row mt"><button className="btn sm ghost" onClick={() => onClose(true)}>Close</button></div>
    </div>}
  </Dialog>;
}

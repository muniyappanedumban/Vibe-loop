/* UX 50: one way to run an action on many rows. First a window lists every row that will change, and the ones that can't with the reason (nothing is sent yet); after
   it ran, the ones that failed are listed with the reason, with "Retry failed only". Used wherever the admin changes many things at once. */
import { useState } from 'react';
import { Dialog } from '../Dialog';
import { Icon } from '../icons';
import { merge, outcome, type BulkAnswer, type BulkOutcome } from '../bulkRun';

export type BulkRow = { id: string; label: string; /** what happens to it, or what to know about it */ note?: string; /** why it can't be changed: it is listed, never sent */ no?: string | null };
type Props = { verb: string; rows: BulkRow[]; send: (ids: string[]) => Promise<BulkAnswer>; onClose: (changed: boolean) => void; /** one more thing to know before it runs */ note?: string };
export function BulkPanel({ verb, rows, send, onClose, note }: Props) {
  const [busy, setBusy] = useState(false); const [res, setRes] = useState<BulkOutcome | null>(null); const [err, setErr] = useState(''); const [waits, setWaits] = useState('');
  const yes = rows.filter(r => !r.no), out = rows.filter(r => r.no); const name = (id: string) => rows.find(r => r.id === id)?.label ?? id; const over = !!res || !!waits;
  const go = async (ids: string[]) => { setBusy(true); setErr('');
    try { const a = await send(ids); if (a.waits) return setWaits(a.waits); const o = outcome(ids, a); setRes(r => (r ? merge(r, o) : o)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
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
      <p><b>{res.done.length} done</b>{res.failed.length ? <>, <b className="red">{res.failed.length} not changed</b></> : null}.</p>
      {res.failed.length ? <><table className="tbl"><thead><tr><th>Not changed</th><th>Why</th></tr></thead><tbody>{res.failed.map(f => <tr key={f.id}><td>{name(f.id)}</td><td className="small">{f.reason}</td></tr>)}</tbody></table>
        <div className="row mt"><button className="btn sm" disabled={busy} onClick={() => void go(res.failed.map(f => f.id))}>{busy ? 'Working…' : `Retry failed only (${res.failed.length})`}</button></div></> : null}
      <div className="row mt"><button className="btn sm ghost" onClick={() => onClose(true)}>Close</button></div>
    </div>}
  </Dialog>;
}

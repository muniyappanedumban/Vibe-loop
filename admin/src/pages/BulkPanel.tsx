/* UX 50: one way to run an action on many rows. First a window lists every row that will change (nothing is sent yet); after it ran, the
   ones that failed are listed with the reason, with "Retry failed only". Used by the accounts list; other bulk actions can use it too. */
import { useState } from 'react';
import { Dialog } from '../Dialog';
import { Icon } from '../icons';
import { merge, outcome, type BulkAnswer, type BulkOutcome } from '../bulkRun';

type Props = { verb: string; rows: { id: string; label: string }[]; send: (ids: string[]) => Promise<BulkAnswer>; onClose: (changed: boolean) => void };
export function BulkPanel({ verb, rows, send, onClose }: Props) {
  const [busy, setBusy] = useState(false); const [res, setRes] = useState<BulkOutcome | null>(null); const [err, setErr] = useState('');
  const name = (id: string) => rows.find(r => r.id === id)?.label ?? id;
  const go = async (ids: string[]) => { setBusy(true); setErr('');
    try { const o = outcome(ids, await send(ids)); setRes(r => (r ? merge(r, o) : o)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  return <Dialog backClassName="drawer-wrap" className="drawer" label={`${verb}: ${rows.length}`} onClose={() => onClose(!!res)}>
    <header className="drawer-h"><b>{verb} · {rows.length}</b><button className="iconbtn sm" aria-label="Close" onClick={() => onClose(!!res)}><Icon name="x" size={14} /></button></header>
    {err ? <div className="errbox" role="alert">{err}</div> : null}
    {!res ? <>
      <p className="small">Nothing is sent yet. These {rows.length} will change:</p>
      <ul className="bulklist">{rows.map(r => <li key={r.id}>{r.label}</li>)}</ul>
      <div className="row mt"><button className="btn sm prism" disabled={busy || !rows.length} onClick={() => void go(rows.map(r => r.id))}>{verb} {rows.length}</button>
        <button className="btn sm ghost" disabled={busy} onClick={() => onClose(false)}>Cancel</button></div>
    </> : <div role="status">
      <p><b>{res.done.length} done</b>{res.failed.length ? <>, <b className="red">{res.failed.length} not changed</b></> : null}.</p>
      {res.failed.length ? <><table className="tbl"><thead><tr><th>Not changed</th><th>Why</th></tr></thead><tbody>{res.failed.map(f => <tr key={f.id}><td>{name(f.id)}</td><td className="small">{f.reason}</td></tr>)}</tbody></table>
        <div className="row mt"><button className="btn sm" disabled={busy} onClick={() => void go(res.failed.map(f => f.id))}>Retry failed only ({res.failed.length})</button></div></> : null}
      <div className="row mt"><button className="btn sm ghost" onClick={() => onClose(true)}>Close</button></div>
    </div>}
  </Dialog>;
}

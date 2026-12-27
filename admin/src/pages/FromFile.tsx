/* Many from a file (switch adminBulk, OFF: nothing is drawn). One card for every list: a sample file, a CSV or Excel file, what can't be used with a file of it, then the window of
   the bulk bar with the list, the count and "Retry failed only". Each row goes to the same address as one typed by hand, so the same right, checks, second person and history count. */
import { useContext, useRef, useState } from 'react';
import { PermCtx } from '../permCtx';
import { oneByOne } from '../bulkRun';
import { badFile, planOf, readTable, sampleFile, type Col, type Line, type Plan } from '../tableFile';
import { BulkPanel } from './BulkPanel';

const MOST = 500;      // rows of one file: each is one call and one line in the history
const save = (text: string, name: string) => { const u = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' })), a = document.createElement('a'); a.href = u; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); };
export function FromFile({ what, verb, cols, one, check, name, send, done, note }: { /** "people", for the words and the file name */ what: string; verb: string; cols: Col[]; one: (v: Line['v']) => string; check?: (v: Line['v']) => string | null; name: (v: Line['v']) => string; send: (v: Line['v']) => Promise<unknown>; done: () => void; note?: string }) {
  const on = useContext(PermCtx)?.tools?.bulk === true; const [plan, setPlan] = useState<Plan | null>(null), [err, setErr] = useState(''), [open, setOpen] = useState(false), [file, setFile] = useState(''); const box = useRef<HTMLInputElement>(null);
  if (!on) return null;
  const read = async (f?: File) => { setErr(''); setPlan(null); if (!f) return; setFile(f.name);
    try { const rows = await readTable(f); if (rows.length < 2) throw new Error('There are no rows under the column names'); const p = planOf(rows, cols, one, check); if (p.good.length > MOST) throw new Error(`At most ${MOST} rows in one file. This one has ${p.good.length}.`); setPlan(p); } catch (e) { setErr(e instanceof Error ? e.message : 'This file can’t be read'); }
    if (box.current) box.current.value = ''; };      // the same file, put right, can be chosen again
  const by = (id: string) => plan!.good.find(l => l.id === id)!;
  return <details className="mt"><summary className="small">Many {what} from a file</summary>
    <p className="small muted">A CSV or Excel file with these names in the first row: {cols.map(c => c.name + (c.must ? '' : ' (may be empty)')).join(', ')}. Nothing is sent before you have seen the list.</p>
    <div className="row wrap"><button type="button" className="btn sm ghost" onClick={() => save(sampleFile(cols), `sample-${what.replace(/\W+/g, '-')}.csv`)}>Sample file</button>
      <label className="small">Choose the file <input ref={box} type="file" accept=".csv,.xlsx,text/csv" style={{ maxWidth: '100%' }} onChange={e => void read(e.target.files?.[0])} /></label></div>
    {err ? <p className="small" role="alert">{err}</p> : null}
    {plan ? <div role="status"><p className="small"><b>{file}</b>: {plan.missing.length ? `nothing can be used. Missing: ${plan.missing.join(', ')}.` : `${plan.good.length} can be sent${plan.bad.length ? `, ${plan.bad.length} can’t be used` : ''}.`}{plan.unknown.length ? ` Not read: ${plan.unknown.slice(0, 10).join(', ')}.` : ''}</p>
      {plan.bad.length ? <><ul className="small">{plan.bad.slice(0, 20).map(b => <li key={b.line}>Row {b.line}: {b.why}</li>)}</ul>{plan.bad.length > 20 ? <p className="small muted">{plan.bad.length - 20} more are in the file.</p> : null}<button type="button" className="btn sm ghost" onClick={() => save(badFile(plan.bad), 'rows-not-used.csv')}>Save these as a file</button> </> : null}
      {plan.good.length ? <button type="button" className="btn sm prism" onClick={() => setOpen(true)}>See the list</button> : null}</div> : null}
    {open && plan ? <BulkPanel verb={verb} rows={plan.good.map(l => ({ id: l.id, label: name(l.v) }))} note={note} send={ids => oneByOne(ids, id => send(by(id).v))} onClose={changed => { setOpen(false); if (changed) { setPlan(null); done(); } }} /> : null}
  </details>;
}

import { useState } from 'react';
import { diff, plainPath } from '../settingsDiff';

/** The bar under a settings form: one Save, nothing more (owner, 17 Dec).
 *  `careful` is for money: there every change is listed (now, after saving) and nothing is sent until "Confirm and save". */
export function ReviewSave({ dirty, busy, msg, onDiscard, onSave, label, was, now, block, careful }: {
  dirty: boolean; busy: boolean; msg: string; onDiscard: () => void; onSave: () => void; label: string; was?: unknown; now?: unknown; block?: boolean; careful?: boolean }) {
  const [open, setOpen] = useState(false);
  const review = !!careful && was !== undefined && now !== undefined, show = review && open && dirty;
  const changes = show ? diff(was, now) : [];
  return <>
    <div className={'savebar' + (dirty ? ' dirty' : '')}><span>{dirty ? 'Unsaved changes.' : msg}</span>
      <div className="row"><button className="btn sm ghost" disabled={!dirty || busy} onClick={() => { setOpen(false); onDiscard(); }}>Discard</button>
        <button className="btn sm prism" aria-label={review ? undefined : label} disabled={!dirty || busy || block} onClick={review ? () => setOpen(true) : onSave}>{review ? 'Review and save' : 'Save'}</button></div></div>
    {show ? <div className="reviewbox" role="region" aria-label="Review your changes">
      <b>Review: {changes.length} {changes.length === 1 ? 'change' : 'changes'}</b>
      <table><thead><tr><th>Setting</th><th>Now</th><th>After saving</th></tr></thead>
        <tbody>{changes.slice(0, 200).map(c => <tr key={c.path}><td title={c.path}>{plainPath(c.path)}</td><td className="muted">{c.a}</td><td><b>{c.b}</b></td></tr>)}</tbody></table>
      {changes.length > 200 ? <p className="small muted">And {changes.length - 200} more.</p> : null}
      <div className="row end mt"><button className="btn sm ghost" disabled={busy} onClick={() => setOpen(false)}>Back to editing</button>
        <button className="btn sm prism" disabled={busy || !changes.length} onClick={() => { setOpen(false); onSave(); }}>Confirm and save</button></div>
    </div> : null}
  </>;
}

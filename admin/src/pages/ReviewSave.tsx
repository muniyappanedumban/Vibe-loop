import { useState } from 'react';
import { diff, plainPath } from '../settingsDiff';

/** The bar under a settings form: one Save, nothing more (owner, 17 Dec).
 *  `careful` is for money: there every change is listed (now, after saving) and nothing is sent until "Confirm and save". */
export function ReviewSave({ dirty, busy, msg, onDiscard, onSave, label, was, now, block, careful }: {
  dirty: boolean; busy: boolean; msg: string; onDiscard: () => void; onSave: () => void; label: string; was?: unknown; now?: unknown; block?: boolean; careful?: boolean }) {
  const [open, setOpen] = useState(false);
  const review = !!careful && was !== undefined && now !== undefined, show = review && open && dirty;
  const changes = show ? diff(was, now) : [];
  const plain = !careful && dirty && was !== undefined && now !== undefined;      // UX 43: every settings page shows what was and what will be, still with one Save
  return <>
    {plain ? <Changes was={was} now={now} /> : null}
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

/** UX 43: before and after of an unsaved change, under any settings form. Short lists are open; nothing is asked, Save stays one press. */
export function Changes({ was, now, most = 50 }: { was: unknown; now: unknown; most?: number }) {
  const rows = diff(was, now); if (!rows.length) return null;
  return <details className="changes" open={rows.length <= 3}><summary>What changes: {rows.length} {rows.length === 1 ? 'setting' : 'settings'}</summary>
    <table><thead><tr><th>Setting</th><th>Was</th><th>Now</th></tr></thead>
      <tbody>{rows.slice(0, most).map(c => <tr key={c.path}><td title={c.path}>{plainPath(c.path)}</td><td className="muted">{c.a}</td><td><b>{c.b}</b></td></tr>)}</tbody></table>
    {rows.length > most ? <p className="small muted">And {rows.length - most} more.</p> : null}</details>;
}

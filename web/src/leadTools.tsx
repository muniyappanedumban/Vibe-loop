/* Lead forms: how a form is doing, notes on an answer, asking for a check of a charged one, and deleting one. Rules: leadInbox.ts. */
import { useState } from 'react';
import { api, num } from './api';
import { FormError, Gate, useAction, useLoad } from './ui';
import { beingChecked, canReport, deleteAsk, funnelText, ownNote, placeName, places, reasonOk, STEPS, type Funnel } from './leadInbox';
import { ask } from './ask';

/** `seen`: how many answers the list shows; a change reads the counts again. */
export function FormCounts({ id, seen }: { id: string; seen: number }) {
  const q = useLoad(() => api<Funnel>(`/lead-forms/${id}/funnel`), [id, seen]);
  return <Gate q={q}>{f => <><p>{funnelText(f)}</p>
    {places(f).length > 0 && <div className="table-wrap" style={{ marginBottom: 16 }}><table><thead><tr><th scope="col">Where</th><th scope="col">Views</th><th scope="col">Answers</th></tr></thead>
      <tbody>{places(f).map(p => <tr key={p.id}><td>{placeName(p.kind)}</td><td>{num(p.views)}</td><td>{num(p.responses)}</td></tr>)}</tbody></table></div>}</>}</Gate>;
}

type Lead = { id: string; status: string; note?: string; billing?: { billed: boolean }; contactShown?: boolean };   // L1452: false = phone/email masked until revealed
export function LeadStep({ r, busy, set }: { r: Lead; busy: boolean; set: (status: string) => void }) {
  if (beingChecked(r.status)) return <span className="pill pill--warn">Being checked</span>;
  return <select value={r.status} disabled={busy} onChange={e => set(e.target.value)} aria-label="Status">{STEPS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>;
}

export function LeadTools({ form, r, done }: { form: string; r: Lead; done: () => void }) {
  const mine = ownNote(r.note); const [open, setOpen] = useState<'' | 'note' | 'report'>(''); const [text, setText] = useState(''); const a = useAction(); const url = `/lead-forms/${form}/responses/${r.id}`;
  const show = (k: 'note' | 'report') => { setText(k === 'note' ? mine : ''); setOpen(open === k ? '' : k); };
  const send = () => a.run(async () => {
    if (open === 'report') await api(`${url}/dispute`, { method: 'POST', body: { reason: text.trim() } });
    else await api(url, { method: 'PATCH', body: { note: text.trim() } });
    setOpen(''); done();
  });
  return <>
    {mine && open !== 'note' ? <p className="small">{mine}</p> : null}
    {open ? <form onSubmit={e => { e.preventDefault(); send(); }}>
      <label className="small">{open === 'note' ? 'Note (only you see it)' : 'What is wrong with this answer? Our team checks it and returns the charge if you’re right.'}
        <textarea value={text} onChange={e => setText(e.target.value)} rows={2} maxLength={open === 'note' ? 1000 : 500} autoFocus /></label>
      <button className="btn btn--primary" disabled={a.busy || (open === 'report' && !reasonOk(text))}>{open === 'note' ? 'Save note' : 'Ask for a check'}</button>
      <button type="button" className="btn btn--link" onClick={() => setOpen('')}>Cancel</button></form>
    : <div className="row"><button className="btn btn--link" onClick={() => show('note')}>{mine ? 'Edit note' : 'Add note'}</button>
      {r.contactShown === false && <span className="muted small" title="Showing them is recorded.">Phone and email hidden</span>}
      {r.contactShown === false && <button className="btn btn--link" disabled={a.busy} onClick={() => a.run(async () => { await api(`${url}/reveal`, { method: 'POST' }); done(); })}>Show phone and email</button>}
      {canReport(r) && <button className="btn btn--link" onClick={() => show('report')}>Not a real enquiry?</button>}
      <button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask(deleteAsk(r), 'Delete')) a.run(async () => { await api(url, { method: 'DELETE' }); done(); }); }}>Delete</button></div>}
    <FormError err={a.err} /></>;
}

/* Lead forms: how a form is doing, notes on an answer, asking for a check of a charged one, and deleting one. Rules: leadInbox.ts. */
import { useState } from 'react';
import { api, fromIstInput, num, when } from './api';
import { ErrorBox, FormError, Gate, notThere, useAction, useLoad } from './ui';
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

// Growth 06 (features.leadMore, OFF: the server answers 404 and nothing is drawn): tags, tasks, the same person in two forms, one step back.
type Task = { id: string; text: string; due: number | null; done: number | null };
type Other = { id: string; form: string; name: string; status: string; at: number };
export type LeadExtra = { tags: string[]; tasks: Task[]; undo: boolean; with: Other[]; same: Other[] };
export type LeadExtras = { items: Record<string, LeadExtra>; tags: string[] };
const stepName = (s: string) => STEPS.find(([k]) => k === s)?.[1] ?? 'Being checked';
export function LeadMore({ form, id, x, done }: { form: string; id: string; x?: LeadExtra; done: () => void }) {
  const [add, setAdd] = useState<'' | 'tag' | 'task'>(''); const [text, setText] = useState(''); const [due, setDue] = useState(''); const a = useAction(); const url = `/lead-forms/${form}/responses/${id}`;
  if (!x) return null;
  const go = (path: string, method: string, body?: unknown) => a.run(async () => { await api(`${url}/${path}`, { method, body }); setAdd(''); setText(''); setDue(''); done(); });
  const send = () => add === 'tag' ? go('tags', 'PUT', { tags: [...x.tags, text.trim()] }) : go('tasks', 'POST', { text: text.trim(), due: due ? fromIstInput(due) : null });
  return <div className="small">
    {x.tags.length ? <div className="row">{x.tags.map(t => <span key={t} className="pill">{t} <button className="btn btn--link" disabled={a.busy} aria-label={`Remove tag ${t}`} onClick={() => go('tags', 'PUT', { tags: x.tags.filter(y => y !== t) })}>×</button></span>)}</div> : null}
    {x.tasks.map(t => <div key={t.id} className="row"><label className="check"><input type="checkbox" checked={!!t.done} disabled={a.busy} onChange={e => go(`tasks/${t.id}`, 'PATCH', { done: e.target.checked })} /> {t.text}{t.due ? <span className="muted"> · {when(t.due)}</span> : null}</label>
      <button className="btn btn--link" disabled={a.busy} aria-label={`Delete task ${t.text}`} onClick={() => go(`tasks/${t.id}`, 'DELETE')}>Delete</button></div>)}
    {x.with.length ? <p>Same person: {x.with.map(o => `${o.name} (${stepName(o.status)})`).join(', ')} <button className="btn btn--link" disabled={a.busy} onClick={() => go('same', 'DELETE')}>Take apart</button></p> : null}
    {x.same.map(o => <p key={o.id}>Also answered {o.name} <button className="btn btn--link" disabled={a.busy} onClick={() => go('same', 'POST', { with: o.id })}>Put together</button></p>)}
    {add ? <form onSubmit={e => { e.preventDefault(); send(); }}><label>{add === 'tag' ? 'Tag' : 'What has to be done'}<input value={text} onChange={e => setText(e.target.value)} maxLength={add === 'tag' ? 30 : 200} autoFocus /></label>
      {add === 'task' ? <label>Until (IST, optional)<input type="datetime-local" value={due} onChange={e => setDue(e.target.value)} /></label> : null}
      <button className="btn btn--primary" disabled={a.busy || !text.trim()}>Add</button><button type="button" className="btn btn--link" onClick={() => setAdd('')}>Cancel</button></form>
    : <div className="row"><button className="btn btn--link" onClick={() => setAdd('tag')}>Add tag</button><button className="btn btn--link" onClick={() => setAdd('task')}>Add task</button>{x.undo ? <button className="btn btn--link" disabled={a.busy} onClick={() => go('undo', 'POST')}>Undo last step</button> : null}</div>}
    <FormError err={a.err} /></div>;
}

type OpenTask = { id: string; text: string; due: number | null; form: string; formName: string; answer: string; late: boolean };
/** Everything that still has to be done, the soonest first, over all forms. Nothing while leadMore is off or the list is empty. */
export function OpenTasks({ show }: { show: (form: string) => void }) {
  const q = useLoad(() => api<{ items: OpenTask[] }>('/lead-tasks').catch(e => { if (notThere(e)) return null; throw e; }), []); const a = useAction(); const items = q.data?.items ?? [];
  if (q.error) return <div className="card"><h2 style={{ marginTop: 0 }}>To do</h2><ErrorBox error={q.error} retry={q.reload} /></div>;      // a list that did not come is not an empty list
  if (!items.length) return null;
  const tick = (t: OpenTask) => a.run(async () => { await api(`/lead-forms/${t.form}/responses/${t.answer}/tasks/${t.id}`, { method: 'PATCH', body: { done: true } }); q.reload(); });
  return <div className="card"><h2 style={{ marginTop: 0 }}>To do</h2>{items.map(t => <div key={t.answer + t.id} className="row"><label className="check"><input type="checkbox" checked={false} disabled={a.busy} onChange={() => tick(t)} /> {t.text}</label>
    {t.due ? <span className="muted small">{t.late ? 'Late, ' : ''}{when(t.due)}</span> : null}<span className="grow" /><button className="btn btn--link" onClick={() => show(t.form)}>{t.formName}</button></div>)}<FormError err={a.err} /></div>;
}

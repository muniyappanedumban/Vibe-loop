/* L1644 / L1649 experiment log (backend/app/routes_experiment_log.py; features.experimentLog, OFF). A permanent record of what was
   tried and learnt: entries are only added to, never edited. A person's data pasted by mistake is blanked by two staff. */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { ask } from '../Ask';

type Result = 'won' | 'lost' | 'neutral' | 'stopped';
type Entry = { id: string; key: string; title: string; hypothesis: string; result: Result; learning: string; evidence: string; at: number;
  notes: { text: string; at: number }[]; redactPending?: { field: string } };
const TONE: Record<Result, string> = { won: 'green', lost: 'red', neutral: 'gray', stopped: 'amber' };
const blank = { key: '', title: '', hypothesis: '', result: 'neutral' as Result, learning: '', evidence: '' };

export function ExperimentLog() {
  const { Card, Pill } = KIT;
  const [key, setKey] = useState('');
  const list = useApi<{ items: Entry[] }>(`/admin/experiments/log${key ? `?key=${encodeURIComponent(key)}` : ''}`);
  const [f, setF] = useState(blank); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>, done: string) => {
    if (busy) return; setBusy(true); setMsg(null);
    try { await fn(); setMsg(done); list.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const why = async (what: string) => { const r = await ask(`Why: ${what}? (kept in the audit log)`); return r && r.trim().length >= 3 ? r.trim().slice(0, 300) : null; };
  const ready = f.title.trim().length >= 3 && f.hypothesis.trim().length >= 3 && f.learning.trim().length >= 3;
  const add = async () => { const reason = await noted(`record “${f.title.trim()}”`);
    run(() => api('/admin/experiments/log', { method: 'POST', body: { ...f, reason } }).then(() => setF(blank)), 'Recorded'); };
  const note = async (e: Entry) => { const text = await ask('A later finding (kept with its date)'); if (!text || text.trim().length < 3) return; const reason = await why('add this note'); if (!reason) return;
    run(() => api(`/admin/experiments/log/${e.id}/note`, { method: 'POST', body: { text: text.trim().slice(0, 1000), reason } }), 'Note added'); };
  const redact = async (e: Entry) => { const field = await ask('Which text holds a person’s data: title, hypothesis, learning, evidence, or note:N'); if (!field) return;
    const reason = await why(`blank the ${field.trim()} of “${e.title}”`); if (!reason) return;
    run(() => api(`/admin/experiments/log/${e.id}/redact`, { method: 'POST', body: { field: field.trim(), reason } }), 'Asked: another staff member approves it'); };
  const approve = async (e: Entry) => { const reason = await why(`blank the ${e.redactPending?.field} of “${e.title}”`); if (!reason) return;
    run(() => api(`/admin/experiments/log/${e.id}/redact/approve`, { method: 'POST', body: { reason } }), 'Removed'); };

  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Experiment log" extra={<input aria-label="Filter by switch key" placeholder="Switch key" value={key} onChange={e => setKey(e.target.value.trim())} />}>
      <p className="muted small">Findings stay here even after the feature, post or campaign is removed. Write findings, never people.</p>
      {list.error ? <Off r={list} /> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">Nothing recorded yet.</p> :
        list.data.items.map(e => <div key={e.id} className="mt">
          <div className="row" style={{ gap: 6 }}><b>{e.title}</b><Pill tone={TONE[e.result]}>{e.result}</Pill>{e.key ? <span className="small muted">{e.key}</span> : null}</div>
          <p className="small"><b>Tried:</b> {e.hypothesis}</p><p className="small"><b>Learnt:</b> {e.learning}</p>
          {e.evidence ? <p className="small muted">{e.evidence}</p> : null}
          {e.notes.map((n, i) => <p key={i} className="small muted">{new Date(n.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}: {n.text}</p>)}
          <div className="row" style={{ gap: 4 }}>
            <button className="btn sm ghost" disabled={busy} onClick={() => note(e)}>Add a note</button>
            {e.redactPending ? <button className="btn sm prism" disabled={busy} onClick={() => approve(e)}>Approve removing {e.redactPending.field}</button>
              : <button className="btn sm ghost" disabled={busy} onClick={() => redact(e)}>Remove a person’s data</button>}
          </div></div>)}
    </Card>
    <Card title="Record an experiment">
      <input aria-label="Switch key (optional)" placeholder="Switch key (optional)" maxLength={80} value={f.key} onChange={e => setF({ ...f, key: e.target.value })} />
      <input className="mt" aria-label="Title" placeholder="Title" maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
      <textarea className="mt" aria-label="What was tried" placeholder="What was tried, and what we expected" maxLength={1000} value={f.hypothesis} onChange={e => setF({ ...f, hypothesis: e.target.value })} />
      <select className="mt" aria-label="Result" value={f.result} onChange={e => setF({ ...f, result: e.target.value as Result })}>
        <option value="won">Won</option><option value="lost">Lost</option><option value="neutral">No difference</option><option value="stopped">Stopped</option></select>
      <textarea className="mt" aria-label="What was learnt" placeholder="What we learnt" maxLength={2000} value={f.learning} onChange={e => setF({ ...f, learning: e.target.value })} />
      <textarea className="mt" aria-label="Evidence" placeholder="Evidence: numbers, links to reports (no people)" maxLength={1000} value={f.evidence} onChange={e => setF({ ...f, evidence: e.target.value })} />
      <button className="btn sm prism mt" disabled={busy || !ready} onClick={add}>Record</button>
    </Card>
  </div>;
}

/* Questions of the Assessment Centre (R78, backend/app/assessments.py; features.assessments OFF). The right answer is stored encrypted and never shown again. */
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { SavedFilterBar } from './SavedFilterBar';

type Item = { id: string; area: string; level: number; lang: string; question: string; options: string[]; active: boolean };
const AREAS = { knowledge: 'General knowledge', logic: 'Logic', language: 'Language', job: 'Job skills' } as Record<string, string>;
const LEVELS = [1, 2, 3, 4, 5]; const blank = { question: '', options: ['', '', '', ''], answer: 0 };

export function AssessmentItems() {
  const { Card, Pill } = KIT; const [area, setArea] = useState('knowledge'); const [level, setLevel] = useState(1);
  const list = useApi<{ items: Item[] }>(`/admin/assessments/items?area=${area}&level=${level}`);
  const [f, setF] = useState(blank); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(null); try { await fn(); setMsg(done); list.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const opts = f.options.map(o => o.trim()); const kept = opts.filter(Boolean); const ok = f.question.trim().length >= 5 && kept.length >= 2 && !!opts[f.answer];
  const add = () => run(() => api('/admin/assessments/items', { method: 'POST', body: { area, level, question: f.question.trim(), options: kept, answer: opts.slice(0, f.answer).filter(Boolean).length } }).then(() => setF(blank)), 'Added. Publish it when it has been checked.');
  const live = (list.data?.items ?? []).filter(i => i.active).length;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Questions" extra={<div className="row"><select aria-label="Area" value={area} onChange={e => setArea(e.target.value)}>{Object.entries(AREAS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      <select aria-label="Level" value={level} onChange={e => setLevel(Number(e.target.value))}>{LEVELS.map(n => <option key={n} value={n}>Level {n}</option>)}</select></div>}>
      <SavedFilterBar table="questions" f={{ area: [area, setArea, 'knowledge'], level: [String(level), v => setLevel(Number(v)), '1'] }} />
      <p className="muted small">A test opens once it has enough published questions (10 unless the limit was changed). Published here: {live}.</p>
      {list.error ? <Off r={list} /> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">No questions yet.</p> : <Many ids={list.data.items.map(i => i.id)} name={id => list.data!.items.find(i => i.id === id)?.question ?? id} done={list.reload} acts={([[true, 'Publish'], [false, 'Take back']] as const).map(([v, n]) => ({ key: String(v), name: n, plain: true, no: (id: string) => list.data!.items.find(i => i.id === id)?.active === v ? 'Already so' : null, each: (id: string) => api(`/admin/assessments/items/${id}`, { method: 'PATCH', body: { active: v } }), undo: (id: string) => api(`/admin/assessments/items/${id}`, { method: 'PATCH', body: { active: !v } }) }))}>{pk => <table className="tbl"><thead><tr><PickAll p={pk} /><th>Question</th><th>Options</th><th>Status</th><th /></tr></thead><tbody>
        {list.data!.items.map(i => <tr key={i.id}><Pick p={pk} id={i.id} name={i.question} /><td>{i.question}</td><td className="small">{i.options.join(' · ')}</td><td><Pill tone={i.active ? 'green' : 'amber'}>{i.active ? 'Published' : 'Draft'}</Pill></td>
          <td><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/assessments/items/${i.id}`, { method: 'PATCH', body: { active: !i.active } }), i.active ? 'Taken back' : 'Published')}>{i.active ? 'Take back' : 'Publish'}</button></td></tr>)}</tbody></table>}</Many>}
    </Card>
    <Card title={`New question: ${AREAS[area]}, level ${level}`}>
      <textarea aria-label="Question" placeholder="Question" maxLength={1000} value={f.question} onChange={e => setF({ ...f, question: e.target.value })} />
      <p className="small muted">Mark the right answer.</p>
      {f.options.map((o, n) => <div key={n} className="row mt" style={{ gap: 6 }}><input type="radio" name="right" aria-label={`Option ${n + 1} is right`} checked={f.answer === n} onChange={() => setF({ ...f, answer: n })} />
        <input aria-label={`Option ${n + 1}`} placeholder={`Option ${n + 1}`} maxLength={200} value={o} onChange={e => setF({ ...f, options: f.options.map((x, k) => k === n ? e.target.value : x) })} /></div>)}
      <button className="btn sm prism mt" disabled={busy || !ok} onClick={add}>Add</button>
    </Card>
  </div>;
}

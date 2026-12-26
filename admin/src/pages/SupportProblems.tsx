/* R67: the same problem from several people. Staff write a help article (a draft: Page Studio publishes it) or make a task for somebody.
   GET/POST /admin/support/problems (support); POST /admin/pages needs the content permission. features.supportProblems is OFF. */
import { Many, Pick, PickAll } from './BulkBar';
import { useRef, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Group = { subject: string; category: string; module: string | null; people: number; open: number; lastAt: number; tickets: { id: string; ticket: string }[]; taskId: string | null };
type Task = { id: string; title: string; tickets: string[]; assignee: string | null; article: string | null; done: boolean; by: string; at: number };
type Form = { g: Group; article: boolean; title: string; body: string; who: string };
const slug = () => `help-${Date.now().toString(36)}`;      // titles can be in any script, web addresses can't
const word = (s: string) => s.replace(/_/g, ' ');

export function SupportProblems() {
  const { Card, Gate, Pill } = KIT;
  const [days, setDays] = useState(30); const r = useApi<{ on: boolean; groups: Group[]; tasks: Task[]; readAll?: boolean }>(`/admin/support/problems?days=${days}`);
  const [f, setF] = useState<Form | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); setF(null); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const mark = (id: string, done: boolean) => api(`/admin/support/problems/${encodeURIComponent(id)}`, { method: 'POST', body: { done } });
  const draft = useRef<string | null>(null);   // the draft already saved, when only the task was refused: the next try must not make a second one
  const start = (g: Group, article: boolean) => { setMsg(''); draft.current = null; setF({ g, article, title: '', body: '', who: '' }); };
  const save = (x: Form) => go(async () => {
    if (x.article) {
      const text = { title: x.title.trim(), body: x.body.trim() };
      if (draft.current) await api(`/admin/pages/${draft.current}`, { method: 'PATCH', body: text });
      else { const s = slug(); await api('/admin/pages', { method: 'POST', body: { ...text, slug: s, module: x.g.module ?? 'both', kind: 'guide', published: false } }); draft.current = s; }
    }
    await api('/admin/support/problems', { method: 'POST', body: { title: x.title.trim(), tickets: x.g.tickets.map(t => t.id), assignee: x.who.trim() || null, article: draft.current } });
  }, x.article ? 'Draft saved. Publish it in Page Studio.' : 'Saved successfully.');
  return <Gate rs={[r]}>{() => !r.data!.on ? <Card title="Repeated problems"><p className="muted">This is off. Switch on “supportProblems” in All switches.</p></Card> : <>
    <Card title="Repeated problems" extra={<select aria-label="Days" value={days} onChange={e => setDays(+e.target.value)}>{[7, 30, 90].map(d => <option key={d} value={d}>Last {d} days</option>)}</select>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {r.data!.groups.length ? <table><thead><tr><th>Problem</th><th>People</th><th>Still open</th><th /></tr></thead><tbody>{r.data!.groups.map(g => <tr key={g.tickets[0].id}>
        <td><b>{g.subject}</b><br /><small className="muted">{g.module ? `${g.module} · ` : ''}{word(g.category)} · {g.tickets.slice(0, 5).map(t => t.ticket).join(', ')}{g.tickets.length > 5 ? ` and ${g.tickets.length - 5} more` : ''}</small></td>
        <td className="num">{g.people}</td><td className="num">{g.open}</td>
        <td className="r">{g.taskId ? <Pill tone="mint">Has a task</Pill> : <div className="row end"><button className="btn sm" onClick={() => start(g, true)}>Write an article</button><button className="btn sm ghost" onClick={() => start(g, false)}>Make a task</button></div>}</td></tr>)}</tbody></table>
        : <p className="muted">No problem was reported by three people or more.</p>}
      {r.data!.readAll === false ? <p className="muted small">Only the newest 1,000 tickets were compared.</p> : null}
      {f ? <div className="grid mt" style={{ gap: 8 }}><b>{f.article ? 'Help article' : 'Task'} for “{f.g.subject}”</b>
        <label className="small">Title <input style={{ width: '100%' }} value={f.title} maxLength={120} onChange={e => setF({ ...f, title: e.target.value })} /></label>
        {f.article ? <label className="small">Answer<textarea rows={6} style={{ width: '100%' }} value={f.body} onChange={e => setF({ ...f, body: e.target.value })} /></label> : null}
        <label className="small">Who does it (handle, optional) <input value={f.who} maxLength={120} placeholder="@name" onChange={e => setF({ ...f, who: e.target.value })} /></label>
        <div className="row"><button className="btn sm" disabled={busy || f.title.trim().length < 4 || (f.article && !f.body.trim())} onClick={() => save(f)}>{f.article ? 'Save draft' : 'Save task'}</button><button className="btn sm ghost" onClick={() => setF(null)}>Cancel</button></div></div> : null}
    </Card>
    <Card title="Tasks">{r.data!.tasks.length ? <Many ids={r.data!.tasks.map(t => t.id)} name={id => r.data!.tasks.find(t => t.id === id)?.title ?? id} done={r.reload} acts={[true, false].map(done => ({ key: String(done), name: done ? 'Done' : 'Open again', plain: true,
      no: (id: string) => (r.data!.tasks.find(t => t.id === id)?.done === done ? (done ? 'It is done' : 'It is open') : null), each: (id: string) => mark(id, done), undo: (id: string) => mark(id, !done) }))}>{p => <table>{p.on ? <thead><tr><PickAll p={p} /><th>Task</th><th /></tr></thead> : null}<tbody>{r.data!.tasks.map(t => <tr key={t.id} className={t.done ? 'dim' : ''}><Pick p={p} id={t.id} name={t.title} /><td><b>{t.title}</b><br /><small className="muted">{t.assignee ?? 'Nobody yet'} · {t.tickets.length === 1 ? '1 ticket' : `${t.tickets.length} tickets`}{t.article ? ` · article ${t.article}` : ''}</small></td>
      <td className="r"><button className="btn sm ghost" disabled={busy} onClick={() => go(() => api(`/admin/support/problems/${encodeURIComponent(t.id)}`, { method: 'POST', body: { done: !t.done } }), 'Saved successfully.')}>{t.done ? 'Open again' : 'Done'}</button></td></tr>)}</tbody></table>}</Many> : <p className="muted">No tasks.</p>}</Card>
  </>}</Gate>;
}

/* R90 Admin Academy content: lessons the admin writes (content.write), a short check per lesson, mandatory per staff role, progress (roles.read).
   A lesson whose text or questions change gets a new version, and staff who passed it must do it again. Plain text, never HTML. */
import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import { KIT } from '../App';

type Item = { id: string; title: string; page?: string | null; published: boolean; version: number; questions: number; mandatory: boolean; status: 'todo' | 'done' | 'redo'; roles?: string[] };
type List = { items: Item[]; editor: boolean; seesProgress?: boolean; mandatoryLeft: number; mandatoryTotal: number };
type Q = { q: string; options: string[]; answer?: number };
type Lesson = { id: string; title: string; body: string; page?: string | null; roles: string[]; questions: Q[]; published: boolean; version: number; status: Item['status'] };
type Prog = { staff: { handle: string; role: string; mandatory: number; done: number; left: string[] }[] };
const TONE = { done: 'mint', todo: 'amber', redo: 'coral' } as const;
const WORD = { done: 'done', todo: 'to do', redo: 'changed: redo' } as const;

export function AcademyLessons() {
  const { Card, Pill } = KIT;
  const [ls, setLs] = useState<List | null>(null); const [open, setOpen] = useState<Lesson | null>(null); const [ans, setAns] = useState<number[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [prog, setProg] = useState<Prog | null>(null);
  const [ed, setEd] = useState<{ id: string; json: string } | null>(null);
  const load = useCallback(async () => { try { setLs(await api<List>('/admin/academy/lessons')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>) => { setBusy(true); setMsg(null); try { await f(); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const show = (id: string) => run(async () => { const l = await api<Lesson>(`/admin/academy/lessons/${encodeURIComponent(id)}`); setOpen(l); setAns(l.questions.map(() => -1)); });
  if (!ls) return <Card title="Lessons"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  return <>
    <Card title={`Lessons · ${ls.items.length}`} extra={ls.mandatoryTotal ? <Pill tone={ls.mandatoryLeft ? 'amber' : 'mint'}>{ls.mandatoryLeft ? `${ls.mandatoryLeft} required left` : 'all required done'}</Pill> : null}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <table className="tbl"><thead><tr><th>Lesson</th><th>Check</th><th>For you</th><th>Status</th>{ls.editor ? <th>Edit</th> : null}</tr></thead>
        <tbody>{ls.items.map(i => <tr key={i.id}><td><button className="linkbtn" onClick={() => show(i.id)}>{i.title}</button>{i.published ? null : <> <Pill tone="gray">draft</Pill></>}</td>
          <td>{i.questions ? `${i.questions} questions` : '—'}</td><td>{i.mandatory ? 'required' : 'optional'}</td><td><Pill tone={TONE[i.status]}>{WORD[i.status]}</Pill></td>
          {ls.editor ? <td><button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { const l = await api<Lesson>(`/admin/academy/lessons/${encodeURIComponent(i.id)}`);
            setEd({ id: i.id, json: JSON.stringify({ title: l.title, body: l.body, page: l.page, roles: l.roles, questions: l.questions, published: l.published }, null, 2) }); })}>Edit</button></td> : null}</tr>)}
          {!ls.items.length ? <tr><td colSpan={5} className="muted small">No lessons yet.{ls.editor ? ' Write the first one below.' : ''}</td></tr> : null}</tbody></table>
    </Card>
    {open ? <Card title={open.title} extra={<Pill tone={TONE[open.status]}>{WORD[open.status]}</Pill>}>
      <p style={{ whiteSpace: 'pre-wrap' }}>{open.body}</p>
      {open.page ? <a className="btn sm ghost" href={'#/' + open.page}>Open the page →</a> : null}
      {open.questions.length ? <form className="stack mt" onSubmit={e => { e.preventDefault(); run(async () => {
        const r = await api<{ score: number; of: number; passed: boolean; wrong: number[] }>(`/admin/academy/lessons/${encodeURIComponent(open.id)}/check`, { method: 'POST', body: { answers: ans } });
        setMsg(r.passed ? `Passed: ${r.score}/${r.of}` : `${r.score}/${r.of}. Look again at question ${r.wrong.map(x => x + 1).join(', ')}.`); setOpen({ ...open, status: r.passed ? 'done' : open.status }); }); }}>
        {open.questions.map((q, i) => <fieldset key={i}><legend>{i + 1}. {q.q}</legend>{q.options.map((o, j) => <label key={j} className="row small">
          <input type="radio" name={`q${i}`} checked={ans[i] === j} onChange={() => setAns(ans.map((x, k) => k === i ? j : x))} /> {o}</label>)}</fieldset>)}
        <button className="btn sm" disabled={busy || ans.some(x => x < 0) || !open.published}>Check my answers</button></form> : null}
    </Card> : null}
    {ls.editor ? <Card title={ed ? `Edit lesson ${ed.id}` : 'Write a lesson'}>
      <p className="muted small">JSON: title, body (plain text), page (admin page slug, optional), roles (staff roles it is required for), questions [{'{'}q, options, answer (0-based){'}'}], published.
        Changing the body or questions makes a new version; staff who passed must pass it again.</p>
      <EditBox ed={ed} setEd={setEd} busy={busy} save={(id, body) => run(async () => { await api(`/admin/academy/lessons/${encodeURIComponent(id)}`, { method: 'PUT', body }); setMsg(`Saved ${id}`); setEd(null); })} onError={setMsg} />
      {ls.seesProgress ? <button className="btn sm ghost mt" disabled={busy} onClick={() => run(async () => setProg(await api<Prog>('/admin/academy/progress')))}>Show staff progress</button> : null}
      {prog ? <table className="tbl mt"><thead><tr><th>Staff</th><th>Role</th><th>Required done</th><th>Left</th></tr></thead>
        <tbody>{prog.staff.filter(s => s.mandatory).map(s => <tr key={s.handle}><td>{s.handle}</td><td>{s.role}</td><td>{s.done}/{s.mandatory}</td><td>{s.left.join(', ') || '—'}</td></tr>)}</tbody></table> : null}
    </Card> : null}
  </>;
}

const BLANK = JSON.stringify({ title: '', body: '', page: null, roles: [], questions: [{ q: '', options: ['', ''], answer: 0 }], published: false }, null, 2);
function EditBox({ ed, setEd, busy, save, onError }: { ed: { id: string; json: string } | null; setEd: (x: { id: string; json: string } | null) => void; busy: boolean;
  save: (id: string, body: unknown) => void; onError: (m: string) => void }) {
  const cur = ed ?? { id: '', json: BLANK };
  return <div className="stack">
    <input aria-label="Lesson id" placeholder="lesson id (a-z, 0-9, -)" value={cur.id} onChange={e => setEd({ ...cur, id: e.target.value.toLowerCase() })} />
    <textarea aria-label="Lesson JSON" rows={14} className="mono" value={cur.json} onChange={e => setEd({ ...cur, json: e.target.value })} />
    <div className="row"><button className="btn sm" disabled={busy || cur.id.length < 3} onClick={() => { try { save(cur.id, JSON.parse(cur.json)); } catch { onError('That isn’t valid JSON'); } }}>Save lesson</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => setEd(null)}>Clear</button></div>
  </div>;
}

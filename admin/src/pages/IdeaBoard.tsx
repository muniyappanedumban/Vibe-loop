/* Idea board: what people suggest, and what LoopVib does with it. GET /admin/ideas, POST …/status, …/merge (ideas.py). The person is told by a notice. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { MetaCells, MetaHead, useWorkMeta } from './WorkMeta';

type Idea = { id: string; title: string; body: string; app: string; status: string; note: string; at: number; votes: number; author: string | null };
export const IDEA_STATUS: [string, string][] = [['open', 'Open'], ['planned', 'Planned'], ['in_progress', 'Being built'], ['done', 'Live'], ['declined', 'Not doing'], ['hidden', 'Not shown']];
const WHERE: Record<string, string> = { glow: 'Glow', hush: 'Hush', both: 'Hush and Glow' };

export function IdeaBoard() {
  const { Card, Pill, ApiErr } = KIT; const [from, setFrom] = useState(0); const q = useApi<{ items: Idea[] }>(`/admin/ideas?offset=${from}`);
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('support.write');
  const [sel, setSel] = useState<string | null>(null); const [msg, setMsg] = useState('');
  const wm = useWorkMeta('ideas');      // UX 59: priority, owner and due date beside the idea's own state
  const items = q.data?.items ?? []; const name = (s: string) => IDEA_STATUS.find(x => x[0] === s)?.[1] ?? s;
  return <Card title="Ideas from people" extra={<div className="row"><button className="btn sm ghost" disabled={!from} onClick={() => { setFrom(Math.max(0, from - 100)); setSel(null); }}>Back</button><button className="btn sm ghost" disabled={items.length < 100} onClick={() => { setFrom(from + 100); setSel(null); }}>Next</button></div>}>
    <p className="note">Most votes first. Only staff see whose idea it is.</p>{msg || wm.msg ? <p className="small" role="status">{msg || wm.msg}</p> : null}
    {q.error ? <ApiErr msg={q.error} off={q.off} retry={q.reload} /> : !q.data ? <p className="muted" role="status">Loading…</p> : !items.length ? <div className="empty"><p>No ideas yet.</p><p className="muted small">When people send an idea from the app, it shows here with who sent it and when. Choose Decide to set its state and write a note the person reads, or combine it with the same idea sent before (its votes move).</p></div> : <table className="stack"><thead><tr><th>Idea</th><th className="num">Votes</th><th>State</th><th /><MetaHead wm={wm} /></tr></thead><tbody>
      {items.map(i => <tr key={i.id}><td><b>{i.title}</b>{i.body ? <div className="small">{i.body}</div> : null}<small className="muted">{i.author ?? 'account gone'} · {WHERE[i.app] ?? i.app}{i.note ? ` · ${i.note}` : ''}</small>
        {sel === i.id ? <Decide idea={i} others={items.filter(x => x.id !== i.id && x.status !== 'hidden')} done={t => { setMsg(t); setSel(null); q.reload(); }} /> : null}</td>
        <td className="num" data-l="Votes">{i.votes}</td><td><Pill tone={i.status === 'done' ? 'mint' : ['declined', 'hidden'].includes(i.status) ? 'gray' : 'violet'}>{name(i.status)}</Pill></td>
        <td className="r">{can ? <button className="btn sm ghost" aria-expanded={sel === i.id} aria-label={`Decide: ${i.title}`} onClick={() => setSel(sel === i.id ? null : i.id)}>Decide</button> : null}</td><MetaCells wm={wm} id={i.id} at={i.at} label={i.title} /></tr>)}</tbody></table>}
  </Card>;
}

function Decide({ idea, others, done }: { idea: Idea; others: Idea[]; done: (t: string) => void }) {
  const [status, setStatus] = useState(idea.status); const [note, setNote] = useState(idea.note); const [into, setInto] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const go = async (path: string, body: unknown, t: string) => { setBusy(true); setErr(''); try { await api(`/admin/ideas/${encodeURIComponent(idea.id)}/${path}`, { method: 'POST', body }); done(t); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); setBusy(false); } };
  return <div className="grid mt" style={{ gap: 8 }}>{err ? <p className="small error" role="alert">{err}</p> : null}
    <div className="row" style={{ flexWrap: 'wrap' }}><select aria-label="State" value={status} onChange={e => setStatus(e.target.value)}>{IDEA_STATUS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      <input className="grow" aria-label="Note the person reads" placeholder="Note the person reads (may be empty)" maxLength={500} value={note} onChange={e => setNote(e.target.value)} />
      <button className="btn sm" disabled={busy || (status === idea.status && note.trim() === idea.note)} onClick={() => go('status', { status, note: note.trim() }, 'Saved successfully.')}>Save</button></div>
    {others.length ? <div className="row" style={{ flexWrap: 'wrap' }}><select aria-label="Same idea as" value={into} onChange={e => setInto(e.target.value)}><option value="">The same idea as…</option>{others.map(o => <option key={o.id} value={o.id}>{o.title}</option>)}</select>
      {into ? <button className="btn sm danger" disabled={busy} onClick={() => go('merge', { into }, 'Combined. Its votes were moved.')}>Combine: this one goes, its votes move</button> : null}</div> : null}</div>;
}

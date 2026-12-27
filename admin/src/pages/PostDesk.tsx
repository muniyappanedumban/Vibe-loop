/* R94 AD3 (vibeloop5 bg): one desk to browse recent Glow posts and take one down, the same way a report does.
   GET /admin/posts/browse?q= (moderation.read) · POST /admin/posts/{id}/take-down {reason} (moderation).
   The server does the takedown (report_desk.take_post), tells the author and writes the report's audit line. Off until the owner turns on adminPostDesk. */
import { Many, Pick, PickAll } from './BulkBar';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { type Fail, failOf, Off } from '../TurnOn';

type Item = { id: string; text: string; at: number; author: { id: string; handle: string | null } };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });

export function PostDesk() {
  const { Card } = KIT;
  const [q, setQ] = useState(''); const [items, setItems] = useState<Item[] | null>(null); const [msg, setMsg] = useState('');
  const [open, setOpen] = useState<string | null>(null); const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false);
  const [fail, setFail] = useState<Fail | null>(null);
  const load = useCallback(async (words: string) => {
    try { setItems((await api<{ items: Item[] }>(`/admin/posts/browse?q=${encodeURIComponent(words.trim())}&limit=50`)).items); setFail(null); }
    catch (e) { setItems([]); setFail(failOf(e)); }
  }, []);
  useEffect(() => { load(''); }, [load]);
  const takeDown = async (id: string) => {
    setBusy(true); setMsg('');
    try {
      await api(`/admin/posts/${encodeURIComponent(id)}/take-down`, { method: 'POST', body: { reason: reason.trim() } });
      setItems(xs => (xs ?? []).filter(x => x.id !== id)); setOpen(null); setReason(''); setMsg('Taken down. The author has been told.');
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <><Card title="Post desk">
    <p className="note">Recent public Glow posts that are still up. Taking one down is the same takedown a report uses, and the author is told. Nothing is deleted.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
      <input aria-label="Search words" placeholder="Words in the post" value={q} maxLength={60} onChange={e => setQ(e.target.value)} />
      <button className="btn sm" disabled={busy} onClick={() => load(q)}>Search</button>
    </div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {fail ? <Off r={{ ...fail, reload: () => void load(q) }} /> : null}
    {items === null ? <p className="muted">Loading…</p> : null}
    {items && !items.length && !msg ? <p className="muted">No posts match.</p> : null}
    {items ? <Many ids={items.map(p => p.id)} name={id => { const p = items.find(x => x.id === id); return p ? `${p.author.handle ?? p.author.id}: ${p.text || 'no words'}`.slice(0, 90) : id; }} done={() => void load(q)} acts={[{ key: 'down', name: 'Take down', danger: true, note: 'Every author is told. Nothing is deleted.', each: (id, reason) => api(`/admin/posts/${encodeURIComponent(id)}/take-down`, { method: 'POST', body: { reason } }) }]}>{pk => <table className="stack"><thead><tr><PickAll p={pk} /><th>Post</th><th>By</th><th>When</th><th /></tr></thead><tbody>
      {items.map(p => <tr key={p.id}><Pick p={pk} id={p.id} name={p.text || 'post without words'} /><td data-l="Post">{p.text || <span className="muted">(no words)</span>}</td>
        <td data-l="By">{p.author.handle ?? p.author.id}</td><td data-l="When">{when(p.at)}</td>
        <td>{open === p.id ? <span className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
          <input aria-label="Reason for taking it down" placeholder="Reason (at least 5 characters)" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} />
          <button className="btn sm" disabled={busy || reason.trim().length < 5} onClick={() => takeDown(p.id)}>Take down</button>
          <button className="btn sm ghost" disabled={busy} onClick={() => { setOpen(null); setReason(''); }}>Cancel</button></span>
          : <button className="btn sm ghost" disabled={busy} onClick={() => { setOpen(p.id); setReason(''); }}>Take down…</button>}</td></tr>)}
    </tbody></table>}</Many> : null}
  </Card><PromptsCard /></>;
}

/* "Add yours" (features.storyAddYours, vibeloop2): open prompts on stories everyone can see. Ending one stops new answers; what is there stays until it ends by itself.
   GET /admin/chains · POST /admin/chains/{id}/end (moderation). */
type Prompt = { id: string; text: string; by: string; at: number; answers: number };
function PromptsCard() {
  const { Card } = KIT; const [items, setItems] = useState<Prompt[] | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const [fail, setFail] = useState<Fail | null>(null);
  const load = useCallback(() => api<{ items: Prompt[] }>('/admin/chains').then(r => setItems(r.items)).catch(e => { setItems([]); setFail(failOf(e)); }), []);
  useEffect(() => { load(); }, [load]);
  const end = async (p: Prompt) => { setBusy(true); setMsg(''); try { await api(`/admin/chains/${encodeURIComponent(p.id)}/end`, { method: 'POST' }); setMsg('Ended. Nobody can add to it any more.'); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Add yours prompts">
    <p className="note">Public stories that ask others to add theirs. Ending one stops new answers; the answers already there stay until the story ends. Stories for friends only are not listed.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {fail ? <Off r={{ ...fail, reload: () => void load() }} /> : null}
    {items === null ? <p className="muted">Loading…</p> : !items.length && !msg ? <p className="muted">No open prompts.</p> : null}
    {items?.length ? <Many ids={items.map(p => p.id)} name={id => items.find(p => p.id === id)?.text || id} done={() => void load()} acts={[{ key: 'end', name: 'End', danger: true, plain: true, note: 'Nobody can add to them any more.', each: id => api(`/admin/chains/${encodeURIComponent(id)}/end`, { method: 'POST' }) }]}>{pk => <table className="stack"><thead><tr><PickAll p={pk} /><th>Prompt</th><th>By</th><th>Answers</th><th>When</th><th /></tr></thead><tbody>
      {items.map(p => <tr key={p.id}><Pick p={pk} id={p.id} name={p.text || 'prompt without words'} /><td data-l="Prompt">{p.text || <span className="muted">(no words)</span>}</td><td data-l="By">{p.by}</td><td data-l="Answers">{p.answers}</td><td data-l="When">{when(p.at)}</td>
        <td><button className="btn sm ghost" disabled={busy} onClick={() => end(p)}>End it</button></td></tr>)}</tbody></table>}</Many> : null}
  </Card>;
}

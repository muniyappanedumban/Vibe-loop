/* Ideas desk (CAT10K M082): staff set a status on user ideas (author gets a notice) and merge duplicates. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

const ST = ['open', 'planned', 'in_progress', 'done', 'declined'] as const;
export function IdeasDesk() {
  const { Card, Pill } = KIT;
  const [sort, setSort] = useState<'top' | 'new'>('top');
  const list = useApi<{ items: any[] }>(`/admin/ideas?sort=${sort}`); const [note, setNote] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  const act = async (p: string, body: object) => { try { await api(p, { method: 'POST', body }); setMsg('Saved'); list.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="User ideas" extra={<div className="row">{(['top', 'new'] as const).map(s => <button key={s} className={'btn sm ' + (sort === s ? 'prism' : 'ghost')} onClick={() => setSort(s)}>{s}</button>)}</div>}>
    {msg ? <p className="small">{msg}</p> : null}
    {list.error ? <p className="muted">{list.error}</p> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">No ideas yet.</p> :
      <table><thead><tr><th>Votes</th><th>Idea</th><th>Status</th><th>Set status</th><th>Merge into</th></tr></thead><tbody>
        {list.data.items.map(i => <tr key={i.id}>
          <td><b>{i.votes}</b></td>
          <td><b>{i.title}</b><div className="small muted" style={{ maxWidth: 420 }}>{i.body}</div><div className="small muted">{i.module} · by {i.author} {i.authorHandle}</div>{i.screenshot ? <a className="small" href={i.screenshot.url} target="_blank" rel="noreferrer">Screenshot (shared with consent)</a> : null}</td>
          <td><Pill tone={i.status === 'done' ? 'green' : i.status === 'declined' ? 'red' : 'amber'}>{i.status}</Pill>{i.note ? <div className="small muted">{i.note}</div> : null}</td>
          <td><div className="row" style={{ gap: 4, flexWrap: 'wrap' }}>
            <input aria-label="Note to the author" placeholder="Note to author" value={note[i.id] ?? ''} onChange={e => setNote(n => ({ ...n, [i.id]: e.target.value }))} style={{ minWidth: 160 }} />
            {ST.filter(s => s !== i.status).map(s => <button key={s} className="btn sm ghost" onClick={() => act(`/admin/ideas/${i.id}/status`, { status: s, note: note[i.id] ?? '' })}>{s.replace('_', ' ')}</button>)}</div></td>
          <td><select aria-label="Merge into" defaultValue="" onChange={e => e.target.value && act(`/admin/ideas/${i.id}/merge`, { into: e.target.value })}>
            <option value="">—</option>{list.data!.items.filter(x => x.id !== i.id).map(x => <option key={x.id} value={x.id}>{x.title.slice(0, 40)}</option>)}</select></td>
        </tr>)}</tbody></table>}
    <p className="muted small">Authors are notified of every status change. Merging moves votes to the other idea.</p>
  </Card>;
}

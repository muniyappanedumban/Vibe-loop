/* C/77 The words of the notices people get about plans, payouts and ads. A value in {braces} is filled in when the notice is sent; the server refuses a text
   that loses one. In-app notices only. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Row = { key: string; when: string; title: string; body: string; changed: boolean; first: { title: string; body: string }; values: string[] };
const PATH = '/admin/notice-words';
export function NoticeWords() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<Row[] | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null); const [title, setTitle] = useState(''); const [body, setBody] = useState(''); const [reason, setReason] = useState('');
  const load = useCallback(async () => { try { setRows((await api<{ items: Row[] }>(PATH)).items); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await f(); setOpen(null); setMsg(done); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const edit = (r: Row) => { setOpen(r.key); setTitle(r.title); setBody(r.body); setReason(''); setMsg(null); };
  if (!rows) return <Card title="Notice wording"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  return <Card title="Notice wording">
    <p className="muted small">These notices appear in the app. Words in {'{braces}'} are filled in when a notice is sent, so keep them in the text.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl"><thead><tr><th>Sent when</th><th>Notice</th><th /></tr></thead><tbody>
      {rows.map(r => <tr key={r.key}><td>{r.when} {r.changed ? <Pill tone="violet">changed</Pill> : null}</td>
        <td>{open === r.key ? <div style={{ display: 'grid', gap: 8 }}>
          <label className="small">Title <input value={title} maxLength={120} onChange={e => setTitle(e.target.value)} /></label>
          <label className="small">Text <textarea value={body} maxLength={400} rows={3} onChange={e => setBody(e.target.value)} /></label>
          {r.values.length ? <span className="muted small">Keep: {r.values.map(v => `{${v}}`).join(' ')}</span> : null}
          <label className="small">Reason <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
          <span className="row"><button className="btn sm" disabled={busy || title.trim().length < 3 || reason.trim().length < 3} onClick={() => run(() => api(`${PATH}/${r.key}`, { method: 'PUT', body: { title: title.trim(), body: body.trim(), reason: reason.trim() } }), 'Saved.')}>Save</button>
            {r.changed ? <button className="btn sm ghost" disabled={busy || reason.trim().length < 3} onClick={() => run(() => api(`${PATH}/${r.key}?reason=${encodeURIComponent(reason.trim())}`, { method: 'DELETE' }), 'The original wording is back.')}>Use the original</button> : null}
            <button className="btn sm ghost" disabled={busy} onClick={() => setOpen(null)}>Cancel</button></span>
        </div> : <><b>{r.title}</b><br /><span className="small">{r.body}</span></>}</td>
        <td>{open === r.key ? null : <button className="btn sm" disabled={busy} onClick={() => edit(r)} aria-label={`Edit: ${r.when}`}>Edit</button>}</td></tr>)}
    </tbody></table>
  </Card>;
}

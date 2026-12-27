/* C/77 The words of the notices people get about plans, payouts and ads. A value in {braces} is filled in when the notice is sent; the server refuses a text
   that loses one. Account notices can also go to the phone and by e-mail (backend/app/account_notices.py). */
import { Many, Pick, PickAll } from './BulkBar';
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
  return <><Card title="Notice wording">
    <p className="muted small">These notices appear in the app. Words in {'{braces}'} are filled in when a notice is sent, so keep them in the text.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Many ids={rows.map(r => r.key)} name={k => rows.find(r => r.key === k)?.when ?? k} done={() => void load()} acts={[{ key: 'orig', name: 'Use the original', note: 'Your own wording of these is taken away.', no: k => rows.find(r => r.key === k)?.changed ? null : 'It is the original', each: (k, why) => api(`${PATH}/${k}?reason=${encodeURIComponent(why)}`, { method: 'DELETE' }) }]}>{pk => <table className="tbl"><thead><tr><PickAll p={pk} /><th>Sent when</th><th>Notice</th><th /></tr></thead><tbody>
      {rows.map(r => <tr key={r.key}><Pick p={pk} id={r.key} name={r.when} /><td>{r.when} {r.changed ? <Pill tone="violet">changed</Pill> : null}</td>
        <td>{open === r.key ? <div style={{ display: 'grid', gap: 8 }}>
          <label className="small">Title <input value={title} maxLength={120} onChange={e => setTitle(e.target.value)} /></label>
          <label className="small">Text <textarea value={body} maxLength={400} rows={3} onChange={e => setBody(e.target.value)} /></label>
          {r.values.length ? <span className="muted small">Keep: {r.values.map(v => `{${v}}`).join(' ')}</span> : null}
          <label className="small">Reason <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
          <span className="row"><button className="btn sm" disabled={busy || title.trim().length < 3 || reason.trim().length < 3} onClick={() => run(() => api(`${PATH}/${r.key}`, { method: 'PUT', body: { title: title.trim(), body: body.trim(), reason: reason.trim() } }), 'Saved successfully.')}>Save</button>
            {r.changed ? <button className="btn sm ghost" disabled={busy || reason.trim().length < 3} onClick={() => run(() => api(`${PATH}/${r.key}?reason=${encodeURIComponent(reason.trim())}`, { method: 'DELETE' }), 'The original wording is back.')}>Use the original</button> : null}
            <button className="btn sm ghost" disabled={busy} onClick={() => setOpen(null)}>Cancel</button></span>
        </div> : <><b>{r.title}</b><br /><span className="small">{r.body}</span></>}</td>
        <td>{open === r.key ? null : <button className="btn sm" disabled={busy} onClick={() => edit(r)} aria-label={`Edit: ${r.when}`}>Edit</button>}</td></tr>)}
    </tbody></table>}</Many>
  </Card><NoticeWays /></>;
}

type Way = { key: string; when: string; push: boolean; mail: boolean; mayMail: boolean };
/** Which way each account notice goes. In the app always; e-mail only to an address the person proved. Never SMS. */
function NoticeWays() {
  const { Card } = KIT; const [d, setD] = useState<{ items: Way[]; mailReady: boolean } | null>(null); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; api<{ items: Way[]; mailReady: boolean }>('/admin/notice-ways').then(x => live && setD(x)).catch(e => live && setMsg((e as Error).message)); return () => { live = false; }; }, []);
  const set = async (w: Way, x: Partial<Way>) => { setBusy(true); setMsg(''); try { const n = { ...w, ...x }; setD(await api('/admin/notice-ways', { method: 'PUT', body: { key: n.key, push: n.push, mail: n.mail, reason: why.trim() } })); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const no = busy || why.trim().length < 3;
  return <Card title="Account notices: which way"><p className="muted small">Always in the app. On the phone each person's quiet hours and choices still count. {d && !d.mailReady ? 'No mail service is set up in Plugs, so no e-mail goes out.' : ''}</p>
    {!d ? <p className="muted" role="status">{msg || 'Loading…'}</p> : <><label className="small">Reason <input value={why} maxLength={300} onChange={e => setWhy(e.target.value)} placeholder="Write it first, then tick" /></label>
      <table className="tbl"><thead><tr><th>Sent when</th><th>Phone</th><th>E-mail</th></tr></thead><tbody>{d.items.map(w => <tr key={w.key}><td>{w.when}</td><td><input type="checkbox" aria-label={`Phone: ${w.when}`} checked={w.push} disabled={no} onChange={e => set(w, { push: e.target.checked })} /></td>
        <td>{w.mayMail ? <input type="checkbox" aria-label={`E-mail: ${w.when}`} checked={w.mail} disabled={no} onChange={e => set(w, { mail: e.target.checked })} /> : <span className="muted small">Never</span>}</td></tr>)}</tbody></table>{msg ? <p className="small" role="status">{msg}</p> : null}</>}</Card>;
}

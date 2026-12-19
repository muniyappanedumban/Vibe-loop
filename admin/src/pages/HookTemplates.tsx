/* L1101 Hook templates: the 3-second opening lines creators can put on a Flick (features.hookTemplates). {topic} is filled in by the creator.
   GET /admin/hooks, POST /admin/hooks {title, pattern, style, active}, PUT /admin/hooks/{id}. Never deleted (posts may name them): deactivate instead. Needs config. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Hook = { id: string; title: string; pattern: string; style: string; active: boolean; seconds: number };
type Draft = { id: string | null; title: string; pattern: string; style: string; active: boolean };

export function HookTemplatesPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ items: Hook[]; styles: string[] }>('/admin/hooks');
  const [edit, setEdit] = useState<Draft | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const send = async (path: string, method: 'POST' | 'PUT', body: Record<string, unknown>, done: string) => {
    setBusy(true); setMsg('');
    try { await api(path, { method, body }); setMsg(done); setEdit(null); r.reload(); }
    catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  const save = () => { if (!edit) return; const body = { title: edit.title.trim(), pattern: edit.pattern.trim(), style: edit.style, active: edit.active };
    return edit.id ? send(`/admin/hooks/${edit.id}`, 'PUT', body, 'Saved successfully.') : send('/admin/hooks', 'POST', body, 'Added'); };
  const ok = !!edit && edit.title.trim().length > 0 && edit.title.length <= 40 && edit.pattern.trim().length > 0 && edit.pattern.length <= 120;
  return <Card title="Hook templates" extra={<span className="muted small">Shown on the first 3 seconds of a Flick. Write {'{topic}'} where the creator's topic goes.</span>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => { const styles = r.data!.styles; return <>
      {edit ? <div className="row" style={{ flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
        <input aria-label="Name" placeholder="Name" maxLength={40} value={edit.title} onChange={e => setEdit({ ...edit, title: e.target.value })} />
        <input aria-label="On-screen text" placeholder="Stop scrolling if you love {topic}" maxLength={120} style={{ minWidth: 280 }} value={edit.pattern} onChange={e => setEdit({ ...edit, pattern: e.target.value })} />
        <select aria-label="Style" value={edit.style} onChange={e => setEdit({ ...edit, style: e.target.value })}>{styles.map(s => <option key={s} value={s}>{s}</option>)}</select>
        <label className="small"><input type="checkbox" checked={edit.active} onChange={e => setEdit({ ...edit, active: e.target.checked })} /> Offered to creators</label>
        <button className="btn sm" disabled={busy || !ok} onClick={save}>{edit.id ? 'Save' : 'Add'}</button>
        <button className="btn sm ghost" onClick={() => setEdit(null)}>Back</button>
      </div> : <p><button className="btn sm" onClick={() => { setMsg(''); setEdit({ id: null, title: '', pattern: '', style: styles[0] ?? 'bold-caption', active: true }); }}>Add a hook</button></p>}
      {r.data!.items.length === 0 ? <p className="empty">No hook templates yet.</p> :
        <table><thead><tr><th>Name</th><th>On-screen text</th><th>Style</th><th>Offered</th><th /></tr></thead><tbody>
          {r.data!.items.map(h => <tr key={h.id}><td>{h.title}</td><td>{h.pattern}</td><td>{h.style}</td><td>{h.active ? 'Yes' : 'No'}</td>
            <td className="r"><div className="row">
              <button className="btn sm ghost" aria-label={`Change ${h.title}`} onClick={() => { setMsg(''); setEdit({ id: h.id, title: h.title, pattern: h.pattern, style: h.style, active: h.active }); }}>Change</button>
              <button className="btn sm ghost" disabled={busy} aria-label={`${h.active ? 'Stop offering' : 'Offer'} ${h.title}`} onClick={() => send(`/admin/hooks/${h.id}`, 'PUT', { active: !h.active }, h.active ? 'No longer offered' : 'Offered again')}>{h.active ? 'Deactivate' : 'Activate'}</button>
            </div></td></tr>)}</tbody></table>}
    </>; }}</Gate>
  </Card>;
}

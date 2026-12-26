/* L1101 Hook templates: the 3-second opening lines creators can put on a Flick (features.hookTemplates). {topic} is filled in by the creator.
   Owner 26 Dec: also what to say first, the first picture and the first sound (openingPlan), so one idea gets four openings that belong together.
   GET /admin/hooks, POST /admin/hooks {title, pattern, style, active, kind, own}, PUT /admin/hooks/{id}. Never deleted (posts may name them): deactivate instead. Needs config. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { SwitchHere } from '../TurnOn';
import { codeWord } from '../plainWords';
import { PageActions } from '../PageHead';

type Hook = { id: string; title: string; pattern: string; style: string; active: boolean; seconds: number; kind?: string; own?: boolean };
type Draft = { id: string | null; title: string; pattern: string; style: string; active: boolean; kind: string; own: boolean };
const KIND: Record<string, string> = { text: 'Words on the video', say: 'First line to say', picture: 'First picture', sound: 'First sound' };
const LOOK: Record<string, string> = { 'bold-caption': 'Bold', question: 'Question', countdown: 'Bright', reveal: 'Quiet' };

export function HookTemplatesPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ items: Hook[]; styles: string[]; kinds?: string[] }>('/admin/hooks');
  const [edit, setEdit] = useState<Draft | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const send = async (path: string, method: 'POST' | 'PUT', body: Record<string, unknown>, done: string) => {
    setBusy(true); setMsg('');
    try { await api(path, { method, body }); setMsg(done); setEdit(null); r.reload(); }
    catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  const save = () => { if (!edit) return; const body = { title: edit.title.trim(), pattern: edit.pattern.trim(), style: edit.style, active: edit.active, own: edit.own };
    return edit.id ? send(`/admin/hooks/${edit.id}`, 'PUT', body, 'Saved successfully.') : send('/admin/hooks', 'POST', { ...body, kind: edit.kind }, 'Added'); };
  const ok = !!edit && edit.title.trim().length > 0 && edit.title.length <= 40 && edit.pattern.trim().length > 0 && edit.pattern.length <= 120;
  return <Card title="Hook templates" extra={<span className="muted small">Ideas for the first 3 seconds of a video. Write {'{topic}'} where the creator's topic goes.</span>}>
    <SwitchHere k={['hookTemplates', 'openingPlan', 'openingResults']} />
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => { const styles = r.data!.styles; return <>
      {edit ? <div className="row" style={{ flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
        <input aria-label="Name" placeholder="Name" maxLength={40} value={edit.title} onChange={e => setEdit({ ...edit, title: e.target.value })} />
        <select aria-label="What it is for" value={edit.kind} disabled={!!edit.id} onChange={e => setEdit({ ...edit, kind: e.target.value })}>{(r.data!.kinds ?? ['text']).map(k => <option key={k} value={k}>{KIND[k] ?? codeWord(k)}</option>)}</select>
        <input aria-label="Words" placeholder="Stop scrolling if you love {topic}" maxLength={120} style={{ minWidth: 280 }} value={edit.pattern} onChange={e => setEdit({ ...edit, pattern: e.target.value })} />
        {edit.kind === 'text' ? <select aria-label="Style" value={edit.style} onChange={e => setEdit({ ...edit, style: e.target.value })}>{styles.map(s => <option key={s} value={s}>{LOOK[s] ?? codeWord(s)}</option>)}</select> : null}
        <label className="small"><input type="checkbox" checked={edit.own} onChange={e => setEdit({ ...edit, own: e.target.checked })} /> Only with the person's own result</label>
        <label className="small"><input type="checkbox" checked={edit.active} onChange={e => setEdit({ ...edit, active: e.target.checked })} /> Offered to creators</label>
        <button className="btn sm" disabled={busy || !ok} onClick={save}>{edit.id ? 'Save' : 'Add'}</button>
        <button className="btn sm ghost" onClick={() => setEdit(null)}>Back</button>
      </div> : <p><PageActions><button className="btn sm" onClick={() => { setMsg(''); setEdit({ id: null, title: '', pattern: '', style: styles[0] ?? 'bold-caption', active: true, kind: 'text', own: false }); }}>Add a hook</button></PageActions></p>}
      {r.data!.items.length === 0 ? <p className="empty">No hook templates yet.</p> :
        <table><thead><tr><th>Name</th><th>Words</th><th>What it is for</th><th>Offered</th><th /></tr></thead><tbody>
          {r.data!.items.map(h => <tr key={h.id}><td>{h.title}</td><td>{h.pattern}{h.own ? <div className="small muted">Only with one's own result</div> : null}</td><td>{KIND[h.kind ?? 'text'] ?? h.kind}{(h.kind ?? 'text') === 'text' ? <div className="small muted">{LOOK[h.style] ?? h.style}</div> : null}</td><td>{h.active ? 'Yes' : 'No'}</td>
            <td className="r"><div className="row">
              <button className="btn sm ghost" aria-label={`Change ${h.title}`} onClick={() => { setMsg(''); setEdit({ id: h.id, title: h.title, pattern: h.pattern, style: h.style, active: h.active, kind: h.kind ?? 'text', own: !!h.own }); }}>Change</button>
              <button className="btn sm ghost" disabled={busy} aria-label={`${h.active ? 'Stop offering' : 'Offer'} ${h.title}`} onClick={() => send(`/admin/hooks/${h.id}`, 'PUT', { active: !h.active }, h.active ? 'No longer offered' : 'Offered again')}>{h.active ? 'Deactivate' : 'Activate'}</button>
            </div></td></tr>)}</tbody></table>}
    </>; }}</Gate>
  </Card>;
}

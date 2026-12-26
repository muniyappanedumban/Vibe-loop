/* R167-14 VibeRooms (features.vibeRooms, OFF): the list of room themes a group's owner or admins can choose from. A theme sets the group's rules when it is chosen;
   changing a theme here does not change groups that already use it. GET/PUT /admin/vibe-rooms/themes (config permission, kept in the history; the whole list is sent). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { PageActions } from '../PageHead';

type Theme = { id: string; name: string; mark: string | null; colours: { bg?: string; fg?: string }; rules: { slowModeSec: number; onlyAdminsPost: boolean; voiceRoom: boolean; stage: boolean } };
const SLOW: [number, string][] = [[0, 'Off'], [10, '10 s'], [30, '30 s'], [60, '1 min'], [300, '5 min'], [900, '15 min']];
const BLANK: Theme = { id: '', name: '', mark: null, colours: { bg: '#EAF2FF', fg: '#1B3A6B' }, rules: { slowModeSec: 0, onlyAdminsPost: false, voiceRoom: false, stage: false } };
const RULES = [['onlyAdminsPost', 'Only admins post'], ['voiceRoom', 'Voice room on'], ['stage', 'Calls start as a stage']] as const;

export function RoomThemes() {
  const { Gate, Card } = KIT; const r = useApi<{ items: Theme[] }>('/admin/vibe-rooms/themes');
  const [edit, setEdit] = useState<Theme | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const put = async (change: (now: Theme[]) => Theme[], done: string) => {
    setBusy(true); setMsg('');
    try { const now = (await api<{ items: Theme[] }>('/admin/vibe-rooms/themes')).items;   // read again: another admin's change stays
      await api('/admin/vibe-rooms/themes', { method: 'PUT', body: { items: change(now) } }); setMsg(done); setEdit(null); r.reload(); }
    catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  const save = () => { if (!edit) return; const name = edit.name.trim();
    const id = edit.id || `${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 16) || 'theme'}-${Date.now().toString(36).slice(-4)}`; const t = { ...edit, id, name };
    return put(now => now.some(x => x.id === id) ? now.map(x => (x.id === id ? t : x)) : [...now, t], 'Saved successfully.'); };
  return <Card title="Room themes" extra={<span className="muted small">Groups can choose these while the VibeRooms switch is on. Changing a theme doesn't change groups that already use it.</span>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => <>
      {edit ? <div className="row" style={{ flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
        <input aria-label="Theme name" placeholder="Theme name" maxLength={40} value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} />
        {(['bg', 'fg'] as const).map(k => <label key={k} className="small">{k === 'bg' ? 'Background' : 'Text'} <input type="color" value={edit.colours[k] ?? '#ffffff'} onChange={e => setEdit({ ...edit, colours: { ...edit.colours, [k]: e.target.value } })} /></label>)}
        <label className="small">Slow mode <select value={edit.rules.slowModeSec} onChange={e => setEdit({ ...edit, rules: { ...edit.rules, slowModeSec: Number(e.target.value) } })}>{SLOW.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
        {RULES.map(([k, l]) => <label key={k} className="small"><input type="checkbox" checked={edit.rules[k]} onChange={e => setEdit({ ...edit, rules: { ...edit.rules, [k]: e.target.checked } })} /> {l}</label>)}
        <button className="btn sm" disabled={busy || edit.name.trim().length < 2} onClick={save}>Save</button>
        <button className="btn sm ghost" onClick={() => setEdit(null)}>Back</button>
      </div> : <p><PageActions><button className="btn sm" onClick={() => { setMsg(''); setEdit(BLANK); }}>Add a theme</button></PageActions></p>}
      {r.data!.items.length === 0 ? <p className="empty">No room themes yet. Groups see the choice once you add one.</p> :
        <table className="tbl"><thead><tr><th>Theme</th><th>Slow mode</th><th>Rules</th><th /></tr></thead><tbody>{r.data!.items.map(t => <tr key={t.id}>
          <td><span style={{ background: t.colours.bg, color: t.colours.fg, padding: '2px 8px', borderRadius: 8 }}>{t.name}</span></td><td>{SLOW.find(([v]) => v === t.rules.slowModeSec)?.[1] ?? `${t.rules.slowModeSec} s`}</td>
          <td>{RULES.filter(([k]) => t.rules[k]).map(([, l]) => l).join(', ') || 'Everyone posts'}</td>
          <td className="r"><button className="btn sm ghost" aria-label={`Change ${t.name}`} onClick={() => { setMsg(''); setEdit(t); }}>Change</button>{' '}
            <button className="btn sm ghost" disabled={busy} aria-label={`Remove ${t.name}`} onClick={async () => { if (await sure(`Remove the theme "${t.name}"? Groups that use it keep their rules.`)) void put(now => now.filter(x => x.id !== t.id), 'Removed'); }}>Remove</button></td></tr>)}</tbody></table>}
    </>}</Gate>
  </Card>;
}

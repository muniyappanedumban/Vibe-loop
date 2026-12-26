/* R114 port (the moderation part of Appearance from c04a2e714): shared themes people published (vibeloop8 server user_themes; sharing
   is OFF: features.sharedThemes). A theme is only colours, a preset wallpaper and a font. Moderators hide or show one (kept in the history); a hidden
   theme answers 404 to everyone else. The appearance extras themselves (Black, chat wallpapers, keyboard look, schedule) are config
   switches (All switches / config layers). GET /admin/themes?reported=, POST /admin/themes/{code}/hide|unhide (moderation). */
import { Many, Pick, PickAll } from './BulkBar';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { codeWord } from '../plainWords';

type Theme = { code: string; name: string; module: string; colors: Record<string, string>; wallpaper?: string | null; font?: string; at: number; hidden: boolean; reports: number; owner: string };
const HEX = /^#[0-9a-fA-F]{6}$/;

export function ThemeModeration() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<Theme[] | null>(null); const [reported, setReported] = useState(true); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setRows(await api<Theme[]>(`/admin/themes?reported=${reported}`)); } catch (e) { setMsg((e as Error).message); } }, [reported]);
  useEffect(() => { load(); }, [load]);
  const act = async (t: Theme, action: 'hide' | 'unhide') => { setBusy(true); setMsg(null);
    try { await (action === 'hide' ? api(`/admin/themes/${encodeURIComponent(t.code)}/hide`, { method: 'POST' }) : api(`/admin/themes/${encodeURIComponent(t.code)}/unhide`, { method: 'POST' })); setMsg(`${t.name}: ${action === 'hide' ? 'hidden' : 'shown again'}`); await load(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!rows) return <Card title="Shared themes"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  return <Card title={`Shared themes · ${rows.length}`} extra={<label className="row small"><input type="checkbox" checked={reported} onChange={e => setReported(e.target.checked)} /> Reported only</label>}>
    <p className="muted small">People can share their own colours (sharing is OFF until switched on). A theme holds only colours, a preset wallpaper and a font. Hiding is kept in the history.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Many ids={rows.map(t => t.code)} name={c => rows.find(t => t.code === c)?.name ?? c} done={() => void load()} acts={([['hide', 'Hide'], ['unhide', 'Show']] as const).map(([v, n]) => ({ key: String(v), name: n, plain: true, no: (c: string) => !!rows.find(t => t.code === c)?.hidden === (v === 'hide') ? 'Already so' : null, each: (c: string) => api(`/admin/themes/${encodeURIComponent(c)}/${v}`, { method: 'POST' }), undo: (c: string) => api(`/admin/themes/${encodeURIComponent(c)}/${v === 'hide' ? 'unhide' : 'hide'}`, { method: 'POST' }) }))}>{pk => <table className="tbl"><thead><tr><PickAll p={pk} /><th>Name</th><th>Code</th><th>Section</th><th>Colours</th><th>Reports</th><th>State</th><th /></tr></thead><tbody>
      {rows.map(t => <tr key={t.code}><Pick p={pk} id={t.code} name={t.name} /><td>{t.name}</td><td><code>{t.code}</code></td><td>{codeWord(t.module)}</td>
        <td><span className="row">{Object.values(t.colors ?? {}).filter(c => HEX.test(c)).slice(0, 6).map((c, i) => <span key={i} title={c} style={{ width: 14, height: 14, borderRadius: 3, background: c, display: 'inline-block', border: '1px solid #8884' }} />)}</span></td>
        <td>{t.reports}</td><td><Pill tone={t.hidden ? 'coral' : 'mint'}>{t.hidden ? 'hidden' : 'shown'}</Pill></td>
        <td>{t.hidden ? <button className="btn sm ghost" disabled={busy} onClick={() => act(t, 'unhide')}>Show</button> : <button className="btn sm" disabled={busy} onClick={() => act(t, 'hide')}>Hide</button>}</td></tr>)}
      {!rows.length ? <tr><td colSpan={7} className="muted small">{reported ? 'No reported themes.' : 'No shared themes.'}</td></tr> : null}
    </tbody></table>}</Many>
  </Card>;
}

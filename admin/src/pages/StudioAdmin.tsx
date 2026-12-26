/* R132 screens 72-73 (vibeloop2's studio_jobs.py; features.studioJobs OFF): each Studio tool's switches and limits, and rendering health.
   The health card says which engine really runs; "stub" means none is installed, so jobs wait. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { AvatarDesk } from './AvatarDesk';
import { MagicAdmin } from './MagicAdmin';
import { StudioDesk } from './StudioDesk';
import { StudioTemplatesCard } from './StudioTemplatesCard';
import { WatermarkCard } from './WatermarkCard';
import { TOOL_TEXT, filmProblem, perDayProblem, toolRows, type Tool } from '../studioTools';
import { codeWord } from '../plainWords';

type Dl = { cleanFree: boolean; watermarkRequired: boolean };
type Layer = Record<string, unknown> & { studioTools?: Record<string, Partial<Tool>>; downloads?: Partial<Dl> };
const DL: Dl = { cleanFree: false, watermarkRequired: true };   // backend entitlements.DOWNLOADS
type Health = { engine: string; last24h: Record<string, number>; maxSec: number; qualities: string[] };

export function StudioAdmin() {
  const { Card, Pill, Toggle } = KIT;
  const [rows, setRows] = useState<Record<string, Tool> | null>(null); const [h, setH] = useState<Health | null>(null); const [dirty, setDirty] = useState<Set<string>>(new Set());
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [dl, setDl] = useState<Dl | null>(null);
  const load = useCallback(async () => {
    try { const b = (await api<{ layers: Record<string, Layer> }>('/admin/config/layers')).layers.base; setRows(toolRows(b?.studioTools)); setDl({ ...DL, ...(b?.downloads ?? {}) }); setDirty(new Set()); } catch (e) { setMsg((e as Error).message); }
    try { setH(await api<Health>('/admin/studio/health')); } catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const set = (k: string, v: Partial<Tool>) => { setRows(r => r && { ...r, [k]: { ...r[k], ...v } }); setDirty(d => new Set(d).add(k)); };
  const save = async () => { if (!rows) return; const bad = Object.values(rows).map(t => perDayProblem(t.perDay) ?? filmProblem(t)).find(Boolean); if (bad) { setMsg(bad); return; }
    setBusy(true); setMsg(null);
    try { const base: Layer = { ...((await api<{ layers: Record<string, Layer> }>('/admin/config/layers')).layers.base ?? {}) };   // read again: only the tools changed here are replaced
      await api('/admin/config/base', { method: 'PUT', body: { ...base, studioTools: { ...(base.studioTools ?? {}), ...Object.fromEntries([...dirty].map(k => [k, rows[k]])) } } });
      await load(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const saveDl = async (k: keyof Dl) => { if (!dl) return; setBusy(true); setMsg(null);
    try { const base: Layer = { ...((await api<{ layers: Record<string, Layer> }>('/admin/config/layers')).layers.base ?? {}) };
      await api('/admin/config/base', { method: 'PUT', body: { ...base, downloads: { ...DL, ...(base.downloads ?? {}), [k]: !dl[k] } } });
      await load(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid">
    <StudioDesk /><StudioTemplatesCard /><AvatarDesk />
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Studio tools and limits">
      <p className="muted small">People see nothing from here until Studio jobs is on. Higher export quality can also depend on a person's plan.</p> <SwitchHere k={'studioJobs'} />
      {rows ? <><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Tool</th><th>On</th><th>Glow</th><th>Hush</th><th>Best quality</th><th>Per person, per day</th></tr></thead><tbody>
        {Object.entries(rows).filter(([k]) => k !== 'project').map(([k, t]) => <tr key={k}><td>{TOOL_TEXT[k]}</td>
          {(['on', 'glow', 'hush'] as const).map(f => <td key={f}><Toggle label={`${TOOL_TEXT[k]}: ${f}`} on={t[f]} onClick={() => set(k, { [f]: !t[f] })} /></td>)}
          <td>{k === 'export' ? <select aria-label={`${TOOL_TEXT[k]}: best quality`} value={t.maxQuality} onChange={e => set(k, { maxQuality: e.target.value })}>{(h?.qualities ?? [t.maxQuality]).map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select> : '-'}</td>
          <td><input aria-label={`${TOOL_TEXT[k]}: per day`} type="number" min={0} max={1000} value={t.perDay} onChange={e => set(k, { perDay: Number(e.target.value) })} /></td></tr>)}
      </tbody></table></div>
      <button className="btn sm mt" disabled={busy || !dirty.size} onClick={save}>Save tools</button></> : <p className="muted">{msg ? 'This part could not be loaded.' : 'Loading…'}</p>}
    </Card>
    {dl ? <Card title="Downloads of Glow media">
      <p className="muted small">Only for Drops whose author lets others save them. The author always gets their own file without a watermark. Hush media can never be downloaded.</p> <SwitchHere k={'mediaDownloads'} />
      <table className="tbl"><tbody>
        <tr><td>Save without watermark is free (no purchase)</td><td><Toggle label="Save without watermark is free" on={dl.cleanFree} disabled={busy} onClick={() => saveDl('cleanFree')} /></td></tr>
        <tr><td>Others' standard saves carry the watermark</td><td><Toggle label="Standard saves carry the watermark" on={dl.watermarkRequired} disabled={busy} onClick={() => saveDl('watermarkRequired')} /></td></tr>
      </tbody></table>
    </Card> : null}
    <WatermarkCard />
    <MagicAdmin />
    {h ? <Card title="Rendering, last 24 hours" extra={<Pill tone={h.engine === 'stub' ? 'amber' : 'mint'}>{h.engine === 'stub' ? 'no engine installed' : h.engine}</Pill>}>
      {h.engine === 'stub' ? <p className="small">Videos wait until the video tool is installed on the server.</p> : null}
      <p>{['queued', 'running', 'done', 'failed'].map(s => `${codeWord(s)}: ${h.last24h[s] ?? 0}`).join(' · ')}</p>
    </Card> : null}
  </div>;
}

// §06 Studio: festival themes / scheduled accents (PUT /admin/theme/schedule) and the full contrast report.
import { useEffect, useState } from 'react';
import { api, useApi } from '../api';

type Ev = { id: string; name: string; module: 'social' | 'chat' | 'both'; preset?: string; accent?: string; startAt: number; endAt: number; zones?: string[]; enabled?: boolean };
type Pair = { fg: string; bg: string; use: string; min: number; ratio: number; pass: boolean; enforced: boolean };
const toLocal = (ms: number) => { const d = new Date(ms + 5.5 * 3600_000); return d.toISOString().slice(0, 16); };  // shown in IST
const fromLocal = (v: string) => Date.parse(v + ':00Z') - 5.5 * 3600_000;

export function ThemeContrast() {
  const r = useApi<{ report: Record<string, Pair[]>; note: string }>('/admin/theme/contrast');
  if (!r.data) return null;
  return <div className="card" data-setting="theme.contrast"><b>Contrast check (live theme)</b><small style={{ display: 'block' }}>{r.data.note}</small>
    <table className="tbl"><thead><tr><th>Module</th><th>Pair</th><th>Use</th><th>Ratio</th><th>Result</th></tr></thead><tbody>
      {Object.entries(r.data.report).flatMap(([m, ps]) => ps.map(p => <tr key={m + p.fg + p.bg}><td>{m}</td><td>{p.fg} on {p.bg}</td><td>{p.use}</td><td>{p.ratio}:1 (min {p.min})</td>
        <td>{p.pass ? 'Pass' : p.enforced ? 'Fail — blocked on save' : 'Warning'}</td></tr>))}
    </tbody></table></div>;
}

export function ThemeSchedule({ presets }: { presets: Record<string, { key: string }[]> }) {
  const r = useApi<{ schedule: Ev[]; activeNow: string[] }>('/admin/theme/schedule');
  const [d, setD] = useState<Ev[]>([]); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (r.data) setD(r.data.schedule); }, [r.data]);
  if (!r.data) return null;
  const up = (i: number, p: Partial<Ev>) => setD(d.map((e, j) => j === i ? { ...e, ...p } : e));
  const add = () => { const now = Date.now(); setD([...d, { id: `event-${d.length + 1}`, name: 'Festival', module: 'both', accent: '#FF9933', startAt: now + 86400_000, endAt: now + 4 * 86400_000, enabled: true }]); };
  const save = () => api('/admin/theme/schedule', { method: 'PUT', body: { schedule: d } }).then(() => { setMsg('Saved · audited as config.themeSchedule'); r.reload(); }, e => setMsg((e as Error).message));
  const dirty = JSON.stringify(d) !== JSON.stringify(r.data.schedule);
  const both = (presets.social ?? []).map(p => p.key).filter(k => (presets.chat ?? []).some(c => c.key === k));
  return <div className="card" data-setting="theme.schedule">
    <b>Festival themes &amp; scheduled accents</b>
    <small style={{ display: 'block' }}>Time-boxed (max 31 days, times in IST). While active, the preset or accent is laid over the theme for the chosen module and zones; it switches on and off by itself. Contrast is checked on save.</small>
    {msg && <small style={{ display: 'block' }}>{msg}</small>}
    {d.map((e, i) => <div key={i} className="frow" data-event={e.id}>
      <input aria-label="id" value={e.id} onChange={v => up(i, { id: v.target.value })} style={{ width: 110 }} />
      <input aria-label="name" value={e.name} onChange={v => up(i, { name: v.target.value })} />
      <select aria-label="module" value={e.module} onChange={v => up(i, { module: v.target.value as Ev['module'], preset: undefined })}>{['both', 'social', 'chat'].map(m => <option key={m}>{m}</option>)}</select>
      <select aria-label="preset" value={e.preset ?? ''} onChange={v => up(i, { preset: v.target.value || undefined })}><option value="">(no preset)</option>
        {(e.module === 'both' ? both : (presets[e.module] ?? []).map(p => p.key)).map(k => <option key={k}>{k}</option>)}</select>
      <input aria-label="accent" type="color" value={e.accent ?? '#000000'} onChange={v => up(i, { accent: v.target.value.toUpperCase() })} />
      {e.accent && <button className="linkbtn small" onClick={() => up(i, { accent: undefined })}>no accent</button>}
      <input aria-label="start" type="datetime-local" value={toLocal(e.startAt)} onChange={v => up(i, { startAt: fromLocal(v.target.value) })} />
      <input aria-label="end" type="datetime-local" value={toLocal(e.endAt)} onChange={v => up(i, { endAt: fromLocal(v.target.value) })} />
      <input aria-label="zones" placeholder="zones (blank = all)" value={(e.zones ?? []).join(',')} onChange={v => up(i, { zones: v.target.value ? v.target.value.split(',').map(z => z.trim()).filter(Boolean) : undefined })} />
      <label><input type="checkbox" checked={e.enabled !== false} onChange={v => up(i, { enabled: v.target.checked })} /> on</label>
      {r.data!.activeNow.includes(e.id) && <b>Live now</b>}
      <button className="linkbtn small" onClick={() => setD(d.filter((_, j) => j !== i))}>remove</button>
    </div>)}
    <div className="row"><button className="btn sm ghost" onClick={add}>Add event</button><button className="btn sm prism" disabled={!dirty} onClick={save}>Save schedule</button></div>
  </div>;
}

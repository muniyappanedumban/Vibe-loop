// RAJI for business (features.rajiBusiness, OFF). GET/PUT /admin/raji/business: each tool on/off, free or in the business plan, uses per day,
// and the plan's name and monthly price. The price is typed here in rupees and stored in paise; nothing is charged by this page.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';

type Tool = { on: boolean; access: 'free' | 'plan'; perDay: number };
type Cfg = { switchKey?: string; names?: Record<string, string>; tools: Record<string, Tool>; plan: { name: string; priceMonth: number; on: boolean } };

export default function RajiBusinessCard() {
  const { Card } = KIT;
  const [d, setD] = useState<Cfg | null>(null); const [names, setNames] = useState<Record<string, string>>({}); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { api<Cfg>('/admin/raji/business').then(r => { setD(r); setNames(r.names ?? {}); }).catch(e => setMsg((e as Error).message)); }, []);
  const tool = (id: string, patch: Partial<Tool>) => setD(x => x ? { ...x, tools: { ...x.tools, [id]: { ...x.tools[id], ...patch } } } : x);
  const save = async () => {
    if (!d) return; setBusy(true); setMsg('');
    try { const r = await api<Cfg>('/admin/raji/business', { method: 'PUT', body: { tools: d.tools, plan: d.plan } }); setD({ ...r, names }); setMsg('Saved successfully.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Card title="RAJI for business: tools, limits and price"> <SwitchHere k={'rajiBusiness'} />
    <p>Each tool below works only while the switch “rajiBusiness” is on. Nothing here sends, posts or pays for a business; RAJI drafts and the owner decides.</p>
    {d ? <>
      <table className="tbl"><thead><tr><th>Tool</th><th>On</th><th>Who gets it</th><th>Uses a day</th></tr></thead><tbody>
        {Object.entries(d.tools).map(([id, t]) => <tr key={id}><td>{names[id] ?? id}</td>
          <td><input type="checkbox" aria-label={`${names[id] ?? id} on`} checked={t.on} onChange={e => tool(id, { on: e.target.checked })} /></td>
          <td><select aria-label={`${names[id] ?? id} access`} value={t.access} onChange={e => tool(id, { access: e.target.value as Tool['access'] })}><option value="free">Everyone</option><option value="plan">Business plan only</option></select></td>
          <td>{t.perDay > 0 || id === 'describe' || id === 'draft' ? <input type="number" min={0} max={1000} aria-label={`${names[id] ?? id} uses a day`} value={t.perDay} onChange={e => tool(id, { perDay: Math.max(0, Math.min(1000, Number(e.target.value) || 0)) })} style={{ width: 80 }} /> : 'not counted'}</td></tr>)}
      </tbody></table>
      <div className="row" style={{ gap: 12, marginTop: 12 }}>
        <label>Plan name <input value={d.plan.name} maxLength={40} onChange={e => setD({ ...d, plan: { ...d.plan, name: e.target.value } })} /></label>
        <label>Price a month (₹) <input type="number" min={0} value={d.plan.priceMonth / 100} onChange={e => setD({ ...d, plan: { ...d.plan, priceMonth: Math.max(0, Math.round((Number(e.target.value) || 0) * 100)) } })} style={{ width: 110 }} /></label>
        <label><input type="checkbox" checked={d.plan.on} onChange={e => setD({ ...d, plan: { ...d.plan, on: e.target.checked } })} /> Show this plan to businesses</label>
      </div>
      <p>The plan itself is sold through Money &gt; Plans (a plan marked “for businesses”). The name and price here are what the tools page shows.</p>
      <button type="button" className="btn sm" disabled={busy || d.plan.name.trim().length < 2} onClick={save}>Save</button>
    </> : null}
    {msg ? <p>{msg}</p> : null}
  </Card>;
}

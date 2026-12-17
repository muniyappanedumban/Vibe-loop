/* L1415 creator early access (early_access.py; switch earlyAccess in the feature centre, OFF). Price and the longest window are set here. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type S = { pricePaise: number | null; maxHours: number };

export function EarlyAccess() {
  const { Card, Gate } = KIT; const r = useApi<S>('/admin/early-access/settings'); const [e, setE] = useState<{ rupees?: string; hours?: string }>({});
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  return <div className="grid"><Gate rs={[r]}>{() => {
    const g = r.data!; const rupees = e.rupees ?? (g.pricePaise ? String(g.pricePaise / 100) : ''); const hours = e.hours ?? String(g.maxHours);
    const p = rupees.trim() ? Math.round(Number(rupees) * 100) : null; const h = Number(hours);
    const bad = (p !== null && (!Number.isFinite(p) || p < 100)) || !Number.isInteger(h) || h < 1 || h > 720;
    const save = async () => { setBusy(true); setMsg('');
      try { await api('/admin/early-access/settings', { method: 'PUT', body: { pricePaise: p, maxHours: h } }); setE({}); setMsg('Saved successfully.'); r.reload(); }
      catch (err) { setMsg((err as Error).message); } finally { setBusy(false); } };
    return <Card title="Creator early access">
      <p className="small">Creators can open a Drop to paying fans first; everyone else sees a locked card until the window ends. Turn it on or off with the switch "Creator early access" (earlyAccess) in the feature centre. With no price, nobody can sell it.</p>
      <div className="fgrid mt">
        <label><small>Price for a fan (₹, empty = not for sale)</small><input inputMode="decimal" value={rupees} onChange={ev => setE({ ...e, rupees: ev.target.value })} /></label>
        <label><small>Longest early window a creator may set (hours, 1–720)</small><input inputMode="numeric" value={hours} onChange={ev => setE({ ...e, hours: ev.target.value })} /></label></div>
      <div className="row mt"><button className="btn sm" disabled={busy || bad || !Object.keys(e).length} onClick={save}>Save</button></div>
      {bad ? <p className="small">The price must be at least ₹1, and the window 1 to 720 hours.</p> : null}
      {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
  }}</Gate></div>;
}

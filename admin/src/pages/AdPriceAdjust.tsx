// Owner 12 Dec: ad price adjustments by where the ad runs (Hush only, Glow only, both), each in-app spot, each targeting
// and each account type. 10000 = no change, 12000 = +20 %, 8000 = a 20 % discount. OFF closes that choice for new
// campaigns. Saved to /admin/ads/policy {adjust}; a change waits for a second finance person (the server's own rule).
import { useCallback, useEffect, useState } from 'react';
import { api, ApiError, ApprovalPending } from '../api';
import { KIT } from '../App';

type Adj = { on?: boolean; bps?: number };
type Adjust = Record<string, Record<string, Adj>>;
export const ADJUST_GROUPS: { key: string; title: string; keys: [string, string][] }[] = [
  { key: 'surface', title: 'Where the ad runs', keys: [['hush', 'Hush only'], ['glow', 'Glow only'], ['both', 'Hush and Glow']] },
  { key: 'spots', title: 'Spots in the app', keys: [['feed', 'Glow feed'], ['explore', 'Explore'], ['search', 'Search'], ['flicks', 'Flicks'], ['blinks', 'Blinks'], ['hush_inbox', 'Hush inbox'], ['hush_moods', 'Hush moods'], ['hush_channels', 'Hush channels'], ['hush_directory', 'Hush directory']] },
  { key: 'targeting', title: 'Targeting', keys: [['zone', 'Places (state, city, PIN, radius)'], ['interests', 'Interests'], ['langs', 'Language'], ['cities', 'Cities'], ['hours', 'Hours of the day'], ['ages', 'Age']] },
  { key: 'accountType', title: 'Account type', keys: [['general', 'Personal'], ['verified', 'Verified'], ['professional', 'Professional'], ['organisation', 'Business']] },
];
export const pct = (bps?: number) => (((bps ?? 10000) - 10000) / 100);

export function AdPriceAdjust() {
  const { Card, Toggle } = KIT;
  const [adj, setAdj] = useState<Adjust | null>(null); const [edit, setEdit] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setAdj(((await api<{ adjust?: Adjust }>('/admin/ads/policy')).adjust) ?? {}); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (g: string, k: string, v: Adj) => {
    setBusy(true); setMsg(null);
    try {
      const now = ((await api<{ adjust?: Adjust }>('/admin/ads/policy')).adjust) ?? {};      // read again: another admin's change stays
      const next = { ...now, [g]: { ...(now[g] ?? {}), [k]: { ...(now[g]?.[k] ?? {}), ...v } } };
      await api('/admin/ads/policy', { method: 'PUT', body: { adjust: next, reason: `ad price ${g}.${k}` } }); setMsg('Saved successfully.'); await load();
    } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent for a second finance person to approve' : e instanceof ApiError ? e.message : 'Could not save'); }
    finally { setBusy(false); }
  };
  if (!adj) return <Card title="Price adjustments"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  return <Card title="Price adjustments">
    <p className="muted">Each choice changes the place rate before fees. 0 % = no change; −20 % is a discount. OFF closes that choice for new campaigns. Every account type can advertise unless you switch it OFF here.</p>
    {msg ? <p className="muted" role="status">{msg}</p> : null}
    {ADJUST_GROUPS.map(g => <div key={g.key}><h3>{g.title}</h3>
      <table className="table"><tbody>{g.keys.map(([k, name]) => { const x = adj[g.key]?.[k] ?? {}; const id = `${g.key}.${k}`;
        return <tr key={k}><td>{name}</td>
          <td><Toggle on={x.on !== false} disabled={busy} label={`${name} ON`} onClick={() => save(g.key, k, { on: x.on === false })} /></td>
          <td><input aria-label={`${name} change in percent`} type="number" step="1" value={edit[id] ?? String(pct(x.bps))} onChange={e => setEdit({ ...edit, [id]: e.target.value })} style={{ width: 80 }} /> %</td>
          <td><button className="btn sm" disabled={busy || edit[id] === undefined || !Number.isFinite(Number(edit[id]))} onClick={() => save(g.key, k, { bps: Math.round(10000 + Number(edit[id]) * 100) })}>Save</button></td></tr>; })}</tbody></table></div>)}
  </Card>;
}

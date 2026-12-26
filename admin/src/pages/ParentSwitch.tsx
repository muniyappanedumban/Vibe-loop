/* "A parent approves first" for people under 18 (safety.parentalConsent, OFF until the owner says ON): everyone, one region, one city. The server already reads it by place and
   person (config_resolver.scope_keys); turning it off again needs the owner's right and is written in the log (settings_guard.py). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { sure } from '../Ask';
import { api } from '../api';
import { was } from '../settingsTag';
import { cityKey, pickOf, withPick, type Pick3, type SafeLayer } from '../parentSwitch';

export function ParentSwitch() {
  const { Card } = KIT as any; const [ls, setLs] = useState<Record<string, SafeLayer> | null>(null); const [zones, setZones] = useState<Record<string, { name: string }>>({}); const [city, setCity] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setLs((await api<{ layers: Record<string, SafeLayer> }>('/admin/config/layers')).layers); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { void load(); api<Record<string, { name: string }>>('/admin/zones').then(setZones, () => {}); }, [load]);
  const set = async (key: string, label: string, c: Pick3) => {
    if (c === 'on' && !await sure(`Turn it on for ${label}? People under 18 there can read, but can't post, write or upload until a parent or guardian approves.`)) return;
    setBusy(true); setMsg(null);
    try { const now = (await api<{ layers: Record<string, SafeLayer> }>('/admin/config/layers')).layers[key], next = withPick(now, c);      // read again: another admin's change stays
      const r = next || key === 'base' ? await api<{ message?: string }>(`/admin/config/${encodeURIComponent(key)}`, { method: 'PUT', body: next ?? {} }) : now ? await api<{ message?: string }>(`/admin/config/${encodeURIComponent(key)}` + was(now), { method: 'DELETE' }) : null;
      setMsg(r?.message ?? 'Saved successfully.'); setCity(''); } catch (e) { setMsg((e as Error).message); } finally { await load(); setBusy(false); } };
  const Row = ({ k, label, first }: { k: string; label: string; first?: boolean }) => <tr><td>{label}</td><td className="r"><select aria-label={`A parent approves first: ${label}`} disabled={busy} value={first && pickOf(ls![k]) === 'same' ? 'off' : pickOf(ls![k])} onChange={e => set(k, label, e.target.value as Pick3)}>{first ? null : <option value="same">Same as everyone</option>}<option value="on">On</option><option value="off">Off</option></select></td></tr>;
  const ck = cityKey(city);
  return <Card title="A parent approves first · under 18"><p className="note">On: someone under 18 can read, but can't post, write or upload until a parent or guardian approves. Reporting harm always works. A city's rule wins over its region's, and a region's over everyone's.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {ls ? <><table><tbody><Row k="base" label="Everyone" first />{Object.entries(zones).map(([z, x]) => <Row key={z} k={`zone:${z}`} label={x.name} />)}{Object.keys(ls).filter(k => k.startsWith('city:') && pickOf(ls[k]) !== 'same').map(k => <Row key={k} k={k} label={`City: ${k.slice(5).replace(/-/g, ' ')}`} />)}</tbody></table>
      <div className="frow"><input aria-label="City" value={city} maxLength={40} placeholder="Another city" onChange={e => setCity(e.target.value)} /><button className="btn sm" disabled={busy || !ck} onClick={() => set(ck!, city.trim(), 'on')}>On there</button><button className="btn sm ghost" disabled={busy || !ck} onClick={() => set(ck!, city.trim(), 'off')}>Off there</button></div></> : msg ? null : <p className="muted">Loading…</p>}
    <p className="muted small">One person: record or withdraw a parent's consent in the list on this page.</p></Card>;
}

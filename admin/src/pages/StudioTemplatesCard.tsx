/* Ready-made films (features.studioTemplates, OFF): staff approve each one before anybody sees it. GET and PUT /admin/studio/templates. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Item = { id: string; name: string; use: string; shape: string; least: number; most: number; asks: { key: string; label: string }[]; on: boolean };
export function StudioTemplatesCard() {
  const { Card, Toggle, Gate } = KIT; const r = useApi<{ items: Item[]; on: number }>('/admin/studio/templates'); const [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const show = async (ids: string[], on: boolean, what: string) => { if (busy) return; setBusy(true); setMsg(''); try { await api('/admin/studio/templates', { method: 'PUT', body: { ids, on } }); setMsg(`${what}: ${on ? 'approved' : 'hidden'}`); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } r.reload(); setBusy(false); };
  return <Card title="Ready-made films"><p className="note">People see only what you approve here, and only while Film templates is on in Features. Films people already started stay theirs.</p>{msg ? <p className="note" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => { const d = r.data!, ids = d.items.map(x => x.id); return <><div className="row" style={{ marginBottom: 10, flexWrap: 'wrap' }}><span>{d.on} of {d.items.length} approved</span><button className="btn sm ghost" disabled={busy || d.on === d.items.length} onClick={() => show(ids, true, 'All')}>Approve all</button><button className="btn sm ghost" disabled={busy || !d.on} onClick={() => show(ids, false, 'All')}>Hide all</button></div>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Film</th><th>For</th><th>Shape</th><th>Clips</th><th>Asks for</th><th>Approved</th></tr></thead><tbody>{d.items.map(x => <tr key={x.id}><td><b>{x.name}</b></td><td>{x.use}</td><td>{x.shape}</td><td>{x.least === x.most ? x.least : `${x.least} to ${x.most}`}</td><td>{x.asks.map(a => a.label).join(', ')}</td><td><Toggle on={x.on} disabled={busy} label={`Approve ${x.name}`} onClick={() => show([x.id], !x.on, x.name)} /></td></tr>)}</tbody></table></div></>; }}</Gate></Card>;
}

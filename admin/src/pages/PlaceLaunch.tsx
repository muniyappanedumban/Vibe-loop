/* City and state launch list (owner audit 20 Dec, features.placeLaunch OFF). Ticking a step opens nothing: places open on Zones and the Switch desk. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { PlaceSaid } from './PlaceSaid';

type Step = { id: string; label: string; done: boolean; note?: string; by?: string; at?: number };
type Place = { place: string; steps: Step[]; done: number; of: number; ready: boolean };

export function PlaceLaunch() {
  const { Card, Pill, ApiErr } = KIT;
  const r = useApi<{ places: Place[] }>('/admin/place-launch'); const [name, setName] = useState(''); const [err, setErr] = useState('');
  const tick = (place: string, step: string, done: boolean) => api(`/admin/place-launch/${encodeURIComponent(place)}`, { method: 'PUT', body: { step, done } }).then(r.reload, (e: Error) => setErr(e.message));
  if (r.error) return <ApiErr msg={r.error} off={r.off} retry={r.reload} />;
  return <>
    <Card title="Add a city or state"><form className="row" onSubmit={e => { e.preventDefault(); if (name.trim()) tick(name.trim(), 'zones', false).then(() => setName('')); }}>
      <input aria-label="City or state" placeholder="City or state" value={name} onChange={e => setName(e.target.value)} maxLength={60} /><button className="btn sm">Add</button></form>
      <p className="note">A place is ready when every step is ticked. Ready opens nothing by itself.</p>{err ? <p className="bad small" role="alert">{err}</p> : null}</Card>
    {(r.data?.places ?? []).map(p => <Card key={p.place} title={p.place} extra={<Pill tone={p.ready ? 'mint' : 'gray'}>{p.ready ? 'ready' : `${p.done} of ${p.of}`}</Pill>}>
      <div className="mlist">{p.steps.map(s => <label key={s.id} className="sres"><input type="checkbox" checked={!!s.done} onChange={e => tick(p.place, s.id, e.target.checked)} />
        <div className="grow"><b>{s.label}</b>{s.by ? <small>{s.done ? 'Ticked' : 'Un-ticked'} by {s.by}{s.at ? ' · ' + new Date(s.at * 1000).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : ''}</small> : null}</div></label>)}</div></Card>)}
    {r.data && !r.data.places.length ? <Card><p className="empty">No place added yet.</p></Card> : null}
    <PlaceSaid />
  </>;
}

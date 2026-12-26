/* Stays, tours and parking of businesses, the requests of people, and what a rental shop must have (module 41; switches travelListings, travelRequests, rentalRecord, OFF).
   GET/PUT /admin/travel/listings, GET /admin/travel/requests, GET/PUT /admin/travel/rental-rules. No money moves here. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Run = (f: () => Promise<unknown>, done: string) => Promise<void> | void;
type Listing = { id: string; kind: string; name: string; about: string; unit: string; pricePaise: number; many: number; pictures: string[]; includes: string[]; terms: string; offerPct: number | null; offerUntil: string | null; licence: string; area: string; lat: number; lng: number; state: string; reason: string; shop: string; shopChecked: boolean; at: number };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });
const KIND: Record<string, string> = { stay: 'Stay', tour: 'Tour', parking: 'Parking', vehicle: 'Vehicle' }; const UNIT: Record<string, string> = { night: 'a night', person: 'a person', hour: 'an hour', day: 'a day' };
const STATE: Record<string, string> = { asked: 'Waiting for the business', yes: 'Agreed', no: 'Not possible', cancelled: 'Called off', missed: 'Did not come', out: 'Going on now', done: 'Finished' };
const PART: Record<string, string> = { out: 'handing over', back: 'return', deposit: 'deposit' };
export const PAPER: Record<string, string> = { rc: 'Registration (RC)', insurance: 'Insurance', permit: 'Rental permit', puc: 'Pollution certificate (not for electric)' };

export function ListingsDesk({ run, busy }: { run: Run; busy: boolean }) {
  const { Card, Pill } = KIT; const first = useUrgentFirst('stays'); const [state, setState] = useState<'new' | 'ok' | 'refused'>('new'); const d = useApi<{ items: Listing[]; waiting: number }>(`/admin/travel/listings?state=${state}`); const [why, setWhy] = useState<Record<string, string>>({});
  const decide = async (v: Listing, ok: boolean) => { await run(() => api(`/admin/travel/listings/${v.id}`, { method: 'PUT', body: { ok, reason: why[v.id]?.trim() ?? '', seen: v.at } }), `${v.name}: ${ok ? 'accepted' : 'refused'}`); d.reload(); };
  if (!d.data) return d.error ? <Card title="Stays, tours and parking of businesses"><Off r={d} /></Card> : null;
  return <Card title="Stays, tours and parking of businesses" extra={<Pill tone={d.data.waiting ? 'mint' : 'gray'}>{d.data.waiting} waiting</Pill>}>
    <p className="note">People see one only after you accept it. First check the licence or registration number. New words, pictures or a new place come back here.</p>
    <div className="row">{([['new', 'Waiting'], ['ok', 'Accepted'], ['refused', 'Refused']] as const).map(([k, t]) => <button key={k} className={'btn sm ' + (state === k ? '' : 'ghost')} aria-pressed={state === k} onClick={() => setState(k)}>{t}</button>)}</div>
    {d.data.items.length ? <div style={{ overflowX: 'auto' }}><table><thead><tr><th>What</th><th>Business</th><th>Licence</th><th>Price</th><th>Where</th><th></th></tr></thead><tbody>
      {first(d.data.items, v => v.state === 'new' && v.id).map(v => <tr key={v.id}><td><b>{v.name}</b><div className="muted">{KIND[v.kind]}, {v.many} {v.kind === 'stay' ? 'rooms' : v.kind === 'tour' ? 'people' : 'spaces'}</div>{v.state === 'new' ? <WorkLine q="stays" id={v.id} at={v.at} label={v.name} /> : null}
        <details><summary>Words and pictures</summary><p>{v.about || 'No description'}</p>{v.includes.length ? <p>With: {v.includes.join(', ')}</p> : null}{v.terms ? <p>Conditions: {v.terms}</p> : null}{v.pictures.map((p, i) => <div key={p}><a className="link" href={p} target="_blank" rel="noreferrer">Picture {i + 1}</a></div>)}</details></td>
        <td>{v.shop}{v.shopChecked ? null : <div className="muted">Business not checked yet</div>}</td><td className="mono">{v.licence}</td><td>{rs(v.pricePaise)} {UNIT[v.unit]}{v.offerPct ? <div className="muted">{v.offerPct}% less until {v.offerUntil}</div> : null}</td>
        <td><a className="link" href={`https://www.openstreetmap.org/?mlat=${v.lat}&mlon=${v.lng}#map=17/${v.lat}/${v.lng}`} target="_blank" rel="noreferrer">{v.area}</a></td>
        <td>{v.state !== 'ok' ? <button className="btn sm" disabled={busy || !v.shopChecked} onClick={() => decide(v, true)}>Accept</button> : null}
          {v.state !== 'refused' ? <><input aria-label={`Why ${v.name} is refused`} placeholder="Reason to refuse" maxLength={200} value={why[v.id] ?? ''} onChange={e => setWhy({ ...why, [v.id]: e.target.value })} /> <button className="btn sm ghost" disabled={busy || (why[v.id] ?? '').trim().length < 5} onClick={() => decide(v, false)}>Refuse</button></> : <div className="muted">{v.reason}</div>}</td></tr>)}
    </tbody></table></div> : <p className="note">Nothing here.</p>}
  </Card>;
}

type Found = { number: string; kind: string; what: string; shop: string; from: number; until: number; totalPaise: number; depositPaise: number; state: string; why: string; steps: { s: string; by: string; at: number; why?: string }[]; record: Record<string, { km?: number; fuel?: number; damage?: { what: string; paise: number }[]; note?: string; back?: number; kept?: number; why?: string; ok: boolean | null; words: string }> };
type Counts = { counts: Record<string, Record<string, number>>; disagree: { number: string; what: string; state: string; at: number; parts: string[] }[]; found: Found | null; on: Record<string, boolean> };
export function RequestsDesk() {
  const { Card, Pill } = KIT; const [raw, setRaw] = useState(''); const [number, setNumber] = useState(''); const d = useApi<Counts>(`/admin/travel/requests${number ? `?number=${encodeURIComponent(number)}` : ''}`);
  if (!d.data) return d.error ? <Card title="Travel requests"><Off r={d} /></Card> : null;
  const f = d.data.found; const kinds = Object.keys(d.data.counts); const who = (b: string) => (b === 'mine' ? 'customer' : b === 'shop' ? 'business' : 'LoopVib');
  return <Card title="Travel requests" extra={<Pill tone={d.data.on.travelRequests ? 'mint' : 'gray'}>{d.data.on.travelRequests ? 'on' : 'off'}</Pill>}>
    {kinds.length ? <table><thead><tr><th>Kind</th>{Object.keys(STATE).map(s => <th key={s}>{STATE[s]}</th>)}</tr></thead><tbody>{kinds.map(k => <tr key={k}><td>{KIND[k] ?? k}</td>{Object.keys(STATE).map(s => <td key={s}>{d.data!.counts[k][s] ?? 0}</td>)}</tr>)}</tbody></table> : <p className="note">No requests yet.</p>}
    <form className="row" onSubmit={e => { e.preventDefault(); setNumber(raw.trim()); }}><input aria-label="Number of a request" placeholder="Number of a request" maxLength={20} value={raw} onChange={e => setRaw(e.target.value)} /><button className="btn sm" disabled={!raw.trim()}>Find</button></form>
    {number && !f ? <p role="status">No request has this number.</p> : null}
    {f ? <div><p><b>{f.what}</b>, {f.shop}<br />{when(f.from)} to {when(f.until)}<br />{rs(f.totalPaise)}{f.depositPaise ? `, deposit ${rs(f.depositPaise)}` : ''}<br />{STATE[f.state]}{f.why ? `: ${f.why}` : ''}</p>
      <ul>{f.steps.map((s, i) => <li key={i}>{when(s.at)}: {s.s === 'asked' ? 'Asked' : STATE[s.s] ?? s.s} ({who(s.by)}){s.why ? `. ${s.why}` : ''}</li>)}</ul>
      {Object.entries(f.record).map(([k, r]) => <p key={k}><b>Record of the {PART[k]}</b><br />{k === 'deposit' ? `Given back ${rs(r.back ?? 0)}, kept ${rs(r.kept ?? 0)}${r.why ? `: ${r.why}` : ''}` : `${r.km} km, fuel or charge ${r.fuel}%${r.damage?.length ? `. Damage: ${r.damage.map(x => x.what + (x.paise ? ` (${rs(x.paise)})` : '')).join(', ')}` : ''}${r.note ? `. ${r.note}` : ''}`}<br /><span className="muted">{r.ok === null ? 'The customer has not answered' : r.ok ? 'The customer agrees' : `The customer doesn't agree: ${r.words}`}</span></p>)}</div> : null}
    {d.data.disagree.length ? <><h4>Records the two sides see differently</h4><ul>{d.data.disagree.map(x => <li key={x.number}><button className="btn sm ghost" type="button" onClick={() => { setRaw(x.number); setNumber(x.number); }}>{x.number}</button> {x.what}: {x.parts.map(p => PART[p]).join(', ')}, {when(x.at)}</li>)}</ul></> : null}
  </Card>;
}

type Rules = { papers: string[]; photos: number | null; all: Record<string, string> };
export function RentalRules() {
  const { Card } = KIT; const d = useApi<Rules>('/admin/travel/rental-rules'); const [papers, setPapers] = useState<string[]>([]); const [photos, setPhotos] = useState(''); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { if (d.data) { setPapers(d.data.papers); setPhotos(d.data.photos ? String(d.data.photos) : ''); } }, [d.data]);
  if (!d.data) return d.error ? <Card title="Papers of rental vehicles"><Off r={d} /></Card> : null;
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/travel/rental-rules', { method: 'PUT', body: { papers, photos: photos ? Number(photos) : null, why: why.trim() } }); setMsg('Saved successfully.'); setWhy(''); d.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Papers of rental vehicles"><p className="note">A vehicle is offered only while every paper asked for here is valid. Asking for fewer papers waits for a second person.</p>
    {Object.keys(d.data.all).map(k => <label key={k} style={{ display: 'block' }}><input type="checkbox" checked={papers.includes(k)} onChange={e => setPapers(e.target.checked ? [...papers, k] : papers.filter(x => x !== k))} /> {PAPER[k] ?? d.data!.all[k]}</label>)}
    <label>Least photos at handing over and return <input type="number" style={{ width: 100 }} min={1} max={8} placeholder="Not set" value={photos} onChange={e => setPhotos(e.target.value)} /></label>
    <div className="row"><input aria-label="Why do you change it?" placeholder="Why do you change it?" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy || why.trim().length < 5 || (!!photos && !(Number(photos) >= 1 && Number(photos) <= 8))} onClick={save}>Save</button></div>
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}

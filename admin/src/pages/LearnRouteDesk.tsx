/* R186 Learn Route (backend/app/routes_learn_route.py; features.learnRoute and its surface switches, all OFF). Categories and listings:
   nothing shows to people until a listing is verified here, and every change asks for a reason (kept in the history). A dropped category is archived. */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { ask } from '../Ask';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Cat = { id: string; name: string; order: number; published: boolean; enabled: boolean; archived: boolean };
type Status = 'pending' | 'verified' | 'rejected' | 'archived';
type Listing = { id: string; category: string; kind: 'physical' | 'online'; name: string; address: string; url: string; price: 'free' | 'paid' | 'external';
  status: Status; published: boolean; featured: boolean; summary: string; business?: string; businessName?: string;
  description?: string; appLink?: string; priceText?: string; languages?: string[]; area?: { states: string[]; cities: string[]; pins: string[] }; lat?: number; lng?: number; at?: number };
const TONE: Record<Status, string> = { pending: 'amber', verified: 'green', rejected: 'red', archived: 'gray' };
/** The optional map point of a place: both numbers or neither, inside India (the server checks the same). '' = fine. */
export const pointErr = (lat: string, lng: string): string => { const a = lat.trim(), b = lng.trim(); if (!a && !b) return '';
  if (!a || !b) return 'A map point needs both numbers.'; const x = Number(a), y = Number(b);
  return Number.isFinite(x) && Number.isFinite(y) && x >= 6 && x <= 37.6 && y >= 68 && y <= 97.5 ? '' : 'The map point must be inside India (latitude 6 to 37.6, longitude 68 to 97.5).'; };
const blank = { category: '', kind: 'physical' as 'physical' | 'online', name: '', address: '', url: '', price: 'free' as 'free' | 'paid' | 'external', summary: '', pins: '', lat: '', lng: '', business: '' };

type Cert = { id: string; course: string; status: 'waiting' | 'yes' | 'no' | 'back'; note: string; userId: string; handle: string; name: string; evidence: string[]; certificate?: string; at?: number };
/** "I finished this course": look at the proof, then yes or no; one that was given can be taken back (learnRouteCertificate, OFF). */
function Certificates() {
  const { Card, CaseFile } = KIT; const first = useUrgentFirst('learncerts'); const [status, setStatus] = useState<Cert['status']>('waiting'); const r = useApi<{ items: Cert[] }>(`/admin/learn-route/certificates?status=${status}`);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const act = async (c: Cert, decision: 'yes' | 'no' | 'back') => { const reason = await ask(decision === 'yes' ? 'What did you see on the proof? (kept in the audit log)' : 'Why? The person reads this.'); if (!reason || reason.trim().length < 3) return;
    setBusy(true); try { await api(`/admin/learn-route/certificates/${encodeURIComponent(c.userId)}/${encodeURIComponent(c.id)}`, { method: 'POST', body: { decision, reason: reason.trim().slice(0, 300) } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Course certificates" extra={<select aria-label="Which certificates" value={status} onChange={e => setStatus(e.target.value as Cert['status'])}><option value="waiting">Waiting for a check</option><option value="yes">Given</option><option value="no">Not accepted</option><option value="back">Taken back</option></select>}>
    <p className="small muted">The certificate says that LoopVib saw a proof, not that LoopVib gave the course. Say yes only when the proof shows the person's name and the course.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">None here.</p> :
      <table className="tbl stack"><tbody>{first(r.data.items, c => c.status === 'waiting' && `${c.userId}:${c.id}`).map(c => <tr key={c.userId + c.id}><td><b>{c.course}</b><div className="small muted">{c.name} · {c.handle}{c.certificate ? ` · ${c.certificate}` : ''}{c.note ? ` · ${c.note}` : ''}</div>{c.status === 'waiting' ? <WorkLine q="learncerts" id={`${c.userId}:${c.id}`} at={c.at} label={`${c.course} of ${c.handle}`} /> : null}</td>
        <td>{c.evidence.map((f, i) => <CaseFile key={f} url={`/admin/case-files/course/${encodeURIComponent(c.userId)}/${encodeURIComponent(c.id)}/${f.slice(7)}`} label={`file ${i + 1}`} />)}</td>
        <td><div className="row" style={{ gap: 4 }}>{c.status === 'waiting' ? <><button className="btn sm prism" disabled={busy} onClick={() => act(c, 'yes')}>Yes</button><button className="btn sm ghost" disabled={busy} onClick={() => act(c, 'no')}>No</button></> : c.status === 'yes' ? <button className="btn sm ghost" disabled={busy} onClick={() => act(c, 'back')}>Take back</button> : null}</div></td></tr>)}</tbody></table>}
  </Card>;
}

export function LearnRouteDesk() {
  const { Card, Pill } = KIT; const firstPlace = useUrgentFirst('learnplaces');
  const cats = useApi<{ items: Cat[] }>('/admin/learn-route/categories');
  const [status, setStatus] = useState<Status | ''>('pending');
  const list = useApi<{ items: Listing[] }>(`/admin/learn-route/listings${status ? `?status=${status}` : ''}`);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const [draft, setDraft] = useState<Cat[] | null>(null); const [newCat, setNewCat] = useState(''); const [f, setF] = useState(blank);
  const live = (cats.data?.items ?? []).filter(c => !c.archived);
  const rows = draft ?? live;
  const run = async (fn: () => Promise<unknown>, done: string) => {
    if (busy) return; setBusy(true); setMsg(null);
    try { await fn(); setMsg(done); cats.reload(); list.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const why = async (what: string) => { const r = await ask(`Why: ${what}? (kept in the audit log)`); return r && r.trim().length >= 3 ? r.trim().slice(0, 300) : null; };
  const edit = (i: number, p: Partial<Cat>) => setDraft(rows.map((c, k) => (k === i ? { ...c, ...p } : c)));
  const move = (i: number, d: number) => { const n = [...rows]; const j = i + d; if (j < 0 || j >= n.length) return; [n[i], n[j]] = [n[j], n[i]]; setDraft(n); };
  const saveCats = async () => { const reason = await noted('save the categories');
    run(() => api('/admin/learn-route/categories', { method: 'PUT', body: { reason, items: rows.map(c => ({ ...(c.id ? { id: c.id } : {}), name: c.name, published: c.published, enabled: c.enabled })) } }).then(() => setDraft(null)), 'Saved successfully.'); };
  const decide = async (l: Listing, to: 'verify' | 'reject' | 'archive' | 'restore') => { const reason = await why(`${to} “${l.name}”`); if (!reason) return;
    run(() => api(`/admin/learn-route/listings/${l.id}/${to}`, { method: 'POST', body: { reason } }), `${l.name}: done`); };
  const setBusiness = async (l: Listing) => { const id = await ask(`Which business runs “${l.name}”? Its owner's @ID. Only that business may advertise it. Leave empty for none.`); if (id == null) return;
    const reason = await why(`change the business of “${l.name}”`); if (!reason) return; const { category, kind, name, address, url, price, published, featured, summary, description, appLink, priceText, languages, area, lat, lng } = l;
    run(() => api(`/admin/learn-route/listings/${l.id}`, { method: 'PUT', body: { category, kind, name, address, url, price, published, featured, summary, description, appLink, priceText, languages, area, ...(lat != null ? { lat, lng } : {}), business: id.trim(), reason } }), `${l.name}: saved. Somebody else checks it again before it shows.`); };
  const pins = f.pins.split(',').map(p => p.trim()).filter(Boolean);
  const ready = !!f.category && f.name.trim().length >= 2 && (f.kind === 'physical' ? f.address.trim().length >= 8 : /^https:\/\//.test(f.url.trim())) && !(f.kind === 'physical' && pointErr(f.lat, f.lng));
  const add = async () => { const reason = await why(`add “${f.name.trim()}”`); if (!reason) return;
    run(() => api('/admin/learn-route/listings', { method: 'POST', body: { category: f.category, kind: f.kind, name: f.name, address: f.address, url: f.url.trim(), price: f.price,
      summary: f.summary, area: { pins }, published: true, reason, ...(f.business.trim() ? { business: f.business.trim() } : {}), ...(f.kind === 'physical' && f.lat.trim() && f.lng.trim() ? { lat: Number(f.lat), lng: Number(f.lng) } : {}) } }).then(() => setF(blank)), 'Added. It shows to people only after it is verified.'); };
  const addStarter = async () => { const reason = await why('add the 20 starter categories'); if (!reason) return;
    run(() => api('/admin/learn-route/categories/starter', { method: 'POST', body: { reason } }), 'Starter categories added (unpublished)'); };
  const catName = (id: string) => (cats.data?.items ?? []).find(c => c.id === id)?.name ?? id;

  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <p className="muted small">Only listings that were checked are shown to people.</p> <SwitchHere k={'learnRoute'} />
    <Card title="Categories" extra={<button className="btn sm ghost" disabled={busy} onClick={addStarter}>Add the 20 starter categories</button>}>
      {cats.error ? <Off r={cats} /> : !cats.data ? <p className="muted">Loading…</p> : !rows.length ? <p className="muted">No categories yet.</p> :
        <table className="tbl stack"><tbody>{rows.map((c, i) => <tr key={c.id || `new${i}`}>
          <td><input aria-label="Category name" maxLength={80} value={c.name} onChange={e => edit(i, { name: e.target.value })} /></td>
          <td><label className="small"><input type="checkbox" checked={c.published} onChange={e => edit(i, { published: e.target.checked })} /> Published</label></td>
          <td><label className="small"><input type="checkbox" checked={c.enabled} onChange={e => edit(i, { enabled: e.target.checked })} /> On</label></td>
          <td className="row" style={{ gap: 4 }}><button className="btn sm ghost" aria-label={`Move ${c.name} up`} disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
            <button className="btn sm ghost" aria-label={`Move ${c.name} down`} disabled={i === rows.length - 1} onClick={() => move(i, 1)}>↓</button>
            <button className="btn sm ghost" onClick={() => setDraft(rows.filter((_, k) => k !== i))}>Archive</button></td></tr>)}</tbody></table>}
      <div className="row mt" style={{ gap: 6 }}><input aria-label="New category" placeholder="New category" maxLength={80} value={newCat} onChange={e => setNewCat(e.target.value)} />
        <button className="btn sm ghost" disabled={newCat.trim().length < 2} onClick={() => { setDraft([...rows, { id: '', name: newCat.trim(), order: rows.length, published: false, enabled: true, archived: false }]); setNewCat(''); }}>Add</button>
        <button className="btn sm prism" disabled={busy || !draft} onClick={saveCats}>Save categories</button>
        {draft ? <button className="btn sm ghost" onClick={() => setDraft(null)}>Undo changes</button> : null}</div>
      <p className="small muted">An archived category is kept with its listings; it can be added back by name.</p>
    </Card>
    <Card title="Listings" extra={<select aria-label="Status" value={status} onChange={e => setStatus(e.target.value as Status | '')}>
      <option value="pending">Waiting for a check</option><option value="verified">Verified</option><option value="rejected">Rejected</option><option value="archived">Archived</option><option value="">All</option></select>}>
      {list.error ? <Off r={list} /> : !list.data ? <p className="muted">Loading…</p> : !list.data.items.length ? <p className="muted">None here.</p> :
        <table className="tbl stack"><tbody>{firstPlace(list.data.items, l => l.status === 'pending' && l.id).map(l => <tr key={l.id}>
          <td><b>{l.name}</b><div className="small muted">{catName(l.category)} · {l.kind === 'physical' ? l.address : l.url} · {l.price}{l.business ? ` · run by ${l.businessName || l.business}` : ''}</div>{l.status === 'pending' ? <WorkLine q="learnplaces" id={l.id} at={l.at} label={l.name} /> : null}</td>
          <td><Pill tone={TONE[l.status]}>{l.status}</Pill></td>
          <td className="row" style={{ gap: 4 }}>
            {l.status === 'pending' || l.status === 'rejected' ? <button className="btn sm prism" disabled={busy} onClick={() => decide(l, 'verify')}>Verify</button> : null}
            {l.status === 'pending' || l.status === 'verified' ? <button className="btn sm ghost" disabled={busy} onClick={() => decide(l, 'reject')}>Reject</button> : null}
            {l.status !== 'archived' ? <button className="btn sm ghost" disabled={busy} onClick={() => decide(l, 'archive')}>Archive</button> : <button className="btn sm ghost" disabled={busy} onClick={() => decide(l, 'restore')}>Restore</button>}
            {l.status !== 'archived' ? <button className="btn sm ghost" disabled={busy} onClick={() => setBusiness(l)}>Business</button> : null}
          </td></tr>)}</tbody></table>}
    </Card>
    <Certificates />
    <Card title="New listing">
      <p className="small muted">Only real places and courses you have checked. A place needs its full address; an online course needs the exact https link to the course, not a home page.</p>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
        <select aria-label="Category" value={f.category} onChange={e => setF({ ...f, category: e.target.value })}><option value="">Category…</option>{live.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
        <select aria-label="Kind" value={f.kind} onChange={e => setF({ ...f, kind: e.target.value as 'physical' | 'online' })}><option value="physical">A place</option><option value="online">Online</option></select>
        <select aria-label="Price" value={f.price} onChange={e => setF({ ...f, price: e.target.value as 'free' | 'paid' | 'external' })}><option value="free">Free</option><option value="paid">Paid</option><option value="external">Priced by them</option></select>
      </div>
      <input className="mt" aria-label="Name" placeholder="Name" maxLength={120} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} />
      {f.kind === 'physical'
        ? <><input className="mt" aria-label="Full address" placeholder="Full address" maxLength={300} value={f.address} onChange={e => setF({ ...f, address: e.target.value })} />
          <div className="row mt"><input aria-label="Latitude" inputMode="decimal" placeholder="Map point: latitude (optional)" value={f.lat} onChange={e => setF({ ...f, lat: e.target.value })} />
            <input aria-label="Longitude" inputMode="decimal" placeholder="longitude" value={f.lng} onChange={e => setF({ ...f, lng: e.target.value })} /></div>
          {pointErr(f.lat, f.lng) ? <p className="small muted" role="alert">{pointErr(f.lat, f.lng)}</p> : null}</>
        : null}
      <input className="mt" aria-label="Link" placeholder={f.kind === 'online' ? 'Course link (https)' : 'Website (https, optional)'} maxLength={2000} value={f.url} onChange={e => setF({ ...f, url: e.target.value })} />
      <input className="mt" aria-label="Summary" placeholder="One line about it" maxLength={200} value={f.summary} onChange={e => setF({ ...f, summary: e.target.value })} />
      <input className="mt" aria-label="Only for PIN codes" placeholder="Only for these PIN codes (comma separated; empty = everywhere)" value={f.pins} onChange={e => setF({ ...f, pins: e.target.value })} />
      <input className="mt" aria-label="Business that runs it" placeholder="Business that runs it: its owner's @ID (optional; only that business may advertise it)" maxLength={60} value={f.business} onChange={e => setF({ ...f, business: e.target.value })} />
      <button className="btn sm prism mt" disabled={busy || !ready} onClick={add}>Add for checking</button>
    </Card>
  </div>;
}

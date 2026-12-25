/* R78 internships for verified winners (internships.py, features.internships OFF). Contact details: one person at a time, with a reason, audited. */
import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import { KIT } from '../App';
import { istToMs, msToIst } from '../schedules';
import { codeWord } from '../plainWords';

type Prog = { id: string; title: string; partner: string; about: string; seats: number | null; closesAt: number; open: boolean };
type Appl = { userId: string; status: string; at: number; profile?: { name?: string; location?: string; profession?: string; skills?: string[] } | null; certificate?: string | null };
const NEXT: Record<string, [string, string][]> = { applied: [['screening', 'Start reading'], ['declined', 'Decline']], screening: [['interview', 'Interview'], ['declined', 'Decline']], interview: [['selected', 'Select'], ['declined', 'Decline']], selected: [['completed', 'Completed, give certificate'], ['declined', 'Decline']] };
const when = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const EMPTY = { id: '', title: '', partner: '', about: '', seats: '', closes: '', open: false };

export function Internships() {
  const { Card, Pill } = KIT;
  const [items, setItems] = useState<Prog[] | null>(null); const [f, setF] = useState(EMPTY); const [pid, setPid] = useState<string | null>(null); const [apps, setApps] = useState<Appl[] | null>(null);
  const [note, setNote] = useState(''); const [contact, setContact] = useState<{ id: string; text: string } | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => api<{ items: Prog[] }>('/admin/internships').then(r => setItems(r.items)).catch(e => setMsg((e as Error).message)), []);
  useEffect(() => { void load(); }, [load]);
  const show = async (id: string) => { setPid(id); setApps(null); setContact(null); setApps((await api<{ items: Appl[] }>(`/admin/internships/${id}/applications`)).items); };
  const run = async (fn: () => Promise<unknown>, done = '') => { setBusy(true); setMsg(null); try { await fn(); if (done) setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const closesAt = istToMs(f.closes);
  const save = () => run(async () => { await api(`/admin/internships/${f.id}`, { method: 'PUT', body: { title: f.title.trim(), partner: f.partner.trim(), about: f.about, seats: f.seats ? Number(f.seats) : null, closesAt, open: f.open } }); setF(EMPTY); await load(); }, 'Saved successfully.');
  const step = (u: string, status: string) => run(async () => { await api(`/admin/internships/${pid}/applications/${u}`, { method: 'POST', body: { status, note: note.trim() } }); setNote(''); await show(pid!); }, 'Done. The person was told.');
  const read = (u: string) => run(async () => { const d = await api<{ phone?: string; email?: string; address?: string }>(`/admin/r78/details/${u}`, { method: 'POST', body: { reason: note.trim() } }); setNote(''); setContact({ id: u, text: [d.phone, d.email, d.address].filter(Boolean).join(' · ') || 'No contact details given' }); });
  const why = note.trim().length >= 5;
  return <>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Internships">{!items ? <p className="small">{msg ? '' : 'Loading…'}</p> : !items.length ? <p className="small">None yet.</p> : <div className="tablewrap"><table><thead><tr><th>Title</th><th>Partner</th><th>Apply by</th><th>Status</th><th /></tr></thead><tbody>{items.map(p => <tr key={p.id}><td>{p.title}</td><td>{p.partner}</td><td>{when(p.closesAt)}</td><td><Pill tone={p.open ? 'mint' : 'amber'}>{p.open ? 'Open' : 'Closed'}</Pill></td>
      <td className="row"><button className="btn sm ghost" disabled={busy} onClick={() => run(() => show(p.id))}>Applications</button><button className="btn sm ghost" onClick={() => setF({ id: p.id, title: p.title, partner: p.partner, about: p.about ?? '', seats: p.seats ? String(p.seats) : '', closes: msToIst(p.closesAt), open: p.open })}>Edit</button></td></tr>)}</tbody></table></div>}</Card>
    {pid ? <Card title={`Applications for ${items?.find(p => p.id === pid)?.title ?? pid}`}>
      <input aria-label="Note" maxLength={200} placeholder="Note or reason, at least 5 letters. It is kept in the audit log." value={note} onChange={e => setNote(e.target.value)} />
      {!apps ? <p className="small">{msg ? '' : 'Loading…'}</p> : !apps.length ? <p className="small">Nobody has applied yet.</p> : <div className="tablewrap"><table><thead><tr><th>Person</th><th>Status</th><th /></tr></thead><tbody>{apps.map(a => <tr key={a.userId}><td>{a.profile?.name ?? a.userId}<div className="muted small">{[a.profile?.location, a.profile?.profession, a.profile?.skills?.join(', ')].filter(Boolean).join(' · ')}</div>{contact?.id === a.userId ? <div className="small">{contact.text}</div> : null}</td>
        <td>{codeWord(a.status)}{a.certificate ? <div className="muted small">{a.certificate}</div> : null}</td><td className="row">{(NEXT[a.status] ?? []).map(([s, l]) => <button key={s} className="btn sm ghost" disabled={busy || !why} onClick={() => step(a.userId, s)}>{l}</button>)}{a.status !== 'withdrawn' ? <button className="btn sm ghost" disabled={busy || !why} onClick={() => read(a.userId)}>Contact details</button> : null}</td></tr>)}</tbody></table></div>}</Card> : null}
    <Card title={items?.some(p => p.id === f.id) ? 'Edit internship' : 'New internship'}><div className="fgrid">
      <label><small>Short id (a-z, 0-9, -)</small><input maxLength={40} value={f.id} onChange={e => setF({ ...f, id: e.target.value.toLowerCase() })} /></label>
      <label><small>Title</small><input maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /></label>
      <label><small>Partner company</small><input maxLength={120} value={f.partner} onChange={e => setF({ ...f, partner: e.target.value })} /></label>
      <label><small>Places (empty: no limit)</small><input type="number" min={1} max={1000} value={f.seats} onChange={e => setF({ ...f, seats: e.target.value })} /></label>
      <label><small>Apply by (India time)</small><input type="datetime-local" value={f.closes} onChange={e => setF({ ...f, closes: e.target.value })} /></label>
      <label><small>Applications</small><select value={f.open ? 'o' : 'c'} onChange={e => setF({ ...f, open: e.target.value === 'o' })}><option value="c">Closed</option><option value="o">Open</option></select></label></div>
      <label className="small">About<textarea rows={4} maxLength={4000} value={f.about} onChange={e => setF({ ...f, about: e.target.value })} /></label>
      <button className="btn sm mt" disabled={busy || !/^[a-z0-9-]{3,40}$/.test(f.id) || f.title.trim().length < 3 || f.partner.trim().length < 2 || !closesAt} onClick={save}>Save</button></Card></>;
}

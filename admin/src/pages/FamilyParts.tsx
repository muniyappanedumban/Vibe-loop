/* A family of people (backend/app/family_people.py): the rules for everybody, and how it stands for one person. Staff see counts and states, never who the others are or what is shared. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Rules = { can: string[]; shares: string[]; most: number; families: number; members: number; waiting: number; onHold: number };
type One = { inFamily: boolean; main: boolean; people: number; hold: boolean; why: string };
const NAME: Record<string, string> = { plan: 'Plan name and end', spending: "This month's total spending", bills: "This month's bills", photo: 'The photo they hung (Family frame)' };
const say = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function FamilyRules() {
  const { Card, ApiErr } = KIT; const r = useApi<Rules>('/admin/family'); const [pick, setPick] = useState<string[] | null>(null); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const d = r.data, now = pick ?? d?.shares ?? [];
  if (r.error?.startsWith('Requires permission')) return null;
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/family', { method: 'PUT', body: { shares: now, reason: why.trim() } }); setPick(null); setWhy(''); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg(say(e)); } finally { setBusy(false); } };
  return <Card title="Families">{r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : !d ? <p className="muted" role="status">Loading…</p> : <>
    <p className="note">Families: {d.families}. Members besides the main persons: {d.members}. Questions open: {d.waiting}. On hold: {d.onHold}. At most {d.most} people in one; change that under App settings.</p>
    <p className="small">What a member may choose to share. Everything starts switched off for each person, and chats are never on this list.</p>
    <div className="row" style={{ flexWrap: 'wrap' }}>{d.can.map(k => <label key={k}><input type="checkbox" checked={now.includes(k)} onChange={e => setPick(e.target.checked ? [...now, k] : now.filter(x => x !== k))} /> {NAME[k] ?? k}</label>)}</div>
    {pick ? <div className="row mt"><input className="grow" aria-label="Reason" placeholder="Reason" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy || why.trim().length < 5} onClick={save}>Save</button><button className="btn sm ghost" disabled={busy} onClick={() => setPick(null)}>Cancel</button></div> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</>}</Card>;
}

export function MemberFamily({ id }: { id: string }) {
  const { ApiErr, Pill } = KIT; const path = `/admin/users/${encodeURIComponent(id)}/family`; const r = useApi<One>(path); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const d = r.data;
  if (r.error?.startsWith('Requires permission')) return null; if (d && !d.inFamily) return null;
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(''); try { await f(); setWhy(''); setMsg(done); r.reload(); } catch (e) { setMsg(say(e)); } finally { setBusy(false); } }; const no = busy || why.trim().length < 5;
  return <><h6 className="dsec">Family</h6>{r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : !d ? <p className="loading">Loading…</p> : <>
    <p className="small">{d.main ? 'Main person' : 'Member'} of a family of {d.people} {d.hold ? <Pill tone="amber">On hold</Pill> : null} {d.why}</p>
    <div className="row"><input className="grow" aria-label="Reason" placeholder="Reason" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm" disabled={no} onClick={() => run(() => api(path, { method: 'PUT', body: { hold: !d.hold, reason: why.trim() } }), d.hold ? 'Open again' : 'On hold')}>{d.hold ? 'Open it again' : 'Put on hold'}</button>
      {d.main ? null : <button className="btn sm danger" disabled={no} onClick={() => run(() => api(`${path}?reason=${encodeURIComponent(why.trim())}`, { method: 'DELETE' }), 'Taken out')}>Take out</button>}</div></>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</>;
}

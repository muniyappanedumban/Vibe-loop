/* Colleges and training places that ask for an account (backend/app/institutions.py; switch institutions, OFF). A yes puts the place on the list of colleges above; a no to one that runs stops it. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { ask } from '../Ask';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Row = { id: string; name: string; kindName: string; city: string; state_name: string; state: string; domain: string; proof: string; asker: string | null; why: string | null; admins: number; at: number };
const SHOW: [string, string][] = [['asked', 'Asked for it'], ['yes', 'Open'], ['no', 'Not accepted'], ['stopped', 'Stopped']];
export function InstitutionsCard({ changed }: { changed: () => void }) {
  const { Card } = KIT; const first = useUrgentFirst('colleges'); const [state, setState] = useState('asked'), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); const r = useApi<{ items: Row[] }>(`/admin/institutions?state=${state}`);
  const write = !!useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms.includes('content.write');
  const decide = async (x: Row, yes: boolean) => { const reason = (await ask(yes ? `How did you check ${x.name}? (kept in the audit log)` : 'Why not? They read this.'))?.trim(); if (!reason || reason.length < 3) return; setBusy(true);
    try { await api(`/admin/institutions/${x.id}/decide`, { method: 'POST', body: { yes, reason: reason.slice(0, 300) } }); setMsg(yes ? `${x.name} is open` : 'Answered'); r.reload(); changed(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Colleges and training places that ask" extra={<select aria-label="Which places" value={state} onChange={e => setState(e.target.value)}>{SHOW.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>}>
    <p className="muted small">People can ask while the switches “College groups” and “Colleges and training places” are on. Check that the place is real and that the person may speak for it.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nothing here.</p> : first(r.data.items, x => x.state === 'asked' && x.id).map(x => <div key={x.id} className="mt"><b>{x.name}</b> <span className="muted small">{x.kindName} · {x.city}, {x.state_name}{x.domain ? ` · ${x.domain}` : ''}{x.asker ? ` · asked by ${x.asker}` : ''}{x.state === 'yes' ? ` · ${x.admins} who run it` : ''}</span>{x.state === 'asked' ? <WorkLine q="colleges" id={x.id} at={x.at} label={x.name} /> : null}
      {x.proof ? <p className="small">{x.proof}</p> : null}{x.why ? <p className="small muted">Answer: {x.why}</p> : null}
      {write ? <div className="row">{x.state === 'asked' || x.state === 'stopped' ? <button className="btn sm prism" disabled={busy} onClick={() => decide(x, true)}>{x.state === 'asked' ? 'Yes' : 'Open again'}</button> : null}{x.state === 'asked' || x.state === 'yes' ? <button className="btn sm ghost" disabled={busy} onClick={() => decide(x, false)}>{x.state === 'asked' ? 'No' : 'Stop'}</button> : null}</div> : null}</div>)}</Card>;
}

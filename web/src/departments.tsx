/* Team departments (PUT /org/departments): the owner and admins keep the list and say who belongs where. */
import { useState } from 'react';
import { api } from './api';
import { FormError, useAction } from './ui';
import { withDepartment } from './leadInbox';
import { usePortal } from './portal';
import { mayChange } from './portalModel';
import { ask } from './ask';

export function Departments({ list, done }: { list: string[]; done: () => void }) {
  const [name, setName] = useState(''); const a = useAction(); const next = withDepartment(list, name);
  const save = (departments: string[]) => a.run(async () => { await api('/org/departments', { method: 'PUT', body: { departments } }); setName(''); done(); });
  return <form className="card" onSubmit={e => { e.preventDefault(); if (next) save(next); }}><h2>Departments</h2>
    {list.length ? <ul>{list.map(d => <li key={d}>{d} <button type="button" className="btn btn--link" disabled={a.busy} aria-label={`Remove ${d}`} onClick={async () => { if (await ask(`Remove ${d}? Its people stay in the team, without a department.`, 'Remove')) save(list.filter(x => x !== d)); }}>Remove</button></li>)}</ul> : null}
    <div className="row" style={{ flexWrap: 'nowrap' }}><input style={{ maxWidth: 320 }} aria-label="New department" placeholder="For example Sales" value={name} maxLength={60} onChange={e => setName(e.target.value)} /><button className="btn" disabled={a.busy || !next}>Add</button></div>
    <FormError err={a.err} /></form>;
}

export function MemberDepartment({ mine, m, list, done }: { mine: string; m: { userId: string; role: string; name: string | null; handle: string | null; department: string | null }; list: string[]; done: () => void }) {
  const a = useAction(); const on = usePortal('teamRoles');
  if (!on || !list.length || !mayChange(mine, m.role)) return <>{m.department ?? '—'}</>;
  return <><select aria-label={`Department of ${m.name ?? m.handle ?? 'this person'}`} value={m.department ?? ''} disabled={a.busy} onChange={e => { const department = e.target.value; a.run(async () => { await api(`/org/members/${m.userId}`, { method: 'PUT', body: { department } }); done(); }); }}>
    <option value="">None</option>{list.map(d => <option key={d}>{d}</option>)}</select><FormError err={a.err} /></>;
}

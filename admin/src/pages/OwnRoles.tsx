/* Own staff roles (EM-19-020/021): the owner names a role, picks what it may do, and gives it to a person. Others see the list only.
   GET /admin/custom-roles, /admin/permission-groups (roles.read); PUT/DELETE /admin/custom-roles/{name}, POST /admin/users/{id}/custom-role (owner, confirmed, kept in the history). */
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Role = { label: string; groups: string[]; perms: string[]; holders: string[]; handles?: Record<string, string> };
type Edit = { name: string; isNew: boolean; label: string; groups: string[]; perms: string[] };
type Hit = { id: string; handle: string; name: string; role: string };
const word = (s: string) => s.replace(/_/g, ' ');
const flip = (l: string[], x: string) => l.includes(x) ? l.filter(y => y !== x) : [...l, x];

export function OwnRoles() {
  const { Card, Gate, Pill } = KIT;
  const r = useApi<{ roles: Record<string, Role> }>('/admin/custom-roles'); const g = useApi<{ groups: Record<string, string[]> }>('/admin/permission-groups');
  const m = useApi<{ permissions: string[]; editable: boolean }>('/admin/roles');
  const [edit, setEdit] = useState<Edit | null>(null); const [give, setGive] = useState<string | null>(null); const [q, setQ] = useState(''); const [hits, setHits] = useState<Hit[] | null>(null);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); after?.(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const find = () => go(async () => { const x = await api<Hit[]>(`/admin/users?q=${encodeURIComponent(q.trim())}&limit=20`); setHits(x.filter(h => h.role !== 'owner')); }, '');
  return <Gate rs={[r, g, m]}>{() => { const own = m.data!.editable; const roles = Object.entries(r.data!.roles); const inGroups = new Set(edit?.groups.flatMap(x => g.data!.groups[x] ?? []) ?? []);
    return <Card title="Own roles" extra={own ? <button className="btn sm" onClick={() => { setMsg(''); setEdit({ name: '', isNew: true, label: '', groups: [], perms: [] }); }}>New role</button> : <span className="muted small">Only the owner edits</span>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {roles.length ? <table><thead><tr><th>Role</th><th>May do</th><th>People</th><th /></tr></thead><tbody>{roles.map(([n, x]) => <tr key={n}>
        <td><b>{x.label}</b><br /><small className="muted">{n}</small></td><td className="small">{x.perms.join(', ')}</td><td className="small">{x.holders.map(h => x.handles?.[h] ?? h).join(', ') || 'Nobody'}</td>
        <td className="r">{own ? <div className="row end"><button className="btn sm ghost" onClick={() => { setGive(n); setHits(null); setQ(''); setMsg(''); }}>Give</button>
          <button className="btn sm ghost" onClick={() => { setMsg(''); setEdit({ name: n, isNew: false, label: x.label, groups: x.groups, perms: x.perms.filter(p => !x.groups.some(y => g.data!.groups[y]?.includes(p))) }); }}>Edit</button>
          <button className="btn sm danger" disabled={busy || x.holders.length > 0} title={x.holders.length ? 'First give these people another role' : undefined} onClick={async () => await sure(`Delete the role ${x.label}?`) && go(() => api(`/admin/custom-roles/${n}`, { method: 'DELETE' }), 'Role deleted', r.reload)}>Delete</button></div> : null}</td></tr>)}</tbody></table>
        : <p className="muted">No own roles yet.</p>}
      {edit ? <div className="grid mt" style={{ gap: 10 }}>
        <div className="row"><label className="small">Name people see <input value={edit.label} maxLength={60} onChange={e => setEdit({ ...edit, label: e.target.value })} /></label>
          {edit.isNew ? <label className="small">Short name (small letters, digits, _) <input value={edit.name} maxLength={31} onChange={e => setEdit({ ...edit, name: e.target.value })} /></label> : null}</div>
        <fieldset><legend>Groups</legend>{Object.entries(g.data!.groups).map(([k, p]) => <label key={k} className="small" title={p.join(', ')} style={{ marginRight: 12, display: 'inline-block', whiteSpace: 'nowrap' }}><input type="checkbox" checked={edit.groups.includes(k)} onChange={() => setEdit({ ...edit, groups: flip(edit.groups, k) })} /> {word(k)}</label>)}</fieldset>
        <fieldset><legend>Single permissions</legend>{m.data!.permissions.map(p => <label key={p} className="small" style={{ marginRight: 12, display: 'inline-block', whiteSpace: 'nowrap' }}><input type="checkbox" disabled={inGroups.has(p)} checked={inGroups.has(p) || edit.perms.includes(p)} onChange={() => setEdit({ ...edit, perms: flip(edit.perms, p) })} /> {p}</label>)}</fieldset>
        <div className="row"><button className="btn sm" disabled={busy || edit.label.trim().length < 2 || !/^[a-z][a-z0-9_]{2,30}$/.test(edit.name) || (!edit.groups.length && !edit.perms.length) || (edit.isNew && edit.name in r.data!.roles)}
          onClick={() => go(() => api(`/admin/custom-roles/${edit.name}`, { method: 'PUT', body: { label: edit.label.trim(), groups: edit.groups, perms: edit.perms } }), 'Saved successfully.', () => { setEdit(null); r.reload(); })}>Save role</button>
          <button className="btn sm ghost" onClick={() => setEdit(null)}>Cancel</button></div></div> : null}
      {give ? <div className="grid mt" style={{ gap: 8 }}><b>Give “{r.data!.roles[give]?.label}” to</b>
        <div className="row"><input aria-label="Search people" placeholder="Name, handle or email" value={q} onChange={e => setQ(e.target.value)} /><button className="btn sm" disabled={busy || !q.trim()} onClick={find}>Search</button><button className="btn sm ghost" onClick={() => setGive(null)}>Close</button></div>
        {hits ? hits.length ? <ul>{hits.map(h => <li key={h.id}>{h.name} · {h.handle} <Pill tone="gray">{word(h.role)}</Pill> <button className="btn sm ghost" disabled={busy} onClick={async () => await sure(`Give ${h.handle} this role? It replaces “${word(h.role)}”.`) && go(() => api(`/admin/users/${encodeURIComponent(h.id)}/custom-role`, { method: 'POST', body: { name: give } }), `${h.handle} has the role`, () => { setGive(null); r.reload(); })}>Give</button></li>)}</ul> : <p className="muted small">Nobody found.</p> : null}</div> : null}
      <p className="note">To take an own role away, choose another role for the person on the Users page.</p>
    </Card>; }}</Gate>;
}

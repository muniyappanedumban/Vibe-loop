/* One picker for a group of people: the kind, then the group from the server's own list, or its name where the server has no list (people_groups.py).
   Whoever may not read the list, or while it can't be loaded, types the code as before. */
import { useState } from 'react';
import { useApi } from '../api';
import { canAll, groupWords, join, onlyAll, split, type Kind } from '../groupPick';

const useKinds = () => useApi<{ items: Kind[] }>('/admin/people-groups');
/** Saved groups in words, with their names, for a list. Asks nothing while the list has no groups. */
export function useGroupWords(saved: string[]) {
  const keys = [...new Set(saved)].filter(x => x.includes(':')).sort().slice(0, 60);
  const d = useApi<{ items: Kind[]; names?: Record<string, string> }>(saved.length ? `/admin/people-groups?keys=${encodeURIComponent(keys.join(','))}` : null).data;
  return (v: string) => groupWords(v, d?.items ?? [], d?.names);
}

export function GroupPick({ value, set, plain }: { value: string; set: (v: string) => void; plain?: boolean }) {
  const kinds = useKinds(), [vk, id] = split(value), [picked, setPicked] = useState(vk), [q, setQ] = useState('');
  const kind = vk || picked, k = kinds.data?.items.find(x => x.kind === kind);
  const list = useApi<{ items: { id: string; name: string }[] }>(k?.choices ? `/admin/people-groups/${kind}?q=${encodeURIComponent(kind === 'list' ? '' : q)}` : null);
  if (kinds.error) return <input aria-label="Group code" placeholder="Group code" value={value} onChange={e => set(e.target.value)} />;
  const items = list.data?.items ?? [], put = (x: string) => set(join(kind, x, plain));
  return <>
    <select aria-label="Kind of group" value={kind} disabled={!kinds.data} onChange={e => { const n = e.target.value; setPicked(n); setQ(''); set(onlyAll(n) ? join(n, '*') : ''); }}>
      <option value="">{kinds.data ? 'Choose a kind of group' : 'Loading…'}</option>{(kinds.data?.items ?? []).map(x => <option key={x.kind} value={x.kind}>{x.name}</option>)}</select>
    {!k || onlyAll(kind) ? null : k.choices && kind !== 'list' ? <>
      <input aria-label="Find a group" placeholder="Find by name" maxLength={60} value={q} onChange={e => setQ(e.target.value)} />
      <select aria-label="Group" value={id} onChange={e => put(e.target.value)}><option value="">{list.error ? 'The list didn’t load' : !list.data ? 'Loading…' : items.length ? 'Choose a group' : 'No group found'}</option><option value="*">All of them</option>
        {id && id !== '*' && !items.some(x => x.id === id) ? <option value={id}>{id}</option> : null}{items.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
    </> : <><datalist id="team-groups">{items.map(x => <option key={x.id} value={x.id} />)}</datalist><input aria-label="Group name or ID" list={kind === 'list' ? 'team-groups' : undefined} placeholder={kind === 'list' ? 'Name of the group' : 'Its ID'} disabled={id === '*'} value={id === '*' ? '' : id} onChange={e => put(e.target.value)} />
      {canAll(kind) ? <label className="small"><input type="checkbox" checked={id === '*'} onChange={e => put(e.target.checked ? '*' : '')} /> All of them</label> : null}</>}
  </>;
}

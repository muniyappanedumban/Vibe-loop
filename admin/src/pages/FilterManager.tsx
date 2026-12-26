/* Filter manager: the one place for every filter (backend/app/filter_catalog.py). On top the new list of 26 Dec (NewFilters.tsx). Under it the old list it takes the
   place of (features.filterCatalog), for people whose switch or app still shows that one: on/off, premium, order, categories. Magic filters switched here are the
   same switch as /admin/magic/filters. Every save is kept in the history by the server. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, useSettingsChanged } from '../api';
import { SwitchHere } from '../TurnOn';
import { KIT } from '../App';
import { NewFilters, type Cat, type Look, type LookPatch } from './NewFilters';
import { SavedFilterBar } from './SavedFilterBar';

type Item = { id: string; name: string; cat: string; source: 'vibe' | 'lens' | 'magic'; kind: string; on: boolean; premium: boolean; order: number; catOn: boolean };
type Data = { items: Item[]; cats: Cat[]; looks?: Look[]; lookCats?: Cat[] };
type Patch = { items?: Record<string, { on?: boolean; premium?: boolean; order?: number }>; cats?: Record<string, boolean> };

export function FilterManager() {
  const { Card, Toggle } = KIT;
  const [data, setData] = useState<Data | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [q, setQ] = useState(''); const [kind, setKind] = useState('all');
  const load = useCallback(async () => { try { setData(await api<Data>('/admin/filters')); setErr(null); } catch (e) { setErr((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]); useSettingsChanged(load);
  const put = async (p: Patch | LookPatch) => { setData(await api<Data>('/admin/filters', { method: 'PUT', body: p })); setErr(null); };
  const save = async (p: Patch | LookPatch) => {
    setBusy(true);
    try { await put(p); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const shown = useMemo(() => (data?.items ?? []).filter(x => (kind === 'all' || x.kind === kind || x.kind === 'both') && (!q || `${x.name} ${x.cat} ${x.id}`.toLowerCase().includes(q.toLowerCase()))), [data, q, kind]);
  const move = (i: number, d: -1 | 1) => {
    const a = shown[i], b = shown[i + d]; if (!a || !b) return;
    save({ items: { [a.id]: { order: b.order }, [b.id]: { order: a.order === b.order ? a.order + d : a.order } } });
  };
  return <div>
    <h2>Filter manager</h2>
    <p style={{ opacity: 0.75 }}>Every filter of the camera, Create, Studio, the photo editor and Hush in one place.</p>
    {err ? <p role="alert" style={{ color: '#c0392b' }}>{err}</p> : null}
    {data?.looks ? <NewFilters looks={data.looks} cats={data.lookCats ?? []} busy={busy} save={save} put={put} /> : null}
    <h3>The old list</h3>
    <p style={{ opacity: 0.75 }}>People see it only while New filters is off for them, or in an app from before it. Old posts keep a matching look.</p> <SwitchHere k={'filterCatalog'} />
    <Card title="Categories">
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
        {(data?.cats ?? []).map(c => <label key={c.name} style={{ display: 'flex', gap: 6, alignItems: 'center' }}><Toggle on={c.on} disabled={busy} label={`Category ${c.name}`} onClick={() => save({ cats: { [c.name]: !c.on } })} />{c.name}</label>)}
      </div>
    </Card>
    <Card title={`Filters (${shown.length})`}>
      <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
        <input aria-label="Search filters" placeholder="Search name, category or id" value={q} onChange={e => setQ(e.target.value)} />
        <select aria-label="Kind" value={kind} onChange={e => setKind(e.target.value)}><option value="all">All</option><option value="photo">Photo</option><option value="video">Video</option></select>
      </div>
      <SavedFilterBar table="photo-filters" f={{ kind: [kind, setKind, 'all'], q: [q, setQ] }} />
      <table><thead><tr><th>Order</th><th>Name</th><th>Category</th><th>Kind</th><th>From</th><th>On</th><th>Premium</th><th /></tr></thead>
        <tbody>{shown.map((x, i) => <tr key={x.id} style={{ opacity: x.catOn ? 1 : 0.5 }}>
          <td>{x.order}</td><td>{x.name} <code style={{ opacity: 0.6 }}>{x.id}</code></td><td>{x.cat}</td><td>{x.kind}</td><td>{x.source}</td>
          <td><Toggle on={x.on} disabled={busy} label={`${x.name} on`} onClick={() => save({ items: { [x.id]: { on: !x.on } } })} /></td>
          <td><Toggle on={x.premium} disabled={busy || x.source === 'magic'} label={`${x.name} premium`} onClick={() => save({ items: { [x.id]: { premium: !x.premium } } })} /></td>
          <td><button className="btn sm ghost" disabled={busy || i === 0} aria-label={`Move ${x.name} up`} onClick={() => move(i, -1)}>↑</button> <button className="btn sm ghost" disabled={busy || i === shown.length - 1} aria-label={`Move ${x.name} down`} onClick={() => move(i, 1)}>↓</button></td>
        </tr>)}</tbody></table>
    </Card>
  </div>;
}

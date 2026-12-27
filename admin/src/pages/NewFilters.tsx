/* The new filter list of 26 Dec (backend/app/filter_catalog.py, features.trueFilters and artFilters, OFF), shown on top of the Filter manager: 66 colour looks and
   44 photo filters in one table. Each has a swatch, on/off, premium, order, the strength it starts with and, for a photo filter, its own control; groups go on or off
   too, each with its words and counts (27 Dec). The Frames group is in no list since 27 Dec; old posts still show theirs. */
import { useEffect, useState } from 'react';
import { SwitchHere } from '../TurnOn';
import { KIT } from '../App';
import { BulkPanel } from './BulkPanel';
import { SavedFilterBar } from './SavedFilterBar';
import { groupNotes, swatchStyle } from '../looksTable';

export type Look = { id: string; name: string; cat: string; source: 'look' | 'art'; kind: string; css?: string; wash?: string; on: boolean; premium: boolean; order: number; catOn: boolean; amt: number; v?: number; does?: string; own?: { label: string; min: number; max: number; step: number } };
export type Cat = { name: string; on: boolean };
export type LookPatch = { items?: Record<string, { on?: boolean; premium?: boolean; order?: number; amt?: number; v?: number }>; lookCats?: Record<string, boolean> };

/** The rows in their new places: the same order numbers, given out again, each larger than the one before. */
export function placed(rows: { id: string; order: number }[], from: number, d: -1 | 1): Record<string, { order: number }> {
  const ids = rows.map(x => x.id); const [m] = ids.splice(from, 1); ids.splice(from + d, 0, m); let last = -1;
  return Object.fromEntries(ids.map((id, i) => { last = Math.max(last + 1, rows[i].order); return [id, { order: last }]; }));
}
function Num({ label, value, min, max, step, busy, onSave }: { label: string; value: number; min: number; max: number; step: number; busy: boolean; onSave: (n: number) => void }) {
  const [t, setT] = useState(String(value)); useEffect(() => setT(String(value)), [value]);
  const put = () => { const n = Number(t); if (!t.trim() || !Number.isFinite(n)) return setT(String(value)); const v = Math.min(max, Math.max(min, n)); setT(String(v)); if (v !== value) onSave(v); };
  return <input type="number" aria-label={label} value={t} min={min} max={max} step={step} disabled={busy} style={{ width: 76 }} onChange={e => setT(e.target.value)} onBlur={put} onKeyDown={e => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); }} />;
}
export function NewFilters({ looks, cats, busy, save, put }: { looks: Look[]; cats: Cat[]; busy: boolean; save: (p: LookPatch) => void; /** the same, but a refusal comes back to who asked */ put: (p: LookPatch) => Promise<void> }) {
  const { Card, Toggle } = KIT; const [cat, setCat] = useState('all'); const [q, setQ] = useState('');
  const rows = looks.filter(x => (cat === 'all' || x.cat === cat) && (!q || `${x.name} ${x.cat} ${x.id}`.toLowerCase().includes(q.toLowerCase()))); const on = looks.filter(x => x.on && x.catOn).length;
  const [many, setMany] = useState<boolean | null>(null);      // UX 50: the list first
  const all = (v: boolean) => async (ids: string[]) => { await put({ items: Object.fromEntries(ids.map(id => [id, { on: v }])) }); return { done: ids }; };
  return <Card title={`New filters: ${on} of ${looks.length} on`}>
    <p style={{ opacity: 0.75 }}>Colour looks lie over a photo or video. Photo filters make a new photo on the phone. How strong they may all be, the grain, the dark edges and the swipe are in User app settings, under Filters.</p>
    <SwitchHere k={'trueFilters'} /> <SwitchHere k={'artFilters'} />
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 8, margin: '10px 0' }}>{groupNotes(looks, cats).map(c => <label key={c.name} style={{ display: 'flex', gap: 8, alignItems: 'flex-start', opacity: c.on ? 1 : 0.6 }}><Toggle on={c.on} disabled={busy} label={`Group ${c.name}`} onClick={() => save({ lookCats: { [c.name]: !c.on } })} /><span><b>{c.name}</b> <small style={{ opacity: 0.7 }}>{c.onCount} of {c.count} on</small>{c.words ? <><br /><small style={{ opacity: 0.75 }}>{c.words}</small></> : null}</span></label>)}</div>
    <p style={{ opacity: 0.6, fontSize: 13, margin: '0 0 8px' }}>The Frames group was taken out of every list on 27 Dec; posts made with a frame still show it.</p>
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
      <input aria-label="Search new filters" placeholder="Search name, group or id" value={q} onChange={e => setQ(e.target.value)} />
      <select aria-label="Group" value={cat} onChange={e => setCat(e.target.value)}><option value="all">All groups</option>{cats.map(c => <option key={c.name}>{c.name}</option>)}</select>
      <button disabled={busy || !rows.length} onClick={() => setMany(true)}>Turn these {rows.length} on</button><button disabled={busy || !rows.length} onClick={() => setMany(false)}>Turn these {rows.length} off</button></div>
    {many === null ? null : <BulkPanel verb={many ? 'Turn on:' : 'Turn off:'} rows={rows.map(x => ({ id: x.id, label: x.name, note: x.cat, no: x.on === many ? (many ? 'on already' : 'off already') : null }))} send={all(many)} onClose={() => setMany(null)} />}
    <SavedFilterBar table="new-filters" f={{ cat: [cat, setCat, 'all'], q: [q, setQ] }} />
    {rows.length ? <table data-sort="off"><thead><tr><th>Look</th><th>Name</th><th>Group</th><th>For</th><th>On</th><th>Premium</th><th>Starts at (%)</th><th>Own control</th><th>Order</th></tr></thead>
      <tbody>{rows.map((x, i) => <tr key={x.id} style={{ opacity: x.catOn ? 1 : 0.5 }}>
        <td>{x.source === 'look' ? (() => { const w = swatchStyle(x.css ?? 'none', x.wash ?? ''); return <span role="img" aria-label={`${x.name} sample`} style={w.base}>{w.over ? <span style={w.over} /> : null}</span>; })() : <span aria-label="Photo filter" title={x.does} style={{ opacity: 0.6 }}>✦</span>}</td>
        <td title={x.does}>{x.name}</td><td>{x.cat}</td><td>{x.kind === 'both' ? 'Photo and video' : 'Photo'}</td>
        <td><Toggle on={x.on} disabled={busy} label={`${x.name} on`} onClick={() => save({ items: { [x.id]: { on: !x.on } } })} /></td>
        <td><Toggle on={x.premium} disabled={busy} label={`${x.name} premium`} onClick={() => save({ items: { [x.id]: { premium: !x.premium } } })} /></td>
        <td><Num label={`${x.name} strength`} value={Math.round(x.amt * 100)} min={20} max={100} step={5} busy={busy} onSave={n => save({ items: { [x.id]: { amt: n / 100 } } })} /></td>
        <td>{x.own && x.v !== undefined ? <label>{x.own.label} <Num label={`${x.name} ${x.own.label}`} value={x.v} min={x.own.min} max={x.own.max} step={x.own.step} busy={busy} onSave={n => save({ items: { [x.id]: { v: n } } })} /></label> : null}</td>
        <td><button disabled={busy || i === 0} aria-label={`Move ${x.name} up`} onClick={() => save({ items: placed(rows, i, -1) })}>↑</button> <button disabled={busy || i === rows.length - 1} aria-label={`Move ${x.name} down`} onClick={() => save({ items: placed(rows, i, 1) })}>↓</button></td>
      </tr>)}</tbody></table> : <p>No filter with that name.</p>}
  </Card>;
}

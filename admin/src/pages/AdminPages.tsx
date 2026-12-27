/* Which pages the admin panel lists (owner 16 Dec: keep it simple). Server: GET/PUT /admin/hidden-pages (backend main_switches.py), which also keeps the
   list of pages that always stay. Hidden = not in the menu or the search, for all staff; roles still decide who may do what. */
import { noted } from '../noted';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

import { applyMenu, builtName } from '../adminSections';

type Menu = { names: Record<string, string>; after: Record<string, string> };
type List = { hidden: string[]; always: string[] } & Menu;
export const HIDDEN_CHANGED = 'vl-admin-pages';
/** The hidden pages. With `pages`, the names and places staff chose go onto that list first (the panel's frame does this once for all). */
export function useHiddenPages(pages?: readonly (readonly [string, string])[]): string[] {
  const q = useApi<List>('/admin/hidden-pages'); const { reload } = q;
  useEffect(() => { addEventListener(HIDDEN_CHANGED, reload); return () => removeEventListener(HIDDEN_CHANGED, reload); }, [reload]);
  if (pages) applyMenu(pages, q.data);
  return q.data?.hidden ?? [];
}

export function AdminPages({ pages }: { pages: [string, string][] }) {
  const { Card, Toggle, Pill } = KIT; const q = useApi<List>('/admin/hidden-pages'); const d = q.data;
  const [off, setOff] = useState<string[]>([]); const [find, setFind] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (d) setOff(d.hidden); }, [d]);
  if (!d) return <Card title="Admin panel pages"><p className="muted">{q.error ?? 'Loading…'}</p></Card>;
  const name = (k: string) => pages.find(p => p[0] === k)?.[1] ?? k;
  const went = off.filter(k => !d.hidden.includes(k)), back = d.hidden.filter(k => !off.includes(k)); const dirty = went.length + back.length > 0;
  const save = async () => {
    const r = await noted(`${[went.length ? `Hide: ${went.map(name).join(', ')}` : '', back.length ? `Show again: ${back.map(name).join(', ')}` : ''].filter(Boolean).join('. ')}.\nWhy? (5 characters or more; kept in the activity record)`);
    const reason = (r ?? '').trim(); if (reason.length < 5) { setMsg('Nothing was changed: a reason of 5 characters or more is needed.'); return; }
    setBusy(true);
    try { await api('/admin/hidden-pages', { method: 'PUT', body: { hidden: off, was: d.hidden, reason } }); setMsg('Saved successfully.'); dispatchEvent(new Event(HIDDEN_CHANGED)); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); q.reload(); }
  };
  const list = pages.filter(([k, t]) => (k + ' ' + t).toLowerCase().includes(find.trim().toLowerCase()));
  return <Card title={`Admin panel pages · ${d.hidden.length} hidden`}>
    <p className="muted">Switch off a page you don’t use: it leaves the menu and the search for all staff. Its work goes on, and nothing is deleted. Safety, money, privacy and switch pages always stay.</p>
    {msg ? <p className="muted" role="status">{msg}</p> : null}
    <input aria-label="Find an admin page" placeholder="Find a page" value={find} onChange={e => setFind(e.target.value)} />
    <div className="sgrid mt">{list.map(([k, t]) => <div key={k} className={'stile' + (off.includes(k) ? ' off' : '')}><div className="grow"><b>{t}</b></div>
      {d.always.includes(k) ? <Pill tone="gray">always on</Pill> : <Toggle label={t} disabled={busy} on={!off.includes(k)} onClick={() => setOff(o => o.includes(k) ? o.filter(x => x !== k) : [...o, k])} />}</div>)}</div>
    <div className="row mt" style={{ gap: 8 }}><button className="btn" disabled={busy || !dirty} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      <button className="btn ghost" disabled={busy || !dirty} onClick={() => { setOff(d.hidden); setMsg(null); }}>Undo changes</button></div>
    <MenuEdit d={d} pages={pages} />
  </Card>;
}

/** Another name for a page, or another place in the menu: right after a page that stays where it is. */
function MenuEdit({ d, pages }: { d: List; pages: [string, string][] }) {
  const was: Menu = { names: d.names ?? {}, after: d.after ?? {} }; const [m, setM] = useState<Menu>(was), [k, setK] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const own = (x: string) => builtName(x) ?? pages.find(p => p[0] === x)?.[1] ?? x, free = pages.filter(([x]) => !d.always.includes(x)), dirty = JSON.stringify(m) !== JSON.stringify(was), changed = [...new Set([...Object.keys(m.names), ...Object.keys(m.after)])];
  const put = (part: keyof Menu, key: string, v: string) => setM(o => { const { [key]: _, ...rest } = o[part]; void _; return { ...o, [part]: v ? { ...rest, [key]: v } : rest }; });
  const save = async () => {
    const reason = (await noted('Change names or places in the menu for all staff.\nWhy? (5 characters or more; kept in the activity record)') ?? '').trim(); if (reason.length < 5) { setMsg('Nothing was changed: a reason of 5 characters or more is needed.'); return; }
    setBusy(true); try { setM(await api<Menu>('/admin/menu', { method: 'PUT', body: { ...m, was, reason } })); setMsg('Saved successfully.'); dispatchEvent(new Event(HIDDEN_CHANGED)); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); }
  };
  return <div className="mt"><h4>Name and place in the menu</h4><p className="muted small">Safety, money, privacy and switch pages keep theirs. Rights stay with the page.</p>
    <select aria-label="Page to change" value={k} onChange={e => setK(e.target.value)}><option value="">Choose a page…</option>{free.map(([x]) => <option key={x} value={x}>{own(x)}</option>)}</select>
    {[...new Set([...(k ? [k] : []), ...changed])].map(x => <div key={x} className="row wrap mt" role="group" aria-label={own(x)}><b className="grow">{own(x)}</b>
      <label className="small">Name <input maxLength={40} value={m.names[x] ?? ''} placeholder={own(x)} onChange={e => put('names', x, e.target.value)} /></label>
      <label className="small">Stands after <select value={m.after[x] ?? ''} onChange={e => put('after', x, e.target.value)}><option value="">Its own place</option>{pages.filter(([y]) => y !== x && !m.after[y] && !Object.entries(m.after).some(([z, v]) => v === x && z === y)).map(([y]) => <option key={y} value={y}>{own(y)}</option>)}</select></label>
      {m.names[x] || m.after[x] ? <button className="btn sm ghost" onClick={() => { put('names', x, ''); put('after', x, ''); }}>As built</button> : null}</div>)}
    <div className="row mt"><button className="btn sm" disabled={busy || !dirty} onClick={() => void save()}>{busy ? 'Saving…' : 'Save the menu'}</button>{dirty ? <button className="btn sm ghost" disabled={busy} onClick={() => { setM(was); setMsg(''); }}>Undo changes</button> : null}</div>
    {msg ? <p className="small" role="status">{msg}</p> : null}</div>;
}

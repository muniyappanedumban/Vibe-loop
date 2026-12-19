/* Which pages the admin panel lists (owner 16 Dec: keep it simple). Server: GET/PUT /admin/hidden-pages (backend main_switches.py), which also keeps the
   list of pages that always stay. Hidden = not in the menu or the search, for all staff; roles still decide who may do what. */
import { noted } from '../noted';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type List = { hidden: string[]; always: string[] };
export const HIDDEN_CHANGED = 'vl-admin-pages';
export function useHiddenPages(): string[] {
  const q = useApi<List>('/admin/hidden-pages'); const { reload } = q;
  useEffect(() => { addEventListener(HIDDEN_CHANGED, reload); return () => removeEventListener(HIDDEN_CHANGED, reload); }, [reload]);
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
  </Card>;
}

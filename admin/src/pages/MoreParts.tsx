// Admin for vl8's preview parts (server more_parts.py, all OFF): the Lift driver-queue places, and staff marking a helper's skills as seen.
// The switches themselves are on the Features page; the numbers are in the shop settings.
import { noted } from '../noted';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type Place = { id?: string; name: string; state: string };
export const placesOf = (s: string): Place[] => s.split('\n').map(x => x.split('|').map(y => y.trim())).filter(x => x[0] && x[0].length >= 3).map(([name, state = '', id]) => ({ name: name.slice(0, 80), state: state.toUpperCase().slice(0, 2), ...(id ? { id } : {}) }));

async function why(what: string): Promise<string | null> {
  const r = await noted(`${what}\nWhy? (3 characters or more; kept in the activity record)`); return r && r.trim().length >= 3 ? r.trim() : null;
}

export function LiftQueuePlaces() {
  const { Card } = KIT; const q = useApi<{ items: Place[] }>('/admin/lift/queues');
  const [text, setText] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setText(q.data.items.map(p => `${p.name} | ${p.state} | ${p.id}`).join('\n')); }, [q.data]);
  if (q.error) return <Card title="Lift driver queues"><Off r={q} /></Card>;
  if (!q.data) return <Card title="Lift driver queues"><p className="muted">Loading…</p></Card>;
  const items = placesOf(text); const bad = items.some(p => !/^[A-Z]{2}$/.test(p.state));
  const save = async () => {
    const reason = await why('Save the queue places.'); if (!reason) { setMsg('Not saved: write a reason.'); return; }
    setBusy(true);
    try { await api('/admin/lift/queues', { method: 'PUT', body: { items, reason } }); setMsg('Saved successfully.'); q.reload(); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); }
  };
  return <Card title="Lift driver queues">
    <p className="muted">One place a line: name | state code (e.g. Bus stand | TN). Drivers see a place only where the switch “Driver queue” is open for that state.</p>
    <textarea aria-label="Queue places" rows={6} style={{ width: '100%' }} value={text} onChange={e => setText(e.target.value)} />
    <p className="muted">{items.length} places{bad ? ' (each needs a two-letter state code)' : ''}</p>
    <button className="btn sm" disabled={busy || bad || items.length > 200} onClick={save}>Save</button>{msg ? <p role="status">{msg}</p> : null}
  </Card>;
}

export function HelperSkillsSeen() {
  const { Card } = KIT; const [sid, setSid] = useState(''), [items, setItems] = useState<{ name: string; seen: boolean }[] | null>(null), [msg, setMsg] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const load = async () => { setMsg(null); try { setItems((await api<{ items: { name: string; seen: boolean }[] }>(`/admin/home/skills/${encodeURIComponent(sid.trim())}`)).items); } catch (e) { setItems(null); setMsg((e as Error).message); } };
  const save = async () => {
    const reason = await why('Mark the skills you checked.'); if (!reason) { setMsg('Not saved: write a reason.'); return; }
    setBusy(true);
    try { await api(`/admin/home/skills/${encodeURIComponent(sid.trim())}`, { method: 'PUT', body: { seen: items!.filter(x => x.seen).map(x => x.name), reason } }); setMsg('Saved successfully.'); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); }
  };
  return <Card title="Helper skills checked by staff">
    <p className="muted">Open a helper by their store ID, tick what you checked, save. People see a tick on those skills.</p>
    <input aria-label="Helper store ID" value={sid} onChange={e => setSid(e.target.value)} placeholder="sst_…" /> <button className="btn sm ghost" disabled={!sid.trim()} onClick={load}>Open</button>
    {items ? <div>{items.length ? items.map((x, i) => <label key={x.name} style={{ display: 'block' }}><input type="checkbox" checked={x.seen} onChange={() => setItems(items.map((y, j) => (j === i ? { ...y, seen: !y.seen } : y)))} /> {x.name}</label>) : <p className="muted">This helper named no skills.</p>}
      <button className="btn sm" disabled={busy || !items.length} onClick={save}>Save</button></div> : null}
    {msg ? <p role="status">{msg}</p> : null}
  </Card>;
}

// Language card (travelPhrases, OFF): staff type a state's everyday words; one a line: English | local words | how to say it.
export function TravelPhrases() {
  const { Card } = KIT; const [state, setState] = useState(''), [text, setText] = useState(''), [msg, setMsg] = useState<string | null>(null);
  const path = () => `/admin/travel/phrases/${encodeURIComponent(state.trim())}`;
  const load = async () => { try { const r = await api<{ phrases: { en: string; local: string; say: string }[] }>(path()); setText(r.phrases.map(p => `${p.en} | ${p.local} | ${p.say}`).join('\n')); setMsg(null); } catch (e) { setMsg((e as Error).message); } };
  const save = async () => {
    const phrases = text.split('\n').map(x => x.split('|').map(y => y.trim())).filter(x => x[0] && x[1]).map(([en, local, say = '']) => ({ en: en.slice(0, 80), local: local.slice(0, 120), say: say.slice(0, 120) }));
    try { await api(path(), { method: 'PUT', body: { phrases } }); setMsg(`Saved successfully: ${phrases.length} lines.`); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); }
  };
  return <Card title="Language card (travel)">
    <p className="muted">One line each: English | local words | how to say it. People see these only when “Language card” is on.</p>
    <input aria-label="State" placeholder="Tamil Nadu" value={state} onChange={e => setState(e.target.value)} /> <button className="btn sm ghost" disabled={!state.trim()} onClick={load}>Load</button>
    <textarea aria-label="Phrases" rows={8} style={{ width: '100%' }} value={text} onChange={e => setText(e.target.value)} />
    <button className="btn sm" disabled={!state.trim()} onClick={save}>Save</button>{msg ? <p className="muted">{msg}</p> : null}
  </Card>;
}

// Trip story facts (tripFacts, OFF): staff fill each table; the app says "not available yet" while a table is empty. Rows are JSON, one table at a time.
export function TripFactsTables() {
  const { Card } = KIT; const list = useApi<{ tables: { key: string; fields: string[]; count: number }[] }>('/admin/trip-facts');
  const [table, setTable] = useState(''), [text, setText] = useState(''), [msg, setMsg] = useState<string | null>(null);
  const open = async (k: string) => { setTable(k); setMsg(null); try { const r = await api<{ rows: unknown[] }>(`/admin/trip-facts/${k}`); setText(JSON.stringify(r.rows, null, 1)); } catch (e) { setMsg((e as Error).message); } };
  const save = async () => {
    let rows: unknown; try { rows = JSON.parse(text || '[]'); } catch { setMsg('Not saved: the rows are not valid JSON.'); return; }
    try { const r = await api<{ count: number }>(`/admin/trip-facts/${table}`, { method: 'PUT', body: { rows } }); setMsg(`Saved successfully: ${r.count} rows.`); list.reload(); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); }
  };
  const t = list.data?.tables.find(x => x.key === table);
  return <Card title="Trip story facts">
    <p className="muted">Heights, tolls, tunnels, usual weather, time zones abroad, tides, state boxes and checkposts. People see these only when “Trip story facts” is on.</p>
    {list.error ? <Off r={list} /> : null}
    <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{list.data?.tables.map(x => <button className={table === x.key ? 'btn sm' : 'btn sm ghost'} key={x.key} onClick={() => open(x.key)} aria-pressed={table === x.key}>{x.key} ({x.count})</button>)}</div>
    {t ? <><p className="muted">Fields: {t.fields.join(', ')}</p><textarea aria-label="Rows" rows={10} style={{ width: '100%' }} value={text} onChange={e => setText(e.target.value)} /><button className="btn sm" onClick={save}>Save</button></> : null}
    {msg ? <p className="muted">{msg}</p> : null}
  </Card>;
}

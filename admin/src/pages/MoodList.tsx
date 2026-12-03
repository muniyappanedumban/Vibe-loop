/* AD7 The moods people can give a Drop. The app gets this list with its settings; Drops that already have a removed mood keep it. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

const PATH = '/admin/moods';
type Got = { items: string[]; first: string[] };
export function MoodList() {
  const { Card } = KIT;
  const [was, setWas] = useState<Got | null>(null); const [items, setItems] = useState<string[]>([]); const [add, setAdd] = useState(''); const [reason, setReason] = useState('');
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const took = (g: Got) => { setWas(g); setItems(g.items); };
  const load = useCallback(async () => { try { took(await api<Got>(PATH)); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!was) return <Card title="Mood list"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const up = (i: number) => setItems([...items.slice(0, i - 1), items[i], items[i - 1], ...items.slice(i + 1)]);
  const save = async () => { setBusy(true); setMsg(null);
    try { took(await api<Got>(PATH, { method: 'PUT', body: { items, was: was.items, reason: reason.trim() } })); setReason(''); setMsg('Saved.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const changed = JSON.stringify(items) !== JSON.stringify(was.items);
  return <Card title="Mood list">
    <p className="muted small">People choose one of these for a Drop and can filter their feed by it. Drops with a mood you remove keep it.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl"><tbody>{items.map((m, i) => <tr key={m}><td>{m}</td><td><span className="row">
      <button className="btn sm ghost" disabled={busy || !i} onClick={() => up(i)} aria-label={`Move ${m} up`}>Up</button>
      <button className="btn sm ghost" disabled={busy || items.length < 3} onClick={() => setItems(items.filter(x => x !== m))} aria-label={`Remove ${m}`}>Remove</button></span></td></tr>)}</tbody></table>
    <div className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
      <label className="small">New mood <input value={add} maxLength={20} onChange={e => setAdd(e.target.value)} /></label>
      <button className="btn sm" disabled={busy || add.trim().length < 2 || items.length > 19 || items.some(x => x.toLowerCase() === add.trim().toLowerCase())} onClick={() => { setItems([...items, add.trim()]); setAdd(''); }}>Add</button>
      <label className="small">Reason <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
      <button className="btn sm" disabled={busy || !changed || reason.trim().length < 3} onClick={save}>Save</button>
      {msg ? <button className="btn sm ghost" disabled={busy} onClick={() => { setMsg(null); load(); }}>Load again</button> : null}
    </div>
  </Card>;
}

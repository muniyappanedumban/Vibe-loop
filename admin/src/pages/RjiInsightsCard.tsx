// RAJI Insights (features.rjiInsights, OFF). Counts only: feature use and drop-off, content by language and state, segments, and the
// weekly "what to improve" list worked out by fixed rules. "Put in plain words" uses the free server model only; with none it says so.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { codeWord } from '../plainWords';

type Feat = { feature: string; name: string; uses: number; people: number; usesBefore: number; peopleBefore: number; droppedOff: number; dropOffPct: number | null };
type Group = { key: string; count: number };
type Data = { days: number; from: string; to: string; features: Feat[]; content: { byLanguage: Group[]; byState: Group[] }; note: string;
  segments: { byTier: Group[]; active: number; new: number; returning: number; lapsed: number; reachedFreeChatLimit: number }; improve: { rule: string; text: string }[];
  written?: { text: string | null; source: string; model?: string; note?: string } };

export default function RjiInsightsCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<Data | null>(null); const [days, setDays] = useState(7); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(async (write = false) => {
    setBusy(true); setMsg('');
    try { setD(await api(`/admin/rji/insights?days=${days}${write ? '&write=1' : ''}`)); } catch (e) { setD(null); setMsg((e as Error).message); } finally { setBusy(false); }
  }, [days]);
  useEffect(() => { load(); }, [load]);
  const groups = (title: string, g: Group[]) => <div><b>{title}</b>{g.length ? <table className="tbl"><tbody>{g.map(x => <tr key={x.key}><td>{x.key}</td><td>{x.count}</td></tr>)}</tbody></table> : <p>Not enough to show.</p>}</div>;
  return <Card title="Insights: what people use, where they stop, what to improve"> <SwitchHere k={'rjiInsights'} />
    <div className="row" style={{ gap: 12 }}><label>Days <select value={days} onChange={e => setDays(Number(e.target.value))}>{[7, 14, 28].map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></label>
      <button type="button" className="btn sm" disabled={busy || !d} onClick={() => load(true)}>Put the list in plain words (free server model)</button></div>
    {msg ? <p>{msg}</p> : null}
    {d ? <>
      <p>{d.from} to {d.to}. {d.segments.active} people used RAJI: {d.segments.new} new, {d.segments.returning} returning; {d.segments.lapsed} used it before and not now. {d.segments.reachedFreeChatLimit} reached the free chat limit.</p>
      <b>What to improve this week</b>
      <ul>{d.improve.map((x, i) => <li key={i}>{x.text}</li>)}</ul>
      {d.written ? (d.written.text ? <p><Pill tone="mint">written by {d.written.model ?? 'the server model'}</Pill> {d.written.text}</p> : <p>{d.written.note}</p>) : null}
      {d.features.length ? <table className="tbl"><thead><tr><th>Feature</th><th>Uses</th><th>People</th><th>People before</th><th>Stopped</th><th>Drop-off</th></tr></thead>
        <tbody>{d.features.map(f => <tr key={f.feature}><td>{f.name}</td><td>{f.uses}</td><td>{f.people}</td><td>{f.peopleBefore}</td><td>{f.droppedOff}</td><td>{f.dropOffPct === null ? '' : `${f.dropOffPct}%`}</td></tr>)}</tbody></table> : null}
      <div className="row" style={{ gap: 24, alignItems: 'flex-start', flexWrap: 'wrap' }}>{groups('Posts by language', d.content.byLanguage)}{groups('Posts by state', d.content.byState)}{groups('People by plan', d.segments.byTier)}</div>
      <p>{d.note}</p></> : null}
  </Card>;
}

type Lesson = { id: string; title: string; body: string; route: string; needs: string };
/** The Learning lessons people see (features.rjiLearning). A lesson shows only while its own switch is on. */
export function RjiLessonsCard() {
  const { Card } = KIT;
  const [items, setItems] = useState<Lesson[] | null>(null); const [routes, setRoutes] = useState<string[]>([]); const [msg, setMsg] = useState('');
  const load = useCallback(async () => { try { const r = await api<{ items: Lesson[]; routes: string[] }>('/admin/rji/learning'); setItems(r.items); setRoutes(r.routes); } catch { setItems(null); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!items) return null;
  const set = (i: number, k: keyof Lesson, v: string) => setItems(items.map((x, j) => j === i ? { ...x, [k]: v } : x));
  const save = async () => { try { await api('/admin/rji/learning', { method: 'PUT', body: { items } }); setMsg('Saved successfully.'); await load(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Learning: lessons with “Take me there”"> <SwitchHere k={'rjiLearning'} />
    {items.map((x, i) => <div key={i} className="row" style={{ flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
      <input value={x.id} onChange={e => set(i, 'id', e.target.value)} style={{ width: 90 }} aria-label="Lesson id" />
      <input value={x.title} onChange={e => set(i, 'title', e.target.value)} style={{ width: 240 }} aria-label="Title" />
      <input value={x.body} onChange={e => set(i, 'body', e.target.value)} style={{ width: 420 }} aria-label="Text" />
      <select value={x.route} onChange={e => set(i, 'route', e.target.value)} aria-label="Screen it opens">{routes.map(r => <option key={r} value={r}>{codeWord(r)}</option>)}</select>
      <input value={x.needs} onChange={e => set(i, 'needs', e.target.value)} placeholder="switch it needs" style={{ width: 130 }} aria-label="Switch it needs" />
      <button type="button" className="btn sm" onClick={() => setItems(items.filter((_, j) => j !== i))}>Remove</button></div>)}
    <div className="row" style={{ gap: 8 }}><button type="button" className="btn sm" onClick={() => setItems([...items, { id: `lesson-${items.length + 1}`, title: '', body: '', route: routes[0] ?? 'RjiAi', needs: '' }])}>Add a lesson</button>
      <button type="button" className="btn sm" onClick={save}>Save</button></div>
    {msg ? <p>{msg}</p> : null}
  </Card>;
}

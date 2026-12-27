// Views that count for income (features.qualifiedViews, OFF): the rules, and the days that wait for staff. Numbers only, never who watched. GET /admin/counted-views, /rules. No money here.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { dueFromDay } from '../workMeta';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Row = { id: string; day: string; kind: 'video' | 'post' | 'story' | 'live'; by: string; seen: number; counted: number; held: number; watchSec: number; leftOut: Record<string, number>; state: string; why: string[]; decidedBy: string; note: string };
type Held = { on: boolean; waiting: number; items: Row[] };
type Vals = Record<string, number | null>;
type Change = { v: number; at: number; by: string; why: string; changed: Record<string, [number | null, number | null]> };
type Rules = { on: boolean; rules: Vals; between: Record<string, [number, number]>; missing: Record<string, string[]>; before: Change[] };
const NAMES: Record<string, string> = {
  minSec: 'A video or a post is on the screen for at least (seconds)', share: 'or at least this part of it (percent)', minLen: 'Shorter videos never count (seconds)', againDays: 'The same person counts again after (days; 1 = once a day)',
  liveMinSec: 'A live is watched for at least (seconds)', newDays: 'An account is new for (days)', newShare: 'Wait for staff: more than this part from new accounts (percent)', linkShare: 'Wait for staff: more than this part from shared links (percent)',
  sameNet: 'Wait for staff: more than this many from one internet address', sameDevice: 'Wait for staff: more than this many from one phone', dayNet: 'Wait for staff: more than this many of one creator’s views from one internet address in a day, all videos together', dayDevice: 'Wait for staff: more than this many of one creator’s views from one phone in a day, all videos together', jumpTimes: 'Wait for staff: this many times the creator’s usual day',
  longFrom: 'A video is a long one from (seconds; only for the rate)', jumpDays: 'The usual day is measured over (days)', jumpFrom: 'Parts and jumps are looked at from (views a day)' };
const WHY: Record<string, string> = { same_address: 'many from one internet address', same_phone: 'many from one phone', new_accounts: 'many new accounts', links: 'many from shared links', jump: 'a sudden jump', copyright_open: 'an open copyright notice' };
const OUT: Record<string, string> = { short: 'watched too short', own: 'own', staff: 'our staff', guest: 'a guest of the live', account: 'account closed', under18: 'under 18', promoted: 'came by a boost or an ad', repeat: 'counted before', too_short_video: 'video too short', removed: 'post taken away', staff_decision: 'decided by staff' };
const day = (ms: number) => new Date(ms).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });

export default function CountedViewsCard() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('countedviews'); const [d, setD] = useState<Held | null>(null); const [r, setR] = useState<Rules | null>(null); const [f, setF] = useState<Record<string, string>>({}); const [why, setWhy] = useState('');
  const [state, setState] = useState<'held' | 'decided'>('held'); const [notes, setNotes] = useState<Record<string, string>>({}); const [msg, setMsg] = useState(''); const [whole, setWhole] = useState(false); const [busy, setBusy] = useState(false);
  const load = useCallback(() => api<Held>(`/admin/counted-views?state=${state}`).then(setD).catch(e => setMsg((e as Error).message)), [state]);
  const fill = (x: Rules) => { setR(x); setF(Object.fromEntries(Object.keys(x.between).map(k => [k, x.rules[k] == null ? '' : String(x.rules[k])]))); };
  useEffect(() => { void load(); }, [load]);
  useEffect(() => { void api<Rules>('/admin/counted-views/rules').then(fill).catch(() => setR(null)); }, []);      // the rules are for money staff; without that right only the list shows
  const act = async (go: () => Promise<void>) => { setBusy(true); setMsg(''); try { await go(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const save = () => act(async () => { fill(await api<Rules>('/admin/counted-views/rules', { method: 'PUT', body: { why, values: Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v.trim() === '' ? null : Number(v)])) } })); setWhy(''); });      // a change waits for a second person: api() says so
  const decide = (x: Row, count: boolean) => act(async () => { await api(`/admin/counted-views/${x.id}/${x.day}`, { method: 'POST', body: { count, day: whole, note: notes[x.id + x.day] ?? '' } }); await load(); });
  const list = (o: Record<string, number>) => Object.entries(o).map(([k, n]) => `${OUT[k] ?? k}: ${n}`).join(', ');
  const miss = r ? [...new Set(Object.values(r.missing).flat())] : [];
  return <Card title="Views that count for income" extra={<label><input type="checkbox" checked={state === 'decided'} onChange={e => setState(e.target.checked ? 'decided' : 'held')} /> Already decided</label>}>
    <p className="muted">One row is one video and one day. A creator sees the reasons as numbers, never who watched. {d && !d.on ? <Pill tone="gray">switch is off</Pill> : null}</p>
    {d && state === 'held' && d.items.length > 1 ? <label><input type="checkbox" checked={whole} onChange={e => setWhole(e.target.checked)} /> My decision is for all waiting videos of the same creator and day</label> : null}
    {msg ? <p role="status">{msg}</p> : null}
    {!d ? (msg ? null : <p>Loading…</p>) : d.items.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Video</th><th>Views</th><th>Why it waits</th><th>Your decision</th></tr></thead><tbody>{first(d.items, x => x.state === 'held' && `${x.id}:${x.day}`).map(x => { const k = x.id + x.day; return <tr key={k}>
      <td><b>{x.by || 'A creator'}</b><br />{x.day}{x.kind === 'live' ? ', live' : ''}<br /><span className="mono muted">{x.id}</span></td>
      <td>{x.seen} seen<br />{x.held ? `${x.held} waiting` : `${x.counted} counted`}<br /><span className="muted">{Math.round(x.watchSec / 60)} min watched</span>{Object.keys(x.leftOut).length ? <><br /><span className="muted">Left out: {list(x.leftOut)}</span></> : null}</td>
      <td>{x.state === 'held' ? <WorkLine q="countedviews" id={`${x.id}:${x.day}`} at={dueFromDay(x.day)} label={`${x.id} on ${x.day}`} /> : null}{x.why.map(w => WHY[w] ?? w).join(', ') || 'Nothing odd'}{x.decidedBy ? <><br /><span className="muted">{x.decidedBy}: {x.note}</span></> : null}</td>
      <td><input aria-label={`Reason for ${x.id} on ${x.day}`} placeholder="Reason" maxLength={300} value={notes[k] ?? ''} onChange={e => setNotes({ ...notes, [k]: e.target.value })} />
        <div className="row">{x.state === 'held' || !x.counted ? <button type="button" className="btn sm ghost" disabled={busy || (notes[k] ?? '').trim().length < 5} onClick={() => decide(x, true)}>Count them</button> : null}
          {x.state === 'held' || x.counted ? <button type="button" className="btn sm danger" disabled={busy || (notes[k] ?? '').trim().length < 5} onClick={() => decide(x, false)}>Leave out</button> : null}</div></td></tr>; })}</tbody></table></div>
      : <p>{state === 'held' ? 'Nothing waits for you.' : 'Nothing decided yet.'}</p>}
    {d && d.waiting > d.items.length && state === 'held' ? <p className="muted">{d.waiting} wait in all. The oldest 100 are shown.</p> : null}
    {r ? <details open={miss.length > 0}><summary>Rules{miss.length ? ` (${miss.length} not set: nothing counts before they are)` : ''}</summary>
      <p className="muted">In India many people share one internet address, so keep that number high. An empty box is “not set”.</p>
      <div className="grid g2-1">{Object.keys(r.between).map(k => <label key={k}>{NAMES[k] ?? k}<input type="number" style={{ width: 100 }} min={r.between[k][0]} max={r.between[k][1]} value={f[k] ?? ''} placeholder="Not set" onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)}</div>
      <div className="row"><input aria-label="Why do you change them?" placeholder="Why do you change them?" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button type="button" className="btn sm" disabled={busy || why.trim().length < 5} onClick={save}>Ask for this change</button></div>
      {r.before.length ? <ul>{r.before.map(c => <li key={c.v}>{day(c.at)}, {c.by}: {c.why} <span className="muted">({Object.entries(c.changed).map(([k, [a, b]]) => `${NAMES[k] ?? k}: ${a ?? 'not set'} to ${b ?? 'not set'}`).join('; ')})</span></li>)}</ul> : null}
    </details> : null}
  </Card>;
}

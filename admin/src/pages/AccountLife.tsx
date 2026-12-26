/* Account states (owner 20 Dec; backend/app/account_life.py, switch accountLife OFF). Find people by state and reason, open one to see their
   history and move them, or move many at once: preview first, then confirm. Serious moves wait for a second staff member. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { inParts, type BulkAnswer } from '../bulkRun';
import { BulkPanel } from './BulkPanel';
import { SavedFilterBar } from './SavedFilterBar';

type Life = { state: string; reason: string; since: number | null; until: number | null; review: number | null; by: string | null; features: string[] };
type Lists = { states: Record<string, string>; moves: Record<string, string[]>; high: string[]; stops: string[]; people: ({ id: string; handle: string } & Life)[] };
type One = Life & { label: string; next: string[]; running: { shopOrders: number; rides: number }; history: (Life & { from: string; at: number })[] };
type Row = { id: string; handle: string | null; from: string | null; ok: boolean; why: string | null; running: { shopOrders: number; rides: number } | null };
const MOST = 100;      // the server takes 100 accounts at a time
const day = (t: number | null) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' }) : '');
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
const ms = (d: string) => (d ? new Date(d + 'T00:00:00+05:30').getTime() : undefined);

export function AccountLife() {
  const { Card, Pill } = KIT;
  const [state, setState] = useState(''); const [reason, setReason] = useState('');
  const q = useApi<Lists>(`/admin/account-life?state=${encodeURIComponent(state)}&reason=${encodeURIComponent(reason)}`);
  const [pick, setPick] = useState<string[]>([]); const [one, setOne] = useState<(One & { id: string }) | null>(null);
  const [to, setTo] = useState(''); const [why, setWhy] = useState(''); const [until, setUntil] = useState(''); const [review, setReview] = useState(''); const [feats, setFeats] = useState('');
  const [rows, setRows] = useState<Row[] | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const open = async (id: string) => { setMsg(null); try { setOne({ ...(await api<One>(`/admin/users/${id}/life`)), id }); } catch (e) { setMsg((e as Error).message); } };
  const who = new URLSearchParams(location.hash.split('?')[1] ?? '').get('who'), ready = !!q.data; useEffect(() => { if (who && ready) void open(who); }, [who, ready]);      // from the person's own page
  if (q.error) return <Card title="Account states"><Off r={q} /></Card>;
  if (!q.data) return <p className="muted" role="status">Loading…</p>;
  const S = q.data.states; const name = (k: string | null) => (k ? S[k] ?? k : '');
  const body = () => ({ to, reason: why.trim(), until: ms(until), review: ms(review), features: feats.split(/[\s,]+/).filter(Boolean) });
  const done = (r: { approvalRequired?: boolean; done?: string[]; failed?: Record<string, string> }) =>
    setMsg(r.approvalRequired ? 'Sent for approval: a second staff member must approve it.' : `Changed ${r.done?.length ?? 0}.${r.failed && Object.keys(r.failed).length ? ` Not changed: ${Object.entries(r.failed).map(([k, v]) => `${k} (${v})`).join(', ')}` : ''}`);
  const moveOne = async () => { if (!one) return; setBusy(true); setMsg(null);
    try { done(await api(`/admin/users/${one.id}/life`, { method: 'POST', body: body() })); await open(one.id); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const preview = async () => { setBusy(true); setMsg(null); const all: Row[] = [];
    try { for (let i = 0; i < pick.length; i += MOST) all.push(...(await api<{ rows: Row[] }>('/admin/account-life/preview', { method: 'POST', body: { ids: pick.slice(i, i + MOST), move: body() } })).rows); setRows(all); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const send = (ids: string[]) => inParts(ids, MOST, async part => { const r = await api<BulkAnswer & { approvalRequired?: boolean }>('/admin/account-life/bulk', { method: 'POST', body: { ids: part, move: body(), confirm: true } });
    return r.approvalRequired ? { waits: 'Sent for approval: a second staff member must approve it. Nothing is changed until then.' } : r; });
  const says = (r: Row) => `${name(r.from)} → ${name(to)}${r.running && (r.running.shopOrders || r.running.rides) ? `, running now: ${r.running.shopOrders} orders, ${r.running.rides} rides` : ''}`;
  const targets = one ? one.next : Object.keys(S);
  const form = <div className="grid" style={{ gap: 8 }}>
    <label>New state <select value={to} onChange={e => setTo(e.target.value)}><option value="">Choose</option>{targets.map(k => <option key={k} value={k}>{name(k)}{q.data!.high.includes(k) ? ' (second approval)' : ''}</option>)}</select></label>
    <label>Reason (kept in the history and told to the person) <input value={why} maxLength={300} onChange={e => setWhy(e.target.value)} /></label>
    {['suspended_temp', 'hold', 'restricted', 'review', 'deletion_scheduled'].includes(to) ? <label>Ends on <input type="date" value={until} onChange={e => setUntil(e.target.value)} /></label> : null}
    {to === 'review' ? <label>Review on <input type="date" value={review} onChange={e => setReview(e.target.value)} /></label> : null}
    {to === 'restricted' ? <label>Features to turn off for them (switch names, comma between) <input value={feats} onChange={e => setFeats(e.target.value)} /></label> : null}
    {q.data.stops.includes(to) ? <p className="muted small">This signs them out everywhere. Shop orders and rides already running finish; nothing new starts.</p> : null}
  </div>;
  return <div className="grid">
    <Card title="Find accounts by state">
      <div className="row"><select aria-label="State" value={state} onChange={e => setState(e.target.value)}><option value="">Choose a state</option>{Object.entries(S).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <input aria-label="Reason has" placeholder="Words in the reason" value={reason} onChange={e => setReason(e.target.value)} /></div>
        <SavedFilterBar table="account-states" f={{ state: [state, setState], reason: [reason, setReason] }} />
      {!state && !reason ? <p className="muted small">Choose a state or type words from a reason to list the people.</p> : !q.data.people.length ? <p className="muted small">Nobody here.</p> : null}
      {q.data.people.map(p => <div key={p.id} className="frow"><input type="checkbox" aria-label={`Pick ${p.handle}`} checked={pick.includes(p.id)} onChange={e => setPick(e.target.checked ? [...pick, p.id] : pick.filter(x => x !== p.id))} />
        <div className="grow"><b>@{p.handle}</b><small>{name(p.state)} · {p.reason}{p.until ? ` · until ${day(p.until)}` : ''}{p.by ? ` · by ${p.by}` : ''}</small></div>
        <button className="btn sm ghost" onClick={() => open(p.id)}>Open</button></div>)}
      <div className="row mt"><input aria-label="Account IDs" placeholder="Or paste account IDs, comma between" onBlur={e => setPick([...new Set([...pick, ...e.target.value.split(/[\s,]+/).filter(Boolean)])])} /><Pill tone="gray">{pick.length} picked</Pill></div>
    </Card>
    {one ? <Card title={`Account ${one.id}: ${one.label}`} extra={<button className="btn sm ghost" onClick={() => setOne(null)}>Close</button>}>
      <p className="muted small">Running now: {one.running.shopOrders} shop orders, {one.running.rides} rides.</p>
      {form}<button className="btn mt" disabled={busy || !to || why.trim().length < 5} onClick={moveOne}>Save</button>
      <h4 className="mt">History</h4>{one.history.length ? one.history.map((h, i) => <p key={i} className="small">{when(h.at)}: {name(h.from)} → {name(h.state)} by {h.by}. {h.reason}</p>) : <p className="muted small">No changes yet.</p>}
    </Card> : null}
    {pick.length && !one ? <Card title={`Move ${pick.length} account(s)`}>{form}
      <button className="btn mt" disabled={busy || !to || why.trim().length < 5} onClick={preview}>Preview</button>
      {rows ? <BulkPanel verb={`Move to ${name(to)}:`} rows={rows.map(r => ({ id: r.id, label: r.handle ? `@${r.handle}` : r.id, note: says(r), no: r.ok ? null : r.why }))} send={send}
        note={q.data.stops.includes(to) ? 'They are signed out everywhere.' : undefined} onClose={changed => { setRows(null); if (changed) { setPick([]); q.reload(); } }} /> : null}
    </Card> : null}
    {msg ? <p className="muted" role="status">{msg}</p> : null}
  </div>;
}

/* Level rewards, milestones and season campaigns for creators (backend creator_rewards.py; switches creatorLevels, creatorMilestones, creatorSeasons, OFF).
   Nothing is filled in. An amount needs a budget made in Creators' income, and a new or changed amount waits for a second person. */
import { useState } from 'react';
import { KIT, useMay } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type Item = { id: string; name: string; paise: number; budget: string; views?: number; watch?: number; what?: 'views' | 'watch'; goal?: number; from?: string; to?: string; states?: string[]; levels?: string[]; rules?: string; stopped?: boolean };
type Part = 'levels' | 'milestones' | 'seasons';
type Plan = Record<Part, Item[]> & { on: Record<Part, boolean> };
const PARTS: [Part, string, string][] = [['levels', 'Levels', 'From the lowest to the highest. A person has the highest one that their last full month reached.'], ['milestones', 'Milestones', 'Once for each person.'], ['seasons', 'Season campaigns', 'People join with a button. Empty states or levels means everybody.']];
const fresh = (p: Part, ids: string[]): Item => { let n = 1; while (ids.includes(`${p.slice(0, -1)}-${n}`)) n++; const x = { id: `${p.slice(0, -1)}-${n}`, name: '', paise: 0, budget: '' };
  return p === 'levels' ? { ...x, views: 0, watch: 0 } : p === 'milestones' ? { ...x, what: 'views', goal: 1 } : { ...x, what: 'views', goal: 1, from: '', to: '', states: [], levels: [], rules: '' }; };
const list = (s: string) => s.split(/[\s,]+/).filter(Boolean);

export function CreatorRewardsCard() {
  const { Card, Pill } = KIT; const see = useMay()('income_rules.read'); const r = useApi<Plan>(see ? '/admin/creator-rewards' : null); const [draft, setDraft] = useState<Plan | null>(null); const [reason, setReason] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (!see) return null;
  if (!r.data) return <Card title="Creator rewards">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const d = draft ?? r.data; const ids = (['levels', 'milestones', 'seasons'] as Part[]).flatMap(p => d[p].map(x => x.id));
  const put = (p: Part, i: number, x: Partial<Item>) => setDraft({ ...d, [p]: d[p].map((o, n) => n === i ? { ...o, ...x } : o) });
  const run = async (f: () => Promise<unknown>, said: string) => { setBusy(true); setMsg(''); try { const a = await f() as { approvalRequired?: boolean } | undefined; setMsg(a?.approvalRequired ? 'Sent to a second person. Nothing changes until they say yes.' : said); setDraft(null); setReason(''); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const save = () => run(() => api('/admin/creator-rewards', { method: 'PUT', body: { levels: d.levels, milestones: d.milestones, seasons: d.seasons, reason: reason.trim() } }), 'Saved successfully.');
  const num = (label: string, v: number | undefined, set: (n: number) => void, min = 0) => <label className="small">{label} <input className="narrow" type="number" min={min} value={v ?? 0} onChange={e => set(Math.max(min, Math.floor(Number(e.target.value) || 0)))} /></label>;
  return <Card title="Creator rewards">
    <p className="muted">Only checked views and minutes count. An amount is optional: without one the person gets the recognition only. Nothing is paid from here.</p>
    {PARTS.map(([p, title, help]) => <section key={p} style={{ marginTop: 16 }}><h4>{title}</h4><p className="muted small">{help}</p><SwitchHere k={{ levels: 'creatorLevels', milestones: 'creatorMilestones', seasons: 'creatorSeasons' }[p]} />
      {d[p].map((x, i) => <div key={i} className="row" style={{ flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
        <label className="small">Name <input value={x.name} maxLength={60} onChange={e => put(p, i, { name: e.target.value })} /></label>
        {p === 'levels' ? <>{num('Views in the month', x.views, v => put(p, i, { views: v }))}{num('Minutes in the month', x.watch, v => put(p, i, { watch: v }))}</> : <>{num('Goal', x.goal, v => put(p, i, { goal: v }), 1)}<label className="small">Counts <select value={x.what} onChange={e => put(p, i, { what: e.target.value as 'views' })}><option value="views">views</option><option value="watch">minutes</option></select></label></>}
        {p === 'seasons' ? <><label className="small">First day <input type="date" value={x.from} onChange={e => put(p, i, { from: e.target.value })} /></label><label className="small">Last day <input type="date" value={x.to} onChange={e => put(p, i, { to: e.target.value })} /></label>
          <label className="small">States, as two-digit GST codes (optional) <input defaultValue={x.states?.join(', ')} onBlur={e => put(p, i, { states: list(e.target.value) })} /></label>
          {d.levels.length ? <label className="small">Levels (optional) <select multiple value={x.levels} onChange={e => put(p, i, { levels: [...e.target.selectedOptions].map(o => o.value) })}>{d.levels.map(l => <option key={l.id} value={l.id}>{l.name || l.id}</option>)}</select></label> : null}
          <label className="small">Rules people read (optional) <input value={x.rules} maxLength={600} onChange={e => put(p, i, { rules: e.target.value })} /></label></> : null}
        <label className="small">Amount in ₹ (optional) <input className="narrow" type="number" min={0} step="0.01" value={x.paise / 100 || ''} onChange={e => put(p, i, { paise: Math.round((Number(e.target.value) || 0) * 100) })} /></label>
        {x.paise ? <label className="small">Name of the budget <input value={x.budget} maxLength={40} onChange={e => put(p, i, { budget: e.target.value })} /></label> : null}
        {x.stopped ? <Pill tone="gray">stopped</Pill> : null}
        {r.data![p].some(o => o.id === x.id && !o.stopped) ? <button className="btn sm ghost" disabled={busy || reason.trim().length < 5} onClick={() => void run(() => api('/admin/creator-rewards/stop', { method: 'POST', body: { id: x.id, reason: reason.trim() } }), 'Stopped')}>{p === 'seasons' ? 'Stop now' : 'Take away now'}</button>
          : !x.stopped ? <button className="btn sm ghost" onClick={() => setDraft({ ...d, [p]: d[p].filter((_, n) => n !== i) })}>Remove</button> : null}
      </div>)}
      <button className="btn sm ghost" onClick={() => setDraft({ ...d, [p]: [...d[p], fresh(p, ids)] })}>Add</button></section>)}
    <div className="row" style={{ gap: 8, marginTop: 16 }}><label className="small">Reason <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
      <button className="btn sm" disabled={busy || !draft || reason.trim().length < 5} onClick={() => void save()}>Save</button>{draft ? <button className="btn sm ghost" onClick={() => setDraft(null)}>Undo</button> : null}</div>
    {msg ? <p className="note" role="status">{msg}</p> : null}</Card>;
}

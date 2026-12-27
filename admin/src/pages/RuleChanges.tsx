/* New prices by day (ruleChanges, OFF): write a draft, see now and after, a second person says yes, it counts from the day chosen, and it can go back. Backend rule_changes.py; each page's own save does the work. */
import { useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { TurnOn } from '../TurnOn';
import { sayVal, typedOf, valuesOf, type Field, type Val } from '../ruleChanges';

type Item = { id: string; kind: string; name: string; reason: string; day: string | null; state: string; by: string; ok?: string | null; note?: string | null; moved: boolean; lines: { key: string; label: string; unit: string; from: Val; to: Val; people: number | null }[] };
type Data = { on: boolean; kinds: { kind: string; name: string; fields: Field[] }[]; items: Item[] };
const WORD: Record<string, string> = { draft: 'Draft', asked: 'Waits for a second person', planned: 'Planned', done: 'Done', stopped: 'Stopped', dropped: 'Dropped' };
const U = '/admin/rule-changes', day = (d: string) => new Date(`${d}T00:00:00+05:30`).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' });

export function RuleChanges({ write }: { write: boolean }) {
  const { Card } = KIT; const r = useApi<Data>(U); const [kind, setKind] = useState('plans'); const [typed, setTyped] = useState<Record<string, string>>({}); const [when, setWhen] = useState(''); const [why, setWhy] = useState(''); const [back, setBack] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; if (!d) return null; const k = d.kinds.find(x => x.kind === kind) ?? d.kinds[0]; if (!k) return <Card title="New prices from a day"><p className="muted">There are no prices to plan yet.</p></Card>;
  const { values, wrong } = valuesOf(k.fields, typed), n = Object.keys(values).length, first = new Date(Date.now() + 86_400_000 + 19_800_000).toISOString().slice(0, 10);
  const run = async (go: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(''); try { await go(); setMsg(done); setTyped({}); setWhy(''); setWhen(''); setBack(null); r.reload(); } catch (e) { if (e instanceof ApprovalPending) { setMsg('Sent. A second person must approve it in Approvals.'); r.reload(); } else setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="New prices from a day"><p className="small muted">Write the new values, look at them, and ask a second person. They count from the day you choose, or at once when you choose none. Every change can go back.</p>
    {d.on ? null : <TurnOn k="ruleChanges" title="Plan price changes by day" then={r.reload} />}
    {d.on && write ? <><div className="row"><select aria-label="What to change" value={k.kind} disabled={busy} onChange={e => { setKind(e.target.value); setTyped({}); }}>{d.kinds.map(x => <option key={x.kind} value={x.kind}>{x.name}</option>)}</select></div>
      <div className="tablewrap"><table className="tbl"><thead><tr><th>Line</th><th>Now</th><th>New</th></tr></thead><tbody>{k.fields.map(f => <tr key={f.key}><td>{f.label}{f.people ? <div className="small muted">{f.people} have it</div> : null}</td><td>{sayVal(f.value, f.unit)}</td><td>{f.unit === 'yes'
        ? <select aria-label={`${f.label}, new`} value={typed[f.key] ?? typedOf(f)} disabled={busy} onChange={e => setTyped(o => ({ ...o, [f.key]: e.target.value }))}><option value="yes">yes</option><option value="no">no</option></select>
        : <input className="narrow" inputMode="decimal" aria-label={`${f.label}, new${f.unit === 'paise' ? ', in rupees' : ''}`} value={typed[f.key] ?? typedOf(f)} disabled={busy} onChange={e => setTyped(o => ({ ...o, [f.key]: e.target.value }))} />}</td></tr>)}</tbody></table></div>
      {wrong ? <p className="small" role="alert">{wrong}</p> : null}
      <div className="row mt"><input type="date" aria-label="From this day, empty is at once" min={first} value={when} disabled={busy} onChange={e => setWhen(e.target.value)} /><input aria-label="Why" placeholder="Why" maxLength={200} value={why} disabled={busy} onChange={e => setWhy(e.target.value)} />
        <button className="btn" disabled={busy || !!wrong || !n || why.trim().length < 5} onClick={() => void run(() => api(U, { method: 'POST', body: { kind: k.kind, values, reason: why.trim(), day: when || null } }), 'Draft saved. Look at it below, then ask for a yes')}>{n > 1 ? `Save a draft of ${n} changes` : 'Save a draft'}</button></div></> : null}
    {d.items.map(i => <div key={i.id} className="easyrow"><div><b>{i.name}: {WORD[i.state] ?? i.state}{i.day && i.state !== 'done' ? `, from ${day(i.day)}` : ''}</b>
      {i.lines.map(l => <div key={l.key} className="easyline">{l.label}: {sayVal(l.from, l.unit)} → {sayVal(l.to, l.unit)}{l.people ? ` (${l.people} have it)` : ''}</div>)}
      <div className="small muted">{i.reason} · {i.by}{i.ok ? `, yes by ${i.ok}` : ''}{i.note ? `. ${i.note}` : ''}</div>{i.moved ? <div className="small" role="alert">A value was changed since. This draft can’t start any more: write it again.</div> : null}</div>
      {write ? <div className="row">
        {d.on && i.state === 'draft' && !i.moved ? <button className="btn sm" disabled={busy} onClick={() => void run(() => api(`${U}/${i.id}/ask`, { method: 'POST' }), 'Sent')}>Ask for a yes</button> : null}
        {['draft', 'asked', 'planned', 'stopped'].includes(i.state) ? <button className="btn sm ghost" disabled={busy} onClick={() => void run(() => api(`${U}/${i.id}`, { method: 'DELETE' }), 'Dropped. Everything stays as it is')}>Drop</button> : null}
        {d.on && i.state === 'done' ? back === i.id ? <><input aria-label="Why it goes back" placeholder="Why" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy || why.trim().length < 5} onClick={() => void run(() => api(`${U}/${i.id}/back`, { method: 'POST', body: { reason: why.trim() } }), 'A draft with the values from before is ready')}>Make the draft</button></>
          : <button className="btn sm ghost" disabled={busy} onClick={() => setBack(i.id)}>Go back</button> : null}</div> : null}</div>)}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

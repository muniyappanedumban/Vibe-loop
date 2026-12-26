/* Planned maintenance (G7; switch plannedWork, OFF): pause the whole app, one part or one feature between two times, everywhere or in some zones.
   GET/PUT /admin/planned-work (planned_work.py): the same rights, second person and history as the scheduled switches. Times are India time. */
import { useState } from 'react';
import { sure } from '../Ask';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { istToMs, msToIst, plannedProblem, plannedState, type Planned } from '../schedules';
import { TurnOn } from '../TurnOn';

type All = { on: boolean; items: Planned[]; zones: string[]; parts: { what: string; name: string }[] };
const HOUR = 3_600_000;
export function PlannedWork({ feats }: { feats: string[] }) {
  const { Card, Gate, Pill } = KIT; const r = useApi<All>('/admin/planned-work'); const [draft, setDraft] = useState<Planned[] | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  return <Card title="Planned maintenance"><Gate rs={[r]}>{() => {
    const d = r.data!, rows = draft ?? d.items, now = Date.now(), problem = plannedProblem(rows, now), up = (i: number, x: Partial<Planned>) => setDraft(rows.map((y, j) => (j === i ? { ...y, ...x } : y)));
    const nameOf = (w: string) => w === 'app' ? 'The whole app' : d.parts.find(p => p.what === w)?.name ?? codeWord(w);
    const save = async () => {
      const whole = rows.filter(w => w.what === 'app' && w.endAt > now && !d.items.some(x => JSON.stringify(x) === JSON.stringify(w)));
      if (!await sure(whole.length ? `Save? The whole app stops for ${whole.some(w => !w.zones.length) ? 'everybody' : `people in ${[...new Set(whole.flatMap(w => w.zones))].join(', ')}`} at the set time. Only staff can use it then.` : 'Save? The chosen parts pause and come back by themselves at the set times.')) return;
      setBusy(true); setMsg('');
      try { const a = await api<{ items?: Planned[] }>('/admin/planned-work', { method: 'PUT', body: rows.map(w => ({ ...w, title: w.title.trim(), body: w.body.trim() })) }); setMsg(a.items ? 'Saved successfully.' : 'Sent to a second person. Nothing changes before they agree.'); setDraft(null); r.reload(); }
      catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
    const add = () => { let n = rows.length + 1; while (rows.some(w => w.key === `work-${n}`)) n++; setDraft([...rows, { key: `work-${n}`, what: 'app', title: '', body: '', startAt: now + 24 * HOUR, endAt: now + 25 * HOUR, zones: [] }]); };
    return <>{d.on ? null : <TurnOn k="plannedWork" title="Planned maintenance" then={r.reload} />}
      <p className="small muted">It starts and ends by itself (India time). People it touches read your title from two days before. Orders, rides and payments under way in a part can be finished. Help, blocks and emergency parts never pause.</p>
      {rows.map((w, i) => <div key={w.key} className="row wrap mt" role="group" aria-label={w.title || `Row ${i + 1}`} style={{ gap: 8, borderTop: '1px solid var(--line)', paddingTop: 10 }}>
        <Pill tone={w.endAt <= now ? 'gray' : w.startAt <= now ? 'amber' : 'mint'}>{plannedState(w, now)}</Pill>
        <label className="small">What pauses <select value={w.what} onChange={e => up(i, { what: e.target.value })}><option value="app">The whole app</option><optgroup label="A part of the app">{d.parts.map(p => <option key={p.what} value={p.what}>{p.name}</option>)}</optgroup><optgroup label="One feature">{feats.map(f => <option key={f} value={f}>{codeWord(f)}</option>)}</optgroup>
          {w.what !== 'app' && !feats.includes(w.what) && !d.parts.some(p => p.what === w.what) ? <option value={w.what}>{nameOf(w.what)}</option> : null}</select></label>
        <label className="small">Title people read <input value={w.title} maxLength={120} placeholder="Shop is being improved" onChange={e => up(i, { title: e.target.value })} /></label>
        <label className="small">More words (optional) <input value={w.body} maxLength={160} onChange={e => up(i, { body: e.target.value })} /></label>
        <label className="small">Starts <input type="datetime-local" value={msToIst(w.startAt)} onChange={e => up(i, { startAt: istToMs(e.target.value) ?? w.startAt })} /></label>
        <label className="small">Ends <input type="datetime-local" value={msToIst(w.endAt)} onChange={e => up(i, { endAt: istToMs(e.target.value) ?? w.endAt })} /></label>
        <details><summary className="small">{w.zones.length ? `Only in: ${w.zones.join(', ')}` : 'Everywhere'}</summary>{[...new Set([...d.zones, ...w.zones])].map(z => <label key={z} className="small" style={{ display: 'block' }}><input type="checkbox" checked={w.zones.includes(z)} onChange={() => up(i, { zones: w.zones.includes(z) ? w.zones.filter(x => x !== z) : [...w.zones, z] })} /> {z}</label>)}</details>
        {w.startAt <= now && now < w.endAt ? <button className="btn sm" disabled={busy} onClick={() => up(i, { endAt: Math.max(w.startAt + 60_000, Date.now() + 60_000) })}>End in a minute</button> : null}
        <button className="btn sm ghost" disabled={busy} onClick={() => setDraft(rows.filter((_, j) => j !== i))}>Take out</button></div>)}
      {!rows.length ? <p className="empty">Nothing planned.</p> : null}
      {draft && problem ? <p className="small" role="status">{problem}</p> : null}
      <div className="row mt"><button className="btn sm ghost" disabled={busy || rows.length >= 50} onClick={add}>Plan maintenance</button>
        {draft ? <><button className="btn sm prism" disabled={busy || !!problem} onClick={() => void save()}>{busy ? 'Saving…' : 'Save'}</button><button className="btn sm ghost" disabled={busy} onClick={() => { setDraft(null); setMsg(''); }}>Undo changes</button></> : null}</div></>; }}</Gate>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

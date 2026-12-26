/* What stands on the festivals (backend festival_more.py; nine switches, all OFF): what is near and still open, planned looks, days of one district, and the checks of one festival. */
import { useState } from 'react';
import { api, useApi } from '../api';
import { LANG, NEAR, onIst, istInput, signed, type More, type Year } from '../festivalYear';
import { SwitchHere } from '../TurnOn';
import { Got } from './Figures';
import { useRun } from './SmallCards';
type Run = (f: () => Promise<string | void>) => void;
export const FEST_MORE = ['festivalNotice', 'festivalRemind', 'festivalPlans', 'festivalDistricts', 'festivalRaji', 'festivalMaker', 'festivalMotion', 'festivalSite', 'festivalAdmin'];

export function FestivalMore({ y, busy: off, place }: { y: Year; busy: boolean; place: (s: string[]) => string }) {
  const r = useApi<More>('/admin/festivals/more'), { busy, run, said } = useRun(r.reload), b = off || busy;
  return <><h4>What else a festival does</h4><p className="small muted">Each part has its own switch. Mails, payment, safety, legal and sign-in pages always stay plain.</p><SwitchHere k={FEST_MORE} />{said}
    <Got r={r}>{m => <>{m.near.length ? <><h4>Open in the next days</h4><ul>{m.near.map(n => <li key={n.key} className="small"><b>{n.name}</b>, {n.date}: {NEAR[n.why]}</li>)}</ul></> : <p className="small muted">Every festival day of the next ten days is checked.</p>}
      {m.told.date ? <p className="small muted">Greetings on {m.told.date}: {m.told.sent ?? 0} sent{m.told.done ? '' : ', still going'}.</p> : null}
      <Plans m={m} y={y} place={place} busy={b} run={run} /><Local m={m} y={y} busy={b} run={run} /></>}</Got></>;
}

function Plans({ m, y, place, busy, run }: { m: More; y: Year; place: (s: string[]) => string; busy: boolean; run: Run }) {
  const [id, setId] = useState(''), [a, setA] = useState(''), [z, setZ] = useState(''), [st, setSt] = useState(''), [lang, setLang] = useState(''), [fresh, setFresh] = useState(0); const way = { PUT: (body: object) => api('/admin/festivals/plans', { method: 'PUT', body }), POST: (body: object) => api('/admin/festivals/plans', { method: 'POST', body }), DELETE: (body: object) => api('/admin/festivals/plans', { method: 'DELETE', body }) }, send = (how: keyof typeof way, body: object, done: string) => run(async () => { await way[how](body); return done; });
  return <><h4>Planned looks</h4><p className="small muted">A look from one minute to another, India time. A quiet day and what a person chose always go first. A festival whose day needs two people needs them here too. Of two plans at one time the narrower one shows, then the later one.</p>
    {m.plans.map(p => <p key={p.k} className="row"><span className="small grow"><b>{y.items.find(f => f.id === p.id)?.name ?? p.id}</b>: {onIst(p.startAt)} to {onIst(p.endAt)} · {place(p.states)}{p.langs.length ? ` · ${p.langs.map(l => LANG[l] ?? l).join(', ')}` : ''}{p.newDays ? ` · people who joined in the last ${p.newDays} days` : ''} · by {signed(p)}{p.ready ? '' : ', waits for a second person'}</span>{p.ready ? null : <button className="btn sm ghost" disabled={busy} onClick={() => send('POST', { k: p.k }, 'Checked')}>I checked it too</button>}<button className="btn sm ghost" disabled={busy} onClick={() => send('DELETE', { k: p.k }, 'Taken away')}>Remove</button></p>)}
    <div className="row"><select aria-label="Which festival's look" value={id} disabled={busy} onChange={e => setId(e.target.value)}><option value="">Choose a look</option>{y.items.filter(f => !f.calm && f.scene !== 'none').map(f => <option key={f.id} value={f.id}>{f.name}</option>)}</select>
      <label className="small">From <input type="datetime-local" value={a} disabled={busy} onChange={e => setA(e.target.value)} /></label><label className="small">to <input type="datetime-local" value={z} disabled={busy} onChange={e => setZ(e.target.value)} /></label>
      <select aria-label="Which state sees it" value={st} disabled={busy} onChange={e => setSt(e.target.value)}><option value="">All India</option>{Object.entries(y.names).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select><select aria-label="Which language" value={lang} disabled={busy} onChange={e => setLang(e.target.value)}><option value="">Every language</option>{Object.entries(LANG).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
      <select aria-label="New people only" value={fresh} disabled={busy} onChange={e => setFresh(Number(e.target.value))}><option value={0}>Everybody</option>{[7, 14, 30].map(n => <option key={n} value={n}>Joined in the last {n} days</option>)}</select>
      <button className="btn sm" disabled={busy || !id || !a || !z} onClick={() => send('PUT', { id, startAt: istInput(a), endAt: istInput(z), states: st ? [st] : [], langs: lang ? [lang] : [], newDays: fresh }, 'Planned')}>Plan it</button></div></>;
}

function Local({ m, y, busy, run }: { m: More; y: Year; busy: boolean; run: Run }) {
  const [name, setName] = useState(''), [like, setLike] = useState(''), [date, setDate] = useState(''), [st, setSt] = useState(''), [dist, setDist] = useState(''), [src, setSrc] = useState(''); const ds = useApi<{ name: string }[]>(st ? `/geo/states/${st}/districts` : null); const way = { POST: (body: object) => api('/admin/festivals/local', { method: 'POST', body }), DELETE: (body: object) => api('/admin/festivals/local', { method: 'DELETE', body }) }, send = (how: keyof typeof way, body: object, done: string) => run(async () => { await way[how](body); return done; });
  return <><h4>Days of a district</h4><p className="small muted">A local fair or a temple day. Two people check it, and only people who chose that district see it.</p>
    {m.local.map(l => <p key={l.k} className="row"><span className="small grow"><b>{l.name}</b>, {l.date}: {l.districts.join(', ')} ({y.names[l.state] ?? l.state}) · {l.source} · checked by {signed(l)}{l.by2 ? '' : ', waits for a second person'}</span>{l.by2 ? null : <button className="btn sm ghost" disabled={busy} onClick={() => send('POST', { k: l.k }, 'Checked')}>I checked it too</button>}<button className="btn sm ghost" disabled={busy} onClick={() => send('DELETE', { k: l.k }, 'Taken away')}>Remove</button></p>)}
    <div className="row"><input aria-label="Name of the day" placeholder="Name of the day" maxLength={60} value={name} disabled={busy} onChange={e => setName(e.target.value)} /><input type="date" aria-label="Its date" value={date} disabled={busy} onChange={e => setDate(e.target.value)} /><select aria-label="State of the district" value={st} disabled={busy} onChange={e => { setSt(e.target.value); setDist(''); }}><option value="">State</option>{Object.entries(y.names).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
      <select aria-label="District" value={dist} disabled={busy || !st} onChange={e => setDist(e.target.value)}><option value="">District</option>{(ds.data ?? []).map(d => <option key={d.name}>{d.name}</option>)}</select><select aria-label="Colours and drawing" value={like} disabled={busy} onChange={e => setLike(e.target.value)}><option value="">Look like</option>{y.items.filter(f => !f.calm && f.scene !== 'none').map(f => <option key={f.id} value={f.id}>{f.name}</option>)}</select>
      <input className="grow" aria-label="Where you checked this day" placeholder="Where you checked it" maxLength={300} value={src} disabled={busy} onChange={e => setSrc(e.target.value)} /><button className="btn sm" disabled={busy || name.trim().length < 3 || !date || !dist || !like || src.trim().length < 4} onClick={() => send('POST', { name, date, state: st, districts: [dist], like, source: src }, 'Saved')}>Add the day</button></div></>;
}

/** The checks of one festival in the one shape every check of LoopVib has: key, ok, says. */
export function Checks({ id }: { id: string }) {
  const r = useApi<{ checks: { key: string; ok: boolean; says: string }[] }>(`/admin/festivals/checks?id=${id}`); return <Got r={r}>{c => <ul>{c.checks.map(x => <li key={x.key} className="small">{x.ok ? '' : <b>To do: </b>}{x.says}</li>)}</ul>}</Got>;
}

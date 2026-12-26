/* Handy answers (owner's yes, 26 Dec 2026): 240 small answers, each with its own on and off and its own rules. The main switch and the switch of each part are the usual ones of the
   Feature Center and stand here too. Staff can try every answer before it opens, look at the page as a named person, see the last changes and take the last one back.
   The answers are worked out in this window by the same code as in the app (src/handy/lib); what is typed here is not sent. */
import { useEffect, useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { Off, SwitchHere } from '../TurnOn';
import { BOOK, SECTIONS, byId, type Handy } from '../handy/book';
import { answer, first } from '../handy/lib/index';
import { faults } from '../handy/lib/check';
import type { Inp } from '../handy/lib/base';
import { bodyOf, fits, HOW, KINDS, NEW, NONE, partKey, picture, PLACES, numOf, rulesLine, running, endsAt, whyLine, type Plain, type Filter, type Num, type Rules, type State } from '../handy/desk';
import { useSave } from './OtherApps';

type Desk = { rules: Record<string, Rules>; waits: Record<string, string>; also?: Record<string, string[]>; states: State[]; log: { id: string; at: number; name: string; what: string; why: string }[]; undo: boolean; me: string; people: number; real?: string[]; same: string[]; place: string[]; nums: Record<string, Num> };
type Seen = { person: { id: string; name: string; handle: string; state: string; kind: string; paid: boolean }; parts: Record<'android' | 'ios' | 'web', string[]>; why: Record<'android' | 'ios' | 'web', Record<string, string>> };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const secName = (id: string) => SECTIONS.find(s => s.id === id)?.name ?? id;

export function HandyDesk() {
  const { Card, Pill, Search } = KIT; const q = useApi<Desk>('/admin/handy'); const [f, setF] = useState<Filter>(NONE); const [open, setOpen] = useState(''); const [how, setHow] = useState<'rules' | 'try'>('rules'); const [seen, setSeen] = useState<Seen | null>(null);
  const [got, setGot] = useState<{ d: Desk; from: Desk | null } | null>(null);      // the answer to a save is shown at once; the list that loads after it takes its place
  const { busy, save, say } = useSave(() => { q.reload(); if (seen) api<Seen>(`/admin/handy/person?q=${encodeURIComponent(seen.person.id)}`).then(setSeen, () => setSeen(null)); }); const d = got && got.from === q.data ? got.d : q.data; const send = (path: string, method: string, body: unknown) => api<Desk>(path, { method, body }).then(n => setGot({ d: n, from: q.data })); const now = Date.now(); const of = (id: string): Rules => ({ ...NEW, ...(d?.rules[id] ?? {}) });
  const rows = useMemo(() => (d ? BOOK.filter(x => fits(x, { ...NEW, ...(d.rules[x.id] ?? {}) }, !!d.waits[x.id], f, Date.now(), d.nums[x.id], d.same.includes(x.id))) : []), [d, f]); if (q.error) return <Off r={q} title="Handy answers" />; if (!d) return <p className="muted" role="status">Loading…</p>;
  const on = BOOK.filter(x => running(of(x.id), now)).length, waiting = Object.keys(d.waits).length; const all = (sec: string | null, v: boolean) => async () => { const what = sec ? `the answers of ${secName(sec)}` : 'every answer';
    if (await sure(v ? `Switch on ${what}? People see them only where the main switch and the switch of the part are on too.` : `Switch off ${what}?`)) void save(`${v ? 'Switch on' : 'Switch off'} ${what}.`, reason => send('/admin/handy/all', 'POST', { sec, on: v, reason })); };
  const show = (id: string, h: 'rules' | 'try') => { setHow(h); setOpen(open === id && how === h ? '' : id); };
  return <>
    <Card title="Handy answers" extra={<Pill tone={on ? 'mint' : 'gray'}>{on} of {BOOK.length} on</Pill>}><p className="muted">Small answers for every part of LoopVib. People see one only when the main switch, the switch of its part and its own switch are all on. Everything is worked out on the phone; what people type is never sent.</p><SwitchHere k="handy" />
      <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}><button className="btn sm ghost" disabled={busy} onClick={() => void all(null, true)()}>Switch on every answer</button><button className="btn sm ghost" disabled={busy} onClick={() => void all(null, false)()}>Switch off every answer</button>
        <button className="btn sm ghost" disabled={busy || !d.undo} onClick={() => void save('Take back the last change.', reason => send('/admin/handy/undo', 'POST', { reason, id: d.log[0]?.id }))}>Take back the last change</button><TryAll /></div>{say}
      <p className="small muted">{waiting ? `${waiting} wait for something the app does not have yet. ` : ''}{d.people} {d.people === 1 ? 'person has' : 'people have'} made their own choices.</p></Card>
    <Person seen={seen} set={setSeen} />
    <Card title="The answers"><div className="row" style={{ gap: 8, flexWrap: 'wrap' }}><Search v={f.q} set={v => setF({ ...f, q: v })} ph="Find an answer" />
        <label>Part<select value={f.sec} onChange={e => setF({ ...f, sec: e.target.value })}><option value="">Every part</option>{SECTIONS.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label>Kind<select value={f.how} onChange={e => setF({ ...f, how: e.target.value as Filter['how'] })}><option value="">Every kind</option>{(Object.keys(HOW) as Handy['how'][]).map(k => <option key={k} value={k}>{HOW[k]}</option>)}</select></label>
        <label>State<select value={f.state} onChange={e => setF({ ...f, state: e.target.value as Filter['state'] })}><option value="">All</option><option value="on">On</option><option value="off">Off</option><option value="rules">With rules</option><option value="waits">Waiting</option></select></label></div>
      {f.sec ? <><p className="muted mt">{SECTIONS.find(s => s.id === f.sec)?.where}</p><SwitchHere k={partKey(f.sec)} /><div className="row mt" style={{ gap: 8 }}><button className="btn sm ghost" disabled={busy} onClick={() => void all(f.sec, true)()}>Switch on all of this part</button><button className="btn sm ghost" disabled={busy} onClick={() => void all(f.sec, false)()}>Switch off all of this part</button></div></> : null}
      {rows.length ? <table className="tbl mt"><thead><tr><th>Answer</th><th>Kind</th><th>Rules</th>{seen ? <th>{seen.person.name}</th> : null}<th>On</th></tr></thead><tbody>
        {rows.map(x => <Answer key={x.id} x={x} r={of(x.id)} d={d} seen={seen} busy={busy} open={open === x.id ? how : ''} show={h => show(x.id, h)} save={save} send={send} />)}</tbody></table> : <p className="muted mt">No answer fits.</p>}</Card>
    <Card title="Last changes">{d.log.length ? <table className="tbl"><thead><tr><th>When</th><th>Who</th><th>What</th></tr></thead><tbody>{d.log.map(l => <tr key={l.id}><td>{when(l.at)}</td><td>{l.name}</td><td>{l.what}</td></tr>)}</tbody></table> : <p className="muted">Nothing was changed yet.</p>}</Card></>;
}

type Save = ReturnType<typeof useSave>['save']; type Send = (path: string, method: string, body: unknown) => Promise<void>;
function Answer({ x, r, d, seen, busy, open, show, save, send }: { x: Handy; r: Rules; d: Desk; seen: Seen | null; busy: boolean; open: '' | 'rules' | 'try'; show: (h: 'rules' | 'try') => void; save: Save; send: Send }) {
  const { Pill, Toggle } = KIT; const wait = d.waits[x.id], at = `/admin/handy/${encodeURIComponent(x.id)}`, fixed = d.same.includes(x.id), now = Date.now(), live = running(r, now), end = endsAt(r); const [dirty, setDirty] = useState(false); const put = (n: Plain) => (reason: string) => send(at, 'PUT', { ...bodyOf(n, reason), was: r }); const say = (p: Plain) => `${p.on ? 'on' : 'off'}, ${rulesLine(p, d.states, d.nums[x.id], fixed) || 'everybody'}`; const line = rulesLine(r, d.states, d.nums[x.id], fixed);
  const w = seen ? { android: seen.why.android[x.id], ios: seen.why.ios[x.id], web: seen.why.web[x.id] } : null; const yes = (ok: boolean) => void save(ok ? `Second yes for ${x.name}: ${say(r.next!)}.` : `No to what waits for ${x.name}.`, reason => send(`${at}/second`, 'POST', { reason, yes: ok, was: r }));
  return <><tr><td><b>{x.name}</b> {x.uniq ? <Pill tone="violet">New idea</Pill> : null}<div className="small muted">{x.say}</div><div className="small muted">{secName(x.sec)}</div>{wait ? <div className="small">Waits: {wait}</div> : d.also?.[x.id] ? <div className="small">Helps only while this is on too: {d.also[x.id].join(', ')}</div> : null}
      <div className="row" style={{ gap: 6, marginTop: 4 }}><button className="btn sm ghost" aria-expanded={open === 'try'} onClick={() => show('try')}>Try it</button>{wait ? null : <button className="btn sm ghost" aria-expanded={open === 'rules'} onClick={() => show('rules')}>Rules</button>}
      </div>{r.next ? <div className="small" style={{ marginTop: 6 }}>Waits for a second yes: {say(r.next)}. Until then it stays as it is.{r.by === d.me ? ' You asked for it, so somebody else must say yes.' : ''}
        <div className="row" style={{ gap: 6, marginTop: 4 }}><button className="btn sm" disabled={busy || r.by === d.me} onClick={() => yes(true)}>Second yes</button><button className="btn sm ghost" disabled={busy} onClick={() => yes(false)}>{r.by === d.me ? 'Take it back' : 'No'}</button></div></div> : null}</td>
    <td>{HOW[x.how]}</td><td>{line || (r.on ? (x.how === 'staff' ? 'Staff' : 'Everybody') : 'None yet')}{end ? <div className="small muted">{live ? `Ends on ${when(end)}` : `Its days were over on ${when(end)}`}</div> : null}</td>{w ? <td>{whyLine(w)}</td> : null}
    <td><Toggle label={x.name} on={live} disabled={busy || !!wait || dirty} onClick={() => void save(`${live ? 'Switch off' : 'Switch on'}: ${x.name}.`, put({ ...r, on: !live }))} />{dirty ? <div className="small">Save or undo your changes first</div> : null}</td></tr>
    {open ? <tr><td colSpan={seen ? 5 : 4}>{open === 'try' ? <Try x={x} real={!!d.real?.includes(x.id)} /> : <RulesForm key={JSON.stringify(bodyOf(r, ''))} x={x} r={r} states={d.states} n={d.nums[x.id]} same={fixed} place={d.place.includes(x.id)} busy={busy} onDirty={setDirty} onSave={n => void save(`The rules of ${x.name}.`, put(n))} />}</td></tr> : null}</>;
}

const many = (l: string[], k: string) => (l.includes(k) ? l.filter(x => x !== k) : [...l, k]);
function RulesForm({ x, r, states, n, same: all, place, busy, onSave, onDirty }: { x: Handy; r: Rules; states: State[]; n?: Num; same: boolean; place: boolean; busy: boolean; onSave: (r: Rules) => void; onDirty: (v: boolean) => void }) {
  const [v, setV] = useState(r); const set = (p: Partial<Rules>) => setV({ ...v, ...p }); const num = (s: string, hi: number) => Math.max(0, Math.min(hi, Math.round(Number(s) || 0))); const same = JSON.stringify(bodyOf(v, '')) === JSON.stringify(bodyOf(r, '')); const people = x.how !== 'staff', who = people && !place;
  useEffect(() => { onDirty(!same); return () => onDirty(false); }, [same]);
  const [typed, setTyped] = useState(String(r.num || n?.usual || ''));
  return <div className="grid" style={{ gap: 12 }}>{all ? <p className="small muted">{place ? 'This is a rule of the ad place itself. While it is on it is the same for everybody, so what a business pays never depends on who looks.' : 'People can’t hide this one.'}</p> : null}
    {n ? <label>{n.label} (from {n.least} to {n.most}, usual {n.usual})<input inputMode="numeric" value={typed} onChange={e => { setTyped(e.target.value.replace(/\D/g, '').slice(0, 5)); set({ num: numOf(e.target.value.replace(/\D/g, ''), n) }); }} onBlur={() => setTyped(String(v.num || n.usual))} /></label> : null}
    {who ? <><label>Share of people: {v.share}%<input type="range" min={0} max={100} step={5} value={v.share} onChange={e => set({ share: num(e.target.value, 100) })} /></label>
    <fieldset><legend>States (none chosen: all of India)</legend><div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>{states.map(s => <label key={s.code} className="small"><input type="checkbox" checked={v.states.includes(s.code)} onChange={() => set({ states: many(v.states, s.code) })} /> {s.name}</label>)}</div></fieldset>
    <fieldset><legend>Kind of account (none chosen: every kind)</legend><div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>{KINDS.map(([k, n]) => <label key={k} className="small"><input type="checkbox" checked={v.kinds.includes(k)} onChange={() => set({ kinds: many(v.kinds, k) })} /> {n}</label>)}</div></fieldset>
    <fieldset><legend>Where (none chosen: both)</legend><div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>{PLACES.map(([k, n]) => <label key={k} className="small"><input type="checkbox" checked={v.places.includes(k)} onChange={() => set({ places: many(v.places, k) })} /> {n}</label>)}</div></fieldset>
    <label className="small"><input type="checkbox" checked={v.paid} onChange={e => set({ paid: e.target.checked })} /> Only for people with a paid plan</label></> : null}
    {people && !all ? <label className="small"><input type="checkbox" checked={v.own} onChange={e => set({ own: e.target.checked })} /> People may hide it for themselves</label> : null}
    {x.how === 'tool' ? <label>Uses a day for one person (0: no limit)<input inputMode="numeric" value={v.limit} onChange={e => set({ limit: num(e.target.value, 1000) })} /></label> : null}
    <label>Ends by itself after how many days (0: stays). A new number counts from now<input inputMode="numeric" value={v.days} onChange={e => set({ days: num(e.target.value, 365) })} /></label>
    <label className="small"><input type="checkbox" checked={v.two} onChange={e => set({ two: e.target.checked })} /> A second person must say yes to every change. Switching off never waits</label>
    <div className="row" style={{ gap: 8 }}><button className="btn" disabled={busy || same} onClick={() => onSave(v)}>Save</button><button className="btn ghost" disabled={same} onClick={() => { setV(r); setTyped(String(r.num || n?.usual || '')); }}>Undo my changes</button></div></div>;
}

function Box({ i, v, set }: { i: Inp; v: string | number; set: (v: string | number) => void }) {
  if (i.type === 'c') return <label>{i.label}<select value={String(v)} onChange={e => set(e.target.value)}>{i.opts!.map(o => <option key={o}>{o}</option>)}</select></label>;
  if (i.type === 'n') return <label>{i.label}: {Number(v).toLocaleString('en-IN')}<input type="range" min={i.min} max={i.max} step={i.step} value={Number(v)} onChange={e => set(Number(e.target.value))} /></label>;
  return <label>{i.label}{i.type === 'col' ? <input type="color" value={String(v)} onChange={e => set(e.target.value)} /> : <textarea rows={2} maxLength={2000} value={String(v)} onChange={e => set(e.target.value)} />}</label>;
}
/** The answer as people get it. "Use real numbers" fills in what LoopVib has at this moment, for the staff answers that can. */
function Try({ x, real }: { x: Handy; real: boolean }) {
  const { Bar } = KIT; const [v, setV] = useState<Record<string, string | number>>(first(x)); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const a = answer(x, v);
  const load = async () => { setBusy(true); setMsg(''); try { const r = await api<{ v: Record<string, string | number>; from: string }>(`/admin/handy/${encodeURIComponent(x.id)}/real`); setV({ ...v, ...r.v }); setMsg(r.from); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid" style={{ gap: 12 }}><div aria-live="polite"><h3 style={{ margin: 0 }}>{a.big}</h3><p>{a.sub}</p></div>{a.s ? <img src={picture(a.s)} alt="A small drawing of the answer" style={{ maxWidth: 320, width: '100%' }} /> : null}
    {a.b?.length ? <div className="grid" style={{ gap: 6 }}>{a.b.map((b, i) => <div key={i}><div className="row between small"><span>{b[0]}</span><b>{b[2] ?? ''}</b></div><Bar v={b[1]} max={1} /></div>)}</div> : null}{a.l?.length ? <ol>{a.l.map((t, i) => <li key={i}>{t}</li>)}</ol> : null}
    {real ? <div className="row" style={{ gap: 8 }}><button className="btn sm" disabled={busy} onClick={() => void load()}>Use real numbers</button></div> : null}{msg ? <p role="status" className="small">{msg}</p> : null}
    {x.ins.map(i => <Box key={i.k} i={i} v={v[i.k]} set={n => setV({ ...v, [i.k]: n })} />)}<div className="row"><button className="btn sm ghost" onClick={() => { setV(first(x)); setMsg(''); }}>Show the example</button></div></div>;
}
/** Every answer is run in this window with its example, with the ends of every box and with strange texts. */
function TryAll() {
  const [msg, setMsg] = useState(''); const run = () => { let runs = 0; const bad: string[] = []; for (const x of BOOK) { const r = faults(x); runs += r.runs; if (r.bad.length) bad.push(x.name); } setMsg(bad.length ? `${bad.length} answers have a fault: ${bad.join(', ')}` : `${BOOK.length} answers tried ${runs.toLocaleString('en-IN')} times, no fault.`); };
  return <><button className="btn sm ghost" onClick={run}>Try them all</button>{msg ? <span role="status" className="small">{msg}</span> : null}</>;
}
function Person({ seen, set }: { seen: Seen | null; set: (s: Seen | null) => void }) {
  const { Card, Pill } = KIT; const [who, setWho] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const look = async () => { setBusy(true); setMsg(''); try { set(await api<Seen>(`/admin/handy/person?q=${encodeURIComponent(who.trim())}`)); } catch (e) { set(null); setMsg((e as Error).message); } finally { setBusy(false); } }; const n = seen ? Object.keys(seen.why.android).filter(i => Object.values(seen.why).some(w => w[i] === '')).length : 0; const p = seen?.person;
  return <Card title="See it as a person" extra={p ? <Pill tone={n ? 'mint' : 'gray'}>{n} {n === 1 ? 'answer' : 'answers'}</Pill> : undefined}><p className="muted">Write a name with @. The list below then says for each answer whether this person sees it, and why not. Every look is in the activity record.</p>
    <form className="row" style={{ gap: 8, flexWrap: 'wrap' }} onSubmit={e => { e.preventDefault(); if (who.trim()) void look(); }}><input aria-label="Name with @" placeholder="@name" value={who} maxLength={60} onChange={e => setWho(e.target.value)} /><button className="btn sm" disabled={busy || !who.trim()}>Look</button>{p ? <button type="button" className="btn sm ghost" onClick={() => { set(null); setWho(''); }}>Close</button> : null}</form>
    {msg ? <p role="status" className="small">{msg}</p> : null}{p ? <p className="small">{p.name}, {KINDS.find(k => k[0] === p.kind)?.[1] ?? p.kind} account, {p.state || 'no state in the profile'}, {p.paid ? 'paid plan' : 'no paid plan'}. Parts that are open: {SECTIONS.filter(s => Object.values(seen!.parts).some(l => l.includes(s.id))).map(s => s.name).join(', ') || 'none'}.</p> : null}</Card>;
}
export const answerName = (id: string) => byId.get(id)?.name ?? id;

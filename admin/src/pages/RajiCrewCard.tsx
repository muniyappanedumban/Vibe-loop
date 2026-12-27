// RAJI skills, skill maker, crew and LoopVib research (server raji_crew.py; owner 21 Dec). GET/PUT /admin/raji/skills.
// The four on/off switches live in Feature registry (rajiSkills, rajiSkillMaker, rajiCrew, rajiLoopResearch), all OFF. This card sets the
// per-person skill limit, hides ready skills and adds skills for everybody. Skills only find, write and plan: they never send, pay or book.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { codeWord } from '../plainWords';

type Step = { do: string; arg: string };
type Skill = { id?: string; name: string; steps: Step[] };
type View = { limit: number; hidden: string[]; added: Skill[]; base: { id: string; name: string }[]; readyTotal: number; switches: string[] };
const ACTS = ['research', 'shop', 'draft', 'remind', 'plan'];

export default function RajiCrewCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<View | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const [name, setName] = useState(''); const [act, setAct] = useState('research'); const [arg, setArg] = useState('');
  useEffect(() => { api<View>('/admin/raji/skills').then(setD).catch(e => setMsg((e as Error).message)); }, []);
  const save = async (v: View) => {
    setBusy(true); setMsg('');
    try { await api('/admin/raji/skills', { method: 'PUT', body: { limit: v.limit, hidden: v.hidden, added: v.added } }); setD(await api<View>('/admin/raji/skills')); setMsg('Saved successfully.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  if (!d) return <Card title="Skills and crew">{msg ? <p>{msg}</p> : <p>Loading…</p>}</Card>;
  return <Card title="Skills and crew" extra={<Pill tone="mint">{d.readyTotal} ready skills</Pill>}>
    <p className="muted">Each person can also turn RAJI off for themselves.</p>
    <SwitchHere k={d.switches} />
    <label>Skills each person can keep<input type="number" min={1} max={1000} value={d.limit} onChange={e => setD({ ...d, limit: Math.max(1, Math.min(1000, Number(e.target.value) || 1)) })} /></label>
    <h4>Ready skill kinds</h4>
    {d.base.map(b => <label key={b.id} style={{ display: 'block' }}><input type="checkbox" checked={!d.hidden.includes(b.id)}
      onChange={e => setD({ ...d, hidden: e.target.checked ? d.hidden.filter(x => x !== b.id) : [...d.hidden, b.id] })} /> {b.name.replace('{kind}', 'shop kind').replace('{town}', 'town')}</label>)}
    <h4>Skills added for everybody ({d.added.length})</h4>
    {d.added.map((s, i) => <div key={s.id ?? i} style={{ display: 'flex', gap: 8, alignItems: 'center' }}><span>{s.name}: {s.steps.map(x => `${x.do} ${x.arg}`).join(' → ')}</span>
      <button type="button" className="btn sm" onClick={() => setD({ ...d, added: d.added.filter((_, j) => j !== i) })}>Remove</button></div>)}
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
      <input aria-label="Skill name" placeholder="Skill name" value={name} maxLength={80} onChange={e => setName(e.target.value)} />
      <select aria-label="Action" value={act} onChange={e => setAct(e.target.value)}>{ACTS.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select>
      <input aria-label="What, e.g. bakery in Salem" placeholder="What, e.g. bakery in Salem" value={arg} maxLength={200} onChange={e => setArg(e.target.value)} />
      <button type="button" className="btn sm" disabled={name.trim().length < 2} onClick={() => { setD({ ...d, added: [...d.added, { name: name.trim(), steps: [{ do: act, arg }] }] }); setName(''); setArg(''); }}>Add</button>
    </div>
    <div style={{ marginTop: 12 }}><button type="button" className="btn" disabled={busy} onClick={() => save(d)}>Save</button></div>
    {msg ? <p>{msg}</p> : null}
    <SharedSkills />
  </Card>;
}

/** Shared skills (raji_crew2.py, rajiSharedSkills): hide any skill a person shared. Also lists the part-2 switches (chains, shared, schedule, replies, prices). */
function SharedSkills() {
  type Sh = { id: string; name: string; by: string; users: number };
  const [d, setD] = useState<{ items: Sh[]; hidden: string[]; switches: string[] } | null>(null); const [msg, setMsg] = useState('');
  useEffect(() => { api<{ items: Sh[]; hidden: string[]; switches: string[] }>('/admin/raji/shared-skills').then(setD).catch(e => setMsg((e as Error).message)); }, []);
  const hide = async (id: string, off: boolean) => {
    if (!d) return; const hidden = off ? [...d.hidden, id] : d.hidden.filter(x => x !== id);
    try { await api('/admin/raji/shared-skills', { method: 'PUT', body: { hidden } }); setD({ ...d, hidden }); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); }
  };
  if (!d) return msg ? <p>{msg}</p> : null;
  return <div style={{ marginTop: 16 }}>
    <h4>More RAJI parts</h4>
    <p className="muted">Each person can turn each one off for themselves.</p>
    <SwitchHere k={d.switches} />
    <h4>Skills people shared ({d.items.length})</h4>
    {d.items.length ? d.items.map(x => <label key={x.id} style={{ display: 'block' }}><input type="checkbox" checked={!d.hidden.includes(x.id)} onChange={e => hide(x.id, !e.target.checked)} /> {x.name} · {x.users} using · {x.by}</label>)
      : <p>No shared skills yet.</p>}
    {msg ? <p>{msg}</p> : null}
  </div>;
}

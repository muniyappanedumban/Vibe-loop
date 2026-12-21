// RAJI skills, skill maker, crew and LoopVib research (server raji_crew.py; owner 21 Dec). GET/PUT /admin/raji/skills.
// The four on/off switches live in Feature registry (rajiSkills, rajiSkillMaker, rajiCrew, rajiLoopResearch), all OFF. This card sets the
// per-person skill limit, hides ready skills and adds skills for everybody. Skills only find, write and plan: they never send, pay or book.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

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
    <p>Switch each part on or off in Feature registry: {d.switches.map(s => <code key={s} style={{ marginRight: 6 }}>{s}</code>)}. All start OFF. Each person can also turn RAJI off.</p>
    <label>Skills each person can keep<input type="number" min={1} max={1000} value={d.limit} onChange={e => setD({ ...d, limit: Math.max(1, Math.min(1000, Number(e.target.value) || 1)) })} /></label>
    <h4>Ready skill kinds</h4>
    {d.base.map(b => <label key={b.id} style={{ display: 'block' }}><input type="checkbox" checked={!d.hidden.includes(b.id)}
      onChange={e => setD({ ...d, hidden: e.target.checked ? d.hidden.filter(x => x !== b.id) : [...d.hidden, b.id] })} /> {b.name.replace('{kind}', 'shop kind').replace('{town}', 'town')}</label>)}
    <h4>Skills added for everybody ({d.added.length})</h4>
    {d.added.map((s, i) => <div key={s.id ?? i} style={{ display: 'flex', gap: 8, alignItems: 'center' }}><span>{s.name}: {s.steps.map(x => `${x.do} ${x.arg}`).join(' → ')}</span>
      <button type="button" className="btn sm" onClick={() => setD({ ...d, added: d.added.filter((_, j) => j !== i) })}>Remove</button></div>)}
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
      <input placeholder="Skill name" value={name} maxLength={80} onChange={e => setName(e.target.value)} />
      <select value={act} onChange={e => setAct(e.target.value)}>{ACTS.map(a => <option key={a}>{a}</option>)}</select>
      <input placeholder="What, e.g. bakery in Salem" value={arg} maxLength={200} onChange={e => setArg(e.target.value)} />
      <button type="button" className="btn sm" disabled={name.trim().length < 2} onClick={() => { setD({ ...d, added: [...d.added, { name: name.trim(), steps: [{ do: act, arg }] }] }); setName(''); setArg(''); }}>Add</button>
    </div>
    <div style={{ marginTop: 12 }}><button type="button" className="btn" disabled={busy} onClick={() => save(d)}>Save</button></div>
    {msg ? <p>{msg}</p> : null}
  </Card>;
}

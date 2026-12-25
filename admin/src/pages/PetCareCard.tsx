// Pets: feelings, health signs, food and RAJI for pets (petMood, petHealth, petFood, rajiPets; all OFF). GET/PUT /admin/pets/care.
// Health and food open only with the name of the vet who checked both lists; a changed food asks for the check again.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { codeWord } from '../plainWords';

type Food = { name: string; words: string[]; verdicts: Record<string, string> };
type Cfg = { vet: { name: string; source: string; on: string; at: number } | null; foods: Food[]; builtIn: { name: string; verdicts: Record<string, string> }[]; signs: { name: string; level: string }[]; switches: Record<string, boolean>; note: string };
const ANIMALS = ['dog', 'cat', 'bird', 'rabbit', 'hamster', 'horse', 'fish', 'reptile']; const SAY: Record<string, string> = { fine: 'Fine', little: 'A little', never: 'Never' };

export default function PetCareCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Cfg | null>(null); const [vet, setVet] = useState(''); const [src, setSrc] = useState(''); const [on, setOn] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const [n, setN] = useState({ name: '', words: '', animal: 'dog', verdict: 'never' });
  const take = (r: Cfg) => { setD(r); setVet(r.vet?.name ?? ''); setSrc(r.vet?.source ?? ''); setOn(r.vet?.on ?? ''); };
  useEffect(() => { api<Cfg>('/admin/pets/care').then(take).catch(e => setMsg((e as Error).message)); }, []);
  const save = async (foods: Food[], vetName: string) => { setBusy(true); setMsg('');
    try { const r = await api<Cfg>('/admin/pets/care', { method: 'PUT', body: { vetName, vetSource: src.trim(), checkedOn: on, foods } }); take(r); setMsg(r.vet ? 'Saved. The vet check is written down.' : 'Saved. Health and food are closed until a vet check is written down.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const add = () => { if (!d) return; const name = n.name.trim(); const old = d.foods.find(f => f.name.toLowerCase() === name.toLowerCase()); const base = old?.verdicts ?? d.builtIn.find(f => f.name.toLowerCase() === name.toLowerCase())?.verdicts ?? {};
    const row = { name, words: n.words.split(',').map(w => w.trim()).filter(Boolean).slice(0, 8), verdicts: { ...base, [n.animal]: n.verdict } }; if (!row.words.length) row.words = old?.words ?? [name.toLowerCase()];
    save([...d.foods.filter(f => f !== old), row], vet.trim()); setN({ ...n, name: '', words: '' }); };
  const line = (v: Record<string, string>) => Object.entries(v).map(([a, x]) => `${a}: ${SAY[x] ?? x}`).join(', ');
  return <Card title="Pets: feelings, health signs, food and RAJI"> <SwitchHere k={['petMood', 'petHealth', 'petFood', 'rajiPets']} />
    {d ? <><p>{d.note}</p>
      <p>{Object.entries(d.switches).map(([k, v]) => `${k} ${v ? 'on' : 'off'}`).join(' · ')}. Change them under feature switches, for everyone or one person.</p>
      <div className="row" style={{ gap: 12 }}><label>Vet who checked both lists <input value={vet} maxLength={80} onChange={e => setVet(e.target.value)} /></label>
        <label>Source <input value={src} maxLength={200} placeholder="e.g. clinic, guideline" onChange={e => setSrc(e.target.value)} /></label>
        <label>Checked on <input type="date" value={on} onChange={e => setOn(e.target.value)} /></label>
        <button type="button" className="btn sm" disabled={busy} onClick={() => save(d.foods, vet.trim())}>{vet.trim() && src.trim() ? 'Write down the check' : 'Close health and food'}</button>
        <Pill tone={d.vet ? 'green' : 'gray'}>{d.vet ? `Checked by ${d.vet.name}, ${d.vet.on}, source: ${d.vet.source}` : 'Not checked: closed'}</Pill></div>
      <table className="tbl"><thead><tr><th>Food</th><th>Advice</th><th></th></tr></thead><tbody>
        {d.foods.map(f => <tr key={f.name}><td>{f.name}</td><td>{line(f.verdicts)}</td><td><button type="button" className="btn sm" disabled={busy} onClick={() => save(d.foods.filter(x => x !== f), vet.trim())}>Remove</button></td></tr>)}
        {d.builtIn.filter(f => !d.foods.some(x => x.name.toLowerCase() === f.name.toLowerCase())).map(f => <tr key={f.name}><td>{f.name}</td><td>{line(f.verdicts)}</td><td>Built in</td></tr>)}</tbody></table>
      <div className="row" style={{ gap: 12, marginTop: 12 }}><label>Food <input value={n.name} maxLength={60} onChange={e => setN({ ...n, name: e.target.value })} /></label><label>Other words, with commas <input value={n.words} onChange={e => setN({ ...n, words: e.target.value })} /></label>
        <label>Animal <select value={n.animal} onChange={e => setN({ ...n, animal: e.target.value })}>{ANIMALS.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select></label>
        <label>Advice <select value={n.verdict} onChange={e => setN({ ...n, verdict: e.target.value })}>{Object.entries(SAY).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <button type="button" className="btn sm" disabled={busy || n.name.trim().length < 2} onClick={add}>Add or change</button></div>
      <p>Health signs: {d.signs.map(s => `${s.name} (${s.level === 'vet' ? 'call a vet now' : 'watch'})`).join(', ')}.</p></> : null}
    {msg ? <p role="status">{msg}</p> : null}
  </Card>;
}

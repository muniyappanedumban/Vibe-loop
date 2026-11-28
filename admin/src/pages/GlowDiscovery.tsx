/* V2 registry (vlq #349): F002 TimeBox + F015 Discovery Reset limits. The ON/OFF switches are features.timeBox and
   features.discoveryReset in Switchboard (OFF by default); this page sets what users may choose once they are ON. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Mood = { key: string; label: string; emoji: string; category: string; weight: number; on: boolean };
type Cfg = { focus: { panels: string[] }; mood: { moods: Mood[]; maxItems: number }; timebox: { durations: number[]; customMaxMin: number; maxItems: number; photoSec: number }; reset: { scopes: string[] } };
const SCOPES: [string, string][] = [['history', 'Viewing history'], ['interests', 'Picked interests'], ['notInterested', 'Hidden posts & people']];

export function GlowDiscovery() {
  const { Card } = KIT;
  const [c, setC] = useState<Cfg | null>(null); const [dur, setDur] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const load = () => api<Cfg>('/admin/glow/discovery').then(x => { setC(x); setDur(x.timebox.durations.join(', ')); }).catch(e => setMsg((e as Error).message));
  useEffect(() => { load(); }, []);
  if (!c) return <Card title="Glow discovery"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const save = () => api<Cfg>('/admin/glow/discovery', { method: 'PUT', body: { timebox: { ...c.timebox, durations: dur.split(',').map(x => parseInt(x.trim(), 10)).filter(n => n > 0) }, reset: c.reset } })
    .then(x => { setC(x); setMsg('Saved'); }).catch(e => setMsg((e as Error).message));
  const t = c.timebox; const setT = (k: keyof Cfg['timebox'], v: number) => setC({ ...c, timebox: { ...t, [k]: v } });
  return (
    <div className="grid">
      <Card title="Mood Discovery (F001)">
        <p className="note">Turn it on with <b>features.moodDiscovery</b>. Higher weight shows first. Off moods are hidden; posts keep their mood tag.</p>
        <table><thead><tr><th>Mood</th><th>Emoji</th><th>Category</th><th>Weight</th><th>On</th><th /></tr></thead><tbody>
          {c.mood.moods.map((m, i) => { const up = (x: Partial<Mood>) => setC({ ...c, mood: { ...c.mood, moods: c.mood.moods.map((y, j) => j === i ? { ...y, ...x } : y) } });
            return <tr key={i}><td><input value={m.key} maxLength={30} onChange={e => up({ key: e.target.value, label: e.target.value })} /></td><td><input value={m.emoji} maxLength={4} style={{ width: 50 }} onChange={e => up({ emoji: e.target.value })} /></td>
              <td><input value={m.category} maxLength={20} onChange={e => up({ category: e.target.value })} /></td><td><input type="number" min={0} max={100} value={m.weight} style={{ width: 70 }} onChange={e => up({ weight: +e.target.value })} /></td>
              <td><input type="checkbox" checked={m.on} onChange={e => up({ on: e.target.checked })} /></td>
              <td><button className="btn sm ghost" onClick={() => setC({ ...c, mood: { ...c.mood, moods: c.mood.moods.filter((_, j) => j !== i) } })}>Remove</button></td></tr>; })}
        </tbody></table>
        <div className="row mt"><button className="btn sm ghost" onClick={() => setC({ ...c, mood: { ...c.mood, moods: [...c.mood.moods, { key: 'New mood', label: 'New mood', emoji: '', category: '', weight: 10, on: true }] } })}>Add mood</button>
          <label>Max Drops per mood <input type="number" min={1} max={200} value={c.mood.maxItems} onChange={e => setC({ ...c, mood: { ...c.mood, maxItems: +e.target.value } })} /></label></div>
      </Card>
      <Card title="TimeBox (F002)">
        <p className="note">Turn it on with <b>features.timeBox</b> in Switchboard. People pick a time and get a finite list — nothing more loads.</p>
        <label className="lbl">Time choices (minutes, comma separated)</label><input value={dur} onChange={e => setDur(e.target.value)} />
        <div className="row mt">
          <label>Custom up to (min) <input type="number" min={1} max={240} value={t.customMaxMin} onChange={e => setT('customMaxMin', +e.target.value)} /></label>
          <label>Max items <input type="number" min={1} max={200} value={t.maxItems} onChange={e => setT('maxItems', +e.target.value)} /></label>
          <label>Seconds per photo <input type="number" min={1} max={60} value={t.photoSec} onChange={e => setT('photoSec', +e.target.value)} /></label>
        </div>
      </Card>
      <Card title="Focus Viewing (F013)">
        <p className="note">Turn it on with <b>features.focusViewing</b>. Each viewer can then switch Focus on; it hides the panels ticked here.</p>
        {[['counts', 'Like / share counts'], ['sound', 'Sound chip'], ['products', 'Product tags'], ['reactionsStrip', 'Reaction strip'], ['sponsored', 'Sponsored posts (business decision)']].map(([k, l]) =>
          <label key={k} className="row"><input type="checkbox" checked={c.focus.panels.includes(k)} onChange={e => setC({ ...c, focus: { panels: e.target.checked ? [...c.focus.panels, k] : c.focus.panels.filter(x => x !== k) } })} /> {l}</label>)}
      </Card>
      <Card title="Discovery Reset (F015)">
        <p className="note">Turn the shortcut on with <b>features.discoveryReset</b>. The statutory history reset in Privacy always works, whatever this says.</p>
        {SCOPES.map(([k, l]) => <label key={k} className="row"><input type="checkbox" checked={c.reset.scopes.includes(k)} onChange={e => setC({ ...c, reset: { scopes: e.target.checked ? [...c.reset.scopes, k] : c.reset.scopes.filter(x => x !== k) } })} /> {l}</label>)}
      </Card>
      {msg ? <p className="small">{msg}</p> : null}
      <button className="btn prism" onClick={save}>Save</button>
    </div>
  );
}

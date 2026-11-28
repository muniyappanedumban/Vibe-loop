/* V2 registry (vlq #349): F002 TimeBox + F015 Discovery Reset limits. The ON/OFF switches are features.timeBox and
   features.discoveryReset in Switchboard (OFF by default); this page sets what users may choose once they are ON. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Cfg = { timebox: { durations: number[]; customMaxMin: number; maxItems: number; photoSec: number }; reset: { scopes: string[] } };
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
      <Card title="TimeBox (F002)">
        <p className="note">Turn it on with <b>features.timeBox</b> in Switchboard. People pick a time and get a finite list — nothing more loads.</p>
        <label className="lbl">Time choices (minutes, comma separated)</label><input value={dur} onChange={e => setDur(e.target.value)} />
        <div className="row mt">
          <label>Custom up to (min) <input type="number" min={1} max={240} value={t.customMaxMin} onChange={e => setT('customMaxMin', +e.target.value)} /></label>
          <label>Max items <input type="number" min={1} max={200} value={t.maxItems} onChange={e => setT('maxItems', +e.target.value)} /></label>
          <label>Seconds per photo <input type="number" min={1} max={60} value={t.photoSec} onChange={e => setT('photoSec', +e.target.value)} /></label>
        </div>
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

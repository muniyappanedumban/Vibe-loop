/* R114 port (from bb4708775, V2 #349): limits for the Glow discovery features. The ON/OFF switches stay on All switches (features.timeBox,
   discoveryReset, moodDiscovery, dailyDigest, momentCards, loopPulse, focusViewing; OFF unless turned on); this page sets what people may choose.
   GET/PUT /admin/glow/discovery (config perm; the server checks every range and keeps what isn't sent). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { parseList, emojiTooLong } from '../schedules';
import { MyAlgorithmCard } from './MyAlgorithmCard';

type Mood = { key: string; label: string; emoji: string; category: string; weight: number; on: boolean };
type Cfg = {
  timebox: { durations: number[]; customMaxMin: number; maxItems: number; photoSec: number }; reset: { scopes: string[] };
  digest: { hours: number[]; maxItems: number; categories: string[] }; moments: { maxExcerptSec: number; authorOnlyExcerpts: boolean };
  pulse: { windowHours: number; minCommenters: number; maxItems: number; excludeNewAccountsDays: number; excludeHeld: boolean };
  focus: { panels: string[] }; mood: { moods: Mood[]; maxItems: number };
};
const SCOPES: [string, string][] = [['history', 'Viewing history'], ['interests', 'Picked interests'], ['notInterested', 'Hidden posts and people']];
const PANELS: [string, string][] = [['counts', 'Like and view counts'], ['sound', 'Sound'], ['products', 'Products'], ['reactionsStrip', 'Reactions'], ['sponsored', 'Sponsored posts']];

export function GlowDiscovery() {
  const { Card } = KIT;
  const [c, setC] = useState<Cfg | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [dur, setDur] = useState(''); const [hours, setHours] = useState(''); const [cats, setCats] = useState(''); const [mood, setMood] = useState('');
  const take = (x: Cfg) => { setC(x); setDur(x.timebox.durations.join(', ')); setHours(x.digest.hours.join(', ')); setCats(x.digest.categories.join(', ')); };
  const load = useCallback(async () => { try { take(await api<Cfg>('/admin/glow/discovery')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!c) return <Card title="Glow discovery limits"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const save = async () => { setBusy(true); setMsg(null);
    try {
      take(await api<Cfg>('/admin/glow/discovery', { method: 'PUT', body: { ...c, timebox: { ...c.timebox, durations: parseList(dur).map(Number) },
        digest: { ...c.digest, hours: parseList(hours).map(Number), categories: parseList(cats) } } }));
      setMsg('Saved successfully.');
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const num = (label: string, v: number, min: number, max: number, set: (n: number) => void) =>
    <label className="row small">{label} <input type="number" min={min} max={max} value={v} onChange={e => set(+e.target.value)} /></label>;
  const tick = (list: string[], k: string, on: boolean) => on ? [...new Set([...list, k])] : list.filter(x => x !== k);
  return <div className="grid">
    <MyAlgorithmCard />
    <Card title="TimeBox">
      <p className="muted small">People pick a time and get a finite list; nothing more loads.</p> <SwitchHere k={'timeBox'} />
      <label className="row small">Time choices (minutes, comma separated, 1–6 values of 1–240) <input aria-label="TimeBox choices" value={dur} onChange={e => setDur(e.target.value)} /></label>
      <div className="row">{num('Custom up to (min)', c.timebox.customMaxMin, 1, 240, n => setC({ ...c, timebox: { ...c.timebox, customMaxMin: n } }))}
        {num('Max items', c.timebox.maxItems, 1, 200, n => setC({ ...c, timebox: { ...c.timebox, maxItems: n } }))}
        {num('Seconds per photo', c.timebox.photoSec, 1, 60, n => setC({ ...c, timebox: { ...c.timebox, photoSec: n } }))}</div>
    </Card>
    <Card title="Discovery Reset">
      <p className="muted small">What people may clear to start their feed fresh.</p> <SwitchHere k={'discoveryReset'} />
      {SCOPES.map(([k, l]) => <label key={k} className="row small"><input type="checkbox" checked={c.reset.scopes.includes(k)} onChange={e => setC({ ...c, reset: { scopes: tick(c.reset.scopes, k, e.target.checked) } })} /> {l}</label>)}
    </Card>
    <Card title="Daily Digest">
      <p className="muted small">A short summary of the day, once a day.</p> <SwitchHere k={'dailyDigest'} />
      <label className="row small">Hours people may pick (0–23, comma separated) <input aria-label="Digest hours" value={hours} onChange={e => setHours(e.target.value)} /></label>
      <label className="row small">Categories (comma separated, 1–40) <input aria-label="Digest categories" value={cats} onChange={e => setCats(e.target.value)} /></label>
      {num('Max items', c.digest.maxItems, 1, 50, n => setC({ ...c, digest: { ...c.digest, maxItems: n } }))}
    </Card>
    <Card title="Moment Cards">
      {num('Longest excerpt (s)', c.moments.maxExcerptSec, 3, 120, n => setC({ ...c, moments: { ...c.moments, maxExcerptSec: n } }))}
      <label className="row small"><input type="checkbox" checked={c.moments.authorOnlyExcerpts} onChange={e => setC({ ...c, moments: { ...c.moments, authorOnlyExcerpts: e.target.checked } })} /> Only the author may make excerpts</label>
    </Card>
    <Card title="Loop Pulse">
      <div className="row">{num('Window (hours)', c.pulse.windowHours, 1, 720, n => setC({ ...c, pulse: { ...c.pulse, windowHours: n } }))}
        {num('Min commenters', c.pulse.minCommenters, 1, 1000, n => setC({ ...c, pulse: { ...c.pulse, minCommenters: n } }))}
        {num('Max items', c.pulse.maxItems, 1, 100, n => setC({ ...c, pulse: { ...c.pulse, maxItems: n } }))}
        {num('Leave out accounts newer than (days)', c.pulse.excludeNewAccountsDays, 0, 365, n => setC({ ...c, pulse: { ...c.pulse, excludeNewAccountsDays: n } }))}</div>
      <label className="row small"><input type="checkbox" checked={c.pulse.excludeHeld} onChange={e => setC({ ...c, pulse: { ...c.pulse, excludeHeld: e.target.checked } })} /> Leave out held posts</label>
    </Card>
    <Card title="Focus Viewing">
      <p className="muted small">What stays visible in focus view.</p> <SwitchHere k={'focusViewing'} />
      {PANELS.map(([k, l]) => <label key={k} className="row small"><input type="checkbox" checked={c.focus.panels.includes(k)} onChange={e => setC({ ...c, focus: { panels: tick(c.focus.panels, k, e.target.checked) } })} /> {l}</label>)}
    </Card>
    <Card title={`Mood Discovery · ${c.mood.moods.length} moods`}>
      <p className="muted small">People give a Drop one of these moods. Higher weight shows first. A mood that is off or removed can't be chosen; posts keep their mood tag.</p> <SwitchHere k={'moodDiscovery'} />
      <table className="tbl"><thead><tr><th>Mood</th><th>Emoji</th><th>Category</th><th>Weight</th><th>On</th><th></th></tr></thead><tbody>
        {c.mood.moods.map((m, i) => { const up = (x: Partial<Mood>) => setC({ ...c, mood: { ...c.mood, moods: c.mood.moods.map((y, j) => j === i ? { ...y, ...x } : y) } });
          return <tr key={i}><td><input aria-label={`Mood ${i + 1}`} value={m.label} maxLength={30} onChange={e => up({ label: e.target.value })} /></td>
            <td><input aria-label={`Mood ${i + 1} emoji`} value={m.emoji} maxLength={24} onChange={e => up({ emoji: e.target.value })} />{emojiTooLong(m.emoji) ? <span className="small" role="status"> one emoji only</span> : null}</td>
            <td><input aria-label={`Mood ${i + 1} category`} value={m.category} maxLength={20} onChange={e => up({ category: e.target.value })} /></td>
            <td><input aria-label={`Mood ${i + 1} weight`} type="number" min={0} max={100} value={m.weight} onChange={e => up({ weight: +e.target.value })} /></td>
            <td><input type="checkbox" aria-label={`Mood ${i + 1} on`} checked={m.on} onChange={e => up({ on: e.target.checked })} /></td>
            <td><button className="btn sm ghost" disabled={c.mood.moods.length < 2} aria-label={`Remove mood ${m.label}`} onClick={() => setC({ ...c, mood: { ...c.mood, moods: c.mood.moods.filter((_, j) => j !== i) } })}>Remove</button></td></tr>; })}
      </tbody></table>
      <span className="row"><label className="small">New mood <input value={mood} maxLength={30} onChange={e => setMood(e.target.value)} /></label>
        <button className="btn sm ghost" disabled={!mood.trim() || c.mood.moods.length > 29 || c.mood.moods.some(m => m.key.toLowerCase() === mood.trim().toLowerCase())}
          onClick={() => { setC({ ...c, mood: { ...c.mood, moods: [...c.mood.moods, { key: mood.trim(), label: mood.trim(), emoji: '', category: '', weight: 0, on: true }] } }); setMood(''); }}>Add mood</button></span>
      {num('Max posts per mood', c.mood.maxItems, 1, 200, n => setC({ ...c, mood: { ...c.mood, maxItems: n } }))}
    </Card>
    <Card title="Save"><button className="btn sm" disabled={busy || c.mood.moods.some(m => emojiTooLong(m.emoji))} onClick={save}>Save discovery limits</button>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>
  </div>;
}

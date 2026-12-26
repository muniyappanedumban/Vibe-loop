/* Indian film songs (rights perm): one licence for many songs. Nothing can be switched on without the music company, the licence paper, a start and an end date,
   and a second person's approval; it stops by itself on the end date. Songs themselves are added on the Sounds page. Backend film_songs.py; features.filmSongs, OFF. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { ask } from '../Ask';
import { reasonOk } from '../simplePlaces';

type Song = { id: string; title: string; artist: string };
type Batch = { id: string; company: string; paper: string; startsAt: number; expiresAt: number; states: string[]; platforms: string[]; by: string; state: string; songs: Song[] };
const PLACES: [string, string][] = [['android', 'Android app'], ['ios', 'iPhone app'], ['web', 'Website']];
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const ist = (d: string, end = false) => new Date(`${d}T${end ? '23:59:59' : '00:00:00'}+05:30`).getTime();
const EMPTY = { company: '', paper: '', from: '', to: '', states: '', platforms: [] as string[], songs: [] as string[], mayTrim: false };

export function FilmSongs() {
  const { Card, Pill } = KIT; const q = useApi<{ on: boolean; batches: Batch[]; free: Song[] }>('/admin/film-songs');
  const [f, setF] = useState(EMPTY); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const run = async (what: string, go: (reason: string) => Promise<unknown>, done: string) => {
    const why = await ask(`${what}\nWhy? (5 characters or more; kept in the activity record)`); if (why === null) return;
    if (!reasonOk(why)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { await go(why.trim()); setMsg(done); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { q.reload(); setBusy(false); }
  };
  const flip = (k: 'platforms' | 'songs', v: string) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter(x => x !== v) : [...f[k], v] });
  const need = !f.company.trim() ? 'Write the music company.' : f.paper.trim().length < 3 ? 'Write the licence paper: its number, or a link to it.' : !f.from || !f.to ? 'Choose both dates.' : f.to <= f.from ? 'The end date must be after the start date.'
    : !f.songs.length ? 'Choose at least one song.' : !f.mayTrim ? 'People cut songs to fit a post, so the licence must allow trimming.' : null;
  const add = () => run(`Add this licence for ${f.songs.length} song${f.songs.length === 1 ? '' : 's'}.`, async reason => { await api('/admin/film-songs/batches', { method: 'POST', body: { company: f.company, paper: f.paper, startsAt: ist(f.from), expiresAt: ist(f.to, true), states: f.states.split(/[\s,]+/).filter(Boolean), platforms: f.platforms, soundIds: f.songs, mayTrim: f.mayTrim, reason } }); setF(EMPTY); }, 'Added. Another rights reviewer must approve it.');
  const d = q.data; const field = { display: 'grid', gap: 4 } as const;
  return <Card title="Indian film songs" extra={d ? <Pill tone={d.on ? 'green' : 'gray'}>{d.on ? 'Switched on' : 'Switched off'}</Pill> : null}>
    <p className="muted">A song is offered only with an approved licence between its two dates, and stops by itself on the end date. Turn the whole part on or off on the Features page (Indian film songs). A video already made with a song keeps its sound: take it down from the post if the company asks.</p>
    {msg ? <p role="status" className="small">{msg}</p> : null}
    {q.error ? <Off r={q} /> : !d ? <p className="muted">Loading…</p> : <>
      {!d.batches.length ? <p className="muted">No licences yet.</p> : <table><thead><tr><th>Music company</th><th>Dates</th><th>Where</th><th>Songs</th><th>State</th><th /></tr></thead><tbody>
        {d.batches.map(b => <tr key={b.id}><td><b>{b.company}</b><div className="small muted">{b.paper}</div></td><td>{day(b.startsAt)} to {day(b.expiresAt)}</td>
          <td>{b.states.length ? b.states.join(', ') : 'All of India'}<div className="small muted">{b.platforms.length ? PLACES.filter(([k]) => b.platforms.includes(k)).map(([, l]) => l).join(', ') : 'App and website'}</div></td>
          <td>{b.songs.length}<div className="small muted">{b.songs.slice(0, 3).map(s => s.title).join(', ')}</div></td><td><Pill tone={b.state === 'live' ? 'green' : b.state === 'waiting' || b.state === 'not started' ? 'amber' : 'red'}>{b.state}</Pill></td>
          <td>{b.state === 'waiting' || b.state === 'stopped' ? <button className="btn sm" disabled={busy} onClick={() => run(`Approve the licence from ${b.company}.`, reason => api(`/admin/film-songs/batches/${b.id}/approve`, { method: 'POST', body: { reason } }), 'Approved.')}>Approve</button> : null}{' '}
            {b.state === 'live' || b.state === 'waiting' || b.state === 'not started' ? <button className="btn sm danger" disabled={busy} onClick={() => run(`Stop all songs from this licence (${b.company}).`, reason => api(`/admin/film-songs/batches/${b.id}/stop`, { method: 'POST', body: { reason } }), 'Stopped.')}>Stop</button> : null}</td></tr>)}</tbody></table>}
      <h4>Add a licence</h4>
      <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
        <label style={field}>Music company<input value={f.company} maxLength={160} onChange={e => setF({ ...f, company: e.target.value })} /></label>
        <label style={field}>Licence paper (number or link)<input value={f.paper} maxLength={300} onChange={e => setF({ ...f, paper: e.target.value })} /></label>
        <label style={field}>Start date<input type="date" value={f.from} onChange={e => setF({ ...f, from: e.target.value })} /></label>
        <label style={field}>End date<input type="date" value={f.to} onChange={e => setF({ ...f, to: e.target.value })} /></label>
        <label style={field}>Only these states (empty: all of India)<input value={f.states} placeholder="TN, KL" onChange={e => setF({ ...f, states: e.target.value })} /></label>
      </div>
      <fieldset style={{ border: 0, padding: 0, marginTop: 12 }}><legend>Only in (none ticked: everywhere)</legend>{PLACES.map(([k, l]) => <label key={k} style={{ marginRight: 16 }}><input type="checkbox" checked={f.platforms.includes(k)} onChange={() => flip('platforms', k)} /> {l}</label>)}</fieldset>
      <fieldset style={{ border: 0, padding: 0, marginTop: 12, maxHeight: 220, overflowY: 'auto' }}><legend>Songs (from the Sounds page, not under a licence yet)</legend>{!d.free.length ? <p className="muted">No songs to choose. Add them on the Sounds page first.</p> : d.free.map(s => <label key={s.id} style={{ display: 'block' }}><input type="checkbox" checked={f.songs.includes(s.id)} onChange={() => flip('songs', s.id)} /> {s.title}{s.artist ? `, ${s.artist}` : ''}</label>)}</fieldset>
      <label style={{ display: 'block', marginTop: 12 }}><input type="checkbox" checked={f.mayTrim} onChange={e => setF({ ...f, mayTrim: e.target.checked })} /> The licence allows cutting a song to fit a post</label>
      {need ? <p className="muted small">{need}</p> : null}<button className="btn mt" disabled={busy || !!need} onClick={add}>{busy ? 'Saving…' : 'Add licence'}</button></>}
  </Card>;
}

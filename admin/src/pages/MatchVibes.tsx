/* Match Vibes (L998, features.matchVibes OFF): matches whose fan room opens 60 min before the start and closes 6 h after.
   NO betting, odds, money predictions or fantasy points: the room says so to every fan. GET/PUT /admin/match-vibes (content.read / content.write, kept in the history);
   POST /admin/match-vibes/{id}/ban keeps one person out of one room. */
import { PersonBox } from './PersonBox';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { MatchMessages } from './CheckCards';

type Match = { id?: string; sport: string; home: string; away: string; startAt: number; venue: string; state?: string };
const SPORTS = ['cricket', 'football', 'kabaddi', 'hockey', 'badminton', 'tennis', 'chess', 'other'];
const local = (ms: number) => { const d = new Date(ms - new Date().getTimezoneOffset() * 60000); return d.toISOString().slice(0, 16); };

export function MatchVibesPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ items: Match[] }>('/admin/match-vibes');
  const [items, setItems] = useState<Match[]>([]); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const [ban, setBan] = useState<{ id: string; user: string }>({ id: '', user: '' });
  useEffect(() => { if (r.data) setItems(r.data.items); }, [r.data]);
  const set = (i: number, k: keyof Match, v: string | number) => setItems(x => x.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  const save = async () => {
    if (items.some(m => m.home.trim().length < 2 || m.away.trim().length < 2 || !m.startAt)) return setMsg('Each match needs two teams and a start time');
    setBusy(true); setMsg(null);
    try { await api('/admin/match-vibes', { method: 'PUT', body: { items: items.map(({ state: _s, ...m }) => m) } }); setMsg('Saved successfully.'); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Not saved'); } finally { setBusy(false); }
  };
  const keepOut = async () => {
    try { await api(`/admin/match-vibes/${ban.id}/ban`, { method: 'POST', body: { userId: ban.user.trim(), on: true } }); setMsg('Kept out of that room'); } catch (e: any) { setMsg(e?.message ?? 'Not saved'); }
  };
  return <Card title="Match Vibes"><p className="muted small">Fan rooms for matches. No betting, odds or fantasy points.</p> <SwitchHere k={'matchVibes'} />
    <Gate rs={[r]}>{() => <>
      <table><thead><tr><th>Sport</th><th>Home</th><th>Away</th><th>Start</th><th>Venue</th><th>Room</th><th /></tr></thead><tbody>
        {items.map((m, i) => <tr key={m.id ?? `new${i}`}>
          <td><select aria-label="Sport" value={m.sport} onChange={e => set(i, 'sport', e.target.value)}>{SPORTS.map(s => <option key={s} value={s}>{codeWord(s)}</option>)}</select></td>
          <td><input aria-label="Home team" value={m.home} maxLength={60} onChange={e => set(i, 'home', e.target.value)} /></td>
          <td><input aria-label="Away team" value={m.away} maxLength={60} onChange={e => set(i, 'away', e.target.value)} /></td>
          <td><input aria-label="Start time" type="datetime-local" value={m.startAt ? local(m.startAt) : ''} onChange={e => set(i, 'startAt', new Date(e.target.value).getTime() || 0)} /></td>
          <td><input aria-label="Venue" value={m.venue} maxLength={80} onChange={e => set(i, 'venue', e.target.value)} /></td>
          <td className="small muted">{m.state ?? 'new'}</td>
          <td><button className="btn sm ghost" onClick={() => setItems(x => x.filter((_, j) => j !== i))}>Remove</button></td>
        </tr>)}
      </tbody></table>
      <div className="row" style={{ gap: 8, marginTop: 8 }}>
        <button className="btn sm ghost" disabled={items.length >= 300} onClick={() => setItems(x => [...x, { sport: 'cricket', home: '', away: '', startAt: 0, venue: '' }])}>Add a match</button>
        <button className="btn ink" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      </div>
      <div className="row" style={{ gap: 8, marginTop: 12 }}>
        <select aria-label="Match" value={ban.id} onChange={e => setBan(b => ({ ...b, id: e.target.value }))}><option value="">Keep a person out of…</option>{items.filter(m => m.id).map(m => <option key={m.id} value={m.id}>{`${m.home} vs ${m.away}`}</option>)}</select>
        <PersonBox aria-label="Person's id" placeholder="Name, @name or ID" value={ban.user} onChange={e => setBan(b => ({ ...b, user: e.target.value }))} />
        <button className="btn sm ghost" disabled={!ban.id || ban.user.trim().length < 3} onClick={keepOut}>Keep out</button>
      </div>
      {msg && <p className="note">{msg}</p>}
      <MatchMessages matches={items} />
    </>}</Gate>
  </Card>;
}

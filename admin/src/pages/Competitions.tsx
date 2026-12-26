/* R78 competitions (competitions.py, features.competitions OFF). Only the games of skill two phones can play against each other: the server refuses the dice games. */
import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import { KIT } from '../App';
import { istToMs } from '../schedules';

type Comp = { id: string; title: string; kind: string; teamMin: number; teamMax: number; entryMax: number; status: string; startsAt: number | null; entries: number };
type Side = { id: string; name: string } | null;
type Match = { id: string; round: number; a: Side; b: Side; winner: Side; state: string };
const STATE: Record<string, string> = { decided: 'Decided', playing: 'Being played', waiting: 'Waiting for players', empty: 'Nobody reached it', needs_staff: 'You decide: these two can\'t play each other' };
const NEXT: Record<string, [string, string][]> = { draft: [['open', 'Open entries'], ['cancel', 'Cancel it']], open: [['start', 'Start'], ['cancel', 'Cancel it']], running: [['cancel', 'Cancel it']] };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const GAMES = [['chess', 'Chess'], ['carrom', 'Carrom'], ['badminton', 'Badminton'], ['volleyball', 'Volleyball'], ['footballmatch', 'Football match']];      // only games where the server checks or plays every move
const EMPTY = { game: 'chess', title: '', kind: 'solo', teamMin: '2', teamMax: '5', entryMax: '64', startsAt: '', adultsOnly: true };

export function Competitions() {
  const { Card, Pill } = KIT;
  const [items, setItems] = useState<Comp[] | null>(null); const [one, setOne] = useState<(Comp & { matches: Match[] }) | null>(null);
  const [f, setF] = useState(EMPTY); const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => api<{ items: Comp[] }>('/admin/competitions').then(r => setItems(r.items)).catch(e => setMsg((e as Error).message)), []);
  const open = (id: string) => api<Comp & { matches: Match[] }>(`/admin/competitions/${id}`).then(setOne).catch(e => setMsg((e as Error).message));
  useEffect(() => { void load(); }, [load]);
  const why = reason.trim().length >= 5;
  const post = async (path: string, body: object, done: string, id?: string) => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/competitions${path}`, { method: 'POST', body: { ...body, reason: reason.trim() } }); setReason(''); setMsg(done); if (!path) setF(EMPTY); await load(); if (id) await open(id); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const team = f.kind === 'team';
  const make = () => post('', { game: f.game, title: f.title.trim(), kind: f.kind, teamMin: team ? Number(f.teamMin) : 1, teamMax: team ? Number(f.teamMax) : 1, entryMax: Number(f.entryMax), startsAt: istToMs(f.startsAt) ?? null, adultsOnly: f.adultsOnly }, 'Made. Open its entries when you are ready.');
  return <>
    <Card title="Reason for what you do next"><input aria-label="Reason" maxLength={300} placeholder="At least 5 letters. It is kept in the audit log." value={reason} onChange={e => setReason(e.target.value)} />{msg ? <p className="small" role="status">{msg}</p> : null}</Card>
    <Card title="Competitions">{!items ? <p className="small">{msg ? 'This part could not be loaded.' : 'Loading…'}</p> : !items.length ? <p className="small">None yet.</p> :
      <div className="tablewrap"><table><thead><tr><th>Title</th><th>Entries</th><th>Starts</th><th>Status</th><th /></tr></thead><tbody>{items.map(c => <tr key={c.id}><td>{c.title}</td><td>{c.entries} of {c.entryMax}</td><td>{c.startsAt ? when(c.startsAt) : 'Not set'}</td><td><Pill tone={c.status === 'running' ? 'mint' : 'amber'}>{c.status}</Pill></td>
        <td className="row">{(NEXT[c.status] ?? []).map(([a, l]) => <button key={a} className="btn sm ghost" disabled={busy || !why} onClick={() => post(`/${c.id}/${a}`, {}, 'Done.', one?.id)}>{l}</button>)}<button className="btn sm ghost" onClick={() => open(c.id)}>Matches</button></td></tr>)}</tbody></table></div>}</Card>
    {one ? <Card title={`Matches in ${one.title}`}>{!one.matches.length ? <p className="small">Matches appear when it starts.</p> : <div className="tablewrap"><table><thead><tr><th>Round</th><th>Players</th><th>Result</th><th /></tr></thead><tbody>{one.matches.map(m => <tr key={m.id}><td>{m.round}</td><td>{[m.a, m.b].map(s => s?.name).filter(Boolean).join(' and ') || 'Not decided yet'}</td><td>{m.winner ? `${m.winner.name} won` : STATE[m.state] ?? m.state}</td>
      <td className="row">{one.status === 'running' && m.a && m.b && (m.state === 'playing' || m.state === 'needs_staff') ? [m.a, m.b].map(s => <button key={s.id} className="btn sm ghost" disabled={busy || !why} onClick={() => post(`/${one.id}/matches/${m.id}/decide`, { winnerEntry: s.id }, 'Decided.', one.id)}>{s.name} wins</button>) : null}</td></tr>)}</tbody></table></div>}</Card> : null}
    <Card title="New competition"><div className="fgrid">
      <label><small>Title</small><input maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /></label>
      <label><small>Game</small><select value={f.game} onChange={e => setF({ ...f, game: e.target.value })}>{GAMES.map(([id, l]) => <option key={id} value={id}>{l}</option>)}</select></label>
      <label><small>Who enters</small><select value={f.kind} onChange={e => setF({ ...f, kind: e.target.value })}><option value="solo">One person</option><option value="team">Teams</option></select></label>
      {team ? <><label><small>Smallest team</small><input type="number" min={1} max={200} value={f.teamMin} onChange={e => setF({ ...f, teamMin: e.target.value })} /></label><label><small>Largest team</small><input type="number" min={1} max={200} value={f.teamMax} onChange={e => setF({ ...f, teamMax: e.target.value })} /></label></> : null}
      <label><small>Most entries</small><input type="number" min={2} max={1024} value={f.entryMax} onChange={e => setF({ ...f, entryMax: e.target.value })} /></label>
      <label><small>Starts (India time, shown to people; you start it)</small><input type="datetime-local" value={f.startsAt} onChange={e => setF({ ...f, startsAt: e.target.value })} /></label>
      <label><small>Age</small><select value={f.adultsOnly ? 'a' : 't'} onChange={e => setF({ ...f, adultsOnly: e.target.value === 'a' })}><option value="a">18 and over</option><option value="t">Under 18 only</option></select></label></div>
      <button className="btn sm mt" disabled={busy || !why || f.title.trim().length < 3} onClick={make}>Make it</button></Card></>;
}

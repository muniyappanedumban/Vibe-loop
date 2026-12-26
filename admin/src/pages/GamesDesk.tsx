/* R51 Games desk (owner, confirmed 2 Dec). The 30 games come from the server's registry (GET /games/registry: the same list the app
   ships), never from a list in this page. For each game: its own switch (features.game_<id>, OFF until set exactly true here), and a
   mode: on, read only, maintenance or off (feature modes: the server answers 503 with a notice in maintenance). Above them all, the
   chats master (features.chatGames). Players and minutes are each game's own rules (shown); a person can also turn a game off for
   themselves in the app. Switch changes live in the base layer (versioned, kept in the history, put back on All switches); mode changes need a reason
   and are kept in the history by the server. Voice rooms are a separate R51 item; anonymous rooms stay adults-only and OFF. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, useSettingsChanged } from '../api';
import { KIT } from '../App';
import { ArcadeRules } from './ArcadeRules';
import { GameQuestions, Missions } from './ListDesks';

type Layer = Record<string, unknown>;
type Game = { id: string; name: string; group: string; modes: string[]; min: number; max: number; minutes: number; rules: string[]; voice: boolean; judged: boolean; retired?: boolean; aliasOf?: string | null };
type Mode = { mode: string; reason?: string };
type Tune = { strength: number | null; timeBudgetMs: number | null; by?: string; at?: number; reason?: string };
const GROUPS: Record<string, string> = { nostalgic: 'Indian nostalgic', childhood: 'Childhood', social: 'Social' };
const MODES = ['on', 'read_only', 'maintenance', 'off'] as const;

export function GamesDesk() {
  const { Card, Pill, Toggle } = KIT;
  const [games, setGames] = useState<Game[] | null>(null); const [base, setBase] = useState<Layer | null>(null); const [modes, setModes] = useState<Record<string, Mode>>({});
  const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState(''); const [tunes, setTunes] = useState<Record<string, Tune>>({}); const [used, setUsed] = useState<Record<string, string[]>>({}); const [draft, setDraft] = useState<{ strength: string; time: string }>({ strength: '', time: '' }); const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const load = useCallback(async () => {
    try {
      setGames(await api<Game[]>('/games/registry'));
      const l = await api<{ layers: Record<string, Layer> }>('/admin/config/layers'); setBase(l.layers.base ?? {});
      setModes(await api<Record<string, Mode>>('/admin/features/modes'));
      const t = await api<{ items: Record<string, Tune>; used?: Record<string, string[]> }>('/admin/games/tuning'); setTunes(t.items); setUsed(t.used ?? {}); setErr(null);
    } catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]); useSettingsChanged(load);
  const feats = (base?.features ?? {}) as Record<string, unknown>;
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(done); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  // D3: an old name of this game's switch (game_mokshapatam for game_snakeladder) is turned off with it, so OFF really is off.
  const olds = (k: string) => (games ?? []).filter(g => g.aliasOf && `game_${g.aliasOf}` === k).map(g => `game_${g.id}`);
  const setFeat = (k: string, v: boolean) => run(() => api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...feats, [k]: v, ...(v ? {} : Object.fromEntries(olds(k).map(o => [o, false]))) } } }), `${k}: ${v ? 'ON' : 'OFF'}`);
  const setMode = (k: string, mode: string) => run(() => api(`/admin/features/modes/${k}`, { method: 'PUT', body: { mode, reason: reason.trim() } }), `${k}: ${mode.replace('_', ' ')}`);
  const setTune = (id: string) => run(() => api(`/admin/games/tuning/${id}`, { method: 'PUT', body: { strength: draft.strength ? Number(draft.strength) : null, timeBudgetMs: draft.time ? Number(draft.time) : null, reason: reason.trim() } }), `${id}: difficulty saved`);
  const resetTune = (id: string) => run(() => api(`/admin/games/tuning/${id}/reset`, { method: 'POST', body: { reason: reason.trim() } }), `${id}: back to its defaults`);
  const shown = useMemo(() => (games ?? []).filter(g => !g.aliasOf).filter(g => !q || g.name.toLowerCase().includes(q.toLowerCase()) || g.group.includes(q.toLowerCase())), [games, q]);
  if (!games || !base) return <Card title="Games"><p className="muted">{err ?? 'Loading…'}</p></Card>;
  const master = feats.chatGames === true; const ok = reason.trim().length >= 5;
  const allOn = games.filter(g => !g.aliasOf).every(g => feats[`game_${g.id}`] === true);

  return (
    <div className="grid">
      <Card title="Games in chats" extra={<Pill tone={master ? 'mint' : 'amber'}>{master ? 'ON' : 'OFF'}</Pill>}>
        <p className="muted">The first switch is for all games: with it off, nobody can start or play any. A game shows to a person only
          while that switch and its own switch are on and they haven't turned it off for themselves. All {games.filter(g => !g.aliasOf).length} games start OFF.</p>
        <div className="row">
          <Toggle on={master} disabled={busy} label="Games master" onClick={() => setFeat('chatGames', !master)} />
          <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...feats, ...Object.fromEntries(games.map(g => [`game_${g.id}`, !allOn])) } } }), allOn ? 'All games OFF' : 'All games ON')}>
            {allOn ? 'Turn every game off' : 'Turn every game on'}</button>
        </div>
        <label className="small">Reason for a mode change (5–300 characters, kept in the history) <input aria-label="Reason" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
        {msg ? <p className="muted">{msg}</p> : null}
      </Card>
      <ArcadeRules />
      <Card title={`Games · ${shown.length}`}>
        <input aria-label="Search games" placeholder="Search by name or group" value={q} onChange={e => setQ(e.target.value)} />
        <table className="tbl"><thead><tr><th>Game</th><th>Group</th><th>Players</th><th>Minutes</th><th>Play</th><th>On</th><th>Mode</th></tr></thead>
          <tbody>{shown.map(g => { const k = `game_${g.id}`; const on = feats[k] === true || (feats[k] === undefined && olds(k).some(o => feats[o] === true));   /* D3: an old name saved alone still opens the game */ const m = modes[k]?.mode ?? 'on';
            return [<tr key={g.id}>
              <td><button className="btn sm ghost" onClick={() => { setOpen(open === g.id ? null : g.id); setDraft({ strength: '', time: '' }); }}>{g.name}</button>{g.voice ? <Pill tone="gray">voice</Pill> : null}{g.retired ? <Pill tone="amber">retired · kept, OFF</Pill> : null}</td>
              <td>{GROUPS[g.group] ?? g.group}</td><td>{g.min === g.max ? g.min : `${g.min}–${g.max}`}</td><td>{g.minutes}</td>
              <td className="small">{g.modes.join(', ')}{g.judged ? ' · judged' : ''}</td>
              <td><Toggle on={on && !g.retired} disabled={busy || !!g.retired} label={`${g.name} on`} onClick={() => setFeat(k, !on)} /></td>
              <td><select aria-label={`${g.name} mode`} value={m} disabled={busy || !ok} onChange={e => setMode(k, e.target.value)}>
                {MODES.map(x => <option key={x} value={x}>{x.replace('_', ' ')}</option>)}</select></td>
            </tr>, open === g.id ? <tr key={`${g.id}-r`}><td colSpan={7}><ol className="small">{g.rules.map((r, i) => <li key={i}>{r}</li>)}</ol>
              {modes[k]?.reason ? <p className="muted small">Mode reason: {modes[k].reason}</p> : null}
              {!used[g.id] ? <p className="muted small">This game has no computer strength to set.</p> : <div className="row small" aria-label={`${g.name} difficulty (admin only)`}>
                <strong>Difficulty (admin only, never shown to people)</strong>
                <span className="muted">Now: strength {tunes[g.id]?.strength ?? 'default (5, the hardest)'}{used[g.id].includes('timeBudgetMs') ? ` · time per move ${tunes[g.id]?.timeBudgetMs ? `${tunes[g.id].timeBudgetMs} ms` : 'default'}` : ''}{tunes[g.id]?.by ? ` · ${tunes[g.id].by}` : ''}</span>
                <select aria-label={`${g.name} strength`} value={draft.strength} onChange={e => setDraft({ ...draft, strength: e.target.value })}>
                  <option value="">strength: default</option>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>strength {n}</option>)}</select>
                {used[g.id].includes('timeBudgetMs') ? <input aria-label={`${g.name} time budget ms`} type="number" min={200} max={2000} placeholder="ms per move (200–2000)" value={draft.time} onChange={e => setDraft({ ...draft, time: e.target.value })} /> : null}
                <button className="btn sm" disabled={busy || !ok || (!draft.strength && !draft.time)} onClick={() => setTune(g.id)}>Save difficulty</button>
                <button className="btn sm ghost" disabled={busy || !ok || !tunes[g.id]} onClick={() => resetTune(g.id)}>Back to defaults</button>
              </div>}</td></tr> : null];
          })}</tbody></table>
        <p className="muted small">Difficulty needs the same reason; it is kept in the history, and people never see a level. A game being played takes it up the next time it is opened. Mode needs a reason above. Maintenance shows the game as under maintenance; read only lets running games be seen but not played.
          Each switch's full history (and put back) is on All switches.</p>
      </Card>
      <GameQuestions />
      <Missions />
    </div>
  );
}

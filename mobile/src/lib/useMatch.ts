// One server-judged game between people on different phones (chat_games.py). The server rolls, checks and decides; the screen shows what it says.
import { useCallback, useEffect, useState } from 'react';
import { AppState } from 'react-native';
import { call } from './api';
import { same, scope } from './accountScope';
import { onEvent } from './realtime';
import { newer, type Match } from './matchRules';

export function useMatch<S>(id: string | undefined, navigation?: any) {
  const [g, setG] = useState<Match<S> | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const path = id ? `/games/${encodeURIComponent(id)}` : null;
  const load = useCallback((): Promise<void> => { if (!path) return Promise.resolve(); const who = scope();
    return call<Match<S>>('GET', path).then(r => { if (same(who)) { setG(x => newer(x, r)); setMsg(null); } }).catch(e => { if (same(who)) setMsg(e?.message ?? 'Could not load'); }); }, [path]);
  useEffect(() => {
    if (!path) return; setG(null); load();
    const off = onEvent('game.updated', ev => { if (ev?.gameId === id) load(); });
    const back = navigation?.addListener?.('focus', load), front = AppState.addEventListener('change', s => { if (s === 'active') load(); });   // an event can be missed while the phone sleeps
    return () => { off(); back?.(); front.remove(); };
  }, [path, id, load, navigation]);
  const send = async (move: object): Promise<boolean> => {   // false: not played
    if (!g || busy || !path) return false; setBusy(true); setMsg(null); const who = scope();
    try { const r = await call<Match<S>>('POST', `${path}/move`, { version: g.version, move }); if (same(who)) setG(x => newer(x, r)); return true; }
    catch (e: any) { await load(); if (same(who)) setMsg(e?.message ?? 'Move not sent'); return false; } finally { setBusy(false); }
  };
  return { g, msg, busy, load, send };
}

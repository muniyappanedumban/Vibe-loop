// Live play between two phones (POST /games/{id}/tick → game.tick): each phone runs its own side and sends what happened there.
// An event is sent again every second until the other side answers with a newer one, so a lost message never stops the game.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useRef, useState, type MutableRefObject } from 'react';
import { call, useSession } from './api';
import { t as $t } from './config';
import { useMatch } from './useMatch';
import { onEvent } from './realtime';
import { sendOldest } from './inOrder';

export type Live = { n: number; v: number[] };
/** Where the talk between the phones stands: kept on this phone so that a restart goes on from there. */
export type Talk = { n: number; held: Live | null; /** Not yet accepted by the referee of a competition, oldest first. */ wait?: Live[] };
export function useGameLink(id: string | undefined, on: boolean, from: MutableRefObject<Talk>, got: (m: Live) => void, at: (p: number[]) => void, others = 1, refused?: (m: Live, later: Live[]) => void, /** Given: every event goes to the server in order; called when one was accepted. */ accepted?: () => void) {
  const seq = useRef(0), heard = useRef<Record<string, number>>({}); const [here, setHere] = useState(true);
  const cb = useRef({ got, at, refused, accepted }); cb.current = { got, at, refused, accepted }; const match = useRef(id); match.current = id;
  const post = useCallback((m: object) => { if (id) call('POST', `/games/${encodeURIComponent(id)}/tick`, { seq: ++seq.current, m }).catch(e => {
    if (e?.status === 422 && from.current.held && (m as Live).n === from.current.n) cb.current.refused?.(from.current.held, []);   // a competition's referee: that can't have happened
    if (e?.status === 409 && from.current.held && (m as Live).n === from.current.n) from.current = { n: from.current.n - 1, held: null };   // the other phone was first: its event comes again
  }); }, [id]);
  const busy = useRef(false); const pump = useCallback(async () => {
    if (!id || busy.current) return; busy.current = true;
    try { while (match.current === id && await sendOldest(from, m => call('POST', `/games/${encodeURIComponent(id)}/tick`, { seq: ++seq.current, m }), (m, later) => cb.current.refused?.(m, later))) if (match.current === id) cb.current.accepted?.(); }
    finally { busy.current = false; }
  }, [id]);
  useEffect(() => {
    if (!id || !on) return; const began = Date.now(); heard.current = {}; seq.current = 0;
    const off = onEvent('game.tick', (ev: any) => {
      if (ev?.gid !== id) return; heard.current[ev.from] = Date.now(); const m = ev.m ?? {};
      if (Array.isArray(m.p)) cb.current.at(m.p);
      if (Array.isArray(m.v) && m.n > from.current.n) { from.current = { n: m.n, held: null }; cb.current.got(m); }
    });
    const t = setInterval(() => { if (from.current.wait?.length) pump(); else if (from.current.held) post(from.current.held); const now = Date.now(); setHere(now - began < 10_000 || Object.values(heard.current).filter(x => now - x < 10_000).length >= others); }, 1000);
    return () => { off(); clearInterval(t); };
  }, [id, on, post, pump, others]);
  /** Something happened on my side. */
  const send = (v: number[]) => { const n = from.current.n + 1, held = { n, v }; if (accepted) { from.current = { n, held, wait: [...(from.current.wait ?? []), held] }; pump(); } else { from.current = { n, held }; post(held); } };
  /** Where I stand: not repeated when lost. */
  const stand = (p: number[]) => post({ p });
  /** Counts only once the server has said yes. */
  const claim = (v: number[]) => { const n = from.current.n + 1; return call('POST', `/games/${encodeURIComponent(id ?? '')}/tick`, { seq: ++seq.current, m: { n, v } }).then(() => { from.current = { n, held: { n, v } }; return true; }, () => false); };
  return { send, stand, here, claim };
}

/** How a game takes part in live play. Pure functions of the game's own rules file. */
export type LiveRules<G> = { /** In a competition the server plays the match: useServerPlay. */ server?: boolean; claim?: (g: G) => { g: G; v: number[] } | null; lose?: (g: G) => G; seats?: number; start: (iServe: boolean, seat: number) => G; event: (before: G, after: G) => number[] | null; apply: (g: G, v: number[]) => G; stand: (g: G) => number[]; at: (g: G, p: number[]) => G };
/** A whole live match on this phone: `put` takes every change on my side. The phone that loses the match ends it on the server. */
export function useLiveGame<G extends { winner: number | null }>(id: string | undefined, on: boolean, navigation: any, pick: LiveRules<G> | ((game?: string) => LiveRules<G>), cur: MutableRefObject<G>, show: (g: G) => void, won: () => void) {
  const me = useSession(s => s.activeId); const { g, msg, load, send } = useMatch<any>(id, navigation); const rules = typeof pick === 'function' ? pick(g?.game) : pick, seats = rules.seats ?? 2, side = (who: string | null) => Math.floor((g?.players.indexOf(who ?? '') ?? -1) / (seats / 2));
  const open = !!id && g?.status === 'open' && g.players.length === seats; const first = g?.players[0];
  const [ready, setReady] = useState(false); const playing = open && ready; const talk = useRef<Talk>({ n: 0, held: null }), gaveUp = useRef(0), [stuck, setStuck] = useState(false), judged = /^comp:/.test(g?.convId ?? ''); const key = `vl_live_${me}_${id}`;
  const server = judged && !!rules.server, run = playing && !server;
  const set = (n: G) => { cur.current = n; show(n); };
  const keep = () => { AsyncStorage.setItem(key, JSON.stringify({ talk: talk.current, g: cur.current })).catch(() => {}); };
  const link = useGameLink(id, on && run, talk, m => { const was = cur.current.winner; set(rules.apply(cur.current, m.v)); keep(); if (was == null && cur.current.winner === 0) won(); }, p => { cur.current = rules.at(cur.current, p); }, seats - 1, (m, later) => {   // the refused event never reached anybody: in its place I give up the rally
    const gave = later.find(x => x.v.length < m.v.length); if (gave && gaveUp.current !== m.n) { gaveUp.current = m.n; talk.current = { n: m.n - 1, held: null }; link.send(gave.v); keep(); return; }   // I had lost it by then anyway
    if (!rules.lose || gaveUp.current === m.n) { talk.current = { ...talk.current, held: null }; setStuck(true); return; } gaveUp.current = m.n; talk.current = { n: m.n - 1, held: null }; const was = cur.current, n = rules.lose(was); set(n); const ev = rules.event(was, n); if (ev) { link.send(ev); keep(); }
  }, judged ? keep : undefined);
  useEffect(() => {   // a match left half way goes on where this phone was
    if (!open) return; let live = true; setReady(false); gaveUp.current = 0; setStuck(false); talk.current = { n: 0, held: null };
    AsyncStorage.getItem(key).then(r => (r ? JSON.parse(r) : null)).catch(() => null).then(old => { if (!live) return; if (old?.g && old.talk) talk.current = old.talk; set(old?.g ?? rules.start(first === me, g!.players.indexOf(me ?? ''))); setReady(true); });
    return () => { live = false; };
  }, [open, first, key]);
  useEffect(() => { if (id && g && g.status !== 'open') AsyncStorage.removeItem(key).catch(() => {}); }, [g?.status, key]);
  // judged: the server ends a competition match itself
  const tell = useRef(send); tell.current = send;
  useEffect(() => { if (!playing) return; const t = setInterval(() => { if (cur.current.winner === 1 && !judged) tell.current({ end: true }); }, 3000); return () => clearInterval(t); }, [playing, judged]);   // until the server has it
  useEffect(() => { if (!run) return; let was = '', at = 0; const t = setInterval(() => { const p = rules.stand(cur.current); if (p.join() !== was || Date.now() - at > 3000) { was = p.join(); at = Date.now(); link.stand(p); } }, 200); return () => clearInterval(t); }, [run]);
  useEffect(() => { if (!playing || !judged || !rules.claim) return; let busy = false; const t = setInterval(async () => { const c = busy ? null : rules.claim!(cur.current); if (!c) return; busy = true; if (await link.claim(c.v)) { set(c.g); keep(); if (c.g.winner === 0) won(); } busy = false; }, 5000); return () => clearInterval(t); }, [playing, judged]);
  const put = (n: G) => { const was = cur.current; set(n); if (!run) return; const ev = rules.event(was, n); if (ev) { link.send(ev); keep(); } if (n.winner === 1 && was.winner == null && !judged) send({ end: true }); };
  const end = g?.state?.log?.slice(-1)[0]; const champ = g?.state?.result?.winner; const lost: string | null = champ ? g!.players.find(p => p !== champ) ?? null : end?.m?.end ? end.by : null;
  const bad = g && g.status !== 'open' ? null : msg;   // a finished match shows its result, also when the partner's phone ended it first
  /** Shown instead of the board while there is nothing to play. */
  const notice = (other: string) => (stuck && g?.status === 'open' ? $t("app.lib.useGameLink.stuck", "The two phones don't agree on the score. VibeLoop staff decide this match.") : !id || playing ? null : bad ?? (!g ? 'Loading…' : g.status === 'open' ? 'Waiting for players.' : !lost ? 'This game is over.' : side(lost) === side(me) ? `${other} wins the match.` : 'You win the match!'));
  return { g, playing, server, put, notice, failed: !!bad, load, here: link.here };
}

/** A competition match that the server plays: this phone says where it steers, five times a second and at once for a button, and shows what comes back. */
export function useServerPlay(id: string | undefined, on: boolean, seat: number, steer: (k: number, button?: string) => number[], see: (s: unknown) => void, over: () => void) {
  const k = useRef(0), busy = useRef(0), cb = useRef({ steer, see, over }); cb.current = { steer, see, over };
  const got = useCallback((s: any) => { if (Array.isArray(s)) { k.current = Math.max(k.current, s[2 + seat] ?? 0); cb.current.see(s); } }, [seat]);      // after a restart the count goes on from the server's
  const send = useCallback((button?: string) => { if (!id) return; const at = Date.now(), n = ++k.current; busy.current = at;
    call<any>('POST', `/games/${encodeURIComponent(id)}/tick`, { seq: n, m: { i: cb.current.steer(n, button) } }).then(r => got(r?.s), e => { if (e?.status === 409) cb.current.over(); }).finally(() => { if (busy.current === at) busy.current = 0; }); }, [id, got]);
  useEffect(() => {
    if (!id || !on) return; const off = onEvent('game.tick', (ev: any) => { if (ev?.gid === id) got(ev.m?.s); });
    const t = setInterval(() => { if (!busy.current || Date.now() - busy.current > 2000) send(); }, 200); return () => { off(); clearInterval(t); };      // a slow network gets fewer messages, not a queue
  }, [id, on, send, got]);
  return send;
}

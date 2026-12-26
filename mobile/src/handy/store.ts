// Which Handy answers this person sees (owner's yes, 26 Dec 2026; all OFF). The server only says which ones (backend/app/handy.py); every answer is worked out
// on the phone, and what a person types is never sent. The list is kept for each account, so the answers also work without a line.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, onForgetAccount, online, useSession } from '../lib/api';
import { onLeave, same, scope } from '../lib/accountScope';
import { feature, t as $t, useSwitch } from '../lib/config';
import { flash } from '../lib/flash';

/** num: the number of an answer (the admin's, or the person's own where `lim` gives the least and the most); quiet: kinds of notices this person does not want to hear. */
export type Got = { items: Record<string, { own: boolean; left?: number; num?: number }>; off: string[]; fav: string[]; ok: string[]; quiet: string[]; lim: Record<string, [number, number]> };
/** nos: how often a help was closed. opens: the notices this person tapped lately (which kind and when, nothing about what was in them). yes: the last answers to RAJI's drafts, 'y' or 'n', one row per kind. games: who won the last games of a chat. All of it stays on the phone. */
type St = { who: string; got: Got | null; at: number; late: string[]; nos: Record<string, number>; opens: { k: string; at: number }[]; yes: Record<string, string>; games: Record<string, { id: string; won: boolean }[]>;
  /** the pages opened lately and the lists each asks for first (names only) */ trail: string[]; asks: Record<string, string[]>; /** the data that is left: MB, until when, minutes of film a day */ diet: { mb: number; until: number; min: number; /** for how many days the MB were meant, on the day they were written down */ days?: number } | null; /** how smooth pages ran, in % */ smooth: { p: string; s: number; at: number }[] };
const EMPTY: St = { who: '', got: null, at: 0, late: [], nos: {}, opens: [], yes: {}, games: {}, trail: [], asks: {}, diet: null, smooth: [] };
export const useHandyStore = create<St>(() => EMPTY);
export const swOf = (id: string) => { const s = id.slice(0, id.indexOf('-')); return 'handy' + s[0].toUpperCase() + s.slice(1); };
const KEY = (id: string) => `vibeloop.handy.${id}`; const FRESH = 10 * 60_000; let busy: Promise<void> | null = null;
onLeave(() => { busy = null; useHandyStore.setState(EMPTY, true); }); onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });

const clean = (g: any): Got | null => (g && typeof g.items === 'object' && g.items ? { items: g.items, off: g.off ?? [], fav: g.fav ?? [], ok: g.ok ?? [], quiet: g.quiet ?? [], lim: g.lim ?? {} } : null);
const keep = () => { const { who, at: _, ...rest } = useHandyStore.getState(); if (who) AsyncStorage.setItem(KEY(who), JSON.stringify(rest)).catch(() => {}); };
let soon: ReturnType<typeof setTimeout> | undefined;
/** For what changes with every page: written once, a few seconds later. */
export const keepSoon = (): void => { clearTimeout(soon); soon = setTimeout(keep, 4000); };
const take = (g: Got) => { useHandyStore.setState({ got: g, at: Date.now() }); keep(); };

/** Reads the list: first what the phone kept, then the server. One at a time, and at most every ten minutes unless `now`. */
export function loadHandy(now = false): Promise<void> {
  const me = useSession.getState().activeId; if (!me || feature('handy') !== true) return Promise.resolve();
  const st = useHandyStore.getState(); if (busy) return busy; if (!now && st.who === me && Date.now() - st.at < FRESH) return Promise.resolve();
  const who = scope(); busy = (async () => {
    if (st.who !== me) { const s = await AsyncStorage.getItem(KEY(me)).then(x => JSON.parse(x ?? 'null')).catch(() => null); if (!same(who)) return; useHandyStore.setState({ who: me, got: clean(s?.got), late: Array.isArray(s?.late) ? s.late : [], nos: s?.nos && typeof s.nos === 'object' ? s.nos : {}, opens: Array.isArray(s?.opens) ? s.opens : [], yes: s?.yes && typeof s.yes === 'object' ? s.yes : {}, games: s?.games && typeof s.games === 'object' ? s.games : {},
      trail: Array.isArray(s?.trail) ? s.trail : [], asks: s?.asks && typeof s.asks === 'object' ? s.asks : {}, diet: s?.diet && s.diet.mb > 0 && s.diet.until > 0 ? s.diet : null, smooth: Array.isArray(s?.smooth) ? s.smooth : [], at: 0 }); }
    if (online()) { const g = clean(await call('GET', '/handy').catch(() => null)); if (same(who)) { if (g) take(g); else useHandyStore.setState({ at: Date.now() - FRESH + 60_000 }); } }      // no answer: try again in a minute, not on every page
  })().finally(() => { if (same(who)) busy = null; }); return busy;
}
/** Is this answer there for this person now? For code that is not a component. */
export const handyOn = (id: string): boolean => { if (feature('handy') !== true || feature(swOf(id)) !== true) return false; void loadHandy(); const x = useHandyStore.getState().got?.items[id]; return !!x && x.left !== 0; };
/** The same for a component: it is drawn again when the answer comes or goes. */
export function useHandy(id: string): boolean {
  const main = useSwitch('handy'), part = useSwitch(swOf(id)), x = useHandyStore(s => s.got?.items[id]); if (main && part) void loadHandy(); return main && part && !!x && x.left !== 0;
}
/** The number an admin (or the person) chose for an answer; `usual` while there is none. */
export const handyNum = (id: string, usual: number): number => useHandyStore.getState().got?.items[id]?.num || usual;
/** The person's own choice: hide it, mark it, let friends see what it says about them, their own number (0: the usual one), or the notices that stay quiet. */
export async function chooseHandy(id: string, b: { off?: boolean; fav?: boolean; ok?: boolean; num?: number; quiet?: string[] }): Promise<void> { const who = scope(); const g = clean(await call('PUT', `/handy/${encodeURIComponent(id)}/mine`, b)); if (g && same(who)) take(g); }
/** One use of an answer that has a number a day. The others are not counted and nothing is sent. False: today's are used up. */
export async function countUse(id: string): Promise<boolean> {
  const x = useHandyStore.getState().got?.items[id]; if (!x) return false; if (x.left === undefined) return true; if (x.left <= 0) return false; if (!online()) return true;
  const who = scope(); try { const r = await call<{ left: number | null }>('POST', `/handy/${encodeURIComponent(id)}/use`); const g = useHandyStore.getState().got; if (g && same(who) && r.left !== null) take({ ...g, items: { ...g.items, [id]: { ...x, left: r.left } } }); return true; } catch (e: any) { if (e?.status !== 429) return true; const g = useHandyStore.getState().got; if (g && same(who)) take({ ...g, items: { ...g.items, [id]: { ...x, left: 0 } } }); return false; }
}
/** The last answers this person opened, newest first. Kept on the phone only. */
export const openedHandy = (id: string) => { useHandyStore.setState(s => ({ late: [id, ...s.late.filter(x => x !== id)].slice(0, 8) })); keep(); };
/** A notice was tapped: only its kind and the time are kept, for a month, and only while "Learns what you ignore" is there. */
export const noticeOpened = (k?: string | null): void => { if (!k || !handyOn('set-learns-what-you-ignore')) return; const now = Date.now(); useHandyStore.setState(s => ({ opens: [...s.opens.filter(x => now - x.at < 30 * 86_400_000), { k, at: now }].slice(-300) })); keep(); };
/** A draft of RAJI got a yes without a change (true), a no or a change (false), or the row starts again (null). Only while "Trust steps" is there. */
export const answeredRaji = (kind: string, ok: boolean | null): void => { if (ok !== null && !handyOn('raji-trust-steps')) return; useHandyStore.setState(s => ({ yes: { ...s.yes, [kind]: ok === null ? '' : ((s.yes[kind] ?? '') + (ok ? 'y' : 'n')).slice(-20) } })); keep(); };
/** A game of a chat ended: counted once, the last ten of the last thirty chats. */
export const gameEnded = (conv: string, id: string, won: boolean): void => { const { games } = useHandyStore.getState(), q = games[conv] ?? []; if (q.some(x => x.id === id)) return; const { [conv]: _, ...rest } = games; useHandyStore.setState({ games: Object.fromEntries([...Object.entries(rest).slice(-29), [conv, [...q, { id, won }].slice(-10)]]) }); keep(); };
/** A help inside a page was closed. The third time it stays away, unless the admin made it the same for everybody. */
export async function closedHandy(id: string): Promise<void> {
  const { nos, got } = useHandyStore.getState(), n = (nos[id] ?? 0) + 1; useHandyStore.setState({ nos: { ...nos, [id]: n } }); keep(); if (n < 3 || got?.items[id]?.own !== true || !online()) return;
  try { await chooseHandy(id, { off: true }); useHandyStore.setState(s => ({ nos: { ...s.nos, [id]: 0 } })); keep(); flash($t('app.handy.live.gone', 'This help stays away now. You find it again under Handy answers.'), 'ok', () => { void chooseHandy(id, { off: false }).catch(() => {}); }); } catch { /* the next time it is closed, it is tried again */ }
}

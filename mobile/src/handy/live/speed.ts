// What makes LoopVib quick on this phone (Handy answers, all OFF): the next page has its first answers ready, a lost line is tried again by itself, pictures fit the
// data that is left, and the phone counts how smooth it runs. What it learns (page names, never what was on them) stays on this phone and can be forgotten.
import { AppState } from 'react-native';
import NetInfo from '@react-native-community/netinfo';
import { call, online, quick, useSession } from '../../lib/api';
import * as early from '../../lib/bootBundle';
import { inCall } from '../../lib/guard';
import { daysLeft, dietFor, nextPages, retryIn, rungFor, smoothShare } from '../lib/core';
import { handyOn, keepSoon, useHandyStore } from '../store';

/** Lists that only read: these routes write nothing on the server, so asking for one a minute early changes nothing for anybody. Money, chats, codes and live places are not here on purpose. */
const READS = new Set(['/shop/home', '/shop/kinds', '/shop/near', '/shop/offers', '/shop/orders', '/shop/me', '/shop/addresses', '/shop/my-shops', '/shop/gifts', '/shop/bookings', '/shop/guides', '/lift', '/jobs', '/jobs/mine', '/jobs/applied',
  '/learn/guides', '/learn-route/categories', '/learn-route/listings', '/learn-route/saved', '/me/library/continue', '/me/library/saved', '/me/library/history', '/me/saved-searches', '/raji/status', '/raji/day', '/raji/folders', '/raji/crew', '/raji/skills', '/raji/schedule',
  '/communities', '/games/registry', '/games/made', '/near/now', '/pets/food', '/pets/fun/stickers', '/map/marks']);
let net = { on: true, paid: false }; NetInfo.addEventListener(n => { net = { on: n.isConnected !== false && n.isInternetReachable !== false, paid: n.type === 'cellular' }; });

let here = '', since = 0, timer: ReturnType<typeof setTimeout> | undefined, mine = false;
/** A page is open (App.tsx). */
export function pageOpened(name?: string | null): void {
  if (!name || name === here) return; here = name; since = Date.now(); clearTimeout(timer);
  if (handyOn('fast-page-guesser')) { useHandyStore.setState(s => ({ trail: [...s.trail, name].slice(-120) })); keepSoon(); timer = setTimeout(prepare, 1600); }
  if (handyOn('fast-smoothness-meter')) watch(name);
}
/** Which lists a page asks for first. */
quick.heard = path => {
  if (mine || Date.now() - since > 1500 || !READS.has(path.split('?')[0]) || !handyOn('fast-page-guesser')) return;
  const { asks } = useHandyStore.getState(), q = [path, ...(asks[here] ?? []).filter(x => x !== path)].slice(0, 3); useHandyStore.setState({ asks: { ...asks, [here]: q } }); keepSoon();
};
/** The page opened after this one at least three times and more often than all others together: its first lists are asked for now and used once, within a minute. */
function prepare(): void {
  if (AppState.currentState !== 'active' || !online() || !net.on || inCall()) return; const { trail, asks } = useHandyStore.getState(), q = nextPages(trail, here), all = q.reduce((s, x) => s + x[1], 0), [page, n] = q[0] ?? ['', 0];
  if (n < 3 || n * 2 <= all) return; const who = String(useSession.getState().activeId ?? '');
  for (const p of (asks[page] ?? []).filter(x => !early.wants(x, who))) { mine = true; call('GET', p).then(v => early.put(p, v, who)).catch(() => {}); mine = false; }
}
export const forgetPages = (): void => { useHandyStore.setState({ trail: [], asks: {} }); keepSoon(); };

/** The line broke while something was read: asked again, twice at most, each phone at its own moment. A phone without any line does not try. null: say it now. */
quick.again = asked => (asked >= 2 || !net.on || !handyOn('fast-patient-retry') ? null : Math.round(retryIn(0.7, asked, 5, Math.random()) * 1000));

/** On mobile data: the picture size with which the person's own data lasts to the last day. null: as always. */
export function dietSize(all: string[]): string | null {
  const d = useHandyStore.getState().diet; if (!d || !net.paid || !all.length || !handyOn('fast-data-diet')) return null; const days = daysLeft(d.until, Date.now()); return days ? rungFor(dietFor(d.mb, d.days ?? days, d.min), all) : null;
}

let turn = 0, busy = false;
/** Every third page: one second of pictures is counted. Under 25 ms is one picture of a usual phone; longer than two seconds means the app was away. */
function watch(page: string): void {
  if (busy || turn++ % 3 || AppState.currentState !== 'active' || inCall()) return; busy = true; const ms: number[] = []; let last = 0;
  const end = () => { busy = false; if (ms.length < 30) return; const s = Math.round(smoothShare(ms.map(x => (x < 25 ? 16 : x))) * 100); useHandyStore.setState(x => ({ smooth: [...x.smooth, { p: page, s, at: Date.now() }].slice(-60) })); keepSoon(); };
  const tick = (t: number) => { if (last && t - last < 2000) ms.push(t - last); last = t; if (here === page && ms.length < 60 && AppState.currentState === 'active') requestAnimationFrame(tick); else end(); };
  setTimeout(() => requestAnimationFrame(tick), 300);
}

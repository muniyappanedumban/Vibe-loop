import { sha256Words } from './sha256';
/** A tapped notification opens a screen only as the account it was sent to (test/pushOpen.test.ts). */
export type Opening = 'open' | 'switch' | 'elsewhere' | 'unknown';
/** The server's mark (backend/app/push.py mark(), one shared example in both tests): the first 22 letters of base64url(sha256(push token + ":" + account id)). */
export function mark(token: string, id: string): string {
  const L = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_', w = sha256Words(`${token}:${id}`), b = (i: number) => (w[i >> 2] >>> (24 - 8 * (i & 3))) & 255; let out = '';
  for (let i = 0; i < 18; i += 3) { const n = (b(i) << 16) | (b(i + 1) << 8) | b(i + 2); out += L[n >> 18] + L[(n >> 12) & 63] + L[(n >> 6) & 63] + L[n & 63]; }
  return out.slice(0, 22);
}
export type Whose = { how: Opening; id?: string };
/** No mark (an older server) or no token known here: with one account it can only be that one's, with several nobody knows. A mark that fits nobody here opens nothing, also with one. */
export function opening(to: unknown, token: string | null, active: string | null, here: string[]): Whose {
  if (typeof to === 'string' && to && token) { const id = here.find(x => mark(token, x) === to); return id === undefined ? { how: 'elsewhere' } : id === active ? { how: 'open', id } : { how: 'switch', id }; }
  return active !== null && here.length === 1 && here[0] === active ? { how: 'open', id: active } : { how: here.length ? 'unknown' : 'elsewhere' };
}
export const SAYS: Record<'elsewhere' | 'unknown' | 'failed', string> = {
  elsewhere: 'This notification isn’t for an account that is signed in on this phone now. Open it from the notifications of its account.',
  unknown: 'You have several accounts on this phone and this notification doesn’t say which one it is for. Open it from that account’s notifications.',
  failed: 'This notification is for another account on this phone, and it couldn’t be opened now. Switch to it and try again.' };
/** The one table, for push taps and for the notices lists. Server route names that differ from the app's screen names (notif_rules.digest_due sends "Notices"; the Glow screen is "Notifications"). */
export const ROUTE_ALIAS: Record<string, string> = { ChatThread: 'ChatRoom', Notices: 'Notifications', Notes: 'MyPlans', Planner: 'MyPlans', Meeting: 'MyMeetings', HiringApplication: 'MyApplications', Calls: 'CallLog', Town: 'TownRoom',
  Admin: 'Notifications', JobApplication: 'MyApplications',
  AdminLawful: 'Notifications', RjiAds: 'BusinessCampaign' };   // staff work in the web admin: here the notice says it all; a RAJI budget alert opens the advertiser's own campaign
export const routeFor = (r: unknown) => { const s = String(r); return ROUTE_ALIAS[s] ?? s; };
const TABS = ['Home', 'Explore', 'Create', 'Motion', 'Profile', 'Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe'];
/** Does a notice in the list lead anywhere? `names`: the screens this app has (empty: not known, so yes). */
export const canOpen = (route: unknown, names: readonly string[]): boolean => { const r = routeFor(route); return r !== 'Notifications' && (!names.length || TABS.includes(r) || names.includes(r)); };
/** Where a tapped notification lands. A screen this app doesn't have: the notices, which say it all (a tap never does nothing). */
export function landing(route: unknown, names: readonly string[], params?: any): { tab?: 'social' | 'chat'; screen: string } {
  const r = route === 'Profile' && params?.id ? 'CreatorProfile' : routeFor(route), i = TABS.indexOf(r);   // somebody's profile is a page; without an id it is your own tab
  return i >= 0 ? { tab: i < 5 ? 'social' : 'chat', screen: r } : { screen: !names.length || names.includes(r) ? r : 'Notifications' };
}
/** Friends and Vibes are pages of their own when the Hush bar doesn't carry them (the simple app): a friend request opened the chat list (APK 219). */
export const PAGE_OF_TAB: Record<string, string> = { Friends: 'HushFriendsPage', Vibes: 'HushVibesPage' };
export const pageFor = (tab: string, bar: readonly string[]): string | null => (PAGE_OF_TAB[tab] && !bar.includes(tab) ? PAGE_OF_TAB[tab] : null);
type Phone = { /** this phone's push token, if it is known */ token: () => Promise<string | null>; ready: () => boolean; active: () => string | null; here: () => string[]; switchTo: (id: string) => Promise<unknown>; go: (route: string, params: any) => void; nav: () => boolean; after: (fn: () => void) => void; say: (m: string) => void; wait: (ms: number) => Promise<unknown> };
/** One at a time, each tap once (the system hands the last one over again at the start). */
export function tapped(p: Phone) {
  const seen = new Set<string>(); let line: Promise<unknown> = Promise.resolve();
  const settled = () => new Promise<void>(r => p.after(r));   // not while the account is changing
  const one = async (d: any) => {
    for (let i = 0; i < 100 && !(p.ready() && p.nav()); i++) await p.wait(300);   // nobody's yet while the list of accounts hasn't been read
    if (!p.ready() || !p.nav()) return;
    const token = await p.token().catch(() => null); await settled();
    let o = opening(d.for, token, p.active(), p.here());
    if (o.how === 'switch') {
      const id = o.id!; try { await p.switchTo(id); } catch { p.say(SAYS.failed); return; }
      await settled(); o = opening(d.for, token, p.active(), p.here()); if (o.how !== 'open' || o.id !== id) { p.say(SAYS.failed); return; }
    }
    if (o.how !== 'open') { p.say(SAYS[o.how as 'elsewhere' | 'unknown']); return; }
    p.go(String(d.route), d.params ?? {});   // no wait between the question and this
  };
  return (id: string | undefined, d: any): Promise<unknown> => { if (!d?.route || (id && seen.has(id))) return line; if (id) seen.add(id); return (line = line.then(() => one(d)).catch(() => {})); };
}

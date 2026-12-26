// Public share links (#169): built from the server's public site origin (/app-config → links), never a hardcoded domain.
// Older servers without `links`: fall back to this API's own public site (<apiUrl>/_site), which serves /p/<id> and /@<handle>.
import { Platform } from 'react-native';
import { t, useConfig } from './config';
import { inCall, isCovered, useRoute } from './guard';
import { goneStatus, linkHold } from './linkHold';
import { flash } from './flash';
import { call, online, useSession } from './api';
import { parseIncoming, type Parsed } from './incoming';
const goneOn = () => (useConfig.getState().cfg.features as any)?.linkGone === true;

export function siteBase(): string {
  const s = (useConfig.getState().cfg as any).links?.site as string | undefined;
  return (s || `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site`).replace(/\/+$/, '');
}
/** A page of the website itself. null while the server has no website address set (then siteBase is the server's own small pages). */
export const websitePage = (path: string) => (siteBase().endsWith('/_site') ? null : siteBase() + path);
export const postLink = (id: string) => `${siteBase()}/p/${encodeURIComponent(id)}`;
export const profileLink = (handle: string) => `${siteBase()}/@${encodeURIComponent(handle.replace(/^@/, ''))}`;

/** Incoming links (§18): https://<site>/p/<id>, /@<handle> and vibeloop://p/<id> are resolved by the SERVER (it alone knows
 *  which hosts are ours and what is public), then opened in-app. vibeloop://open/… and QR links must pass the allow-list in
 *  incoming.ts. Anything else is ignored (never opened in a browser from here, so no open-redirect). Signed out or busy (quiet()): it waits. */
type Nav = (route: string, params?: any) => void;
const TTL = 600_000; let go: Nav = () => {}; let stopWatch: (() => void) | null = null;
const hold = linkHold({ now: Date.now, ttl: TTL, state: () => ({ online: online(), route: useRoute.getState().name, call: inCall(), covered: isCovered() }), open: p => { open(p, go); } });
/** While a link waits: look again after sign-in or a screen change (once the new screen is up), and every few seconds for a call that ended. */
function watch() {
  if (stopWatch) return; const later = new Set<any>();
  const look = () => { if (!hold.check()) stopWatch?.(); };
  const soon = () => { const t = setTimeout(() => { later.delete(t); look(); }, 600); later.add(t); };
  const subs = [useSession.subscribe(soon), useRoute.subscribe(soon)]; const tick = setInterval(look, 3000);
  stopWatch = () => { subs.forEach(f => f()); clearInterval(tick); later.forEach(clearTimeout); stopWatch = null; };
}
export async function openIncoming(url: string | null | undefined, nav: Nav): Promise<boolean> {
  if (Platform.OS === 'web') return false;   // on web the "initial URL" is this page's own address; App reads it itself
  const p = parseIncoming(url); if (!p) return false;
  go = nav; const r = hold.offer(p); if (r === 'held') watch();
  if (r === 'held' && !online() && goneOn()) flash(t('app.lib.links.after_sign_in', 'Sign in and your link opens right after.'));   // UX lane 1: the person knows it waits
  return r === 'opened';
}
async function open(p: NonNullable<Parsed>, nav: Nav): Promise<boolean> {
  if (p.kind === 'open') { nav(p.target.route, p.target.params); return true; }
  try {
    const r = await call<any>('GET', `/links/resolve?url=${encodeURIComponent(p.url)}`);
    if (r?.route === 'PostDetail' || r?.route === 'CreatorProfile') { if (hold.offer({ kind: 'open', target: { route: r.route, params: r.route === 'PostDetail' ? { ...r.params, ...p.moment } : r.params } }) === 'held') watch(); return true; }  // a call may have started while the server answered; only these two, whatever the server says
  } catch (e: any) {   // UX lane 1 (linkGone, OFF): a removed post or profile says so, instead of nothing happening
    const st = goneOn() ? goneStatus(e?.status, e?.message) : null;
    if (st) { if (hold.offer({ kind: 'open', target: { route: 'LinkGone', params: { status: String(st) } } }) === 'held') watch(); return true; }
  }
  return false;
}

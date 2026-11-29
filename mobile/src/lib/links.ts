// Public share links (#169): built from the server's public site origin (/app-config → links), never a hardcoded domain.
// Older servers without `links`: fall back to this API's own public site (<apiUrl>/_site), which serves /p/<id> and /@<handle>.
import { Platform } from 'react-native';
import { useConfig } from './config';
import { quiet, useRoute } from './guard';
import { call, online, useSession } from './api';
import { parseIncoming, holder, type Parsed } from './incoming';

export function siteBase(): string {
  const s = (useConfig.getState().cfg as any).links?.site as string | undefined;
  return (s || `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site`).replace(/\/+$/, '');
}
export const postLink = (id: string) => `${siteBase()}/p/${encodeURIComponent(id)}`;
export const profileLink = (handle: string) => `${siteBase()}/@${encodeURIComponent(handle.replace(/^@/, ''))}`;

/** Incoming links (§18): https://<site>/p/<id>, /@<handle> and vibeloop://p/<id> are resolved by the SERVER (it alone knows
 *  which hosts are ours and what is public), then opened in-app. vibeloop://open/… and QR links must pass the allow-list in
 *  incoming.ts. Anything else is ignored (never opened in a browser from here, so no open-redirect). Signed out or busy (quiet()): it waits. */
const held = holder(); let unsub: (() => void) | null = null;
type Nav = (route: string, params?: any) => void;
/** Not now: signed out, or on a call, checkout, sign-in or security screen that a link must not cover. */
const PAYING = new Set(['Stash', 'ProductView', 'Backstage', 'Subscriptions', 'BusinessBilling']);   // coming back from paying on these must show the status
const wait = (p: Parsed) => !online() || (quiet() && !(p?.kind === 'open' && p.target.route === 'PaymentResult' && PAYING.has(useRoute.getState().name ?? '')));
export async function openIncoming(url: string | null | undefined, nav: Nav): Promise<boolean> {
  if (Platform.OS === 'web') return false;   // on web the "initial URL" is this page's own address; App reads it itself
  const p = parseIncoming(url); if (!p) return false;
  if (!wait(p)) return open(p, nav);
  held.put(p); unsub?.();
  const check = () => { if (wait(p)) return; unsub?.(); const w = held.take(); if (w) open(w, nav); };
  const subs = [useSession.subscribe(() => { setTimeout(check, 600); }), useRoute.subscribe(() => { setTimeout(check, 600); })];   // after the new screen is up
  const t = setInterval(check, 3000); const stop = setTimeout(() => unsub?.(), 600_000);   // a call can end without a route change
  unsub = () => { subs.forEach(f => f()); clearInterval(t); clearTimeout(stop); unsub = null; };
  return false;
}
async function open(p: NonNullable<Parsed>, nav: Nav): Promise<boolean> {
  if (p.kind === 'open') { nav(p.target.route, p.target.params); return true; }
  try {
    const r = await call<any>('GET', `/links/resolve?url=${encodeURIComponent(p.url)}`);
    if (r?.route === 'PostDetail' || r?.route === 'CreatorProfile') { nav(r.route, r.params); return true; }  // only these two, whatever the server says
  } catch {}
  return false;
}

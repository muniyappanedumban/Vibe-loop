// Where promotions may NEVER interrupt (owner rule + Promotion Centre §06): calls, sign-in/recovery, payments and payouts,
// security screens, and anything in Hush for commercial content. Renderers ask quiet() before showing anything full-screen.
import { create } from 'zustand';

export const SENSITIVE = new Set(['Call', 'GroupCall', 'SignIn', 'AccountRecovery', 'TwoFactor', 'SecurityCenter', 'ChangePassword', 'Devices', 'DeleteAccount',
  'Payout', 'PayoutDetails', 'BusinessBilling', 'Stash', 'ProductView', 'Backstage', 'Subscriptions', 'GuardianConsent', 'Onboarding']);
export const useRoute = create<{ name: string | null; module: 'social' | 'chat'; overlay: string | null }>(() => ({ name: null, module: 'social', overlay: null }));
/** One interruptive layer at a time, highest priority first: consent → announcement → full-screen promo → popup/toast.
 *  A host claims the overlay while it shows something and releases it when done; lower ones wait. */
const RANK: Record<string, number> = { consent: 0, announcement: 1, promo: 2, inapp: 3 };
export function claim(who: keyof typeof RANK): boolean { const cur = useRoute.getState().overlay; if (cur && cur !== who && RANK[cur] <= RANK[who]) return false; useRoute.setState({ overlay: who }); return true; }
export function release(who: string) { if (useRoute.getState().overlay === who) useRoute.setState({ overlay: null }); }
let callActive = false;
export const setCallActive = (on: boolean) => { callActive = on; };
/** True when nothing interruptive may be shown right now. */
export function quiet(): boolean {
  const r = useRoute.getState().name;
  return callActive || (r != null && SENSITIVE.has(r));
}
/** Commercial content is never shown in Hush (owner decision 2026-11-27). Official announcements are. */
export const inHush = () => useRoute.getState().module === 'chat';

/** Navigation for server-provided deep links (set once by App). Only routes in the app's own stack are reachable. */
let navFn: ((route: string, params?: any) => void) | null = null;
export const setNavigator = (f: (route: string, params?: any) => void) => { navFn = f; };
/** "vibeloop://open/<Route>?a=b" or "/open/<Route>" → navigate. https:// URLs open in the browser. Anything else is ignored. */
export function openLink(link?: string | null) {
  if (!link) return;
  const qr = link.match(/^vibeloop:\/\/qr\/([A-Za-z0-9_-]{10,64})$/);  // Gatecode invite links
  if (qr && navFn) { navFn('QrJoin', { token: qr[1] }); return; }
  const m = link.match(/^(?:vibeloop:\/\/|\/)open\/([A-Za-z][A-Za-z0-9]{1,40})(?:\?(.*))?$/);
  if (m && navFn) { const params = Object.fromEntries(new URLSearchParams(m[2] ?? '').entries()); navFn(m[1], params); return; }
  if (/^https:\/\//.test(link)) {
    // EM-05-019: when the admin set an allow-list (menus.allowedDomains), external links must be on it.
    try { const allowed = require('./config').useConfig.getState().cfg?.menus?.allowedDomains as string[] | undefined;
      if (allowed?.length && !require('../components/MenuHost').safeUrl(link, allowed)) return; } catch {}
    const { Linking } = require('react-native'); Linking.openURL(link).catch(() => {});
  }
}

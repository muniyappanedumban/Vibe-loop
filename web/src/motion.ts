// Adforge web motion (motion plan 266, area "Public website & Ads Manager web", lane vibeloop5). Same rule as the app's
// useMotion: off when the admin master switch is off (theme.social.motion.enabled), the area or the place is switched off in
// config `motion`, or the visitor prefers reduced motion. Unknown keys never animate. Enabled keys become classes on <html>
// (e.g. m-both-hero) and index.css scopes each animation to its class, so turning a key off removes exactly that motion.
import { API_URL } from './api';

// both.upi_qr has no web screen yet (Adforge billing uses the provider's payment page, not an on-site QR): the key is honoured but animates nothing.
export const WEB_KEYS = ['both.hero', 'both.campaign_wizard_steps', 'both.upi_qr', 'both.plan_cards', 'both.sign_in', 'both.help_search_public'] as const;
const AREA = 'Public website & Ads Manager web';

export function allowed(cfg: any, key: string, reduced: boolean): boolean {
  if (reduced || !(WEB_KEYS as readonly string[]).includes(key)) return false;
  if (cfg?.theme?.social?.motion?.enabled === false) return false;
  const m = cfg?.motion ?? {};
  if (m.areas?.[AREA] === false) return false;
  const p = m.places?.[key]; return typeof p === 'boolean' ? p : true;   // catalogue default: on
}

export function applyMotion(cfg: any) {
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false; const cl = document.documentElement.classList;
  for (const k of WEB_KEYS) cl.toggle('m-' + k.replace(/[._]/g, '-'), allowed(cfg, k, reduced));
}

export function loadMotion() {
  applyMotion(null);   // defaults first (on unless reduced motion), then the admin's real switches
  fetch(API_URL + '/app-config').then(r => r.ok ? r.json() : null).then(c => { if (c) applyMotion(c); }).catch(() => { /* keep defaults */ });
}

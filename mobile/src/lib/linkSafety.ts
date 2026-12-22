// Safe links (curated #016 + P13): before a link from a chat opens, show where it really goes and why it might be risky.
// Runs entirely on this device — links from private chats are never sent to LoopVib. Signals are explainable and never
// claim a link is "safe". Staff can add known-bad domains (GET /safety/link-blocklist, cached for the session).
import { confirm, notify } from './dialog';
import { Linking } from 'react-native';
import { call, online } from './api';
import { rememberLink } from './linksOpened';
import { openInApp } from './linkSheet';
import { feature } from './config';

let blocked: Set<string> | null = null; let loading: Promise<void> | null = null;
async function loadList() {
  if (blocked || !online()) return;
  loading ??= call<{ blockedDomains: string[] }>('GET', '/safety/link-blocklist').then(r => { blocked = new Set(r.blockedDomains); }).catch(() => {}).finally(() => { loading = null; });
  await loading;
}
// Well-known names people imitate (India-first). Official domains are allowed; look-alikes are flagged.
const OFFICIAL: Record<string, string[]> = {
  sbi: ['sbi.co.in', 'onlinesbi.sbi', 'sbi'], hdfc: ['hdfcbank.com', 'hdfc.com'], icici: ['icicibank.com'], axis: ['axisbank.com'], paytm: ['paytm.com'],
  phonepe: ['phonepe.com'], gpay: ['pay.google.com'], google: ['google.com', 'google.co.in'], amazon: ['amazon.in', 'amazon.com'], flipkart: ['flipkart.com'],
  whatsapp: ['whatsapp.com', 'wa.me'], instagram: ['instagram.com'], facebook: ['facebook.com'], irctc: ['irctc.co.in'], uidai: ['uidai.gov.in'],
  incometax: ['incometax.gov.in'], npci: ['npci.org.in'], vibeloop: ['vibeloop.app', 'dendo.store'],
};
const SECOND = new Set(['co', 'gov', 'ac', 'org', 'net', 'edu', 'nic', 'res', 'gen', 'firm', 'ind', 'com']);
export function registrable(host: string) {
  const p = host.split('.'); if (p.length <= 2) return host;
  return SECOND.has(p[p.length - 2]) && p[p.length - 1].length === 2 ? p.slice(-3).join('.') : p.slice(-2).join('.');
}
const skeleton = (s: string) => s.toLowerCase().replace(/0/g, 'o').replace(/[1|]/g, 'l').replace(/3/g, 'e').replace(/5/g, 's').replace(/rn/g, 'm').replace(/vv/g, 'w').replace(/[-_.]/g, '');

export type LinkCheck = { url: string; host: string; site: string; level: 'info' | 'caution' | 'danger'; reasons: string[] };
export function checkLink(raw: string): LinkCheck {
  let u: URL | null = null; try { u = new URL(raw); } catch { /* not a URL */ }
  if (!u || !/^https?:$/.test(u.protocol)) return { url: raw, host: '', site: '', level: 'danger', reasons: ['This is not a normal web link.'] };
  const host = u.hostname.toLowerCase(); const site = registrable(host); const reasons: string[] = []; let level: LinkCheck['level'] = 'info';
  const bump = (l: LinkCheck['level']) => { if (l === 'danger' || (l === 'caution' && level === 'info')) level = l; };
  if (blocked && [...blocked].some(d => host === d || host.endsWith('.' + d))) { reasons.push('LoopVib safety staff have marked this website as harmful.'); bump('danger'); }
  if (u.protocol === 'http:') { reasons.push('Not encrypted (http) — anything you type can be read on the way.'); bump('caution'); }
  if (u.username || u.password) { reasons.push('The address hides its real destination behind an “@”.'); bump('danger'); }
  if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host) || host.includes(':')) { reasons.push('Goes to a bare number address, not a named website.'); bump('caution'); }
  if (host.split('.').some(l => l.startsWith('xn--'))) { reasons.push('Uses special letters that can imitate another website’s name.'); bump('caution'); }
  for (const [name, domains] of Object.entries(OFFICIAL)) {
    const official = domains.some(d => host === d || host.endsWith('.' + d));
    if (official) break;
    const labels = host.split('.'); const siteLabel = site.split('.')[0];
    const words = siteLabel.split('-').map(skeleton);  // sbi-kyc-update.in, paytm-refund.com; not sbiscuits.com
    if (skeleton(siteLabel) === name || (words.length > 1 && words.includes(name)) || labels.slice(0, -2).some(l => skeleton(l) === name)) {
      reasons.push(`Mentions “${name}” but is not ${name}'s official website (${domains[0]}).`); bump('danger'); break;
    }
  }
  return { url: u.toString(), host, site, level, reasons };
}

/** Shows the real destination (and any warnings) and opens only if the person confirms. */
export async function openLinkSafely(raw: string) {
  await loadList();
  const c = checkLink(raw);
  const title = c.level === 'danger' ? 'This link may be harmful' : c.level === 'caution' ? 'Check this link' : 'Open link?';
  const msg = [`Goes to: ${c.site || c.url}${c.host && c.host !== c.site ? `\n(${c.host})` : ''}`, ...c.reasons, c.level !== 'info' ? 'Never enter passwords, OTPs or UPI PINs on a site you reached from a message.' : ''].filter(Boolean).join('\n\n');
  const open = () => { if (c.host) rememberLink(c.url); if (c.host && !openInApp(c.url, feature('inAppBrowser'))) Linking.openURL(c.url).catch(() => {}); };   // in-app sheet when ON (next phase)
  if (!c.host) { notify(title, msg); return; }
  if (await confirm({ title, message: msg, ok: c.level === 'danger' ? 'Open anyway' : 'Open', destructive: c.level === 'danger' })) open();
}

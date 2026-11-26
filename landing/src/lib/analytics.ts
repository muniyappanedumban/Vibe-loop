// Minimal, consent-gated analytics. Nothing is sent unless BOTH VITE_ANALYTICS_ENDPOINT is set AND the visitor
// opted in on /cookies. Payloads never include names, emails, message text, handles, tokens or location.
// Event map: docs/ANALYTICS.md.
import { config } from '../config';

export type AnalyticsEvent =
  | { name: 'page_view'; path: string }
  | { name: 'cta_click'; id: string; path: string }
  | { name: 'form_result'; form: 'contact' | 'signup' | 'login'; outcome: 'success' | 'error' | 'not_configured' | 'invalid' };

const KEY = 'vl-analytics-consent';
export type Consent = 'granted' | 'denied' | 'unset';

export function getConsent(): Consent {
  try { const v = localStorage.getItem(KEY); return v === 'granted' || v === 'denied' ? v : 'unset'; } catch { return 'unset'; }
}
export function setConsent(v: 'granted' | 'denied') { try { localStorage.setItem(KEY, v); } catch { /* storage blocked */ } }
export const analyticsAvailable = () => Boolean(config.analyticsEndpoint);

export function track(e: AnalyticsEvent) {
  if (!config.analyticsEndpoint || getConsent() !== 'granted' || typeof navigator === 'undefined') return;
  const body = JSON.stringify({ ...e, ts: Date.now() });
  try {
    if (!navigator.sendBeacon?.(config.analyticsEndpoint, new Blob([body], { type: 'application/json' })))
      void fetch(config.analyticsEndpoint, { method: 'POST', body, keepalive: true, credentials: 'omit', headers: { 'Content-Type': 'application/json' } }).catch(() => {});
  } catch { /* never let analytics break the page */ }
}

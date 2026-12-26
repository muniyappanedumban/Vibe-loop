// What a link from OUTSIDE the app may open. Any website or app can send us a loopvib:// (or older vibeloop://) link, so this is a short allow-list with
// checked params: never calls, camera, payouts, account or security screens, and never a url to load. Server-made links inside the
// app (announcements, notices) keep using guard.openLink. Pure, so it can be tested.
import { WIDGET_TO } from './homeWidgetRules';
import { momentOf } from './moment';
export type Target = { route: string; params: Record<string, string> };
export type Parsed = { kind: 'open'; target: Target } | { kind: 'resolve'; url: string; moment?: { t: string; end?: string } } | null;
export const OUTSIDE: Record<string, Record<string, RegExp>> = { PaymentResult: { orderId: /^[A-Za-z0-9_-]{1,64}$/ }, QrJoin: { token: /^[A-Za-z0-9_-]{10,64}$/ }, PrivateLink: { token: /^[A-Za-z0-9_-]{10,64}$/ }, /* back from the sign-in page of one of our own apps: the server checks that this person asked for it */ OwnApp: { id: /^[a-z0-9_-]{2,40}$/, state: /^[A-Za-z0-9_-]{20,60}$/, code: /^[A-Za-z0-9._~-]{8,300}$/ }, PartyJoin: { code: /^[A-HJ-NP-Z2-9]{7}$/ }, LeadFormFill: { code: /^[A-Za-z0-9_-]{8,40}$/ }, ShopStorePage: { id: /^sst_[A-Za-z0-9]{4,40}$/ }, ShopVisit: { code: /^[a-f0-9]{12}$/ }, FromWidget: { to: /^(?:talks|alerts|post)$/ } };   // PartyJoin only fills in the code: the person still taps Ask to join

export function parseIncoming(raw: string | null | undefined): Parsed {
  if (!raw || raw.length > 500) return null;
  const url = raw.replace(/#.*$/s, '');   // gateways and sign-in pages add fragments such as #_=_
  const qr = /^(?:loopvib|vibeloop):\/\/qr\/([A-Za-z0-9_-]{10,64})$/i.exec(url); if (qr) return { kind: 'open', target: { route: 'QrJoin', params: { token: qr[1] } } };
  const open = /^(?:loopvib|vibeloop):\/\/open\/([A-Za-z][A-Za-z0-9]{1,40})\/?(?:\?(.*))?$/i.exec(url);
  if (open) {
    const rules = Object.prototype.hasOwnProperty.call(OUTSIDE, open[1]) ? OUTSIDE[open[1]] : null; if (!rules) return null;
    const q = new Map((open[2] ?? '').split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return (i < 0 ? [p, ''] : [p.slice(0, i), p.slice(i + 1)]) as [string, string]; }));
    const params: Record<string, string> = {};
    for (const k of Object.keys(rules)) { const v = q.get(k); if (!v || !rules[k].test(v)) return null; params[k] = v; }   // only the known params are copied
    if (open[1] === 'FromWidget') return { kind: 'open', target: { route: WIDGET_TO[params.to], params: {} } };   // the home-screen widget: three fixed pages, nothing is sent by opening them
    return { kind: 'open', target: { route: open[1], params } };
  }
  // Post and profile links only; the query is dropped so nothing from it reaches the server's logs. Anything else is ignored, never guessed.
  // A moment's time (two plain numbers) stays on the phone and goes to the Drop page.
  const m = momentOf(url), extra = m ? { moment: m } : {};
  const web = /^https:\/\/[^\s?]+/i.exec(url); if (web) return { kind: 'resolve', url: web[0], ...extra };
  const app = /^(?:loopvib|vibeloop):\/\/(?:p\/|@)[A-Za-z0-9._-]{1,64}\/?(?=$|\?)/i.exec(url); return app ? { kind: 'resolve', url: app[0], ...extra } : null;
}

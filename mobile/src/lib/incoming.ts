// What a link from OUTSIDE the app may open. Any website or app can send us a vibeloop:// link, so this is a short allow-list with
// checked params: never calls, camera, payouts, account or security screens, and never a url to load. Server-made links inside the
// app (announcements, notices) keep using guard.openLink. Pure, so it can be tested.
export type Target = { route: string; params: Record<string, string> };
export type Parsed = { kind: 'open'; target: Target } | { kind: 'resolve'; url: string } | null;
const ALLOWED: Record<string, Record<string, RegExp>> = { PaymentResult: { orderId: /^[A-Za-z0-9_-]{1,64}$/ } };

export function parseIncoming(url: string | null | undefined): Parsed {
  if (!url || url.length > 500) return null;
  const qr = /^vibeloop:\/\/qr\/([A-Za-z0-9_-]{10,64})$/i.exec(url); if (qr) return { kind: 'open', target: { route: 'QrJoin', params: { token: qr[1] } } };
  const open = /^vibeloop:\/\/open\/([A-Za-z][A-Za-z0-9]{1,40})\/?(?:\?(.*))?$/i.exec(url);
  if (open) {
    const rules = Object.prototype.hasOwnProperty.call(ALLOWED, open[1]) ? ALLOWED[open[1]] : null; if (!rules) return null;
    const q = new Map((open[2] ?? '').split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return (i < 0 ? [p, ''] : [p.slice(0, i), p.slice(i + 1)]) as [string, string]; }));
    const params: Record<string, string> = {};
    for (const k of Object.keys(rules)) { const v = q.get(k); if (!v || !rules[k].test(v)) return null; params[k] = v; }   // only the known params are copied
    return { kind: 'open', target: { route: open[1], params } };
  }
  if (/^vibeloop:\/\/(open|qr)/i.test(url)) return null;   // looked like one of ours but didn't match: ignore, never guess
  return /^(https:\/\/|vibeloop:\/\/)/i.test(url) ? { kind: 'resolve', url } : null;
}

/** One link waits for sign-in (a payment return on a signed-out cold start). It opens once, and not after ten minutes. */
export function holder(now: () => number = Date.now, ttl = 600_000) {
  let held: { p: Parsed; at: number } | null = null;
  return { put(p: Parsed) { held = p ? { p, at: now() } : null; }, take(): Parsed { const h = held; held = null; return h && now() - h.at < ttl ? h.p : null; } };
}

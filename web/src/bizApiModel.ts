// Business Messaging API (owner 15 Dec, preview boards 1, 2, 6): words and checks for the business's developer page. The server decides; this only explains.
export type Key = { id: string; name: string; last4: string; scopes: string[]; purposes?: string[]; ips: string[]; dayLimit: number; test: boolean; createdAt: number; lastUsedAt: number | null; endsAt: number | null; state: 'active' | 'ending' | 'revoked' };
export type Tpl = { id: string; name: string; lang: string; kind: string; text: string; status: 'new' | 'ok' | 'no'; reason: string; at: number };
export type Panel = { owner: boolean; keys: Key[]; templates: Tpl[]; usage: { days: number[]; month: number }; rules: { rule24h: boolean; perMinute: number; perKeyDay: number };
  plan: { model: 'message' | 'monthly' | 'both'; msgPaise: number | null; monthPaise: number | null }; parts: Record<string, boolean>; scopes: string[]; purposes?: string[]; events: string[] };

export const PURPOSE_WORDS: Record<string, string> = { otp: 'Sign-in codes', alerts: 'Alerts', inbox: 'Inbox replies', offers: 'Offers', signin: 'Sign in with LoopVib', payInChat: 'Pay in chat', raji: 'RAJI replies', places: 'Places and ads' };
export const SCOPE_WORDS: Record<string, string> = { send: 'Send messages', templates: 'Templates', status: 'Delivery status', webhooks: 'Webhook settings' };
export const STATE_WORDS = { active: 'Active', ending: 'Ends within 24 hours', revoked: 'Revoked' } as const;
export const TPL_WORDS = { new: 'Waiting for review', ok: 'Approved', no: 'Refused' } as const;

/** The first thing wrong with a new key's form, or null. */
export function keyProblem(name: string, scopes: string[], day: string, ips: string): string | null {
  if (name.trim().length < 2) return 'Give the key a name of 2 letters or more.';
  if (!scopes.length) return 'Choose at least one thing this key may do.';
  if (!/^\d+$/.test(day.trim()) || Number(day) < 1 || Number(day) > 100000) return 'Messages per day: a whole number from 1 to 100,000.';
  if (ipList(ips).some(x => !/^[0-9a-fA-F:.]+(\/\d{1,3})?$/.test(x))) return 'IP addresses: one per line, like 203.0.113.7 or 203.0.113.0/24.';
  return null;
}
export const ipList = (s: string) => s.split(/[\s,]+/).map(x => x.trim()).filter(Boolean);

/** The first thing wrong with a template, or null. Fields are written {{like_this}}. */
export function tplProblem(name: string, text: string): string | null {
  if (!/^[a-z0-9_]{2,60}$/.test(name)) return 'Name: small letters, numbers and _ only, like order_ready.';
  if (text.trim().length < 3) return 'Write the message.';
  if (/\{\{[^}]*[^\w}][^}]*\}\}/.test(text)) return 'A field is written {{name}}: letters, numbers and _ only.';
  return null;
}
export const fieldsOf = (text: string) => [...new Set([...text.matchAll(/\{\{(\w+)\}\}/g)].map(m => m[1]))];

export function planLine(p: Panel['plan']): string {
  const r = (x: number | null) => x == null ? 'not set yet' : `₹${(x / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
  return p.model === 'message' ? `Per message: ${r(p.msgPaise)}` : p.model === 'monthly' ? `Per month: ${r(p.monthPaise)}` : `Per month ${r(p.monthPaise)} plus per message ${r(p.msgPaise)}`;
}

/** The example on the guide: a real request a developer can copy. */
export function example(base: string, template?: Tpl): string {
  const body = template ? { to: 'CUSTOMER_ID', template: template.name, lang: template.lang, fields: Object.fromEntries(fieldsOf(template.text).map(f => [f, '...'])) } : { to: 'CUSTOMER_ID', text: 'Your order is ready.' };
  return `curl -X POST ${base}/v1/business-api/messages \\\n  -H "Authorization: Bearer YOUR_KEY" \\\n  -H "Idempotency-Key: order-4471" \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify(body)}'`;
}

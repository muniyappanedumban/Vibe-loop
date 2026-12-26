/** UX 45: a change about money, keys or staff rights never leaves the admin without a reason, and a high-impact switch not before its word is typed. Asked in one place, on
 *  the way out (api.ts), so a page can't forget it; a page that already sends a reason is not asked twice. The server writes the reason beside the change (X-Reason).
 *  Ordinary settings stay one press (owner, 17 Dec). Pure; test/saveDoor.test.ts. */
import { careful, highImpact } from './noted';
import { diff, plainPath, riskyChanges, type Change } from './settingsDiff';

export const REGISTRY = '/admin/features/registry', LAYERS = '/admin/config/layers';
/** Not a change that stays, or one case out of a queue (who decided it is in the history already): never asked. */
const NOT = /\/(test|try|preview|simulate|quote|check|check-file|bank-check|lookup|read|recheck|run|run-now|sync|reconcile|settlement|draft|cancel|decide|paid|send|approve|received|settle|lines|backfill|rule-requests|utr-statement|credits|burn-rate|rcm|vendor-bills|refunds|exceptions|release)(\/|$)|^\/admin\/prices\/[^/]+$/;
/** Money and rights in words careful() does not have. */
const ALSO = /^\/admin\/(finance|income|earn|slabs|integrations|kyc\/settings|custom-roles|ads\/(policy|slabs|spend-jumps)|ads$)/;
/** With POST only these change a rule. The others make something new or work on one case. */
const POSTS = /^\/admin\/(roles\/[^/]+\/reset|access\/grants|users\/[^/]+\/custom-role|money\/activate|prices\/rollback|income\/rates)$/;
const SWITCH = /^\/admin\/(?:features\/center\/([^/]+)\/switch|features\/modes\/([^/]+)|turn-on\/([^/]+))$/, LAYER = /^\/admin\/config\/([^/]+)$/;
/** Real money or not, for everyone at once. */
const MASTER: Record<string, string> = { '/admin/money/live': 'Real payments', '/admin/payouts/live': 'Sending real payouts', '/admin/money/activate': 'Real payments', '/admin/turn-on/payments': 'Payments' };
const MONEY_KEYS = /(paise|price|percent|fee|commission|refund|payout|gst|secret)/i;
const NOTED = 'Changed in the admin, no reason typed';
const only = (path: string) => path.split('?')[0];
const obj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const said = (body: unknown): string | null => obj(body) ? (['reason', 'why', 'note', 'comment'].map(k => body[k]).find(v => typeof v === 'string' && v.trim().length > 2) as string | undefined) ?? null : null;

/** The page asked already: a reason somebody typed, in the address or in the body. */
export const hasWhy = (path: string, body: unknown): boolean => /[?&](why|reason)=[^&]/.test(path) || !!said(body) && !said(body)!.startsWith(NOTED);
/** Must the switch list be known before asking? */
export const asksRegistry = (method: string | undefined, path: string): boolean => (method ?? 'GET') !== 'GET' && (SWITCH.test(only(path)) || LAYER.test(only(path)));

export type Needs = { why: boolean; high: string[]; word: string };
/** Does this change need a reason, which high-impact switches does it touch, and which word is typed for them? `layers`: the settings as last read; `sens`: the server's own word for a switch. */
export function needs(method: string | undefined, path: string, body: unknown, layers: Record<string, unknown> = {}, sens: (key: string) => string | undefined = () => undefined): Needs {
  const p = only(path), m = method ?? 'GET', none: Needs = { why: false, high: [], word: 'SAVE' };
  if (m === 'GET' || !p.startsWith('/admin/') || NOT.test(p)) return none;
  const on = obj(body) && typeof body.on === 'boolean' ? body.on : null, word = on === false ? 'OFF' : on || p.startsWith('/admin/turn-on/') || m === 'POST' ? 'ON' : 'SAVE';
  if (MASTER[p]) return { why: !hasWhy(path, body), high: [MASTER[p]], word };
  const layer = LAYER.exec(p), sw = SWITCH.exec(p);
  if (sw) { const k = decodeURIComponent(sw[1] ?? sw[2] ?? sw[3]), hi = highImpact(sens(k)); return { why: hi && !hasWhy(path, body), high: hi ? [k] : [], word }; }
  if (layer) { const r = riskyChanges(layers[decodeURIComponent(layer[1])] ?? {}, m === 'DELETE' ? {} : body, sens); return { why: r.risky.length > 0 && !hasWhy(path, body), high: r.high, word }; }
  if (m === 'POST' && !POSTS.test(p)) return none;
  const risky = POSTS.test(p) || ALSO.test(p) || careful(p.replace(/\//g, ' ')) || (obj(body) && Object.keys(body).some(k => MONEY_KEYS.test(k)));
  return { ...none, why: risky && !hasWhy(path, body) };
}

const rupees = (v: string) => (/^-?\d+$/.test(v) ? `₹${(Number(v) / 100).toLocaleString('en-IN')}` : v);
/** What was and what will be, in words, for the question: only what this change sends, against what the page read before. Money kept in paise is said in rupees. */
export function changesOf(was: unknown, body: unknown): Change[] {
  if (!obj(body) || !obj(was)) return [];
  const keys = Object.keys(body).filter(k => k in was);
  return diff(Object.fromEntries(keys.map(k => [k, was[k]])), Object.fromEntries(keys.map(k => [k, body[k]])))
    .map(c => /paise$/i.test(c.path) ? { path: plainPath(c.path.replace(/paise$/i, '')), a: rupees(c.a), b: rupees(c.b) } : { ...c, path: plainPath(c.path) });
}
/** A typed reason takes the place of the note that says none was typed. */
export const withReason = (body: unknown, why: string): unknown => (why && obj(body) && typeof body.reason === 'string' && body.reason.startsWith(NOTED) ? { ...body, reason: why } : body);

// The developer website (owner 15 Dec): its switch, its sections and the playground's checks. The server decides everything else.
export const devOn = (f?: Record<string, unknown> | null) => f?.bizApi === true;

/** The pages of the developer website: #/developers (Dashboard) and #/developers/<part>. Try it needs its own switch. */
export type DevPart = '' | 'keys' | 'try' | 'webhooks' | 'logs' | 'inbox' | 'billing' | 'team';
export function devSections(f?: Record<string, unknown> | null): [DevPart, string][] {
  return ([['', 'Dashboard'], ['keys', 'Keys and templates'], ['try', 'Try it'], ['webhooks', 'Webhooks'], ['logs', 'Logs'], ['inbox', 'Customer inbox'], ['billing', 'Billing and wallet'], ['team', 'Team and roles']] as [DevPart, string][])
    .filter(([id]) => id !== 'try' || f?.bizApiSandbox === true);
}
export const devPart = (route: string, f?: Record<string, unknown> | null): DevPart => devSections(f).find(([p]) => p === (route.split('/')[2] ?? ''))?.[0] ?? '';

/** One line of the request log. The server never sends the message or the customer. */
export type Call = { at: number; key: string; last4: string; test: boolean; call: string; status: number; why: string };
const WHY: Record<string, string> = { not_allowed: 'The person did not say yes, or pressed Stop', 'outside_24h: use an approved template': 'More than 24 hours since they wrote: use an approved template' };
const DONE: Record<string, string> = { 'POST /business-api/messages': 'Send a message', 'GET /business-api/messages/{mid}': 'Read a message status', 'GET /business-api/templates': 'List templates', 'GET /business-api/webhook': 'Read webhook settings' };
export const callName = (c: string): string => (Object.hasOwn(DONE, c) ? DONE[c] : c);
export const callResult = (c: Pick<Call, 'status' | 'why'>): { ok: boolean; text: string } => (c.status < 400 ? { ok: true, text: `${c.status} Done` } : { ok: false, text: `${c.status} ${Object.hasOwn(WHY, c.why) ? WHY[c.why] : c.why.startsWith('Not available for: ') ? 'LoopVib has not turned on this kind of message yet' : c.why || 'Refused'}` });

/** The wallet lines made by the Business API, newest first as the server sends them. */
export const apiMoves = <T extends { kind: string }>(h: T[] | undefined): T[] => (h ?? []).filter(x => x.kind === 'bizapi');

/** The first thing wrong with a test request, or null. Live keys are refused here, so the playground never bills. */
export function tryProblem(key: string, to: string, text: string): string | null {
  const k = key.trim();
  if (!k) return 'Paste a key.';
  if (k.startsWith('lvb_live_')) return 'Use a test key here. Live keys send real, billed messages.';
  if (!k.startsWith('lvb_test_')) return 'A test key starts with lvb_test_.';
  if (!to.trim()) return 'Write the customer ID.';
  if (text.trim().length < 1) return 'Write the message.';
  return null;
}

/** Points 67 and 69 (owner, 15 Dec): the developer website stands on its own. It opens at #/developers, and at "/" on a developers.* address. */
export const devHost = (host: string): boolean => /^developers?\./i.test(host);
export const onDevSite = (route: string, host: string): boolean => /^\/developers(\/|$)/.test(route) || (devHost(host) && (route === '/' || route === ''));

export type DevLook = 'light' | 'dark' | 'glass';
export const LOOK_WORDS: Record<DevLook, string> = { light: 'Light', dark: 'Dark', glass: 'Glass' };
const LOOK_KEY = 'vibeloop.dev.look';
type LookCfg = { features?: Record<string, unknown>; appearance?: { modes?: { social?: unknown } } } | null | undefined;
/** The looks the admin allows for this person (appearance.modes.social); none while Skyline is off. The server takes glass out where it is not allowed. */
export function devLooks(cfg: LookCfg): DevLook[] {
  if (cfg?.features?.skyline !== true) return [];
  const m = cfg.appearance?.modes?.social; const allowed: unknown[] = Array.isArray(m) ? m : ['light', 'dark'];
  return (['light', 'dark', 'glass'] as const).filter(x => allowed.includes(x));
}
export const savedLook = (): string | null => { try { return localStorage.getItem(LOOK_KEY); } catch { return null; } };
export const saveLook = (l: DevLook) => { try { localStorage.setItem(LOOK_KEY, l); } catch { /* storage blocked: the look lasts until the page closes */ } };
/** The person's own choice, when the admin still allows it; else null and the site keeps the admin's look. */
export const pickLook = (cfg: LookCfg, saved: string | null): DevLook | null => devLooks(cfg).find(l => l === saved) ?? null;

const ASKS = 'asks for access to the Business API. What it is for:';
/** Point 68: what "Ask for access" sends to the support desk that already exists. */
export const accessTicket = (business: string, about: string) => ({ module: 'glow', category: 'technical', subject: 'Business API access', details: `${business} ${ASKS} ${about.trim()}` });
/** A request that is still open, so nobody asks twice. The desk's own list has no subject, so the words are the mark. */
export const openRequest = (list: { id: string; details?: string; status?: string }[] | null | undefined): string | undefined =>
  (list ?? []).find(t => (t.details ?? '').includes(ASKS) && !['resolved', 'closed', 'rejected'].includes(t.status ?? ''))?.id;
export const accessProblem = (about: string): string | null => (about.trim().length < 10 ? 'Write in a few words what you want to send, like order updates from your shop.' : null);

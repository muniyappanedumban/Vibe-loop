/** Choosing single people for a Blink works only while features.blinkChoose is on (`open`). Off, the server can't carry it out: A Blink with such a choice is never sent, whoever made it: today's
 *  screens don't offer it, but an older build may have left one in the outbox. Pure (test/blinkAudience.test.ts). */
export const BLINK_NOT_YET = "Choosing who sees a story isn't available yet. Nothing was posted.";
const PEOPLE = ['include', 'hideFrom', 'audienceIds', 'visibility', 'exclude', 'only', 'hide'];
const none = (v: unknown) => v === undefined || v === null || (Array.isArray(v) && v.length === 0);
export function blinkChoice(path: string, body: any, open = false): string | null {
  if (path !== '/sparks') return null;
  if (!body || typeof body !== 'object' || Array.isArray(body)) return BLINK_NOT_YET;
  const ids = (v: unknown) => Array.isArray(v) && v.length > 0 && v.every(x => typeof x === 'string' && !!x);
  if (open && PEOPLE.every(k => k === 'include' || k === 'hideFrom' || none(body[k])) && (body.audience === 'custom' ? ids(body.include) && none(body.hideFrom) : body.audience === 'everyone' && none(body.include) && ids(body.hideFrom))) return null;
  return PEOPLE.some(k => !none(body[k])) || !(body.audience === undefined || body.audience === null || body.audience === 'everyone' || body.audience === 'close') ? BLINK_NOT_YET : null;
}
/** What a Blink says about who sees it: both fields, and they agree. */
export const blinkAudience = (audience: 'public' | 'circle' | 'quiet' | 'members' | 'chosen', c?: { mode: string; people: { id: string }[] }) => (audience === 'chosen' ? (c?.mode === 'except' ? { audience: 'everyone', close: false, hideFrom: c.people.map(p => p.id) } : { audience: 'custom', close: false, include: (c?.people ?? []).map(p => p.id) }) : audience === 'public' ? { audience: 'everyone', close: false } : { audience: 'close', close: true });
/** A saved draft that carries such a choice (no build we know saves one): true until the person chooses again who sees it. */
export const draftHasChoice = (b: any): boolean => !!b && b.mode === 'story' && (b.held === true || PEOPLE.some(k => !none(b[k])) || ['only', 'hide', 'include', 'hideFrom'].some(k => !none(b.pick?.[k])) || b.audience === 'custom');

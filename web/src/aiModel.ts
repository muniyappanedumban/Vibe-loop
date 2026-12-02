// R71 (owner confirmed 2 Dec, page JbR6Yc2SgeNQ3KKh6TUjNA items 25–33): the Ads Manager AI section. Our own small models on the
// server (vibeloop5); the web only shows what the server says, explains it, and never applies anything by itself. Pure, tested.
export const AI_FLAG = 'adworks.ai';
export const aiOn = (features: Record<string, unknown> | null | undefined) => features?.[AI_FLAG] === true;
export type Suggestion = { kind: string; title: string; explain: string; value?: string | number | null; confidence?: number | null; model?: { name: string; version: string | number } };
export type Suggestions = { enabled?: boolean; items?: Suggestion[] } | null | undefined;
const ORDER = ['health', 'summary', 'precheck', 'quality', 'budget', 'audience', 'time_area', 'lead_quality', 'fraud'];
export const KIND_LABEL: Record<string, string> = { health: 'Campaign health', summary: 'In plain words', precheck: 'Before review', quality: 'Ad quality',
  budget: 'Budget and bid', audience: 'Audience size', time_area: 'Best time and area', lead_quality: 'Lead quality', fraud: 'Unusual clicks' };
/** Only well-formed items, known kinds first in a fixed order; nothing when the server says the section is off. */
export function shown(s: Suggestions): Suggestion[] {
  if (!s || s.enabled === false) return [];
  const ok = (s.items ?? []).filter(i => i && typeof i.title === 'string' && i.title.trim() && typeof i.explain === 'string');
  return [...ok].sort((a, b) => (ORDER.indexOf(a.kind) + 99 * +(ORDER.indexOf(a.kind) < 0)) - (ORDER.indexOf(b.kind) + 99 * +(ORDER.indexOf(b.kind) < 0)));
}
/** "Fairly sure" style words instead of a raw score; nothing when the server sent none. */
export function sureness(c: number | null | undefined): string | null {
  if (c == null || !Number.isFinite(c)) return null;
  return c >= 0.8 ? 'Fairly sure' : c >= 0.5 ? 'Somewhat sure' : 'A guess, check it';
}

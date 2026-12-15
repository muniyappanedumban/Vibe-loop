// Messages, emoji, the caller's name and effects during a call (backend call_extras.py; owner, 15 Dec). Pure rules, test/callExtras.test.ts.
export type Feel = 'friends' | 'work' | 'class';
export type CallExtrasCfg = { chat: boolean; emoji: Record<Feel, string[]> | null; sayName: boolean; effects: boolean };
export type Own = { callChat?: boolean; callEmoji?: boolean; callSayName?: boolean; callEffects?: boolean };
export type Line = { id: number; who: string; text: string; to?: string; mine?: boolean };
export const FEELS: [Feel, string][] = [['friends', 'Friends'], ['work', 'Work'], ['class', 'Class']];
/** What is on for this person: the admin's switch first, then their own choice. Saying the name is off until they turn it on. */
export const extrasNow = (c: CallExtrasCfg | null | undefined, p: Own) => ({
  chat: c?.chat === true && p.callChat !== false, emoji: c?.emoji && p.callEmoji !== false ? c.emoji : null,
  sayName: c?.sayName === true && p.callSayName === true, effects: c?.effects === true && p.callEffects !== false });
/** Said aloud when a call comes in. Nothing for a silenced caller or a chat in the Hidden Vault: the name must not be heard. */
export function callerWords(a: { name?: string | null; media: 'audio' | 'video'; group?: string | null; silent?: boolean; hidden?: boolean }): string | null {
  if (a.silent || a.hidden) return null;
  const name = (a.name ?? '').replace(/[^\p{L}\p{M}\p{N} .'-]/gu, ' ').replace(/\s+/g, ' ').trim().slice(0, 40); const kind = a.media === 'video' ? 'video call' : 'voice call';
  if (a.group) return name ? `${name} is calling. Group ${kind}.` : `Group ${kind}.`;
  return name ? `${name} is calling. ${kind[0].toUpperCase() + kind.slice(1)}.` : null;
}
export const addLine = (l: Line[], x: Line): Line[] => [...l, x].slice(-50);
/** Small text over the call: the newest two that came in, for six seconds each. */
export const captions = (l: (Line & { at: number })[], now: number) => l.filter(x => !x.mine && now - x.at < 6000).slice(-2);
/** Not more than four emoji a second from one phone. */
export const mayReact = (times: number[], now: number): number[] | null => { const t = times.filter(x => now - x < 1000); return t.length >= 4 ? null : [...t, now]; };

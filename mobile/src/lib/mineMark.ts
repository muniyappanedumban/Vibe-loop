// Pictures on this phone that have the own avatar in them (features.myAvatar, avatarUse; OFF). Whatever is made of one is noted too, and every upload of a noted file is marked on the server by the id of the file (lib/uploads.ts), so a post with it says so.
// Kept in memory only: after a restart the small word drawn into the picture still says it. Pure (test/avatarUse.test.ts).
import { onLeave } from './accountScope';
// The same for what the server keeps (a picture of RAJI, a post on a card): madeFrom remembers which kept files are in a new one, uploads.ts sends those ids, and the server alone decides what the new file says.
const has = new Set<string>(), used = new Map<string, string[]>(), MOST = 100;
/** A picture held as text is known by its length and three pieces of it: the whole text of many pictures is not kept twice. */
const bare = (u: string) => (u.startsWith('data:') && u.length > 400 ? `${u.length}:${u.slice(200, 260)}:${u.substr(u.length >> 1, 60)}:${u.slice(-60)}` : u.split('?')[0]);
/** The id of a kept file in its address, or null for a file of this phone. */
export const keptId = (u?: string | null): string | null => (u && !u.startsWith('data:') ? /(?:^|\/)media\/([A-Za-z0-9]{1,40})\.[a-z0-9]{1,5}(?:\?|$)/.exec(u)?.[1] ?? null : null);
export const usedIn = (u?: string | null): string[] => { if (!u) return []; const k = keptId(u); return k ? [k] : used.get(bare(u)) ?? []; };
export const noteMine = (uri: string): void => { has.add(bare(uri)); if (has.size > 60) has.delete(has.values().next().value!); };
export const isMine = (uri?: string | null): boolean => !!uri && has.has(bare(uri));
/** The finished file `out` was made from these: when one of them has the avatar in it, so has the new one; and what was used for them was used for it. */
export const madeFrom = (out: string, ...of: (string | null | undefined)[]): string => {
  if (of.some(isMine)) noteMine(out);
  const ids = [...new Set([...usedIn(out), ...of.flatMap(usedIn)])].slice(0, MOST); if (ids.length && !keptId(out)) { used.delete(bare(out)); used.set(bare(out), ids); if (used.size > 200) used.delete(used.keys().next().value!); }
  return out; };
onLeave(() => { has.clear(); used.clear(); });

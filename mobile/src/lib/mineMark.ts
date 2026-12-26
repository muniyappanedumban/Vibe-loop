// Pictures on this phone that have the own avatar in them (features.myAvatar, avatarUse; OFF). Whatever is made of one is noted too, and every upload of a noted file is marked on the server by the id of the file (lib/uploads.ts), so a post with it says so.
// Kept in memory only: after a restart the small word drawn into the picture still says it. Pure (test/avatarUse.test.ts).
import { onLeave } from './accountScope';
const has = new Set<string>(), bare = (u: string) => u.split('?')[0];
export const noteMine = (uri: string): void => { has.add(bare(uri)); if (has.size > 60) has.delete(has.values().next().value!); };
export const isMine = (uri?: string | null): boolean => !!uri && has.has(bare(uri));
/** The finished file `out` was made from these: when one of them has the avatar in it, so has the new one. */
export const madeFrom = (out: string, ...of: (string | null | undefined)[]): string => { if (of.some(isMine)) noteMine(out); return out; };
onLeave(() => has.clear());

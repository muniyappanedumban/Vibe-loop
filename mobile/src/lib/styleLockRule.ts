/** Style lock (ONE LIST 845): one look for every post of a campaign. Pure (test/styleLock.test.ts). Server: routes_creator_tools.py /me/style-locks. */
export type Lock = { lens: string; look: string; font: string; color: string };
export type Locks = Record<string, Lock>;
export const MAX_LOCKS = 20;
/** Letters of any script we support, numbers, spaces, - and _. Same rule as the server. */
export const nameOk = (n: string) => /^[\p{L}\p{N}_ऀ-෿ -]{2,40}$/u.test(n);
/** Why this can't be saved, or null. */
export const lockProblem = (locks: Locks, name: string): 'name' | 'full' | null => !nameOk(name) ? 'name' : !Object.keys(locks).includes(name) && Object.keys(locks).length >= MAX_LOCKS ? 'full' : null;
/** What can be used now. A lens or look that staff have since turned off is left out, so it never reaches a post. */
export function usable(l: Lock, o: { lenses: string[]; looks: string[]; fonts: readonly string[] }): Partial<Lock> {
  return { ...(o.lenses.includes(l.lens) ? { lens: l.lens } : {}), ...(o.looks.includes(l.look) ? { look: l.look } : {}),
    ...(o.fonts.includes(l.font) ? { font: l.font } : {}), ...(/^#[0-9a-fA-F]{6}$/.test(l.color) ? { color: l.color } : {}) };
}

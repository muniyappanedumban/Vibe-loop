/** How long unsent things of an account that is no longer signed in on this phone are kept. Pure (test/unsentRules.test.ts). */
export const KEEP_MS = 30 * 86_400_000;
type Item = { id: string; account: string; at: number };
export const staleUnsent = (items: readonly Item[], here: readonly string[], now: number): string[] =>
  items.filter(i => i.account !== 'none' && !here.includes(i.account) && now - i.at > KEEP_MS).map(i => i.id);
export const unsentOf = (items: readonly Item[], account: string | null): number => items.filter(i => i.account === account).length;

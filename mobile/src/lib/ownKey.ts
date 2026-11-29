/** The key to speak of: the one in use, and only when the same key is kept for THIS account. Reads only; never makes one. */
export function ownKey(inUse: string | null, stored: string | null | undefined): string | null {
  if (!inUse || !stored) return null;
  try { const j = JSON.parse(stored); return j && j.pk === inUse && typeof j.sk === 'string' && j.sk ? inUse : null; } catch { return null; }
}
/** Where e2ee.ts keeps an account's key pair; a test holds the two together. */
export const keyPlace = (id: string) => `vibeloop.e2ee.${id.replace(/[^\w.-]/g, '_')}`;
/** Look again? Only while there is no key, and five looks at most each time the screen is opened. */
export const again = (pk: string | null, looks: number) => !pk && looks < 5;

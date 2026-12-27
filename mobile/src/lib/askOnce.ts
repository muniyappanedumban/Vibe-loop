/** One ask per little while. A tab tapped twice in a minute asks the server for the same thing once; the first answer is still on screen. */
export const fresh = (store: Map<string, number>, key: string, ms: number, now = Date.now()): boolean => {
  const t = store.get(key); if (t !== undefined && now - t < ms) return false; store.set(key, now); return true;
};
const asks = new Map<string, number>();
export const askAgain = (key: string, ms: number) => fresh(asks, key, ms);

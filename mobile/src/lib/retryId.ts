/** The same words sent again after a lost answer keep their id: the server knows the id, so they are never there twice. */
const kept = new Map<string, string>(); let n = 0;
export function retryId(what: string): string {
  let id = kept.get(what); if (!id) { id = `cm_${Date.now().toString(36)}${(n++ % 1296).toString(36)}${Math.random().toString(36).slice(2, 8)}`; if (kept.size > 50) kept.delete(kept.keys().next().value!); kept.set(what, id); }
  return id;
}
export const arrived = (what: string): void => { kept.delete(what); };

/** Did the server really say no (a wrong code or password)? No internet (0) or a server fault (500 and up) keeps what was typed. */
export const refusedByServer = (e: any): boolean => e?.status >= 400 && e?.status < 500 && e?.status !== 408 && e?.status !== 429;

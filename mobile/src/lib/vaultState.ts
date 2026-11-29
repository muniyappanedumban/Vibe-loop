/** Lets the chat store ask the vault without importing it (the vault imports the chat store). Until the vault answers, nothing may be loaded. */
let ask: (id: string) => boolean = () => false;
export const setVaultAnswer = (f: (id: string) => boolean) => { ask = f; };
export const chatMayLoad = (id: string): boolean => ask(id);

/** Group calls that really exist: a ring from the server (a minute), or one on screen. Only these skip the PIN; a link naming a chat does not. */
export const RING_MS = 60_000;
const rung = new Map<string, number>(); const onScreen = new Map<string, number>();
export const callRang = (convId: string, now = Date.now()) => { if (convId) rung.set(convId, now); };
export const callShown = (convId: string, on: boolean) => { if (!convId) return; rung.delete(convId); const n = (onScreen.get(convId) ?? 0) + (on ? 1 : -1); n > 0 ? onScreen.set(convId, n) : onScreen.delete(convId); };
export const callIsReal = (convId: string, now = Date.now()): boolean => { const t = rung.get(convId); return onScreen.has(convId) || (t !== undefined && now >= t && now - t < RING_MS); };

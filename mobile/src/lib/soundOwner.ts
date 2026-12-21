// Who is heard now (lib/oneSound): one player at a time, app-wide. Kept free of React so it can be tested alone.
export type Owner = { stop: () => void };
let owner: Owner | null = null;
/** `me` is heard now: the one heard before it pauses. */
export function claimSound(me: Owner) { if (owner && owner !== me) { const was = owner; owner = null; try { was.stop(); } catch { /* released */ } } owner = me; }
export function releaseSound(me: Owner) { if (owner === me) owner = null; }
export const soundOwner = () => owner;

// Signed-in devices in Adworks Settings (owner docs ADV §05/§21, audit B7): the same sessions as the app's Devices screen
// (server routes_security /me/sessions). Pure; test/sessions.test.ts.
export type Ses = { id: string; device: string | null; ip: string | null; createdAt: number; lastSeen: number | null; current: boolean };
/** This device first, then the most recently used. */
export const sortSessions = (xs: Ses[]) => [...xs].sort((a, b) => Number(b.current) - Number(a.current) || (b.lastSeen ?? b.createdAt) - (a.lastSeen ?? a.createdAt));
/** A device name people recognise; never empty. */
export const deviceName = (s: Ses) => (s.device ?? '').trim() || 'Unknown device';
/** After a revoke: did that end this browser's own sign-in? Then sign out here too. */
export const endsHere = (r: { signedOutSelf?: boolean } | null | undefined, s: Ses) => !!(r?.signedOutSelf || s.current);

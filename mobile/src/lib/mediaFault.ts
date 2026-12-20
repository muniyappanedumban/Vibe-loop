// Why a picture or video did not open (owner 20 Dec): a file that is gone or not allowed must not be called a network problem.
export type Fault = 'gone' | 'denied' | 'net';
/** null = no answer at all (offline, server down). */
export const faultOf = (status: number | null): Fault => (status === 404 || status === 410 ? 'gone' : status === 401 || status === 403 ? 'denied' : 'net');
/** Asks for the first byte only, with the same sign-in a player sends to our server. */
export async function whyNot(uri: string): Promise<Fault> {
  try {
    const { clipSource } = require('./showUrl'); const s = clipSource(uri); const u = typeof s === 'string' ? s : s.uri; const h = typeof s === 'string' ? {} : s.headers;
    const r = await fetch(u, { headers: { ...h, Range: 'bytes=0-0' } }); return r.ok ? 'net' : faultOf(r.status);
  } catch { return 'net'; }
}

// A press that failed and that its screen said nothing about. The shared button waits for the press to end (one tap = one action), so it is the
// last one that hears of the failure: it tells the person here instead of staying silent.
export type Fault = { say: string | null; report: boolean };
/** Words meant for programmers: never shown. */
const RAW = /exception|has been rejected|caused by|\bnative\b|undefined|\bnull\b|not a function|\bjava\.|\berrno\b|https?:\/\/|\[object|[{}<>]/i;
export function pressFault(e: any, general: string): Fault {
  if (e?.told || e?.name === 'AbortError' || e?.status === 401) return { say: null, report: false };      // its screen said it, the person closed it, or the app is already asking them to sign in
  const words = typeof e?.message === 'string' ? e.message.trim() : ''; const plain = !!words && words.length <= 300 && !RAW.test(words);
  if (typeof e?.status === 'number') return { say: plain ? words : general, report: false };      // the server's own answer
  return e?.name === 'Error' && plain ? { say: words, report: false } : { say: general, report: true };
}

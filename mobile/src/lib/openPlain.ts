// Opening another app (UPI, phone, e-mail, maps, a link). When the phone has nothing for it, the person is told in plain words:
// a screen that waits for the answer shows them itself, and a tap nobody waits for gets the app's own notice instead of silence.
export type Kind = 'upi' | 'phone' | 'mail' | 'link';
export const kindOf = (url: unknown): Kind => { const u = String(url ?? '').toLowerCase(); return /^(upi|gpay|tez|phonepe|paytmmp|bhim):/.test(u) ? 'upi' : /^(tel|sms|smsto):/.test(u) ? 'phone' : u.startsWith('mailto:') ? 'mail' : 'link'; };

/** The answer is a promise that knows whether anybody listens to it. Not a native one: the browser's await would pass such a one by without asking. */
export function openPlain(open: (url: string) => Promise<any>, words: (k: Kind) => string, tell: (say: string) => void) {
  return (url: string): Promise<any> => {
    let heard = false;
    const real = (async () => open(url))().catch(() => { throw new Error(words(kindOf(url))); });
    real.catch(e => { if (!heard) tell(e.message); });
    const it: any = { then: (a?: any, b?: any) => { heard = true; return real.then(a, b); }, catch: (b?: any) => { heard = true; return real.catch(b); }, finally: (f?: any) => { heard = true; return real.finally(f); }, [Symbol.toStringTag]: 'Promise' };
    return it;
  };
}

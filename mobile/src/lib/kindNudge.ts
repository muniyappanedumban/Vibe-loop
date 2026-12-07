// Audit A/C5: before a comment that may hurt, the server asks once (features.kindNudge, OFF): 409 {code: "kind_nudge"}. The person decides; "post anyway" sends it again, confirmed.
import { create } from 'zustand';
import { same, scope } from './accountScope';
type Send = (method: string, path: string, body?: any) => Promise<any>;
export const useKind = create<{ why: string | null; answer: ((yes: boolean) => void) | null }>(() => ({ why: null, answer: null }));
/** One question at a time; another one meanwhile counts as "no", so nothing is posted without an answer. */
export const askKind = (why: string) => new Promise<boolean>(done => { if (useKind.getState().answer) return done(false);
  useKind.setState({ why, answer: yes => { useKind.setState({ why: null, answer: null }); done(yes); } }); });
export const kindly = (send: Send, ask: (why: string) => Promise<boolean> = askKind): Send => async (method, path, body) => {
  const mine = scope();
  try { return await send(method, path, body); }
  catch (e: any) {
    if (e?.status !== 409 || e?.body?.code !== 'kind_nudge') throw e;
    if (!(await ask(e.message)) || !same(mine)) throw Object.assign(new Error('Not posted. You can change the words and try again.'), { status: 0, kept: same(mine) });
    return send(method, path, { ...body, confirmed: true });
  }
};

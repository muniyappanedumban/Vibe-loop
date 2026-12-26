/** "... is off in your RAJI settings" is not the end of the road: the server names the person's own switch (X-Raji-Switch, backend/app/ai_stop.switch_off), the page offers to turn it on,
 *  and what they asked for then goes on by itself. The app does the same (mobile/src/lib/rajiSwitch.ts). Only after something the person did; "Cancel" holds until the page is opened again. */
const no = new Set<string>();
export const forgetNo = () => no.clear();
export const mayOffer = (method: string, path: string, status: number, sw: string | null): sw is string =>
  status === 403 && method !== 'GET' && !!sw && /^[A-Za-z0-9]{2,20}(,[A-Za-z0-9]{2,20}){0,3}$/.test(sw) && path !== '/rji/settings' && path !== '/me/ai' && !no.has(sw);
/** "all" is the switch for every smart feature of the account, the others are RAJI's own (two that stop the same thing come with a comma). */
export const turnOnCall = (sw: string): { path: string; body: unknown } => (sw === 'all' ? { path: '/me/ai', body: { on: true } } : { path: '/rji/settings', body: { switches: Object.fromEntries(sw.split(',').map(n => [n, true])) } });
/** Asks, and turns it on. True: it is on now. */
export async function offerSwitch(sw: string, says: string, ask: (text: string, yes: string) => Promise<boolean>, put: (path: string, body: unknown) => Promise<unknown>): Promise<boolean> {
  if (!(await ask(`${says.replace(/[.\s]+$/, '')}. Turn it on and go on?`, 'Turn on'))) { no.add(sw); return false; }
  const c = turnOnCall(sw);
  try { await put(c.path, c.body); return true; } catch { return false; }
}

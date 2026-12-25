// "... is off in your RAJI settings" is not the end of the road: the server names the person's own switch (x-raji-switch, backend/app/ai_stop.switch_off), the app offers to turn it on,
// and what they asked for then goes on by itself. Only after something the person did, never for a page that loads or words heard on a call; "Not now" holds until the app is opened again.
const later = new Set<string>(); let open = false;
export const forgetLater = () => later.clear();
/** May the question be put? `who`: the account it is about, so another account on this phone is asked for itself. */
export const mayOffer = (x: { method: string; path: string; status: number; sw: string | null | undefined; who: string | null }): boolean =>
  x.status === 403 && x.method !== 'GET' && !!x.sw && /^[A-Za-z0-9]{2,20}(,[A-Za-z0-9]{2,20}){0,3}$/.test(x.sw) && !/^\/rji\/(settings|call\/)|^\/me\/ai$/.test(x.path) && !later.has(`${x.who}:${x.sw}`);
type Call = (m: string, p: string, b?: any) => Promise<any>;
/** The person's yes was given: "all" is the switch for every smart feature of the account, the others are RAJI's own (two that stop the same thing come with a comma). */
export const turnOn = (call: Call, sw: string): Promise<any> => (sw === 'all' ? call('PUT', '/me/ai', { on: true }) : call('PUT', '/rji/settings', { switches: Object.fromEntries(sw.split(',').map(n => [n, true])) }));
/** Asks, and turns it on. True: it is on now. */
export async function offer(sw: string, says: string, who: string | null, ask: (o: { title: string; message?: string; ok?: string; cancel?: string }) => Promise<boolean>, call: Call, $t: (k: string, en: string) => string): Promise<boolean> {
  if (open) return false; open = true;
  try {
    if (!(await ask({ title: says, message: $t('app.lib.rajiSwitch.ask', 'Turn it on and go on? You can switch it off again in your settings.'), ok: $t('app.lib.rajiSwitch.on', 'Turn on'), cancel: $t('app.lib.rajiSwitch.later', 'Not now') }))) { later.add(`${who}:${sw}`); return false; }
    await turnOn(call, sw); return true;
  } catch { return false; } finally { open = false; }
}

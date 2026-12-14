/** Is the person holding the phone its owner? Asked before a cash-out (owner's question 56). This phone's fingerprint, face or screen lock; a browser can't ask for one.
 *  Pure: everything of the phone is passed in (test/askPerson.test.ts). It protects an unlocked phone in someone else's hand; the server's own rules stay what they are. */
export type Asked = 'yes' | 'no' | 'nolock' | 'web';
export type Phone = { web: boolean; /** 0: no screen lock of any kind is set up. */ level(): Promise<number>; ask(why: string): Promise<{ success: boolean }> };
export async function askPerson(p: Phone, why: string): Promise<Asked> {
  if (p.web) return 'web';
  try { if (!(await p.level())) return 'nolock'; return (await p.ask(why)).success === true ? 'yes' : 'no'; } catch { return 'no'; }   // whatever goes wrong, nobody has been confirmed
}
/** May the cash-out go on? on: the person's own setting; not set means on. */
export async function mayCashOut(p: Phone, on: boolean): Promise<{ ok: boolean; say?: string }> {
  if (!on) return { ok: true };
  const r = await askPerson(p, 'Confirm it’s you to cash out'); if (r === 'yes' || r === 'web') return { ok: true };
  return { ok: false, say: r === 'nolock' ? 'This phone has no screen lock, so we can’t tell it’s you. Set one, or turn the question off in Settings → Account & security.' : 'It wasn’t confirmed that it’s you. Nothing was sent.' };
}
/** L1558: may a Loop be released to the public? Asked only with features.publishBiometric on and the person's own setting on (not set means on). */
export async function mayPublish(p: Phone, featureOn: boolean, on: boolean): Promise<{ ok: boolean; say?: string }> {
  if (!featureOn || !on) return { ok: true };
  const r = await askPerson(p, 'Confirm it’s you to release this'); if (r === 'yes' || r === 'web') return { ok: true };
  return { ok: false, say: r === 'nolock' ? 'This phone has no screen lock, so we can’t tell it’s you. Set one, or turn the question off in Settings → Account & security.' : 'It wasn’t confirmed that it’s you. Nothing was released.' };
}
/** Turning the question on needs a lock that can be asked; turning it off needs the person, unless this phone has nothing to ask with. */
export async function mayChange(p: Phone, to: boolean): Promise<{ ok: boolean; say?: string }> {
  const r = await askPerson(p, to ? 'Confirm it’s you' : 'Confirm it’s you to turn this off');
  if (r === 'yes' || (r === 'nolock' && !to)) return { ok: true };
  return { ok: false, say: r === 'web' ? 'Change this in the app on your phone. A browser can’t confirm that it’s you.' : r === 'nolock' ? 'Set a screen lock on this phone first.' : 'It wasn’t confirmed that it’s you. Nothing was changed.' };
}

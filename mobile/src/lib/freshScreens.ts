/** What is on screen after a change of account. Pure (test/freshScreens.test.ts); App runs it for every change where somebody leaves: a switch, a new
 *  sign-in over another account, a sign-out, a refused renewal. Not for a renewed token (same account) and not at start (nobody leaves).
 *  New routes have no key, so every screen is mounted anew: an open chat, a composer, a profile form never go over to the next account. */
type Route = { name: string; key?: string; params?: object };
export function freshScreens(top: Route | undefined, to: string | null, module: string): Route[] {
  if (top?.name === 'SignIn') return [top];   // it is the one that is changing the account, and goes on by itself
  return [{ name: to === null ? 'SignIn' : module === 'chat' ? 'ChatMain' : 'Main' }];
}

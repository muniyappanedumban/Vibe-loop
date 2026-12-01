// Adworks sign-in steps (pure; tested in web/test/signinFlow.test.ts). Most VibeLoop accounts are made with a code to the
// email or phone and have no password, so "email me a code" is the default; the password path stays for accounts that have one.
export type SignInStep = { kind: 'ask'; method: 'code' | 'password' } | { kind: 'code'; identifier: string } | { kind: 'mfa'; ticket: string };
export type SignInAnswer = { token?: string; refreshToken?: string; mfaRequired?: boolean; mfaTicket?: string };
/** What the server's answer to /auth/login, /auth/otp/verify or /auth/mfa/verify means for the screen. */
export function afterAnswer(r: SignInAnswer): { token: string; refreshToken: string | null } | { step: SignInStep } | { error: string } {
  if (r.mfaRequired && r.mfaTicket) return { step: { kind: 'mfa', ticket: r.mfaTicket } };
  if (r.token) return { token: r.token, refreshToken: r.refreshToken ?? null };
  return { error: 'Finish signing in in the VibeLoop app, then come back here.' };      // e.g. a new-device approval the web can't do
}
/** The identifier as the server expects it: trimmed; an @ID keeps its @. */
export const cleanIdentifier = (s: string) => s.trim();
/** A 6-digit sign-in code (the server checks the same). */
export const isCode = (s: string) => /^\d{6}$/.test(s.trim());

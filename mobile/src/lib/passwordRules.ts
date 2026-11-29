/** The checks the app can make before asking the server (backend/app/seed_password.py decides; this only saves a wasted try). */
export const MIN_PASSWORD = 14;
export const MAX_PASSWORD = 200;
export function passwordProblem(current: string, next: string, again: string): string | null {
  const chars = [...next];   // characters as the server counts them, not UTF-16 units
  if (!next.trim() || chars.length < MIN_PASSWORD) return `Use at least ${MIN_PASSWORD} characters`;
  if (chars.length > MAX_PASSWORD) return `Use at most ${MAX_PASSWORD} characters`;
  if (new Set(chars).size < 6) return 'Use more different characters';
  if (next !== again) return "The two new passwords don't match";
  if (next === current) return 'Choose a password different from the current one';
  return null;
}
/** What to tell the person when the request fails. Only plain server text is shown, never a 422 body (it can repeat what was typed). */
export function changeFailure(status: number, message: string): { text: string; maybeChanged: boolean } {
  if (status === 0) return { text: "We couldn't hear back from the server, so your password may or may not have changed. Try signing in with the new one first.", maybeChanged: true };
  if (status >= 500) return { text: 'Something went wrong on our side. Your password may or may not have changed. Try signing in with the new one first.', maybeChanged: true };
  if (status === 429) return { text: 'Too many tries. Wait a while before trying again.', maybeChanged: false };
  if (status === 400 || status === 403 || status === 409) return { text: message, maybeChanged: false };
  if (status === 404) return { text: "Changing your password isn't available on this server yet.", maybeChanged: false };
  return { text: "That didn't work. Nothing was changed.", maybeChanged: false };
}
/** Time away before typed passwords are wiped: at once without 2FA, after 2 minutes when someone may be fetching a code. */
export const AWAY_LIMIT_MS = 120_000;
export const wipeAfterAway = (awayMs: number, mfa: boolean | null): boolean => mfa === false || awayMs < 0 || awayMs >= AWAY_LIMIT_MS;
/** Authenticator (6 digits) or recovery code (xxxx-xxxx-xxxx-xxxx; dashes optional). The server decides; this only enables the button. */
export const MAX_CODE = 24;
export const cleanCode = (t: string): string => t.replace(/[^0-9A-Za-z-]/g, '').slice(0, MAX_CODE);
export const codeLooksComplete = (c: string): boolean => /^\d{6}$/.test(c) || c.replace(/-/g, '').length === 16;

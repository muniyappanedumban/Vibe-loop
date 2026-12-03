// R125 J10-4: the server refuses an under-18 sign-up with 403. Say it kindly and keep saying it (not a toast that disappears).
// No retry, nothing stored: the screen keeps only what was typed, so a mistyped date can be fixed.
export const AGE_WORDS = 'VibeLoop is for people 18 and over, so we can’t create this account. Nothing was saved. If you typed your date of birth wrong, fix it and try again.';
export function signupRefusal(e: any): string | null {
  if (e?.status !== 403) return null;
  const d = typeof e?.message === 'string' ? e.message : '';
  if (/guardian|suspend/i.test(d)) return null;   // those have their own screens
  return /\b(18|age|aged|old enough|birth|date of birth)\b/i.test(d) ? AGE_WORDS : d || 'We can’t create this account. Nothing was saved.';
}

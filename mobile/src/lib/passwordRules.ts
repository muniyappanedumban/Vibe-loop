// The server decides (routes_password.py, vibeloop2 3418bb11f); this only says early what it would refuse, so a try isn't used up.
export function newPasswordNote(current: string, pw: string, again: string): string | null {
  if (!pw) return null;
  if (pw.length < 8) return 'At least 8 characters';
  if (pw.toLowerCase() === pw || pw.toUpperCase() === pw || !/\d/.test(pw)) return 'Use upper and lower case letters and a number';
  if (pw === current) return 'Choose a password different from the current one';
  if (again && again !== pw) return "The two new passwords don't match";
  return null;
}
export const passwordReady = (current: string, pw: string, again: string, needsCode: boolean, code: string): boolean =>
  !!current && !!pw && again === pw && !newPasswordNote(current, pw, again) && (!needsCode || code.trim().length >= 6);

/** The app's own PIN and the second PIN (features.duressPin). Pure (test/appPin.test.ts). Both are kept on this phone only, as one slow hash each with one salt. */
export type Pins = { salt: string; rounds: number; pin: string; second?: string; signOut?: boolean };
export type As = 'own' | 'second';
const same = (a: string, b: string) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ (b.charCodeAt(i) || 0); return d === 0; };
/** Both are always compared. If they were ever the same, the one that hides wins. */
export function which(p: Pins, hash: string): As | null { const a = same(p.pin, hash), b = !!p.second && same(p.second, hash); return b ? 'second' : a ? 'own' : null; }
/** Whoever is in with the second PIN changes that one, and the page looks the same. The own PIN stays. */
export const changed = (old: Pins | null, as: As, n: Pins): Pins => (old && as === 'second' ? { ...old, second: n.pin } : n);
/** Something is stored but can't be understood: a PIN nobody can type, so the only way on is to sign out. Never "no PIN". */
export const BROKEN: Pins = { salt: '', rounds: 1, pin: '-' };
export const readPins = (t: string | null): Pins | null => { if (t === null) return null; try { const p = JSON.parse(t); return p && typeof p.salt === 'string' && typeof p.pin === 'string' && p.rounds > 0 ? p : BROKEN; } catch { return BROKEN; } };
export function pinProblem(pin: string, again: string, second: string): string | null {
  if (!/^\d{6}$/.test(pin)) return 'Choose a PIN of 6 digits.';
  if (pin !== again) return "The PINs don't match.";
  if (second && !/^\d{6}$/.test(second)) return 'The second PIN needs 6 digits too.';
  return second === pin ? 'The second PIN must be different.' : null;
}
/** Chats with Vibe Lock in a saved copy of the chat list. */
export function lockedIn(saved: string | null): string[] { try { return (JSON.parse(saved ?? '{}').convs ?? []).filter((c: any) => c.locked).map((c: any) => c.id); } catch { return []; } }
export const waitsFor = (path: string, locked: readonly string[]) => locked.some(id => path.startsWith(`/conv/${id}/`));

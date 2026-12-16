// Simple version, New chat (owner, 13 Dec): one list of people to write to. Pure (test/people.test.ts).
import { typedNumbers } from '../lib/typedNumbers';
export type Person = { id: string; name: string; handle: string; hue?: number; avatar?: string | null; verified?: boolean; /** friends we share (findRequest) */ together?: number };
/** The one phone number typed, or null. Letters or an @ mean it is a name or an @ID. */
export const numberIn = (q: string): string | null => (/^[+\d\s()-]+$/.test(q.trim()) ? typedNumbers(q)[0] ?? null : null);
export const wordOf = (q: string) => q.trim().replace(/^@+/, '').toLowerCase();
const fits = (p: Person, w: string) => !w || p.name.toLowerCase().includes(w) || p.handle.toLowerCase().replace(/^@/, '').includes(w);
/** Friends first, then people I follow, each by name; then what the search found. Each person once, never myself. */
export function peopleRows(o: { me: string | null; q: string; friends: readonly Person[]; following: readonly Person[]; found: readonly Person[]; hide?: readonly string[] }): { known: Person[]; others: Person[] } {
  const w = wordOf(o.q); const seen = new Set([o.me, ...(o.hide ?? [])]); const byName = (a: Person, b: Person) => a.name.localeCompare(b.name);
  const take = (l: readonly Person[]) => l.filter(p => !seen.has(p.id) && !!seen.add(p.id));
  return { known: [...take([...o.friends].filter(p => fits(p, w)).sort(byName)), ...take([...o.following].filter(p => fits(p, w)).sort(byName))], others: take(o.found) };
}

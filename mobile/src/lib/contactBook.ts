// Choosing people from the phone's own contacts (features.contactsPicker, OFF). Pure: names stay on this phone; only the chosen numbers are looked up.
export type Entry = { id: string; name: string; numbers: string[] };
export type Ticks = Record<string, string[]>;      // contact id → the numbers ticked

const digits = (s: string) => s.replace(/\D/g, '');
/** One way to write a number, so the same one saved twice (with 0, +91 or spaces) is one. Null: too short to be a whole number. */
export function plainNumber(raw: string): string | null {
  const d = digits(raw);
  if (d.length < 10 || d.length > 15) return null;
  if (d.length === 11 && d[0] === '0') return d.slice(1);
  if (d.length === 12 && d.startsWith('91') && !raw.trim().startsWith('+9100')) return d.slice(2);
  return d.length === 10 ? d : '+' + d;
}
/** The phone's contacts as rows: A to Z, only those with a whole number, the same number under one name once. */
export function book(raw: { id?: string; name?: string | null; firstName?: string | null; lastName?: string | null; phoneNumbers?: { number?: string | null; digits?: string | null }[] | null }[]): Entry[] {
  const out: Entry[] = []; const seen = new Set<string>();
  raw.forEach((c, i) => {
    const numbers = [...new Set((c.phoneNumbers ?? []).map(p => plainNumber(p.number ?? p.digits ?? '')).filter((n): n is string => !!n))];
    if (!numbers.length) return;
    const name = (c.name || [c.firstName, c.lastName].filter(Boolean).join(' ')).trim() || showNumber(numbers[0]);
    const key = name.toLowerCase() + '|' + [...numbers].sort().join(','); if (seen.has(key)) return; seen.add(key);      // the same person kept in two accounts
    out.push({ id: c.id ?? `c${i}`, name, numbers });
  });
  return out.sort((a, b) => a.name.localeCompare(b.name, 'en-IN', { sensitivity: 'base' }));
}
export const showNumber = (n: string): string => (/^\d{10}$/.test(n) ? `${n.slice(0, 5)} ${n.slice(5)}` : n);
/** Search by name (any word's beginning, or inside it) or by any part of a number. */
export function look(list: Entry[], q: string): Entry[] {
  const w = q.trim().toLowerCase(); if (!w) return list;
  const d = digits(w); const byNumber = d.length >= 2 && !/[^\d\s+()-]/.test(w); const n = d.length === 12 && d.startsWith('91') ? d.slice(2) : d.replace(/^0(?=\d{4})/, '');
  return byNumber ? list.filter(c => c.numbers.some(x => x.includes(n)) || c.name.includes(w)) : list.filter(c => c.name.toLowerCase().includes(w));
}
export const tick = (t: Ticks, c: Entry): Ticks => { const { [c.id]: had, ...rest } = t; return had?.length ? rest : { ...rest, [c.id]: c.numbers }; };
export const tickNumber = (t: Ticks, c: Entry, n: string): Ticks => { const { [c.id]: had = [], ...rest } = t; const now = had.includes(n) ? had.filter(x => x !== n) : [...had, n]; return now.length ? { ...rest, [c.id]: now } : rest; };
export const tickAll = (t: Ticks, list: Entry[], on: boolean): Ticks => { const out = { ...t }; for (const c of list) if (on) out[c.id] = c.numbers; else delete out[c.id]; return out; };
export const allTicked = (t: Ticks, list: Entry[]): boolean => list.length > 0 && list.every(c => t[c.id]?.length === c.numbers.length);
/** Every ticked number once. */
export const chosen = (t: Ticks): string[] => [...new Set(Object.values(t).flat())];

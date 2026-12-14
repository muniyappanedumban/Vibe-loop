// One circle per person on the stories row, and a person's stories one after another in the viewer.
type S = { id: string; by: string };
/** A person's stories together, people in the order their first story came. Nothing is added or dropped. */
export function byPerson<T extends S>(list: T[]): T[] {
  const m = new Map<string, T[]>(); for (const x of list) { const a = m.get(x.by); if (a) a.push(x); else m.set(x.by, [x]); }
  return [...m.values()].flat();
}
/** The circles: the person's first story not seen yet (else their first), and where it is in the list. */
export function circles<T extends S>(list: T[], seen: string[]): { x: T; at: number; fresh: boolean }[] {
  const m = new Map<string, { x: T; at: number; fresh: boolean }>();
  list.forEach((x, at) => { const fresh = !seen.includes(x.id), had = m.get(x.by); if (!had) m.set(x.by, { x, at, fresh }); else if (fresh && !had.fresh) { had.x = x; had.at = at; had.fresh = true; } });
  return [...m.values()];
}

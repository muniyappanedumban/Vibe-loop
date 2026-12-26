// What may be done to several rows of a shop desk together. Pure; test/bulkPick.test.ts.
import type { Field } from './shopDesk';
export type DeskCard = { id: string; title: string; actions: { key: string; name: string; danger?: boolean; fields?: (Field & { must?: boolean })[] }[] };
/** Every thing at least one row can do, how many can, and the fields that may be the same for all. Papers and pictures belong to one row. */
export function deskMany(cards: DeskCard[]): { key: string; name: string; danger: boolean; n: number; fields: Field[] }[] {
  const out = new Map<string, { key: string; name: string; danger: boolean; n: number; fields: Field[] }>();
  for (const c of cards) for (const a of c.actions) { const x = out.get(a.key); if (x) { x.n++; x.danger ||= !!a.danger; } else out.set(a.key, { key: a.key, name: a.name, danger: !!a.danger, n: 1, fields: (a.fields ?? []).filter(f => !f.locked && f.kind !== 'paper' && f.key !== 'name') }); }
  return [...out.values()];
}

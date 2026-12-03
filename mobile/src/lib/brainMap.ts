// Brain Map: the topics of a person's own Loops (R151: it used to draw the same made-up topics for everyone).
const PLACES = [{ x: 60, y: 50 }, { x: 250, y: 55 }, { x: 55, y: 180 }, { x: 245, y: 180 }, { x: 150, y: 210 }];
export type Topic = { label: string; count: number; x: number; y: number; r: number };
export function topicsOf(loops: { template?: string | null }[]): Topic[] {
  const n = new Map<string, number>();
  for (const l of loops) { const k = String(l?.template ?? '').trim(); if (k) n.set(k, (n.get(k) ?? 0) + 1); }
  const top = [...n].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, PLACES.length); const most = top[0]?.[1] ?? 1;
  return top.map(([label, count], i) => ({ label: label.length > 14 ? label.slice(0, 13) + '…' : label, count, ...PLACES[i], r: 14 + Math.round((count / most) * 12) }));
}

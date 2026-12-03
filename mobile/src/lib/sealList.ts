/** The seals to draw beside a name: known ones, each once, at most three (the server decides who has which and where it shows). Pure (test/seals.test.ts). */
export type HasSeals = { seals?: { type: string; from?: string }[] | null };
export function sealList(of: HasSeals | null | undefined, known: (t: string) => boolean): string[] {
  const l = Array.isArray(of?.seals) ? of!.seals!.map(s => s?.type).filter((t): t is string => typeof t === 'string' && known(t)) : [];
  return [...new Set(l)].slice(0, 3);
}

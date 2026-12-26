// The groups people can be in, chosen from a list instead of typed as a code (people_groups.py). Pure; test/groupPick.test.ts.
export type Kind = { kind: string; name: string; choices: boolean };
/** "plan:plus" -> its two halves. A name without a kind is a group made by hand; the server knows those as the kind "list". */
export const split = (v: string): [string, string] => { const i = v.indexOf(':'); return i < 0 ? [v ? 'list' : '', v] : [v.slice(0, i), v.slice(i + 1)]; };
/** What is sent. plain: this form keeps the name of a group made by hand without its kind. */
export const join = (kind: string, id: string, plain = false) => (!kind || !id ? '' : plain && kind === 'list' ? id : `${kind}:${id}`);
/** Creators have no groups inside: everybody of that kind, or nobody. */
export const onlyAll = (kind: string) => kind === 'creator';
/** Everybody at once makes no sense for groups made by hand: each has its own name. */
export const canAll = (kind: string) => !!kind && kind !== 'list';
/** A group in words, for lists. An unknown kind stays as it was saved. */
export function groupWords(v: string, kinds: Kind[], names: Record<string, string> = {}): string {
  const [k, id] = split(v), name = kinds.find(x => x.kind === k)?.name;
  return !name ? v : id === '*' ? `${name}: all` : `${name}: ${names[v] ?? id}`;
}

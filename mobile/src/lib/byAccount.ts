/** A set of ids kept apart per signed-in account. `who` names the account an answer belongs to when it comes back after a switch. */
export function byAccount(me: () => string | null) {
  const s = new Set<string>(); const k = (id: string, who: string | null) => `${who ?? ''}|${id}`;
  return { has: (id: string, who = me()) => s.has(k(id, who)), add: (id: string, who = me()) => { s.add(k(id, who)); }, delete: (id: string, who = me()) => { s.delete(k(id, who)); } };
}

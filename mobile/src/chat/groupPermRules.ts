// The small rules behind GroupPerms.tsx, without a screen (test/groupPermRules.test.ts).
export type Rule = 'everyone' | 'admins' | 'chosen';
export const toggled = (ids: string[], id: string): string[] => ids.includes(id) ? ids.filter(x => x !== id) : [...ids, id];
/** What can be picked for a member of this role: only where the Hood picks people, and never for the owner or an admin (they may anyway). */
export function ruleWords(p: { on: boolean; post: Rule; invite: Rule; picked?: object } | null, role: string): ('post' | 'invite')[] {
  if (!p?.on || !p.picked || role === 'owner' || role === 'admin') return [];
  return (['post', 'invite'] as const).filter(k => p[k] === 'chosen');
}

// UX gap 9 (features.actingAsChip, OFF): who a person is acting as, so nobody posts from the wrong account. Pure, so node:test covers it.
// Shown when there is a choice to get wrong: more than one account on this phone (Five Faces), or the creator profile is the one people see now.
export type Face = { id: string; handle: string; name: string; hue: number };
export type Acting = { name: string; handle: string | null; hue: number; avatar: string | null; kind: 'account' | 'creator' };

export function actingAs(accounts: Face[], activeId: string | null, creator?: { name?: string | null; avatar?: string | null } | null, avatar?: string | null): Acting | null {
  const me = accounts.find(a => a.id === activeId); if (!me) return null;
  if (creator && (creator.name ?? '').trim()) return { name: creator.name!.trim(), handle: me.handle || null, hue: me.hue, avatar: creator.avatar ?? null, kind: 'creator' };
  if (accounts.length < 2) return null;
  return { name: me.name || me.handle, handle: me.handle || null, hue: me.hue, avatar: avatar ?? null, kind: 'account' };
}

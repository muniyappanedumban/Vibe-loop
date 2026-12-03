// Audit-A H11: Work and Family fill themselves (features.smartFolders, OFF, plus the person's own switch). Worked out on this phone only:
// nothing is sent or saved. A group is sorted by its name; a person by the small Family or Work groups you share.
// A folder the person chose always wins, and "None" in the chat's settings stops it for that chat.
export type Auto = 'family' | 'work';
type C = { id: string; title: string; group: boolean; folder: string | null; request?: boolean; members: { id: string }[] };
const LATIN: Record<Auto, RegExp> = {
  family: /(^|[^a-z])(family|parivar|kutumbam|kudumbam|kudumba|khandan|cousins|siblings)($|[^a-z])/,
  work: /(^|[^a-z])(work|office|colleagues|coworkers|co-workers|standup)($|[^a-z])/,
};
const OTHER: Record<Auto, string[]> = { family: ['परिवार', 'కుటుంబం', 'குடும்பம்', 'കുടുംബം', 'ಕುಟುಂಬ', 'পরিবার'], work: ['ऑफिस', 'ఆఫీస్', 'அலுவலகம்', 'ഓഫീസ്', 'ಕಚೇರಿ', 'অফিস'] };
const SMALL = 30;   // sharing a very large group says little about a person
const one = (s: Set<Auto>): Auto | null => (s.size === 1 ? [...s][0] : null);   // both = not sure = not sorted
export function byName(title: string): Auto | null {
  const t = title.toLowerCase(); return one(new Set((['family', 'work'] as Auto[]).filter(k => LATIN[k].test(t) || OTHER[k].some(w => t.includes(w)))));
}
/** Chat id → the folder it falls into by itself. `off` = chats the person took out. */
export function autoFolders(convs: C[], off: string[] = []): Record<string, Auto> {
  const out: Record<string, Auto> = {}; const ties = new Map<string, Set<Auto>>();
  for (const c of convs) {
    if (!c.group || c.request) continue;
    const own = c.folder === 'family' || c.folder === 'work' ? c.folder : null; const k = own ?? (c.folder || off.includes(c.id) ? null : byName(c.title)); if (!k) continue;
    if (!c.folder) out[c.id] = k;
    if (c.members.length <= SMALL) for (const m of c.members) ties.set(m.id, (ties.get(m.id) ?? new Set<Auto>()).add(k));
  }
  for (const c of convs) {
    if (c.group || c.request || c.folder || off.includes(c.id) || !c.members[0]) continue;
    const k = one(ties.get(c.members[0].id) ?? new Set<Auto>()); if (k) out[c.id] = k;
  }
  return out;
}

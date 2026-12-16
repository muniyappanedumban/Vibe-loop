// What a group is, said by its admins (backend/app/group_kinds.py, features.groupKinds, OFF): a label and a folder, not another kind of chat.
export type GroupKind = 'family' | 'team' | 'brand' | 'support' | 'college';
export const KINDS: readonly GroupKind[] = ['family', 'team', 'brand', 'support', 'college'];
const K = 'app.chat.groupKinds.';
export function kindName(k: GroupKind, $t: (k: string, d: string) => string): string {
  switch (k) {
    case 'family': return $t(K + 'family', 'Family');
    case 'team': return $t(K + 'team', 'Team');
    case 'brand': return $t(K + 'brand', 'Brand');
    case 'support': return $t(K + 'support', 'Customer help');
    default: return $t(K + 'college', 'College');
  }
}
type C = { group: boolean; folder: string | null; kind?: GroupKind; request?: boolean };
/** Family and team fill the folders there are; the others get one of their own. A folder the person chose always wins. */
export const folderOf = (c: C): string | null => (!c.group || !c.kind || c.folder ? null : c.kind === 'family' ? 'family' : c.kind === 'team' ? 'work' : `k_${c.kind}`);
/** Only folders that have a chat in them are offered. */
export const extraFolders = (convs: C[]): GroupKind[] => KINDS.filter(k => k !== 'family' && k !== 'team' && convs.some(c => !c.request && folderOf(c) === `k_${k}`));

// A family of people: the rules of screens/FamilyPeople.tsx (backend/app/family_people.py, features.familyPeople, OFF).
export type Person = { id: string; name: string; handle: string; main: boolean; me: boolean; state: 'asked' | 'yes'; rel: string | null; share: string[]; shows: Record<string, any> };
export type Asked = { id: string; name: string; handle: string; rel: string | null };
export type FamilyDoc = { asks: Asked[]; family: { main: string; mine: boolean; hold: boolean; members: Person[] } | null; canShare: string[]; most: number; rels: string[] };
type Say = (k: string, d: string) => string;
export const K = 'app.screens.FamilyPeople.';
export function relName(r: string | null, $t: Say): string {
  switch (r) {
    case 'partner': return $t(K + 'r_partner', 'Partner');
    case 'parent': return $t(K + 'r_parent', 'Parent');
    case 'child': return $t(K + 'r_child', 'Son or daughter');
    case 'brother_sister': return $t(K + 'r_sibling', 'Brother or sister');
    case 'grandparent': return $t(K + 'r_grandparent', 'Grandparent');
    case 'other': return $t(K + 'r_other', 'Somebody else');
    default: return '';
  }
}
/** A thing that can be shared. One this app has no words for is never offered: nobody shares what they can't read. */
export function shareName(k: string, $t: Say): { title: string; sub: string } | null {
  switch (k) {
    case 'plan': return { title: $t(K + 's_plan', 'My plan'), sub: $t(K + 's_plan_sub', 'Its name and when it ends') };
    case 'spending': return { title: $t(K + 's_spending', 'My spending'), sub: $t(K + 's_spending_sub', 'Only the total of this month') };
    case 'bills': return { title: $t(K + 's_bills', 'My bills'), sub: $t(K + 's_bills_sub', 'What I bought this month') };
    case 'photo': return { title: $t(K + 's_photo', 'My photo in the family frame'), sub: $t(K + 's_photo_sub', 'The one you hung in Family frame') };
    default: return null;
  }
}
export const shareable = (d: FamilyDoc, $t: Say) => d.canShare.map(k => ({ k, words: shareName(k, $t) })).filter((x): x is { k: string; words: { title: string; sub: string } } => !!x.words);
/** One thing on or off. The server puts it to what is shared now: an older list on this phone never shares or hides anything else. */
export const shareOne = (item: string, on: boolean) => ({ item, on });
export const mayAsk = (d: FamilyDoc): boolean => (!d.family || (d.family.mine && !d.family.hold)) && (d.family?.members.length ?? 1) < d.most;

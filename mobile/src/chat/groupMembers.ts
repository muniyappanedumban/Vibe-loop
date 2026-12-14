// R164: groups of up to 1,000 people. The chat list and the group page carry the first MEMBER_PAGE members of a group and how many there are
// (memberCount); the others come a page at a time, and the names of people who wrote come by their ids. A server without the members table
// (switch membersTable OFF) sends everybody and no memberCount: then nothing here asks for anything.
import { useEffect } from 'react';
import { create } from 'zustand';
import { call, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { onLeave, same, scope } from '../lib/accountScope';

export const MEMBER_PAGE = 50;
export type Person = { id: string; name: string; handle: string; hue: number };
type G = { id: string; group?: boolean; members: { id: string }[]; memberCount?: number };
type Page = { items: string[]; next: string | null; users?: any[] };

/** Everybody in the group, with me. */
export const memberTotal = (c: G): number => c.memberCount ?? c.members.length + 1;
export const memberWords = (n: number): string => (n === 1 ? $t('app.chat.groupMembers.one', '1 member') : $t('app.chat.groupMembers.many', '{n} members').replace('{n}', String(n)));
/** The server sent only the first of them. */
export const partOfMembers = (c: G): boolean => c.memberCount !== undefined && c.members.length + 1 < c.memberCount;
export const memberPage = (id: string, after = '', q = '', limit = MEMBER_PAGE): Promise<Page> =>
  call<Page>('GET', `/conv/${id}/members?cards=1&limit=${limit}${after ? `&after=${encodeURIComponent(after)}` : ''}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
/** `more` put behind `have`: nobody twice, and not me. */
export function joined<T extends { id: string }>(have: T[], more: T[], me: string | null): T[] {
  const seen = new Set(have.map(x => x.id)); return [...have, ...more.filter(x => x.id !== me && !seen.has(x.id) && !!seen.add(x.id))];
}
/** Every member except me, page after page (who may read a sealed chat, who is in the group already). */
export async function allMembers<T extends { id: string }>(c: G & { members: T[] }): Promise<T[]> {
  if (!partOfMembers(c)) return c.members;
  const me = useSession.getState().activeId; let out: T[] = [], after = '';
  for (;;) { const p = await memberPage(c.id, after, '', 500); out = joined(out, (p.users ?? []) as T[], me); if (!p.next || p.next === after) return out; after = p.next; }
}

/** Names of people who wrote in a big group and aren't among the first members: chat id -> person id -> card. Asked once each. */
const useNames = create<Record<string, Record<string, Person | null>>>(() => ({}));
onLeave(() => useNames.setState({}, true));   // another account's chats
export const missingNames = (c: G, known: Record<string, unknown>, ids: string[]): string[] => {
  if (!partOfMembers(c)) return [];
  const have = new Set(c.members.map(m => m.id)); return [...new Set(ids)].filter(i => !!i && i !== 'me' && !have.has(i) && !(i in known)).slice(0, 100);
};
export function useGroupNames(c: G | undefined, ids: string[]): (id: string) => string | undefined {
  const got = useNames(s => (c ? s[c.id] : undefined)); const want = c ? missingNames(c, got ?? {}, ids).join(',') : ''; const id = c?.id;
  useEffect(() => { if (!want || !id) return; const mine = scope(), asked = want.split(',');
    const put = (people: Person[]) => { if (same(mine)) useNames.setState(s => ({ [id]: { ...s[id], ...Object.fromEntries([...asked.map(a => [a, null]), ...people.map(p => [p.id, p])]) } })); };
    put([]); call<Page>('GET', `/conv/${id}/members?cards=1&limit=100&ids=${encodeURIComponent(want)}`).then(p => put((p.users ?? []) as Person[])).catch(() => {}); }, [want, id]);
  return who => (c?.members.find(m => m.id === who) as any)?.name ?? got?.[who]?.name;
}
/** The same without a screen (a saved copy of the chats): what is known now. */
export const knownName = (c: G, who: string): string | undefined => (c.members.find(m => m.id === who) as any)?.name ?? useNames.getState()[c.id]?.[who]?.name;

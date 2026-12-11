/** L1179 Multi Identity (features.multiIdentity, OFF): one account, a personal and a creator Glow presentation (backend/app/multi_identity.py). */
export type Presentation = { name: string; bio: string; avatar: string | null; links: string[]; category: string | null };
export type Identity = { active: 'personal' | 'creator'; creatorAvailable: boolean; personal: Presentation; creator: Presentation | null; linksMax: number };
export const CREATOR_CATEGORIES = ['creator', 'artist', 'musician', 'educator', 'gamer', 'fitness', 'food', 'fashion', 'travel', 'tech', 'comedy', 'other'] as const;
/** Links typed one per line, as the server accepts them: trimmed, https only, at most `max`. */
export const parseCreatorLinks = (text: string, max: number) => {
  const all = text.split('\n').map(s => s.trim()).filter(Boolean);
  const bad = all.filter(s => !/^https:\/\/[^\s<>"']{3,300}$/.test(s));
  return { links: all.slice(0, max), bad, tooMany: all.length > max };
};
/** The presentation others see now: creator only while it exists and the account mode allows it. */
export const shownIdentity = (i: Identity | null | undefined): 'personal' | 'creator' => i && i.active === 'creator' && i.creator && i.creatorAvailable ? 'creator' : 'personal';

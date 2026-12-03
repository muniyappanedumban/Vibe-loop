// R105 members-only posts (owner): pure rules, no imports (test/r105MembersPosts.test.ts). Server contract: vibeloop2, 2 Dec.
// Level 1 (admin): features.membersPosts AND glow.membersPosts, both === true; the Earn layers are checked by the server (403).
// Level 2 (creator): Earn-approved for memberships with at least one active tier. Either level off = nothing members-related shows.
export type TierRow = { id: string; name: string; price: number; active?: boolean; joined?: boolean; memberPosts?: number };
export const membersPostsOn = (f: Record<string, unknown> | null | undefined) => f?.membersPosts === true && f?.['glow.membersPosts'] === true;
/** The creator's tiers they may lock a post to: active only, cheapest first (rank = price order). */
export const lockTiers = (tiers: TierRow[] | null | undefined): TierRow[] => (Array.isArray(tiers) ? tiers.filter(t => t && t.active !== false && typeof t.id === 'string') : []).sort((a, b) => a.price - b.price);
/** Offer "Members" in the audience picker only when both levels are on. */
export const offerMembers = (f: Record<string, unknown> | null | undefined, myTiers: TierRow[] | null | undefined) => membersPostsOn(f) && lockTiers(myTiers).length > 0;
/** The create/edit body part: audience "members" + optional minTier (omitted = any tier). Never sends a tier that isn't the creator's own active one. */
export function membersBody(audience: string, minTier: string | null, myTiers: TierRow[] | null | undefined): { audience: string; minTier?: string } {
  if (audience !== 'members') return { audience };
  return minTier && lockTiers(myTiers).some(t => t.id === minTier) ? { audience, minTier } : { audience };
}
/** On a creator's profile, for someone who can't see them: how many members-only posts exist, and which tiers to offer.
 *  The server omits locked posts and adds memberPosts per tier on GET /creators/{cid}/tiers. A member below the needed tier gets "Upgrade". */
export function joinToSee(f: Record<string, unknown> | null | undefined, tiers: TierRow[] | null | undefined): { count: number; offer: TierRow[]; upgrade: boolean } | null {
  if (!membersPostsOn(f)) return null;
  const xs = lockTiers(tiers); const count = Math.max(0, ...xs.map(t => Number(t.memberPosts) || 0));
  if (!count) return null;
  const mine = xs.find(t => t.joined); const offer = mine ? xs.filter(t => t.price > mine.price) : xs;
  return offer.length ? { count, offer, upgrade: !!mine } : null;
}
/** Edit Post (vibeloop7 read): the audience part of the PATCH. The server never returns minTier, so the app can't know a post's
 *  tier: send audience/minTier ONLY when the person changed them, or a caption edit would reopen a "Gold+" post to every tier.
 *  A members post stays exactly as it is while memberships are off (never widened to Circle). PATCH is partial on the server. */
export function editAudienceBody(origAudience: string, audience: string, minTier: string | null, touched: boolean, membersOk: boolean, myTiers: TierRow[] | null | undefined): { audience?: string; minTier?: string } {
  if (origAudience === 'members' && !membersOk) return {};
  if (!touched) return {};
  if (audience === 'members' && !membersOk) return {};
  return membersBody(audience, minTier, myTiers);
}
/** While memberships are off, a members post can't be re-pointed: show it locked instead of the picker. */
export const membersLocked = (origAudience: string, membersOk: boolean) => origAudience === 'members' && !membersOk;

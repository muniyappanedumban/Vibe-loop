import type { HoodProduct } from '../shop/HoodShop';
/** L1025/L1329 Tribe Board (features.townBoard, OFF): pure rules for the Hood's pinned board. The server checks everything again. */
export type BoardPost = { id: string; text: string; at: number; pinned: boolean; pinnedAt?: number | null; editedAt?: number | null; comments: number; /** a product of a member's store (shopHoods) */ product?: HoodProduct };
/** Pinned first (newest pin first), then newest. */
export const sortBoard = (xs: BoardPost[]): BoardPost[] =>
  [...xs].sort((a, b) => (a.pinned === b.pinned ? (a.pinned ? (b.pinnedAt ?? 0) - (a.pinnedAt ?? 0) : b.at - a.at) : a.pinned ? -1 : 1));
export const boardFull = (n: number, max: number) => n >= max;
export const canManageBoard = (role: string | null | undefined) => role === 'owner' || role === 'admin';
export const canRemoveComment = (role: string | null | undefined, mine: boolean) => mine || role === 'owner' || role === 'admin' || role === 'moderator';

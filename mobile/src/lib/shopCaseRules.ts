// Warnings, money off and stops in the shop (server: backend/app/shop_cases.py). What the page says about each state; no words here, only which ones.
export type ShopCase = { id: string; kind: 'warning' | 'hide' | 'money' | 'block'; about: 'buyer' | 'store' | 'driver' | 'product' | 'link'; name: string; mistake: string; order: string | null; reason: string; state: 'open' | 'answered' | 'decided' | 'dropped';
  penalty: number | null; at: number; answerBy: number | null; canAnswer: boolean; canAccept: boolean; final: boolean; number?: number; of?: number };
export type ShopCaseFull = ShopCase & { proof: string[]; more?: number; answers: { text: string; photos: string[]; at: number }[]; steps: { what: string; at: number; why: string }[] };
export type CaseNow = 'answer' | 'late' | 'understood' | 'reading' | 'stands' | 'final' | 'back';

/** Where it is now, for the person it is about. */
export function caseNow(c: ShopCase, now: number): CaseNow {
  if (c.state === 'dropped') return 'back';
  if (c.state === 'answered') return 'reading';
  if (c.state === 'decided') return c.final ? 'final' : 'stands';
  return c.canAnswer && !c.canAccept ? 'understood' : (c.answerBy ?? 0) < now ? 'late' : 'answer';
}
/** Does somebody have to do something? Those come first in the list. */
export const casesInOrder = <A extends ShopCase>(l: A[], now: number): A[] => [...l].sort((a, b) => Number(caseNow(b, now) === 'answer') - Number(caseNow(a, now) === 'answer') || b.at - a.at);
export const MOST_PHOTOS = 4;
export const canSend = (text: string): boolean => text.trim().length >= 5;

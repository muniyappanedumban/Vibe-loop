// The rules of "Pictures for many products" (no React, so they are tested alone).
import type { AdWords } from '../lib/adPicture';
import { inr } from '../lib/locale';

export type ManyItem = { id: string; name: string; price: number | null; unit: string; photo: string };
export const many = {
  /** The most pictures one post takes. */ POST: 10,
  room: (m: { most: number; left: number | null } | null): number => (m ? (m.left === null ? m.most : Math.min(m.most, m.left)) : 0),
  price: (p: number | null): string => (p ? inr(p) : ''),
  of: (p: { id: string; name: string; price: number | null; unit: string; pictures: string[] }): ManyItem => ({ id: p.id, name: p.name, price: p.price, unit: p.unit, photo: p.pictures[0] }),
  /** Only what the shop itself says: no price, no price shown; never an offer or a claim of our own. The size of the pack is a fact, the shop's price is for that pack. */
  words: (x: ManyItem, o: { price: boolean; shop: string }): AdWords => ({ title: x.name, facts: x.unit ? [x.unit] : [], price: o.price ? many.price(x.price) : '', unit: '', shop: o.shop }),
  say: (x: ManyItem, price: boolean): string => [x.name, price ? many.price(x.price) : ''].filter(Boolean).join(', '),
};

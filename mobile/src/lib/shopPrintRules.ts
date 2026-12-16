/** Printing at a store (test/shopPrint.test.ts; server: backend/app/shop_print.py). */
export type PriceKey = 'a4Black' | 'a4Colour' | 'a3Black' | 'a3Colour' | 'photo' | 'scan' | 'spiral' | 'staple' | 'cover';
export type Prices = Record<PriceKey, number | null>;
export type JobKind = 'print' | 'copy' | 'scan' | 'photo'; export type Paper = 'a4' | 'a3';
export const PRICE_KEYS: PriceKey[] = ['a4Black', 'a4Colour', 'a3Black', 'a3Colour', 'photo', 'scan', 'spiral', 'staple', 'cover'];
const has = (p: Prices, k: PriceKey) => p[k] !== null && p[k] !== undefined;
/** Only what the store has a price for is offered: no choice that is refused later. */
export const papersOf = (p: Prices): Paper[] => (['a4', 'a3'] as Paper[]).filter(x => has(p, `${x}Black`) || has(p, `${x}Colour`));
export const coloursOf = (p: Prices, paper: Paper): boolean[] => [false, true].filter(c => has(p, `${paper}${c ? 'Colour' : 'Black'}` as PriceKey));
export const jobsOf = (p: Prices): JobKind[] => [...(papersOf(p).length ? ['print', 'copy'] as JobKind[] : []), ...(has(p, 'scan') ? ['scan'] as JobKind[] : []), ...(has(p, 'photo') ? ['photo'] as JobKind[] : [])];
export const bindingsOf = (p: Prices): ('spiral' | 'staple')[] => (['spiral', 'staple'] as const).filter(k => has(p, k));
/** The code under a QR: from what a camera read or what was typed. */
export const codeOf = (raw: string): string | null => { const m = /^(?:LVC-)?(\d{6})$/.exec(raw.replace(/\s/g, '')); return m ? m[1] : null; };
export const onceKey = () => `app-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

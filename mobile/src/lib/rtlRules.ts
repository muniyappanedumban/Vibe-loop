// U22 (owner, 26 Dec): what has to turn round in a language written from right to left (Urdu, Kashmiri, Sindhi). Pure, so tests can read it;
// lib/rtl.ts says whether the screen is mirrored now (features.rtlLayout, OFF). React Native itself swaps left and right in styles.

/** An arrow in a text has no mirrored form, so "کراچی → لاہور" would point back to the start. Goes by the text itself: its first letter gives the direction. */
export const arrows = (text: string): string => {
  if (typeof text !== 'string') return '';                  // a title that hasn't come yet must not close the page
  if (text.indexOf('→') < 0 && text.indexOf('←') < 0) return text;
  const first = /[A-Za-z\u00C0-\u024F\u0590-\u08FF\u0900-\u0DFF\uFB1D-\uFEFC]/.exec(text)?.[0];
  return first && /[\u0590-\u08FF\uFB1D-\uFEFC]/.test(first) ? text.replace(/[→←]/g, a => (a === '→' ? '←' : '→')) : text;
};
/** A flipped arrow that is turned to point up or down has to turn the other way. */
export const turnIn = (deg: string, rtl: boolean): string => (!rtl || !parseFloat(deg) ? deg : deg.startsWith('-') ? deg.slice(1) : `-${deg}`);
/** A tap on the side where reading starts goes one back (stories, ads, chains). */
export const startSide = (x: number | undefined, width: number, rtl: boolean, edge = 120): boolean => x !== undefined && (rtl ? x > width - edge : x < edge);
/** How far a sideways row has gone from its first item. Mirrored, a browser counts down from 0 and a phone counts from the left edge of the whole row. */
export const fromStart = (x: number, view: number, content: number, rtl: boolean, web: boolean): number => (!rtl ? x : web ? Math.abs(x) : Math.max(0, content - view - x));
/** The other way: where to scroll so that the row stands `far` from its first item. */
export const toStart = (far: number, view: number, content: number, rtl: boolean, web: boolean): number => (!rtl ? far : web ? -far || 0 : Math.max(0, content - view - far));

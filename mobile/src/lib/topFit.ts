// The top bar of Glow and Hush: me, the Glow/Hush switch, round buttons.
// Owner fault 14 Dec: on a 360-wide Android the switch was squeezed until its words broke, so the bar looked crooked.
// Rule: the switch keeps SWITCH_MIN. Buttons get smaller first; what still has no room goes under "more".
import React from 'react';

export const SWITCH_MIN = 104;
export const BTN_MAX = 44;
export const BTN_MIN = 36;
export const SWITCH_FONT_MAX = 1.15;

export type TopFit = { pad: number; gap: number; size: number; shown: number };

/** screenW: the window; sidePad: the page's own side padding; n: buttons wanted; cap: the page's widest column. */
export function topFit(screenW: number, sidePad: number, n: number, cap = 720, avatar = 38): TopFit {
  const w = Math.min(screenW, cap);
  const tight = w < 350;
  const pad = tight ? 6 : 10;
  const gap = tight ? 4 : 8;
  const room = w - sidePad * 2 - pad * 2 - 2 - avatar - SWITCH_MIN;
  let shown = Math.max(0, n);
  let size = BTN_MAX;
  for (; shown > 0; shown--) {
    size = Math.floor((room - gap * (shown + 1)) / shown);
    if (size >= BTN_MIN) break;
  }
  return { pad, gap, size: Math.max(BTN_MIN, Math.min(BTN_MAX, size)), shown };
}

/** Inside a top bar a round button is never wider than this. Outside a bar: no limit. */
export const TopBtnCap = React.createContext<number | null>(null);
export const useBtnSize = (size: number) => { const cap = React.useContext(TopBtnCap); return cap ? Math.min(size, cap) : size; };

/** Which bar items stay in the row when only `max` fit: the bell first, then the admin's order; the row keeps the admin's order. */
export function keepInRow<T extends { route?: string }>(items: T[], max: number): { row: T[]; rest: T[] } {
  if (items.length <= max) return { row: items, rest: [] };
  const first = [...items].sort((a, b) => Number(b.route === 'Notifications') - Number(a.route === 'Notifications')).slice(0, Math.max(0, max));
  return { row: items.filter(i => first.includes(i)), rest: items.filter(i => !first.includes(i)) };
}

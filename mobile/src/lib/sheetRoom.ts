// 26 Dec: on a tablet or a computer a sheet was as wide as the window. It keeps a readable width in the middle, and its dark ground still covers the whole page.
// MoModal (lib/motion) does this for every pop-up; no sheet does it itself. The same parts in the same order at every width, so turning a tablet loses nothing that was typed.
import React from 'react';

export const SHEET_MAX = 640, WIDE_FROM = 700, PAGE_MAX = 720;
/** A whole page that is no Screen: its words and buttons stay in one readable column, as in components/UI Screen. */
export const PAGE_COL = { width: '100%', maxWidth: PAGE_MAX, alignSelf: 'center' } as const;
const flat = (s: any): any => (Array.isArray(s) ? Object.assign({}, ...s.map(flat)) : s || {});
const look = (c: any): any => (React.isValidElement<any>(c) && c.props.style && typeof c.props.style !== 'function' ? flat(c.props.style) : null);
const wear = (c: any, style: object) => React.cloneElement(c, { style: [c.props.style, style] });

/** most: how wide a sheet gets (a computer: as wide as the app's column there). kids: what a pop-up shows. ground: the colour beside the sheet, for the band under it; width: how wide the sheet is there. */
export function sheetRoom(children: React.ReactNode, width: number, most: number = SHEET_MAX): { kids: React.ReactNode; ground?: string; width?: number } {
  const kids = React.Children.toArray(children) as any[]; const a = look(kids[0]), b = look(kids[1]);
  if (width < WIDE_FROM || !a) return { kids };
  // one part: the dark ground with the sheet in it. A drawer at the side (a row) stays at its side.
  if (kids.length === 1) return a.flexDirection === 'row' || !a.flex ? { kids } : { kids: [wear(kids[0], { paddingHorizontal: Math.round((width - most) / 2) })], ground: String(a.backgroundColor ?? 'rgba(0,0,0,.5)'), width: most };
  if (kids.length !== 2) return { kids };
  // a sheet inside a part that only moves it (Fx): the sheet in it is the one that gets narrower
  if (!b) { const c = React.isValidElement<any>(kids[1]) ? (kids[1] as any).props.children : null; const r = look(c) ? sheetRoom([kids[0], c], width, most) : null; return r?.width ? { ...r, kids: [(r.kids as any[])[0], React.cloneElement(kids[1], undefined, (r.kids as any[])[1])] } : { kids }; }
  // two parts: the dark ground, and the sheet after it
  const max = Math.min(most, typeof b.maxWidth === 'number' ? b.maxWidth : most), side = Math.round((width - max) / 2);
  return { kids: [wear(kids[0], { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0 }), wear(kids[1], b.position === 'absolute' ? { left: side, right: side } : { width: '100%', maxWidth: max, alignSelf: 'center', marginTop: 'auto' })], ground: 'transparent', width: max };
}

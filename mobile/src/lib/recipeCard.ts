// A checked recipe as one picture or PDF page, drawn on this phone with the Design maker's draw steps. Pure.
// The page grows with the recipe, so no ingredient and no step is ever cut. The energy estimate stays out: the card may reach someone of any age.
import { cardLines } from './cardLines';
import type { Look, Op } from './designKinds';
import { ingredientLine, type Recipe } from './myDayRecipes';

export const CARD_W = 420; const PAD = 28, MIN_H = 594, MOST = 2500;      // a PDF page takes pictures up to 2600 pixels a side
type Words = { meta: string; checked: string; serves: string; ingredients: string; steps: string };
export function recipeCard(r: Recipe, w: Words, L: Look, photo: boolean): { ops: Op[]; h: number } {
  const ops: Op[] = []; const inner = CARD_W - PAD * 2; let y = photo ? 220 : 0;
  const say = (text: string, size: number, o: { x?: number; width?: number; fill?: string; weight?: '400' | '700' | '800'; line?: number } = {}) => {
    const line = size * (o.line ?? 1.35);
    for (const l of cardLines(text, Math.max(6, Math.floor((o.width ?? inner) / (size * (o.weight ? 0.6 : 0.56)))), 999)) { y += line; ops.push({ t: 'text', x: o.x ?? PAD, y, size, fill: o.fill ?? L.ink, weight: o.weight, text: l }); } };
  if (photo) ops.push({ t: 'photo', x: 0, y: 0, w: CARD_W, h: 220 }); else { ops.push({ t: 'rect', x: 0, y: 0, w: CARD_W, h: 10, fill: L.accent }); y = 24; }
  say(r.title, 26, { weight: '800', line: 1.2 }); y += 4; say(w.meta, 12, { fill: L.soft }); say(w.checked, 12, { fill: L.soft });
  const part = (name: string) => { y += 14; say(name, 15, { weight: '800', fill: L.accent }); y += 2; };
  part(`${w.ingredients} · ${w.serves}`);
  for (const i of r.ingredients) { const at = ops.length; say(ingredientLine(i), 13, { x: PAD + 14, width: inner - 14 }); const first = ops[at]; if (first?.t === 'text') ops.push({ t: 'circle', x: PAD + 4, y: first.y - 4.5, r: 2.5, fill: L.accent }); }
  part(w.steps);
  r.steps.forEach((s, k) => { const at = ops.length; y += 2; say(s, 13, { x: PAD + 24, width: inner - 24 }); const first = ops[at]; if (first?.t === 'text') ops.push({ t: 'text', x: PAD, y: first.y, size: 13, weight: '800', fill: L.accent, text: `${k + 1}.` }); });
  const h = Math.max(MIN_H, Math.ceil(y + 46)); ops.push({ t: 'text', x: CARD_W - PAD, y: h - 18, size: 10, fill: L.soft, anchor: 'end', text: 'LoopVib' });
  return { ops: [{ t: 'rect', x: 0, y: 0, w: CARD_W, h, fill: L.bg }, ...ops], h };
}
export const cardPixels = (h: number) => { const k = Math.min(3, MOST / h); return { width: Math.round(CARD_W * k), height: Math.round(h * k) }; };

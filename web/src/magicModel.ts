// Magic Edit on the Ads Manager website (owner, 13 Dec; features.magicEdit, OFF): the pure parts of "Make an ad picture". Server: magic_edit.py, text_styles.py.
export type Box = { x: number; y: number; w: number; h: number };
export type Word = { kind: 'text' | 'emoji'; value: string; x: number; y: number; scale: number; color: string; color2?: string | null; font?: string | null; style?: string | null };
export type ToolInfo = { ready: boolean; left?: number | null };
export type Tools = { tools: Record<string, ToolInfo | undefined>; sizes: string[] };
export type Styles = { fonts: { id: string; name: string }[]; styles: { id: string; name: string }[]; blend: boolean; emojis: string[]; own: { id: string; name: string }[]; ownMax: number };

export const magicOn = (f: Record<string, unknown> | undefined | null) => f?.['magicEdit'] === true;
export const ready = (t: Tools | null | undefined, k: string) => t?.tools[k]?.ready === true;
export const COLOURS: [string, string][] = [['#FFFFFF', 'White'], ['#0E1838', 'Navy'], ['#FFD24A', 'Yellow'], ['#F08A00', 'Orange'], ['#E4572E', 'Red'], ['#EE7FA8', 'Pink'], ['#1FA2A6', 'Teal'], ['#2FB67C', 'Green']];
export const SIZES: [string, number][] = [['Small', 0.7], ['Medium', 1], ['Large', 1.5], ['Extra large', 2.2]];
export const PLACES: [string, number, number][] = [['Top left', 0.2, 0.15], ['Top', 0.5, 0.15], ['Top right', 0.8, 0.15], ['Left', 0.2, 0.5], ['Middle', 0.5, 0.5], ['Right', 0.8, 0.5], ['Bottom left', 0.2, 0.85], ['Bottom', 0.5, 0.85], ['Bottom right', 0.8, 0.85]];
export const MAX_WORDS = 20, MAX_TEXT = 40, MAX_BOXES = 20;

/** A drawn box from two corners, kept inside the picture; null when it is only a click. */
export function boxOf(a: [number, number], b: [number, number]): Box | null {
  const c = (n: number) => Math.max(0, Math.min(1, n)); const x = c(Math.min(a[0], b[0])), y = c(Math.min(a[1], b[1])), w = c(Math.max(a[0], b[0])) - x, h = c(Math.max(a[1], b[1])) - y;
  return w < 0.02 || h < 0.02 ? null : { x, y, w, h };
}
/** What is sent for one line of words: nothing empty, nothing the picture doesn't use. */
export const wordBody = (w: Word) => ({ kind: w.kind, value: w.value.trim(), x: w.x, y: w.y, scale: w.scale, color: w.color, ...(w.color2 ? { color2: w.color2 } : {}), ...(w.font ? { font: w.font } : {}), ...(w.style ? { style: w.style } : {}) });
export const usable = (l: Word[]) => l.filter(w => w.value.trim());
export const familyOf = (font: string) => `vl-${font.replace(':', '-')}`;
export const fontPath = (font: string) => (font.startsWith('own:') ? `/text-styles/fonts/${font.slice(4)}` : `/text-styles/files/${font}.ttf`);
/** Black or white under this colour, as the server draws a label. */
export const underOf = (c: string) => ([1, 3, 5].reduce((n, i) => n + parseInt(c.slice(i, i + 2), 16), 0) > 380 ? '#0E1838' : '#FFFFFF');
export const costText = (shown: string) => `You’ve used today’s edits. This one costs ${shown} from your service credits. A failed edit is not charged.`;

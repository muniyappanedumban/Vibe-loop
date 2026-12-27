// Text and drawings over a photo or Blink (filters part 2, features.lookRecipes): what Create may send and what is drawn. Pure.
// Stored in the same list as the plain stickers (Drops: canvas.stickers; Blinks: layers), checked by backend/app/layers.py.
export const ARTS = ['marigold', 'diya', 'kolam', 'lotus', 'kite', 'chai', 'rain', 'star', 'sun', 'hills', 'palm', 'tent', 'train', 'boat', 'auto', 'elephant', 'parrot', 'cat', 'pongal', 'holi', 'rakhi', 'crescent', 'gopuram', 'lighthouse', 'arch', 'fort', 'houseboat', 'bridge'] as const;   // 27 Dec: kinds of landmark for the looks by place, drawn here, no real monument   // L1009 festival stickies
export type ArtKey = (typeof ARTS)[number];
export const THEMES = ['petals', 'rain', 'diyas', 'confetti', 'stars', 'grain'] as const;
export type ThemeKey = (typeof THEMES)[number];
export const ANIMS = ['fade', 'rise', 'type', 'pop', 'wave'] as const;
export type Anim = (typeof ANIMS)[number];
export const TEXT_STYLES = ['shadow', 'glow', 'label', 'stacked', 'curve'] as const;
export type TextStyleKey = (typeof TEXT_STYLES)[number];
/** Icons a picture can carry (features.magicIcons); drawn by Icon.tsx, the same list as backend text_styles.ICONS. */
export const ICONS = ['heart', 'star', 'flame', 'bolt', 'pin', 'music', 'camera', 'smile', 'gift', 'flag', 'spark', 'trophy', 'bookmark', 'check', 'calendar', 'chat', 'clock', 'shop', 'users', 'globe'] as const;
export type Layer = { kind: 'emoji' | 'moji' | 'text' | 'art' | 'theme' | 'icon'; value: string; x: number; y: number; scale?: number; rot?: number; color?: string; photo?: number; anim?: Anim | null; align?: 'left' | 'right' | null; outline?: true | null; /** features.magicFonts: text_styles.FONTS, or own:<id> */ font?: string | null; style?: TextStyleKey | null; /** a blend from color to color2 */ color2?: string | null; tag?: 'place' | null; opacity?: number | null; flipX?: true | null; flipY?: true | null; /** R187: a part of the picture's width, set when it is moved by hand (needs exportLayers) */ size?: number; /** R187 (draft only): not drawn while editing, not sent when posting */ hidden?: true; /** R187 (draft only, max 40, plain text): never sent, never shown to viewers */ name?: string };   // R187: opacity 0.05..1, flips in the layer's own frame (exportLayers)
export const MAX_TEXT = 40, MAX_DROP = 20, MAX_BLINK = 10;
export const COLORS = ['#FFFFFF', '#0E1838', '#FFD24A', '#F08A00', '#E4572E', '#EE7FA8', '#1FA2A6', '#2FB67C'] as const;
export const SIZES: [string, number][] = [['S', 0.7], ['M', 1], ['L', 1.5], ['XL', 2.2]];
/** Nine places; the middle of each third. */
export const SPOTS = [0.15, 0.5, 0.85].flatMap(y => [0.2, 0.5, 0.8].map(x => ({ x, y })));
/** A town or district: letters of any script, no digits (so no PIN code, house number or coordinates). Same rule as the server. */
export const placeOk = (v: string) => /\p{L}/u.test(v) && /^[\p{L}\p{M} .,\-'’\u200c\u200d]+$/u.test(v);
/** What is drawn. Off: the plain text and emoji stickers exactly as before, nothing newer. */
export function shownLayers(list: unknown, photo: number, on: boolean): Layer[] {
  if (!Array.isArray(list)) return [];
  return list.filter((s: any) => s && typeof s.value === 'string' && !s.hidden && (s.photo ?? 0) === photo && (s.kind === 'text' || s.kind === 'emoji' || (on && s.kind === 'art' && ARTS.includes(s.value)) || (on && s.kind === 'icon' && ICONS.includes(s.value)) || (on && s.kind === 'theme' && THEMES.includes(s.value))) && (on || s.tag == null))
    .map((s: any) => (on ? s : { ...s, anim: undefined, align: undefined, outline: undefined, font: undefined, style: undefined, color2: undefined }));
}
/** Why this can't be added, or null. */
export function problem(list: Layer[], l: Layer, o: { max: number; teenPublic: boolean }): string | null {
  if (list.length >= o.max) return `Up to ${o.max} items`;
  const v = l.value.trim(); if (!v) return 'Write something first';
  if ([...v].length > MAX_TEXT) return `Up to ${MAX_TEXT} characters`;
  if (l.tag === 'place') { if (o.teenPublic) return 'Place tags aren’t available on public posts for under-18s'; if (!placeOk(v)) return 'Use the name of a town or district, letters only'; }
  return null;
}
/** The one theme of a picture, or null. */
export const themeOf = (list: Layer[]): ThemeKey | null => (list.find(l => l.kind === 'theme')?.value as ThemeKey | undefined) ?? null;
/** Choosing a theme replaces the one there; null removes it. The rest stays. */
export const withTheme = (list: Layer[], t: ThemeKey | null): Layer[] => [...list.filter(l => l.kind !== 'theme'), ...(t ? [{ kind: 'theme' as const, value: t, x: 0.5, y: 0.5 }] : [])];
/** Where the pieces are: the same for everyone and every time, with no random numbers. x and size are parts of the width, at is where in its fall it starts (0..1). */
export const PIECES = 16;
export const pieces = (t: ThemeKey): { x: number; at: number; size: number; n: number }[] => Array.from({ length: t === 'grain' ? 40 : t === 'diyas' ? 6 : PIECES }, (_, n) => ({ n, x: t === 'diyas' ? (n + 0.5) / 6 : (n * 0.618034 + 0.11) % 1, at: (n * 0.381966 + 0.07) % 1, size: 0.6 + ((n * 7) % 5) / 10 }));
/** Exactly the fields the server knows; nothing empty. `name` and `hidden` are draft-only and never sent (a hidden layer isn't posted at all). */
export const layerBody = (l: Layer): Layer => ({ kind: l.kind, value: l.value.trim(), x: l.x, y: l.y, scale: l.scale ?? 1, rot: l.rot ?? 0, color: l.color ?? '#FFFFFF', photo: 0, ...(l.size ? { size: l.size } : {}),
  ...(l.anim ? { anim: l.anim } : {}), ...(l.align ? { align: l.align } : {}), ...(l.outline ? { outline: true as const } : {}), ...(l.tag ? { tag: l.tag } : {}), ...(l.font ? { font: l.font } : {}), ...(l.style ? { style: l.style } : {}), ...(l.color2 ? { color2: l.color2 } : {}),
  ...(l.opacity != null && l.opacity < 1 ? { opacity: Math.max(0.05, l.opacity) } : {}), ...(l.flipX ? { flipX: true as const } : {}), ...(l.flipY ? { flipY: true as const } : {}) });
/** How many letters of the typing animation are visible after `ms`; whole characters, so Indian scripts never break apart. */
export const typed = (v: string, ms: number): string => { const seg = typeof (Intl as any).Segmenter === 'function' ? Array.from(new (Intl as any).Segmenter(undefined, { granularity: 'grapheme' }).segment(v), (x: any) => x.segment) : null; return seg ? seg.slice(0, Math.max(0, Math.floor(ms / 60))).join('') : v; };

/** R187: the layers a post or Blink gets: hidden ones are left out, so the saved file and the posted view match what was on screen. */
export const postedLayers = (list: Layer[]): Layer[] => list.filter(l => !l.hidden && !(l.kind === 'text' && l.value.endsWith('\u200B')));      // a text nobody typed in (touchLayers HINT) isn't posted
export const LAYER_NAME_MAX = 40;
/** A layer name as stored in the draft: plain text, trimmed, at most LAYER_NAME_MAX letters; empty = no name. */
export const layerName = (v: string): string | undefined => { const t = v.replace(/[\u0000-\u001F\u007F]/g, '').trim().slice(0, LAYER_NAME_MAX); return t || undefined; };

/** A one-letter symbol (U+2708 plane, U+2764 heart) shows as a dark text glyph on Android, invisible on the dark sticker tile: ask for the colour picture. */
export const emojiShown = (e: string) => ([...e].length === 1 && e.codePointAt(0)! < 0x1f000 ? e + '\uFE0F' : e);

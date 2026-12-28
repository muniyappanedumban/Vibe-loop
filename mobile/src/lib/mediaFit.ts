// The size of a post's picture box (owner phone fault 3, 29 Dec: "too high, crop it overall"): the height follows the picture, is capped at 4:5
// (Instagram's cap), is never flatter than 16:9, and never above the height the screen asked for. Names agreed with vibeloop7 (tokens):
// MEDIA and mediaBox live here only; tokens.ts may re-export them. The picture's own size is read in components/Lens.tsx (useNaturalAr).

export const MEDIA = { maxRatio: 5 / 4, minRatio: 9 / 16 } as const;   // height / width

/** The box for a picture `w` × `h` (both unknown = the cap) in a box `width` wide; `most` = the height the screen asked for (its cap). */
export const mediaBox = (width: number, w?: number | null, h?: number | null, most = Infinity) => {
  const cap = Math.min(most, Math.round(width * MEDIA.maxRatio));
  if (!(width > 0) || !w || !h || !(w > 0) || !(h > 0)) return { width, height: cap };
  const floor = Math.min(cap, Math.round(width * MEDIA.minRatio));
  return { width, height: Math.max(floor, Math.min(cap, Math.round(width * h / w))) };
};

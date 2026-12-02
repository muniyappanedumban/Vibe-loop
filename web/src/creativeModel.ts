// R114 port: pure parts of creativeTools.tsx (framing guide maths, the server's shouting rule). Tested in test/creativeTools.test.ts.
export const SIZES = [['1:1', 1, 'Square · feed'], ['4:5', 0.8, 'Portrait · feed'], ['9:16', 0.5625, 'Full screen'], ['1.91:1', 1.91, 'Landscape · link']] as const;
export type SizeKey = typeof SIZES[number][0];
export const ratioOf = (k: SizeKey) => SIZES.find(x => x[0] === k)![1];

/** The centred frame of `ratio` (w/h) inside a w×h picture, as percentages of the picture (for the overlay). */
export function frameBox(w: number, h: number, ratio: number) {
  let fw = w, fh = w / ratio; if (fh > h) { fh = h; fw = h * ratio; }
  return { left: ((w - fw) / 2 / w) * 100, top: ((h - fh) / 2 / h) * 100, width: (fw / w) * 100, height: (fh / h) * 100 };
}

/** Server rule mirrored: the same default as SAFETY_DEFAULTS.maxCapsRatio (an admin can change it on the server). */
export const MAX_CAPS_RATIO = 0.6;
export function shouting(text: string, max = MAX_CAPS_RATIO) {
  const letters = [...text].filter(ch => ch.toLowerCase() !== ch.toUpperCase());
  return letters.length >= 12 && letters.filter(ch => ch !== ch.toLowerCase()).length / letters.length > max;
}


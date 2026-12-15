// Small rules of the six features in screens/SocialMore.tsx (owner's yes, 16 Dec; every switch OFF). Server: social_more.py.
export const CALM_HOURS = [24, 72, 168] as const;
/** What is left of a quiet time, in whole units: never "0". */
export const calmLeft = (until: number | null | undefined, now: number): { days: number; hours: number } | null => {
  const h = until ? Math.ceil((until - now) / 3_600_000) : 0; return h > 0 ? (h > 48 ? { days: Math.round(h / 24), hours: 0 } : { days: 0, hours: h }) : null;
};
/** One picture per choice, in the order of the choices; a choice that was removed takes its picture along. None at all: the poll goes as before. */
export const picsFor = (options: string[], pics: Record<string, string>): (string | null)[] | undefined => { const l = options.map(o => pics[o] ?? null); return l.some(Boolean) ? l : undefined; };
/** The shot lengths a template may bring: up to 10 clips, as Join clips takes. */
export const slotsOf = (v: unknown): number[] => (Array.isArray(v) ? v.filter((x): x is number => typeof x === 'number' && x > 0 && x <= 180).slice(0, 10) : []);
type C = { dur: number; start: string; end: string };
/** Clip i plays as long as shot i; a shorter clip stays whole, and clips after the last shot stay as they are. */
export const fitSlots = <T extends C>(clips: T[], slots: number[]): T[] => clips.map((c, i) => {
  const want = slots[i], from = Number(c.start) || 0; if (!want || (c.dur && c.dur - from <= want)) return c; return { ...c, end: String(Math.round((from + want) * 10) / 10) };
});
export const isPhotoSticker = (a?: { name?: string; mime?: string } | null) => a?.name === 'sticker.png' && a?.mime === 'image/png';

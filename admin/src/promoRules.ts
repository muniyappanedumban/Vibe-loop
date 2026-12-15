// The admin-promotion part of the edit form (pages/PromoRules.tsx): what it starts from and what is sent (test/promoRules.test.ts).
export type Frame = { url: string; kind: string; title?: string; text?: string; alt?: string; ctaLabel?: string; ctaUrl?: string | null };
export type Seg = { langs?: string[]; platforms?: string[]; gender?: string; installed?: string; newWithinDays?: number; olderThanDays?: number; days?: number[]; hours?: number[]; totalCap?: number; lifetimeCap?: number; everyHours?: number; [k: string]: unknown };
export type Style = { frames?: Frame[]; product?: string; billing?: { mode: string; dailyPaise: number; totalPaise: number }; [k: string]: unknown };
export type Extra = { format: string; surfaces: string[]; style: Style; segment: Seg; perUserDaily: number };
export const NEW_LOOKS = ['story', 'carousel', 'shorts', 'drift', 'blink'];
export const NAMES: Record<string, string> = { image: 'Picture', video: 'Video', banner: 'Banner', card: 'Card', text: 'Words only', story: 'Story', carousel: 'Carousel', shorts: 'Short video', drift: 'Drift', blink: 'Flash card',
  home: 'Home', explore: 'Explore', feed: 'Feed', flicks: 'Short videos', blinks: 'Stories', web: 'Website', search: 'Search', notifications: 'Notifications', header: 'Top bar', bottombar: 'Bottom bar',
  raji: 'RAJI', landing: 'Landing page', webapp: 'Web app', adsmgr: 'Ads Manager website', signin: 'Sign-in page, below the form' };
export const toggle = <T,>(xs: T[], v: T): T[] => xs.includes(v) ? xs.filter(x => x !== v) : [...xs, v];
export const frameAt = (x: Extra, i: number, b: Partial<Frame>): Extra => ({ ...x, style: { ...x.style, frames: (x.style.frames ?? []).map((f, j) => j === i ? { ...f, ...b } : f) } });
export const extraOf = (p: unknown): Extra => { const q = p as Partial<Extra> & { format: string }; return { format: q.format, surfaces: q.surfaces ?? [], style: q.style ?? {}, segment: q.segment ?? {}, perUserDaily: q.perUserDaily ?? 3 }; };
// All day is no rule; a look without frames sends none.
export const extraBody = (x: Extra): Extra => { const { hours, ...seg } = x.segment; const { frames, ...st } = x.style;
  return { ...x, segment: { ...seg, ...(hours && (hours[0] > 0 || hours[1] < 24) ? { hours } : {}) }, style: { ...st, ...(frames?.length && ['story', 'carousel'].includes(x.format) ? { frames } : {}) } }; };

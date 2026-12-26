// R62 (owner-approved R53/R54 screens D–M, P, Q): Creator Growth. Every row is OFF until the admin turns it on for this mode;
// numbers are reports, never delivery promises; organic and paid are always shown apart. Pure helpers (tested).
import { num } from './locale';
export const GROWTH_SECTIONS = [
  { key: 'learningCentre', title: 'Learning Centre', route: 'GuideList', params: { section: 'learningCentre' } },
  { key: 'videoGuide', title: 'Video editing guide', route: 'GuideList', params: { section: 'videoGuide' } },
  { key: 'captionGuide', title: 'Captions & writing', route: 'GuideList', params: { section: 'captionGuide' } },
  { key: 'algorithmGuide', title: 'Algorithm & reach guide', route: 'GuideList', params: { section: 'algorithmGuide' } },
  { key: 'creatorAnalytics', title: 'Analytics', route: 'ReachWindows', params: {} },
  { key: 'audienceGrowth', title: 'Audience growth', route: 'AudienceGrowth', params: {} },
  { key: 'adsGuide', title: 'Ads & promotion guide', route: 'GuideList', params: { section: 'adsGuide' } },
] as const;
export const WINDOWS = ['15m', '30m', '1h', '3h', '6h', '12h', '24h', '48h', '7d', '30d'] as const;
export type Win = typeof WINDOWS[number];
const MS: Record<Win, number> = { '15m': 9e5, '30m': 18e5, '1h': 36e5, '3h': 108e5, '6h': 216e5, '12h': 432e5, '24h': 864e5, '48h': 1728e5, '7d': 6048e5, '30d': 2592e6 };
/** A window that hasn't passed yet since posting says "not yet" (the server says the same with reached:false). */
export const windowReached = (postedAt: number, w: Win, now: number) => now - postedAt >= MS[w];
/** vibeloop5 shape (same as R50): master features.<key> AND defaults.<mode>.sections.<key>, both exactly true; default OFF. */
export type Cfg = { features?: Record<string, unknown>; defaults?: Record<string, any> };
const one = (c: Cfg, mode: 'hush' | 'glow', key: string) => c.features?.[key] === true && c.defaults?.[mode]?.sections?.[key] === true;
/** A section shows only when Creator Growth itself is on for the mode, and the section is too. */
export const sectionOn = (c: Cfg, mode: 'hush' | 'glow', key: string) => one(c, mode, 'creatorGrowth') && one(c, mode, key);
export const visibleSections = (c: Cfg, mode: 'hush' | 'glow') => GROWTH_SECTIONS.filter(s => sectionOn(c, mode, s.key));
/** Organic and paid kept apart; shares never exceed 100 and never hide a 0. */
export function splitShare(organic: number, paid: number) { const o = Math.max(0, organic | 0), p = Math.max(0, paid | 0); const t = o + p; return { organic: o, paid: p, organicPct: t ? Math.round((o / t) * 100) : 0, paidPct: t ? 100 - Math.round((o / t) * 100) : 0 }; }
/** Plain number for India: 1,240 · 12.4K only from 10,000. */
export const short = (n: number) => (n >= 1e7 ? `${(n / 1e7).toFixed(1)} Cr` : n >= 1e5 ? `${(n / 1e5).toFixed(1)} L` : n >= 1e4 ? `${(n / 1e3).toFixed(1)}K` : num(Math.round(n)));
/** Counts under 5 people come back as "fewer than 5" (privacy, vibeloop2): show it as it is, never as 0. */
export type Count = number | string;
export const showCount = (c: Count | null | undefined) => (c == null ? '—' : typeof c === 'string' ? c : short(c));
export type WinRow = { label: Win; reached: boolean; sameAsEarlier?: boolean; organic?: Record<string, Count>; paid?: Record<string, Count>; total?: Record<string, Count>; followsAfterView?: Count;
  sources?: Record<string, Count>; states?: Record<string, Count> };   // vibeloop2 d17f5942

/** Compare two posts (features.comparePosts, OFF): the latest age both have reached, so a new post is never set against an old one's whole life. */
export const sameAge = (a: WinRow[], b: WinRow[]): Win | null => [...WINDOWS].reverse().find(w => [a, b].every(x => x.some(r => r.label === w && r.reached))) ?? null;
/** Which of two counts is more; null when either is hidden ("fewer than 5") or missing, or they are the same. */
export const more = (a: Count | null | undefined, b: Count | null | undefined): 'a' | 'b' | null => (typeof a !== 'number' || typeof b !== 'number' || a === b ? null : a > b ? 'a' : 'b');

// Campaign levels (adGroups), what worked (adsDayReports) and the ways an ad can look (adsFormatPage). All OFF on the server until LoopVib opens them. Pure; test/levelsModel.test.ts.
export type Spot = { lat: number; lng: number; km: number; minKm?: number; label: string };
export type Group = { id?: string; name: string; on: boolean; placements: string[]; targeting: { radius?: Spot; langs?: string[]; interests?: string[]; cities?: string[]; hours?: { days?: string[]; from: string; to: string } }; creatives: string[]; dayCap?: number };
export const MAX_GROUPS = 10;
export const newGroup = (n: number): Group => ({ name: `Ad group ${n}`, on: true, placements: [], targeting: {}, creatives: [] });
/** One line under a group's name in the list. */
export function groupLine(g: Group): string {
  const r = g.targeting.radius, h = g.targeting.hours;
  return [g.on ? '' : 'Off', r ? `${r.km} km around ${r.label || 'the place you chose'}` : 'Same place as the campaign', g.dayCap ? `₹${(g.dayCap / 100).toLocaleString('en-IN')} a day` : '', h ? `${h.from} to ${h.to}` : '', `${g.creatives.length} ${g.creatives.length === 1 ? 'ad' : 'ads'}`].filter(Boolean).join(' · ');
}
/** The first thing to put right, in words; null = it can be saved. */
export function groupsProblem(gs: Group[], budget: number): string | null {
  const names = new Set<string>();
  for (const g of gs) { const n = g.name.trim(); if (!n) return 'Give every ad group a name.'; if (names.has(n.toLowerCase())) return `Two ad groups are called “${n}”.`; names.add(n.toLowerCase());
    if (g.dayCap != null && !(g.dayCap >= 100)) return `${n}: the budget for a day is ₹1 or more, or leave it empty.`; if (g.dayCap && g.dayCap > budget) return `${n}: the budget for a day is more than the campaign's budget.`;
    const h = g.targeting.hours; if (h && (!h.from || !h.to || h.from === h.to)) return `${n}: choose both hours, or all day.`; }
  return gs.length > MAX_GROUPS ? `At most ${MAX_GROUPS} ad groups.` : null;
}
/** An ad is in one group only: choosing it here takes it out of the other. */
export const putAd = (gs: Group[], i: number, ad: string, on: boolean): Group[] => gs.map((g, k) => ({ ...g, creatives: k === i && on ? [...g.creatives.filter(x => x !== ad), ad] : g.creatives.filter(x => x !== ad) }));
export const loose = (gs: Group[], ads: string[]): string[] => ads.filter(a => !gs.some(g => g.creatives.includes(a)));

export type PartRow = { name: string; few: boolean; spent: number; impressions: number | null; clicks: number | null; rate: number | null; id?: string; format?: string; day?: string; none?: boolean; on?: boolean };
export type Idea = { do: 'budget' | 'place' | 'ads'; title: string; why: string; button: string };
export type Parts = { days: PartRow[]; areas: { name: string; people: number; clicked: number | null }[]; formats: PartRow[]; ads: PartRow[]; groups: PartRow[]; leads: number; spent: number; fewUnder: number; ideas: Idea[] };
/** Bars from 0 to 100 against the longest; a row without numbers has none. */
export const share = (v: number | null, all: (number | null)[]) => v == null ? 0 : Math.round(100 * v / Math.max(1, ...all.map(x => x ?? 0)));
export const dayName = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });

/** Every way an ad can look: its name and what it needs, in the order people use them. */
export const LOOKS: [key: string, name: string, line: string, path: string][] = [
  ['image', 'Picture', 'One photo and one line', 'M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 5M15.5 9h.01'], ['video', 'Video', 'Up to 60 seconds', 'M4 6h16v12H4zM10 9.5l5 2.5-5 2.5z'], ['carousel', 'Carousel', '2 to 10 cards to swipe', 'M8 5h8v14H8zM5 7v10M2.5 9v6M19 7v10M21.5 9v6'], ['blink', 'Story', 'Full screen, upright, up to 15 seconds', 'M7 3h10v18H7zM10.5 6h3'], ['flick', 'Short video', 'Between short videos, 5 to 60 seconds', 'M7 3h10v18H7zM10.5 9.5l4 2.5-4 2.5z'],
  ['click_to_chat', 'Message me', 'Opens a chat with your business', 'M4 5h16v11H9l-5 4z'], ['lead_form', 'Form', 'Name and phone, filled in the app', 'M5 4h14v16H5zM8 8h8M8 12h8M8 16h4'], ['collection_ad', 'Collection', '2 to 6 items from your store', 'M4 4h16v8H4zM4 15h4.5v5H4zM10 15h4v5h-4zM15.5 15H20v5h-4.5z'], ['product_ad', 'One product', 'One item from your store', 'M5 8h14l-1 12H6zM9 8V6a3 3 0 0 1 6 0v2'], ['service_ad', 'Service', 'One of your services', 'M12 3l2.5 5.5 6 .7-4.5 4 1.2 6L12 16.3 6.8 19.2l1.2-6-4.5-4 6-.7z'],
  ['event', 'Event', 'Date and place, with a reminder', 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5'], ['job_ad', 'Job', 'One open job of your business', 'M4 8h16v11H4zM9 8V5h6v3M4 13h16'], ['group_invite', 'Group invite', 'Join a public group you run', 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 19c0-3 2.7-5 6-5s6 2 6 5M18 8v6M15 11h6'], ['banner_ad', 'Banner', 'A wide photo and a short line', 'M3 8h18v8H3zM6 12h7'], ['audio', 'Sound', 'One sound up to 60 seconds', 'M9 18V6l10-2v12M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0zM19 16a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0z'], ['text', 'Words only', 'No photo needed', 'M5 6h14M12 6v13']];
/** Only what is open now (the admin's format switches); the one already chosen stays. */
export const openLooks = (on: (f: string) => boolean, now: string) => LOOKS.filter(([k]) => k === now || on(k));

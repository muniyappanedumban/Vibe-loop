// Ad groups (adGroups), what worked (adsDayReports) and the ways an ad can look (adsFormatPage) in the app. All OFF on the server until LoopVib opens them. Pure; test/adLevels.test.ts.
export type Spot = { lat: number; lng: number; km: number; label: string };
export type Group = { id?: string; name: string; on: boolean; placements: string[]; targeting: { radius?: Spot; langs?: string[]; interests?: string[]; cities?: string[]; hours?: { days?: string[]; from: string; to: string } }; creatives: string[]; dayCap?: number };
export const MAX_GROUPS = 10;
export const nextGroup = (gs: Group[]): Group => { let n = gs.length + 1; while (gs.some(g => g.name === `Ad group ${n}`)) n++; return { name: `Ad group ${n}`, on: true, placements: [], targeting: {}, creatives: [] }; };
const T = /^([01]\d|2[0-3]):[0-5]\d$/;
/** The first thing to put right, in words; null = it can be saved. */
export function groupsProblem(gs: Group[], budget: number): string | null {
  const seen = new Set<string>();
  for (const g of gs) { const n = g.name.trim(), h = g.targeting.hours; if (!n) return 'Give every ad group a name.'; if (seen.has(n.toLowerCase())) return `Two ad groups are called “${n}”.`; seen.add(n.toLowerCase());
    if (g.dayCap != null && g.dayCap > budget) return `${n}: the budget for a day is more than the campaign's budget.`;
    if (h && (!T.test(h.from) || !T.test(h.to) || h.from === h.to)) return `${n}: write both hours like 17:00, or choose all day.`; }
  return gs.length > MAX_GROUPS ? `At most ${MAX_GROUPS} ad groups.` : null;
}
/** An ad is in one group only: choosing it here takes it out of the other. */
export const putAd = (gs: Group[], i: number, ad: string, on: boolean): Group[] => gs.map((g, k) => ({ ...g, creatives: k === i && on ? [...g.creatives.filter(x => x !== ad), ad] : g.creatives.filter(x => x !== ad) }));
/** One more choice for a group; an empty one is taken out, so it means "as the campaign". */
export function aim(g: Group, x: Partial<Group['targeting']>): Group { const t = { ...g.targeting, ...x }; for (const k of Object.keys(t) as (keyof typeof t)[]) if (t[k] === undefined || (Array.isArray(t[k]) && !(t[k] as string[]).length)) delete t[k]; return { ...g, targeting: t }; }

export type PartRow = { name: string; few: boolean; spent: number; impressions: number | null; clicks: number | null; rate: number | null; id?: string; day?: string; none?: boolean };
export type Idea = { do: 'budget' | 'place' | 'ads'; title: string; why: string; button: string };
export type Parts = { days: PartRow[]; areas: { name: string; people: number; clicked: number | null }[]; formats: PartRow[]; ads: PartRow[]; groups: PartRow[]; leads: number; spent: number; fewUnder: number; ideas: Idea[] };
/** 0 to 100 against the longest bar; a row without numbers has none. */
export const share = (v: number | null, all: (number | null)[]) => v == null ? 0 : Math.round(100 * v / Math.max(1, ...all.map(x => x ?? 0)));
export const dayLetter = (d: string) => ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][new Date(`${d}T00:00:00Z`).getUTCDay()];

/** The looks a phone can make, in the order people use them. The others (items, jobs, events, groups) are made on the Ads Manager website. */
export const LOOKS = [['image', 'Picture', 'One photo and one line', 'image'], ['video', 'Video', 'Up to 60 seconds', 'film'], ['carousel', 'Carousel', '2 to 10 cards to swipe', 'layers'], ['blink', 'Story', 'Full screen, up to 15 seconds', 'camera'],
  ['flick', 'Short video', 'Between short videos, 5 to 60 seconds', 'play'], ['click_to_chat', 'Message me', 'Opens a chat with your business', 'chat'], ['banner_ad', 'Banner', 'A wide photo and a short line', 'flag'], ['text', 'Words only', 'No photo needed', 'text']] as const;
export type Look = typeof LOOKS[number][0];
export const LOOK_NAMES: Record<string, string> = { ...Object.fromEntries(LOOKS.map(([k, n]) => [k, n])), lead_form: 'Form', collection_ad: 'Collection', product_ad: 'One product', service_ad: 'Service', event: 'Event', job_ad: 'Job', group_invite: 'Group invite', audio: 'Sound' };
const ONE: Partial<Record<Look, 'image' | 'video'>> = { image: 'image', banner_ad: 'image', video: 'video', flick: 'video' };
/** What is missing for this look; null = it can be saved. `kinds`: the photos and videos chosen. */
export function lookProblem(k: Look, kinds: string[], places: string[], title: string, body: string, storyPages = 1): string | null {
  const need = k === 'blink' ? ['blinks'] : k === 'flick' ? ['flicks'] : k === 'video' ? ['feed', 'explore', 'flicks'] : ['feed', 'explore'];
  if (!places.some(p => need.includes(p))) return k === 'blink' ? 'A story shows between stories. Go back to Placements and choose that place.' : k === 'flick' ? 'A short video shows between videos. Go back to Placements and choose that place.' : 'This look shows in the Glow stream or Roam. Go back to Placements and choose one.';
  if (k === 'text') return kinds.length ? 'Words only: take the photo away.' : body.trim().length < 10 ? 'Write at least one sentence.' : null;
  if (k === 'carousel') return kinds.length < 2 ? 'Add 2 to 10 photos or videos.' : null;
  if (k === 'blink' && storyPages > 1) return kinds.length < 1 || kinds.length > storyPages ? `Add 1 to ${storyPages} photos or videos.` : null;
  if (kinds.length !== 1) return ONE[k] === 'video' ? 'Add one video.' : ONE[k] === 'image' ? 'Add one photo.' : 'Add one photo or video.';
  if (ONE[k] && kinds[0] !== ONE[k]) return ONE[k] === 'video' ? 'This look needs a video.' : 'This look needs a photo.';
  return k === 'banner_ad' && (title.trim().length > 40 || body.trim().length > 90) ? 'A banner is short: a headline up to 40 letters and text up to 90.' : null;
}
const CTAS = ['Learn more', 'Shop now', 'Sign up', 'Book now', 'Contact us', 'Download', 'Get offer', 'Apply now', 'Watch more', 'Order now'];
export const lookCreative = (k: Look, ad: { title: string; body: string; cta: string; url: string }, urls: string[], /** the more buttons LoopVib opened (adsMoreButtons) */ more: string[] = []) => ({ format: k, title: ad.title.trim(), body: ad.body.trim(), media: urls.map(u => ({ mediaId: /\/media\/([\w-]+)/.exec(u)?.[1] ?? '' })),
  cta: k === 'click_to_chat' ? 'Message us' : [...CTAS, ...more].find(c => c.toLowerCase() === ad.cta.trim().toLowerCase()) ?? 'Learn more', ...(ad.url && k !== 'click_to_chat' ? { url: ad.url } : {}) });

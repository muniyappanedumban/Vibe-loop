// R191 part 5: the guided "Everything" way to make a campaign, 21 short steps over the same form as Advanced.
// features['adworks.guide21'], OFF. Nothing is asked twice and nothing new is sent: each step only points at a field that is already there.
export type GuideStop = { title: string; step: 0 | 1 | 2 | 3; find: string; hint: string };
export const GUIDE: readonly GuideStop[] = [
  { title: 'Brand', step: 0, find: 'Brand', hint: 'Pick the brand this campaign is for.' },
  { title: 'Campaign name', step: 0, find: 'Campaign name', hint: 'A name only you see. Leave it empty and one is made for you.' },
  { title: 'What you promote', step: 0, find: 'What are you promoting?', hint: 'Your profile, a post, or something else you own.' },
  { title: 'Goal', step: 0, find: 'Goal', hint: 'What you want people to do.' },
  { title: 'Where the ad leads', step: 0, find: 'Landing page', hint: 'The page or the app links people open. Optional for most goals.' },
  { title: 'Saved audience', step: 1, find: 'Saved audiences', hint: 'Reuse an audience you saved before, or go on to make a new one.' },
  { title: 'Country', step: 1, find: 'Country', hint: 'Ads run in India only.' },
  { title: 'Interests', step: 1, find: 'Interests', hint: 'Up to 10 interests people chose themselves.' },
  { title: 'Adults only', step: 1, find: 'Adults (18+) only', hint: 'Tick it when the ad is only for adults.' },
  { title: 'Where it shows', step: 1, find: 'placements', hint: 'The places in the app where the ad may appear.' },
  { title: 'States, cities and PIN codes', step: 1, find: 'Where', hint: 'Leave empty for all of India.' },
  { title: 'Area around a place', step: 1, find: 'Area around a place', hint: 'A circle around a shop or a town, in kilometres.' },
  { title: 'Map area', step: 1, find: 'Or a map area', hint: 'Draw your own area by its corner points.' },
  { title: 'Languages', step: 1, find: 'App languages', hint: 'Show the ad only to people who use the app in these languages.' },
  { title: 'App version', step: 1, find: 'App version from', hint: 'Only needed when the ad depends on a newer app.' },
  { title: 'Days and hours', step: 1, find: 'Delivery hours', hint: 'The days and the hours (India time) the ad may run.' },
  { title: 'Audience size', step: 1, find: 'Estimate audience', hint: 'See roughly how many people match before you go on.' },
  { title: 'How you pay', step: 2, find: 'Pricing', hint: 'The kind of result you are charged for.' },
  { title: 'Budget', step: 2, find: 'Total budget', hint: 'The most this campaign may spend, and an optional daily cap.' },
  { title: 'Start and end', step: 2, find: 'Starts', hint: 'When the campaign runs, in India time.' },
  { title: 'Review and save', step: 3, find: 'Review', hint: 'Check everything. Saving makes a draft; nothing is charged.' },
];
export const BRAND_STOP = GUIDE.findIndex(g => g.title === 'Brand');
export const guideOn = (f: Record<string, unknown> | null | undefined) => f?.['adworks.guide21'] === true;
export const guideLabel = (i: number) => `Step ${i + 1} of ${GUIDE.length}: ${GUIDE[i].title}`;
export const clampStop = (i: number) => Math.max(0, Math.min(GUIDE.length - 1, Math.trunc(i) || 0));
/** Does this text name the field a stop points at? Labels may carry " *", "(optional)" or a product name in front ("Glow placements"). */
export const namesStop = (text: string, find: string) => { const t = text.replace(/\s+/g, ' ').trim().toLowerCase(), f = find.toLowerCase(); return t.startsWith(f) || t.endsWith(f) || t.includes(f + ' ('); };
/** The field of a stop inside the form, or null when this campaign has no such field (no brands, another goal). */
export function findStop(root: ParentNode, find: string): HTMLElement | null {
  for (const el of root.querySelectorAll<HTMLElement>('.field__label, legend, summary, h2, label.check, button'))
    if (namesStop(el.textContent ?? '', find)) return el.closest<HTMLElement>('label.field, fieldset, details, label.check') ?? el;
  return null;
}

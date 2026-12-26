// Search on the website: the words people type find the right page, a hidden page is never offered, nothing found is said plainly.
import { describe, expect, it } from 'vitest';
import routes from '../../src/content/routes.json';
import { ASKED, find, near, PAGES } from '../../src/lib/find';

const first = (q: string) => find(q)[0]?.to;
describe('website search', () => {
  it('finds a page by our words, by everyday words and with one wrong letter', () => {
    expect(first('hush')).toBe('/features/hush'); expect(first('reels')).toBe('/features/loops'); expect(first('story')).toBe('/features/blinks'); expect(first('advertise')).toBe('/advertisers');
    expect(first('delete my account')).toBeDefined(); expect(find('delete account').map(x => x.to)).toContain('/delete-account'); expect(first('refnd')).toBe('/refund'); expect(first('kerala')).toBe('/in/kerala'); expect(first('Kerela')).toBe('/in/kerala');
  });
  it('every word counts, and nothing found is an empty list', () => { expect(find('hush zebra')).toEqual([]); expect(find('   ')).toEqual([]); expect(find('qqqqq')).toEqual([]); expect(find('a'.repeat(400)).length).toBe(0); });
  it('a page staff have hidden is not offered', () => { const r = find('hush', to => !to.startsWith('/features/hush')); expect(r.some(x => x.to === '/features/hush')).toBe(false); });
  it('looks through every page and question once, never the search itself, and shows at most 12', () => {
    expect(PAGES.length).toBe(routes.length - 2); expect(new Set(ASKED.map(x => x.title)).size).toBe(ASKED.length); expect(find('loopvib').length).toBeLessThanOrEqual(12); expect(PAGES.some(p => p.to === '/find')).toBe(false);
    for (const p of [...PAGES, ...ASKED]) { expect(p.title.length).toBeGreaterThan(1); expect(p.to.startsWith('/')).toBe(true); }
  });
  it('near: one letter, only in longer words', () => { expect(near('refnd', 'refund')).toBe(true); expect(near('storeis', 'stories')).toBe(true); expect(near('call', 'cell')).toBe(false); expect(near('privacy', 'pirates')).toBe(false); });
  it('a page shown to search engines says in 50 letters or more what it is about', () => { for (const r of routes as { path: string; description: string }[]) { expect(r.description.length, r.path).toBeGreaterThanOrEqual(50); expect(r.description.length, r.path).toBeLessThanOrEqual(170); } });
});

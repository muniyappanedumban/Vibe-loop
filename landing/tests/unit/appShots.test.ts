import { describe, expect, it } from 'vitest';
import { APP_SHOTS, LOOKS, shotSrc, shotsFor } from '../../src/content/appShots';
import { storeLink } from '../../src/lib/siteLook';
import { storeState } from '../../src/components/StoreBadges';
import { FEATURES } from '../../src/content/features';
const FILES = Object.keys(import.meta.glob('../../public/screens/app/*'));
const existsSync = (f: string) => FILES.includes('../../' + f);
import routes from '../../src/content/routes.json';

describe('latest app screens', () => {
  it('every screen has a picture in all three looks, as jpg and webp', () => {
    for (const s of APP_SHOTS) for (const [look] of LOOKS) {
      const f = 'public' + shotSrc(s.file, look);
      expect(existsSync(f), f).toBe(true); expect(existsSync(f.replace(/\.jpg$/, '.webp')), f).toBe(true);
    }
  });
  it('every screen links to a page that exists, and each side has screens', () => {
    const paths = new Set((routes as { path: string }[]).map(r => r.path));
    for (const s of APP_SHOTS) expect(paths.has(s.to), s.to).toBe(true);
    for (const side of ['glow', 'hush', 'ads'] as const) expect(shotsFor(side).length).toBeGreaterThan(2);
    expect(shotsFor('all').length).toBe(APP_SHOTS.length);
  });
  it('the travel guide is a real page with steps and answers', () => {
    const t = FEATURES.find(f => f.slug === 'travel')!;
    expect(t.steps.length).toBeGreaterThan(3); expect(t.faq!.length).toBeGreaterThan(1);
    for (const r of t.related) expect(FEATURES.some(f => f.slug === r), r).toBe(true);
  });
});

describe('store links', () => {
  it('only the official store hosts over https are accepted', () => {
    expect(storeLink('https://play.google.com/store/apps/details?id=in.vibeloop.app', 'play.google.com')).not.toBe('');
    for (const bad of ['http://play.google.com/store/apps', 'https://play.google.com.evil.in/x', 'https://evil.in/play.google.com/', 'javascript:alert(1)', '', null, 5])
      expect(storeLink(bad, 'play.google.com')).toBe('');
  });
  it('with no saved link the site links LoopVib\'s own Google Play page (owner 21 Dec)', () => {
    expect(storeState(null)).toMatchObject({ any: true, play: 'https://play.google.com/store/apps/details?id=app.vibeloop.mobile', appStore: '' });
    expect(storeState({ stores: { play: 'https://play.google.com/store/apps/details?id=x', appStore: '' } } as never)).toMatchObject({ any: true, appStore: '' });
  });
});

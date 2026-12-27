// R100 (owner decision, 2 Dec 2026): English only for launch. The public site serves English and offers no other language until
// the owner names a native-speaker reviewer and the language is switched on (then it is added to LIVE_LANGUAGES with that review).
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../../src/App';
import { preloadPages } from '../../src/App';
beforeAll(() => preloadPages());      // pages are fetched on first use; here once, before any render
import routes from '../../src/content/routes.json';
import { LIVE_LANGUAGES } from '../../src/content/languages';
import indexHtml from '../../index.html?raw';
import prerender from '../../scripts/prerender.mjs?raw';

const NON_LATIN = /[ऀ-෿؀-ۿ]/;   // Devanagari … Sinhala (all Indic scripts) + Arabic (Urdu)

describe('R100 English only', () => {
  beforeAll(() => { window.scrollTo = () => {}; window.matchMedia = (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList; });

  it('only English is listed as a live language', () => {
    expect(LIVE_LANGUAGES.map(l => l[1])).toEqual(['en']);
  });

  it('the site declares English, and pages link no other-language versions', () => {
    expect(indexHtml).toMatch(/<html lang="en-IN"/);
    const alts = [...prerender.matchAll(/hreflang="([^"]+)"/g)].map(m => m[1]);
    expect(alts.every(h => h === 'en-IN' || h === 'x-default')).toBe(true);
  });

  it('no page offers a language picker or shows another language', () => {
    for (const r of routes) {
      const { container, unmount } = render(<MemoryRouter initialEntries={[r.path]}><AppRoutes /></MemoryRouter>);
      const langs = [...container.querySelectorAll('[lang]')].map(e => e.getAttribute('lang')!.toLowerCase());
      expect(langs.filter(l => !l.startsWith('en')), r.path).toEqual([]);
      expect(container.querySelector('select[name*="lang" i], [aria-label*="language" i] select, [data-language-picker]'), r.path).toBeNull();
      expect(NON_LATIN.test(container.textContent || ''), r.path).toBe(false);
      unmount();
    }
  }, 30000);   // every page, one after another
});

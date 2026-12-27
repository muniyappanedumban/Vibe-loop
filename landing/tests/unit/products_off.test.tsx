// The admin's main switches on the public website: a product that is off has no menu entry, card, picture or page.
import { render, waitFor } from '@testing-library/react';
import { PRODUCTS, _setAnswered, pathHidden, readLook } from '../../src/lib/siteLook';

const links = (el: HTMLElement) => [...el.querySelectorAll('a')].map(a => a.getAttribute('href') ?? '');
async function page(path: string, modulesOff: string[]) {
  vi.resetModules(); vi.stubEnv('VITE_API_BASE_URL', 'https://api.test');
  vi.stubGlobal('fetch', vi.fn(async (u: string) => new Response(JSON.stringify(String(u).includes('/web-properties') ? [{ key: 'landing', modulesOff }] : {}), { status: 200 })));
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }));
  const router = await import('react-router-dom'); const { AppRoutes, preloadPages } = await import('../../src/App'); await preloadPages();      // pages are fetched on first use
  return render(<router.MemoryRouter initialEntries={[path]}><AppRoutes /></router.MemoryRouter>);
}
afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals(); });

test('unknown names are ignored; only the product\'s own pages are hidden', () => {
  _setAnswered(true); const l = readLook([{ key: 'landing', modulesOff: ['raji', 'constructor', 4] }], 'landing', 1)!;
  expect(l.off).toEqual(['raji']); expect(pathHidden(l, '/features/raji?x=1')).toBe(true); expect(pathHidden(l, '/features/hush')).toBe(false); expect(pathHidden(l, '/privacy')).toBe(false);
  expect(readLook([{ key: 'landing', modulesOff: [] }], 'landing', 1)).toBeNull();
});

for (const key of ['glow', 'hush', 'raji', 'myDay', 'ads']) {
  test(`${key} off: no link to its pages on the home, features, business and creators pages`, async () => {
    for (const path of ['/', '/features', '/business', '/safety', '/features/wellbeing']) {
      const r = await page(path, key === 'ads' ? ['ads', 'adsApp', 'adsWeb'] : [key]);
      await waitFor(() => expect(links(r.container).filter(h => PRODUCTS[key].includes(h.split(/[?#]/)[0]))).toEqual([]));
      expect(links(r.container)).toContain('/privacy'); r.unmount();
    }
    const gone = await page(PRODUCTS[key][0], [key]); await waitFor(() => expect(gone.container.querySelector('h1')?.textContent).toMatch(/isn.t|not found|page/i)); gone.unmount();
  });
}

test('everything on: RAJI, Glow, Hush and Ads Manager are all linked from the home page', async () => {
  const r = await page('/', []);
  await waitFor(() => { const all = links(r.container); for (const p of ['/features/raji', '/features/glow', '/features/hush', '/advertisers']) expect(all).toContain(p); });
});

test('default not shown: before the site has answered, no product link and no product page', async () => {
  const { _setAnswered: set, pathHidden: hid } = await import('../../src/lib/siteLook'); set(false);
  for (const p of Object.values(PRODUCTS).flat()) expect(hid(null, p)).toBe(true);
  expect(hid(null, '/privacy')).toBe(false); _setAnswered(true);
});

/** 27 Dec (vibeloop11): the not-found page is prerendered at /__not-found__ and opened in the browser at the typed address, where the page frame
 *  draws NotFound itself (lib/missing). Both must give the same markup, or React throws a hydration error (#418) on every missing address. */
import { StrictMode } from 'react';
import { hydrateRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { act } from 'react';
import { renderToString } from 'react-dom/server';
import { StaticRouter } from 'react-router-dom';

describe('not-found page', () => {
  it('hydrates at a typed address without a recoverable error', async () => {
    window.scrollTo = () => {}; window.matchMedia = (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList;
    vi.resetModules();
    document.documentElement.removeAttribute('data-missing');
    const server = await import('../../src/App');
    await server.preloadPages();
    const html = renderToString(<StrictMode><StaticRouter location="/__not-found__"><server.AppRoutes /></StaticRouter></StrictMode>);      // the not-found page has no Suspense part, so this equals the prerender
    expect(html).toContain("We couldn&#x27;t find that page.");      // the server escapes the apostrophe
    // the browser: the server said "not found" (data-missing) and the tab is at the typed address
    vi.resetModules();
    document.documentElement.setAttribute('data-missing', '');
    window.history.pushState({}, '', '/definitely-missing');
    const client = await import('../../src/App');
    await client.preloadPages();
    const root = document.createElement('div'); root.innerHTML = html; document.body.appendChild(root);
    const errors: string[] = [];
    await act(async () => { hydrateRoot(root, <StrictMode><BrowserRouter><client.AppRoutes /></BrowserRouter></StrictMode>, { onRecoverableError: e => errors.push(String((e as Error)?.message ?? e)) }); });
    await act(async () => { await new Promise(r => setTimeout(r, 50)); });
    expect(errors).toEqual([]);
    expect(root.textContent).toContain("We couldn't find that page.");
    document.documentElement.removeAttribute('data-missing'); root.remove();
  });
});

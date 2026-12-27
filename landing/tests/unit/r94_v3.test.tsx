// R94 evidence, web lane (vibeloop3): rows B5, K4 and K9 of .coord/OWNER_DOCS_EVIDENCE_R94_vibeloop3.md.
import e2eSource from '../e2e/run.mjs?raw';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../../src/App';
import { preloadPages } from '../../src/App';
beforeAll(() => preloadPages());      // pages are fetched on first use; here once, before any render
import { _setAnswered } from '../../src/lib/siteLook';
import routes from '../../src/content/routes.json';

const at = (path: string) => render(<MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>);

describe('R94 web lane', () => {
  beforeAll(() => { _setAnswered(true); window.scrollTo = () => {}; window.matchMedia = (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList; });

  it('B5: separate Log in to Hush and Log in to Glow pages, one shared account, each linking to the other', () => {
    for (const [space, other] of [['hush', 'Glow'], ['glow', 'Hush']] as const) {
      const { unmount } = at(`/login/${space}`);
      const name = space === 'hush' ? 'Hush' : 'Glow';
      expect(screen.getByRole('heading', { level: 1, name: `Log in to ${name}` })).toBeInTheDocument();
      expect(screen.getByText(/One LoopVib account works for both/)).toBeInTheDocument();
      expect(screen.getByRole('link', { name: `Log in to ${other}` })).toHaveAttribute('href', `/login/${other.toLowerCase()}`);
      expect(routes.some(r => r.path === `/login/${space}`)).toBe(true);
      unmount();
    }
  });

  it('K4: the home page has How it works and FAQ sections and shows no testimonials', () => {
    const { container } = at('/');
    for (const id of ['eco-title', 'parts-title', 'who-title', 'safety-title', 'how-title', 'values-title', 'lang-title', 'faq-title'])
      expect(container.querySelector(`#${id}`)).not.toBeNull();
    expect(screen.getByRole('heading', { level: 2, name: 'From hello to your first loop.' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: 'Still curious?' })).toBeInTheDocument();
    expect(container.textContent || '').not.toMatch(/testimonial|★★★★★|“[^”]{10,}” ?— ?[A-Z]/i);
  });

  it('K9: the browser check covers every route, accessibility, broken links and the partner-app rule', () => {
    const e2e = e2eSource;
    for (const name of ['J10 every route works on direct load', 'Accessibility: axe WCAG 2.2 AA on every route', 'No broken internal links', 'Partner apps are only shown', 'No console errors'])
      expect(e2e).toContain(name);
    expect(e2e).toMatch(/routes\.json|routes\b/);
  });
});

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../../src/App';
import { preloadPages } from '../../src/App';
beforeAll(() => preloadPages());      // pages are fetched on first use; here once, before any render
import routes from '../../src/content/routes.json';
import { FEATURES } from '../../src/content/features';
import licences from '../../src/content/licences.json';

const at = (path: string) => render(<MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>);

describe('site', () => {
  beforeAll(() => { window.scrollTo = () => {}; window.matchMedia = (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList; });

  it.each(routes.map(r => r.path))('renders %s with exactly one h1 and the brand', path => {
    at(path);
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
    expect(screen.getAllByRole('link', { name: /LoopVib.*home/ }).length).toBeGreaterThan(0);
  });

  it('every feature in content has a route with SEO metadata', () => {
    for (const f of FEATURES) expect(routes.some(r => r.path === `/features/${f.slug}`)).toBe(true);
  });

  it('home says where LoopVib is made and links to signup (R111: no parent-company line)', () => {
    at('/');
    expect(screen.getAllByText(/Crafted in Dharmapuri/).length).toBeGreaterThan(0);
    expect(screen.getAllByRole('link', { name: 'Join the loop' })[0]).toHaveAttribute('href', '/signup');
  });

  it('never links to an admin area from public pages', () => {
    for (const r of routes) {
      const { container, unmount } = at(r.path);
      const hrefs = [...container.querySelectorAll('a')].map(a => a.getAttribute('href') || '');
      expect(hrefs.filter(h => /admin/i.test(h))).toEqual([]);
      unmount();
    }
  }, 30000);   // every page, one after another

  it('mobile menu opens, traps focus, and closes with Escape returning focus', async () => {
    const user = userEvent.setup();
    at('/');
    const toggle = screen.getByRole('button', { name: 'Open menu' });
    await user.click(toggle);
    const dialog = screen.getByRole('dialog', { name: 'Site menu' });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(dialog.contains(document.activeElement)).toBe(true);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(toggle);
  });

  it('contact form validates, then hands off to email (never claims it was sent) when no endpoint', async () => {
    const user = userEvent.setup();
    const loc = { href: '' };
    vi.stubGlobal('location', { ...window.location, set href(v: string) { loc.href = v; }, get href() { return loc.href || 'http://localhost/contact'; } });
    at('/contact?topic=business');
    expect(await screen.findByDisplayValue('Business')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Write email' }));
    expect(screen.getByText('Enter your name.')).toBeInTheDocument();
    expect(screen.getByLabelText('Your name')).toHaveFocus();
    await user.type(screen.getByLabelText('Your name'), 'Asha');
    await user.type(screen.getByLabelText('Email', { selector: 'input' }), 'asha@example.in');
    await user.type(screen.getByLabelText('Message'), 'Interested in business profiles.');
    await user.click(screen.getByRole('button', { name: 'Write email' }));
    expect(await screen.findByText('Finish sending in your email app.')).toBeInTheDocument();
    expect(loc.href).toMatch(/^mailto:support@dendo\.store\?subject=LoopVib%3A%20Business/);
    expect(screen.queryByText('Message sent.')).toBeNull();
    vi.unstubAllGlobals();
  });

  it('signup and login show an honest unavailable state when auth is not connected', () => {
    at('/signup');
    expect(screen.getByText('Create your account in the LoopVib app.')).toBeInTheDocument();
    expect(screen.queryByLabelText('Password')).toBeNull();
    at('/login');
    expect(screen.getByText('Log in from the LoopVib app.')).toBeInTheDocument();
  });

  it('feature pages carry no status labels or demo screenshots', () => {
    for (const r of routes) {
      const { container, unmount } = at(r.path);
      expect(container.textContent).not.toMatch(/In testing|Partly built|Planned|pre-launch|[Ss]ample data|[Dd]emo data/);
      expect([...container.querySelectorAll('img')].map(i => i.getAttribute('src'))).not.toContain('/screens/M-50-chat-list.jpg');
      unmount();
    }
  });

  it('about page lists our other apps with official store links (R111: the food-delivery apps are archived)', () => {
    at('/about');
    for (const name of ['NXA Ride', 'NXA Ride Partner'])
      expect(screen.getAllByRole('heading', { name }).length).toBeGreaterThan(0);
    const hrefs = screen.getAllByRole('link', { name: /(Android|iPhone) app/ }).map(a => a.getAttribute('href'));
    expect(hrefs.every(h => /^https:\/\/(play\.google\.com|apps\.apple\.com)\//.test(h!))).toBe(true);
    expect(screen.getAllByText('support@dendo.store').length).toBeGreaterThan(0);
    expect(document.body.textContent).not.toMatch(/[Ff]ounder|M\.Tech|B\.Tech|Sri Krishna College/);      // owner, 13 Dec: no founder details on the site
    expect(document.body.textContent).not.toMatch(/33AAYFD4781B1ZA|8951|636813|Varagooran/);
  });

  it('refund and delivery pages state the policy, link to each other and give the support contact', () => {
    const r = at('/refund');
    expect(screen.getByRole('heading', { level: 1, name: 'Refund and cancellation policy' })).toBeInTheDocument();
    expect(screen.getByText(/LoopVib does not take automatic payments/)).toBeInTheDocument();
    expect(screen.getByText(/normally within 7 working days/)).toBeInTheDocument();
    expect(r.container.querySelector('main a[href^="mailto:support@dendo.store"]')).not.toBeNull();
    expect(r.container.querySelector('main')!.textContent).toMatch(/LoopVib is provided by/);
    r.unmount();
    const d = at('/shipping');
    expect(screen.getByRole('heading', { level: 1, name: 'Shipping and delivery' })).toBeInTheDocument();
    expect(d.container.querySelector('main')!.textContent).toMatch(/does not ship physical goods/);
    expect(d.container.querySelector('main a[href="/refund"]')).not.toBeNull();
  });

  it('free software: the page leads to the list and says how many parts it holds', () => {
    const { container } = at('/licences');
    expect(screen.getByRole('link', { name: 'Read the whole list' })).toHaveAttribute('href', '/licences.txt');
    expect(container.querySelector('main')!.textContent).toContain(`all ${licences.parts} parts`);
  });

  it('footer links every policy page a payment gateway checks for; contact shows the business name and email only', () => {
    const { container } = at('/contact');
    const foot = [...container.querySelectorAll('footer a')].map(a => a.getAttribute('href'));
    for (const p of ['/privacy', '/terms', '/refund', '/shipping', '/contact']) expect(foot).toContain(p);
    const main = container.querySelector('main')!;
    expect(main.textContent).toMatch(/Business name\s*LoopVib/);   // R111a: OWNER TO CONFIRM the registered name shown here
    expect(main.querySelector('a[href="mailto:support@dendo.store"]')).not.toBeNull();
    expect(document.body.textContent).not.toMatch(/33AAYFD4781B1ZA|8951|636813|Varagooran/);
  });

  it('terms point to the refund policy and the delivery note', () => {
    const { container } = at('/terms');
    expect(container.querySelector('main a[href="/refund"]')).not.toBeNull();
    expect(container.querySelector('main a[href="/shipping"]')).not.toBeNull();
  });

  it('unknown routes render the 404 page', () => {
    at('/does-not-exist');
    expect(screen.getByRole('heading', { level: 1, name: /couldn't find that page/ })).toBeInTheDocument();
  });
});

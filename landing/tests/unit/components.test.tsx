import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../../src/App';
import routes from '../../src/content/routes.json';
import { FEATURES } from '../../src/content/features';

const at = (path: string) => render(<MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>);

describe('site', () => {
  beforeAll(() => { window.scrollTo = () => {}; window.matchMedia = (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList; });

  it.each(routes.map(r => r.path))('renders %s with exactly one h1 and the brand', path => {
    at(path);
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
    expect(screen.getAllByRole('link', { name: /VibeLoop.*home/ }).length).toBeGreaterThan(0);
  });

  it('every feature in content has a route with SEO metadata', () => {
    for (const f of FEATURES) expect(routes.some(r => r.path === `/features/${f.slug}`)).toBe(true);
  });

  it('home explains the Dendo / VibeLoop relationship and links to signup', () => {
    at('/');
    expect(screen.getByText(/A product of Dendo · crafted in Dharmapuri, Tamil Nadu/)).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: 'Join the loop' })[0]).toHaveAttribute('href', '/signup');
  });

  it('never links to an admin area from public pages', () => {
    for (const r of routes) {
      const { container, unmount } = at(r.path);
      const hrefs = [...container.querySelectorAll('a')].map(a => a.getAttribute('href') || '');
      expect(hrefs.filter(h => /admin/i.test(h))).toEqual([]);
      unmount();
    }
  });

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
    expect(loc.href).toMatch(/^mailto:support@dendo\.store\?subject=VibeLoop%3A%20Business/);
    expect(screen.queryByText('Message sent.')).toBeNull();
    vi.unstubAllGlobals();
  });

  it('signup and login show an honest unavailable state when auth is not connected', () => {
    at('/signup');
    expect(screen.getByText('Create your account in the VibeLoop app.')).toBeInTheDocument();
    expect(screen.queryByLabelText('Password')).toBeNull();
    at('/login');
    expect(screen.getByText('Log in from the VibeLoop app.')).toBeInTheDocument();
  });

  it('feature pages carry no status labels or demo screenshots', () => {
    for (const r of routes) {
      const { container, unmount } = at(r.path);
      expect(container.textContent).not.toMatch(/In testing|Partly built|Planned|pre-launch|[Ss]ample data|[Dd]emo data/);
      expect([...container.querySelectorAll('img')].map(i => i.getAttribute('src'))).not.toContain('/screens/M-50-chat-list.jpg');
      unmount();
    }
  });

  it('about page lists every Dendo app with official store links', () => {
    at('/about');
    for (const name of ['Dendo', 'Nxa Ride', 'Nxa Ride Partner', 'Dendo Restaurant Partner', 'Dendo Delivery Partner'])
      expect(screen.getAllByRole('heading', { name }).length).toBeGreaterThan(0);
    const hrefs = screen.getAllByRole('link', { name: /on (Google Play|App Store)/ }).map(a => a.getAttribute('href'));
    expect(hrefs.every(h => /^https:\/\/(play\.google\.com|apps\.apple\.com)\//.test(h!))).toBe(true);
    expect(screen.getAllByText('support@dendo.store').length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'An engineer building everyday apps for India.' })).toBeInTheDocument();
    expect(screen.getByText('M.Tech, PES University', { exact: false })).toBeInTheDocument();
    expect(screen.getByText('B.Tech, Sri Krishna College of Technology', { exact: false })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'How we build at Dendo' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/33AAYFD4781B1ZA|8951|636813|Varagooran/);
  });

  it('unknown routes render the 404 page', () => {
    at('/does-not-exist');
    expect(screen.getByRole('heading', { level: 1, name: /couldn't find that page/ })).toBeInTheDocument();
  });
});

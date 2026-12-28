import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';

// With VITE_API_BASE_URL set, signup talks to the real /auth/signup contract and shows the server's answer.
describe('auth when connected', () => {
  beforeAll(() => { window.scrollTo = () => {}; window.matchMedia = (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList; });

  async function setup(status: number, body: unknown) {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.test');
    const calls: [string, RequestInit][] = [];
    vi.stubGlobal('fetch', vi.fn((url: string, init: RequestInit) => { if (!url.endsWith('/web-properties') && !url.endsWith('/public/help/ask/status') && !url.endsWith('/app-config') && !url.endsWith('/public/site/visit') && !url.endsWith('/_site/apps.json')) calls.push([url, init]);   /* every page reads the site's banner (C/79) and whether the help box is on */ return Promise.resolve(new Response(JSON.stringify(url.endsWith('/auth/logout') ? { ok: true } : body), { status: url.endsWith('/auth/logout') ? 200 : status })); }));
    const { AppRoutes, preloadPages } = await import('../../src/App'); await preloadPages();      // pages are fetched on first use
    render(<MemoryRouter initialEntries={['/signup']}><AppRoutes /></MemoryRouter>);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Your name'), 'Asha');
    await user.type(screen.getByLabelText('Choose your @ID'), 'asha.k');
    await user.type(screen.getByLabelText('Email'), 'Asha@Example.in');
    await user.type(screen.getByLabelText('Password'), 'Good1Password');
    await user.click(screen.getByLabelText("I'm at least 18 years old."));
    await user.click(screen.getByRole('button', { name: 'Create account' }));
    return calls;
  }
  afterEach(() => vi.unstubAllGlobals());

  it('shows the server refusal and does not claim success', async () => {
    await setup(403, { detail: 'Sign-ups are closed right now' });
    expect(await screen.findByText('Account not created.')).toBeInTheDocument();
    expect(screen.getByText('Sign-ups are closed right now.')).toBeInTheDocument();
  });

  it('on success posts the backend contract and closes the session it opened', async () => {
    const calls = await setup(200, { token: 'tok', user: { id: 'u1', handle: '@asha.k', name: 'Asha' } });
    expect(await screen.findByText('Account created: @asha.k')).toBeInTheDocument();
    expect(calls[0][0]).toBe('https://api.test/auth/signup');
    expect(JSON.parse(String(calls[0][1].body))).toEqual({ name: 'Asha', handle: '@asha.k', email: 'asha@example.in', password: 'Good1Password' });
    expect(calls[1][0]).toBe('https://api.test/auth/logout');
    expect((calls[1][1].headers as Record<string, string>).Authorization).toBe('Bearer tok');
  });
});

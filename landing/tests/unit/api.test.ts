import { ApiError, post, isMfa } from '../../src/lib/api';

const res = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }));

describe('api client', () => {
  it('refuses to call anything when no API is configured', async () => {
    await expect(post('/auth/login', {}, { base: '' })).rejects.toMatchObject({ kind: 'not-configured' });
  });
  it('returns JSON on 2xx and sends no cookies', async () => {
    const f = vi.fn(() => res(200, { token: 't' }));
    await expect(post('/auth/login', { a: 1 }, { base: 'https://api.test', fetchImpl: f as unknown as typeof fetch })).resolves.toEqual({ token: 't' });
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('https://api.test/auth/login');
    expect(init.credentials).toBe('omit');
  });
  it('surfaces the server detail message on errors', async () => {
    const f = vi.fn(() => res(403, { detail: 'Sign-ups are closed right now' }));
    const err: ApiError = await post<never>('/auth/signup', {}, { base: 'https://api.test', fetchImpl: f as unknown as typeof fetch }).catch((e: unknown) => e as ApiError);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(403);
    expect(err.message).toBe('Sign-ups are closed right now.');
  });
  it('reports network failures honestly', async () => {
    const f = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')));
    await expect(post('/x', {}, { base: 'https://api.test', fetchImpl: f as unknown as typeof fetch })).rejects.toMatchObject({ kind: 'network' });
  });
  it('detects an MFA challenge', () => {
    expect(isMfa({ mfaRequired: true, mfaTicket: 'abc', expiresIn: 300 })).toBe(true);
    expect(isMfa({ token: 't' })).toBe(false);
  });
});

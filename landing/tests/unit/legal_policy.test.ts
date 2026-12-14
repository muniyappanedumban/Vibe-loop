import { describe, expect, it } from 'vitest';
import { fetchPublishedPolicy } from '../../src/lib/legalPolicy';

const reply = (status: number, body: unknown) => (async () => new Response(JSON.stringify(body), { status })) as unknown as typeof fetch;

describe('fetchPublishedPolicy', () => {
  it('returns the published policy', async () => {
    const p = await fetchPublishedPolicy('privacy', reply(200, { published: true, title: 'Privacy policy', summary: 's', body: '# 1. Data\n\nText' }));
    expect(p).toEqual({ title: 'Privacy policy', summary: 's', body: '# 1. Data\n\nText' });
  });
  it('falls back when nothing is published', async () => {
    expect(await fetchPublishedPolicy('privacy', reply(404, { detail: 'Page not found' }))).toBeNull();
  });
  it('falls back on an unpublished or empty page', async () => {
    expect(await fetchPublishedPolicy('terms', reply(200, { published: false, body: 'x' }))).toBeNull();
    expect(await fetchPublishedPolicy('terms', reply(200, { published: true, body: '  ' }))).toBeNull();
  });
  it('falls back when the server cannot be reached', async () => {
    const down = (async () => { throw new TypeError('offline'); }) as unknown as typeof fetch;
    expect(await fetchPublishedPolicy('terms', down)).toBeNull();
  });
});

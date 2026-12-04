// R160: pages hidden in admin Websites answer 404 from the landing server and leave the sitemap (search engines drop them).
import test from 'node:test';
import assert from 'node:assert/strict';
import { hiddenPages, sitemapWithout, _resetHidden } from '../../server/index.mjs';

const XML = ['<?xml version="1.0"?>', '<urlset>', '  <url><loc>https://x.in/</loc></url>', '  <url><loc>https://x.in/features</loc></url>',
  '  <url><loc>https://x.in/features/hush</loc></url>', '  <url><loc>https://x.in/featuresque</loc></url>', '  <url><loc>https://x.in/privacy</loc></url>', '</urlset>'].join('\n');

test('the sitemap leaves out a hidden page and everything under it, nothing else', () => {
  const out = sitemapWithout(XML, ['features']);
  assert.ok(!out.includes('/features<') && !out.includes('/features/hush') && out.includes('/featuresque') && out.includes('/privacy') && out.includes('https://x.in/<'));
  assert.equal(sitemapWithout(XML, []), XML);
});

test('the hidden list comes from the API, known pages only, asked once a minute, kept when the API fails', async () => {
  _resetHidden(); const real = globalThis.fetch; let calls = 0;
  globalThis.fetch = async () => { calls++; return new Response(JSON.stringify([{ key: 'landing', look: { hidePages: ['about', 'privacy', 'features', 7] } }]), { status: 200 }); };
  try {
    assert.deepEqual(await hiddenPages({ apiOrigin: 'http://api' }, 1_000_000), ['about', 'features']);      // legal pages can't be hidden
    assert.deepEqual(await hiddenPages({ apiOrigin: 'http://api' }, 1_030_000), ['about', 'features']); assert.equal(calls, 1);
    globalThis.fetch = async () => { throw new Error('down'); };
    assert.deepEqual(await hiddenPages({ apiOrigin: 'http://api' }, 1_100_000), ['about', 'features']);      // the last answer stays
    assert.deepEqual(await hiddenPages({ apiOrigin: '' }, 1_200_000), ['about', 'features']);
  } finally { globalThis.fetch = real; _resetHidden(); }
});

// R160: pages hidden in admin Websites answer 404 from the landing server and leave the sitemap (search engines drop them).
import test from 'node:test';
import assert from 'node:assert/strict';
import { hiddenPages, llmsWithout, sitemapWithout, _resetHidden } from '../../server/index.mjs';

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

test('a sitemap written over several lines loses whole <url> blocks, never leaving one without its <loc>', () => {
  const xml = ['<urlset>', '  <url>', '    <loc>https://x.in/about</loc>', '    <lastmod>2026-12-05</lastmod>', '  </url>', '  <url>', '    <loc>https://x.in/help</loc>', '  </url>', '</urlset>'].join('\n');
  const out = sitemapWithout(xml, ['about']);
  assert.ok(!out.includes('/about') && out.includes('/help') && !out.includes('<lastmod>') && (out.match(/<url>/g) || []).length === 1);
});

test('llms.txt loses the lines naming a hidden page, keeps the rest', () => {
  const txt = ['# VibeLoop', '- [Features](https://x.in/features): what it does', '- [Hush](https://x.in/features/hush)', '- [Help](https://x.in/help)', 'Our features are many.'].join('\n');
  assert.equal(llmsWithout(txt, ['features']), ['# VibeLoop', '- [Help](https://x.in/help)', 'Our features are many.'].join('\n'));
});

test('parts switched off on the Switch Desk: contact, login and signup are hidden pages, their posts are refused; unknown names are ignored', async () => {
  _resetHidden(); const real = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify([{ key: 'landing', off: ['contact', 'faq', 'signup', 'privacy'] }]), { status: 200 });
  const { sectionOff, createApp } = await import('../../server/index.mjs');
  try {
    assert.deepEqual(await hiddenPages({ apiOrigin: 'http://api' }, 2_000_000), ['contact', 'signup']);
    assert.equal(await sectionOff({ apiOrigin: 'http://api' }, 'faq', 2_000_001), true);
    assert.equal(await sectionOff({ apiOrigin: 'http://api' }, 'login', 2_000_002), false);
    assert.equal(await sectionOff({ apiOrigin: 'http://api' }, 'privacy', 2_000_003), false);
    const srv = createApp({ apiOrigin: 'http://api', dist: '/nonexistent', dataDir: '/nonexistent', allowed: [] }); await new Promise(r => srv.listen(0, '127.0.0.1', r));
    const base = `http://127.0.0.1:${srv.address().port}`;
    try {
      globalThis.fetch = real;
      const post = p => fetch(base + p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' });
      assert.equal((await post('/api/contact')).status, 404);
      assert.equal((await post('/api/vibeloop/auth/signup')).status, 404);
    } finally { srv.close(); }
  } finally { globalThis.fetch = real; _resetHidden(); }
});

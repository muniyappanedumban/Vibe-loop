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
  const txt = ['# LoopVib', '- [Features](https://x.in/features): what it does', '- [Hush](https://x.in/features/hush)', '- [Help](https://x.in/help)', 'Our features are many.'].join('\n');
  assert.equal(llmsWithout(txt, ['features']), ['# LoopVib', '- [Help](https://x.in/help)', 'Our features are many.'].join('\n'));
});

test('llms-full.txt loses the whole part of a hidden page, heading and steps too', () => {
  const txt = ['## LoopVib features', '', '### Hush — quiet', 'URL: https://x.in/features/hush', 'Chats.', '', '### RAJI — helper', 'URL: https://x.in/features/raji', 'RAJI is the assistant.', '1. Open RAJI', '', '### My Day — calm', 'URL: https://x.in/features/my-day', 'Notes.', '', '## Our other apps', 'More.'].join('\n');
  assert.equal(llmsWithout(txt, ['features/raji', 'features/my-day']), ['## LoopVib features', '', '### Hush — quiet', 'URL: https://x.in/features/hush', 'Chats.', '', '## Our other apps', 'More.'].join('\n'));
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

test('a product switched off in admin: its pages answer 404 and leave the sitemap, every other page says it on <html>; on again, all is back', async () => {
  const { createApp, isHidden, PRODUCTS } = await import('../../server/index.mjs'); const { mkdtemp, mkdir, writeFile, readFile } = await import('node:fs/promises'); const { tmpdir } = await import('node:os'); const { join } = await import('node:path');
  assert.equal(isHidden('/features/raji', ['features/raji']), true); assert.equal(isHidden('/features/raji/index.html', ['features/raji']), true); assert.equal(isHidden('/features/rajini', ['features/raji']), false); assert.equal(isHidden('/features/hush', ['features']), true);
  // the two lists (server and pages) are the same
  const src = await readFile(new URL('../../src/lib/siteLook.ts', import.meta.url), 'utf8'); for (const [k, v] of Object.entries(PRODUCTS)) assert.ok(src.includes(`  ${k}: [${v.map(x => `'${x}'`).join(', ')}],`), k);
  const dist = await mkdtemp(join(tmpdir(), 'lv-')); await mkdir(join(dist, 'features/raji'), { recursive: true }); await mkdir(join(dist, 'features/hush'));
  for (const f of ['index.html', 'features/raji/index.html', 'features/hush/index.html', '404.html']) await writeFile(join(dist, f), `<!doctype html><html lang="en"><body>${f}</body></html>`);
  await writeFile(join(dist, 'sitemap.xml'), '<urlset>\n<url><loc>https://x.in/features/raji</loc></url>\n<url><loc>https://x.in/features/hush</loc></url>\n</urlset>');
  const real = globalThis.fetch; let off = ['raji', 'constructor', 5];
  const srv = createApp({ apiOrigin: 'http://api', dist, dataDir: dist, allowed: [] }); await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = `http://127.0.0.1:${srv.address().port}`;
  globalThis.fetch = (u, o) => String(u).startsWith('http://api') ? Promise.resolve(new Response(JSON.stringify([{ key: 'landing', modulesOff: off }]), { status: 200 })) : real(u, o);
  const get = async p => { const r = await real(base + p); return [r.status, await r.text()]; };
  try {
    _resetHidden(); assert.equal((await get('/features/raji'))[0], 404); assert.equal((await get('/features/hush'))[0], 200);
    assert.ok((await get('/'))[1].includes('<html lang="en" data-off="raji">')); const map = (await get('/sitemap.xml'))[1]; assert.ok(!map.includes('raji') && map.includes('hush'));
    off = []; _resetHidden(); assert.equal((await get('/features/raji'))[0], 200); assert.ok(!(await get('/'))[1].includes('data-off')); assert.ok((await get('/sitemap.xml'))[1].includes('raji'));
  } finally { srv.close(); globalThis.fetch = real; _resetHidden(); }
});

test('the website starts again while the API is still away: the last known switches hold, from its own disk', async () => {
  const { mkdtemp, readFile, writeFile } = await import('node:fs/promises'); const { tmpdir } = await import('node:os'); const { join } = await import('node:path');
  const cfg = { apiOrigin: 'http://api', dataDir: await mkdtemp(join(tmpdir(), 'lv-')) }; const real = globalThis.fetch; let up = true, asked = 0;
  globalThis.fetch = async () => { asked++; if (!up) throw new Error('refused'); return new Response(JSON.stringify([{ key: 'landing', off: ['signup'], modulesOff: ['raji', 'status'], look: { hidePages: ['about'] } }]), { status: 200 }); };
  try {
    _resetHidden(); const was = await hiddenPages(cfg, 5_000_000); assert.deepEqual([...was].sort(), ['about', 'features/raji', 'signup', 'status']);
    _resetHidden(); up = false; assert.deepEqual(await hiddenPages(cfg, 6_000_000), was);      // a restart, and no API: the glow and hush pages stay open
    const n = asked; await hiddenPages(cfg, 6_003_000); assert.equal(asked, n); await hiddenPages(cfg, 6_006_000); assert.equal(asked, n + 1);      // asked again after 5 seconds
    await writeFile(join(cfg.dataDir, 'last-switches.json'), '{"staff":["privacy",7],"off":["nothing"],"gone":["constructor","ads"]}'); _resetHidden();
    assert.deepEqual(await hiddenPages(cfg, 7_000_000), ['advertisers']);      // names we don't know are left out
    await writeFile(join(cfg.dataDir, 'last-switches.json'), 'broken'); _resetHidden(); assert.ok((await hiddenPages(cfg, 8_000_000)).includes('features/glow'));      // nothing usable: closed until the first answer, as before
    up = true; await hiddenPages(cfg, 9_000_000); assert.deepEqual(JSON.parse(await readFile(join(cfg.dataDir, 'last-switches.json'), 'utf8')), { staff: ['about'], off: ['signup'], gone: ['raji', 'status'] });
  } finally { globalThis.fetch = real; _resetHidden(); }
});

test('the new look: the first page says it is coming, only while it is on and Glow and Hush are open', async () => {
  const { createApp } = await import('../../server/index.mjs'); const { mkdtemp, mkdir, writeFile } = await import('node:fs/promises'); const { tmpdir } = await import('node:os'); const { join } = await import('node:path');
  const dist = await mkdtemp(join(tmpdir(), 'ring-')); await mkdir(join(dist, 'features')); for (const f of ['index.html', 'features/index.html']) await writeFile(join(dist, f), '<!doctype html><html lang="en"><head></head><body>x</body></html>');
  const real = globalThis.fetch;
  for (const [answer, want] of [[{ ring: true }, true], [{}, false], [{ ring: 'yes' }, false], [{ ring: true, modulesOff: ['hush'] }, false]]) {
    _resetHidden(); globalThis.fetch = async (u, o) => (String(u).startsWith('http://api') ? new Response(JSON.stringify([{ key: 'landing', ...answer }]), { status: 200 }) : real(u, o));
    const srv = createApp({ apiOrigin: 'http://api', dist, dataDir: dist, allowed: [] }); await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = `http://127.0.0.1:${srv.address().port}`;
    try { assert.equal((await (await fetch(base + '/')).text()).includes('data-ring="soon"'), want); assert.ok(!(await (await fetch(base + '/features')).text()).includes('data-ring')); }
    finally { srv.close(); globalThis.fetch = real; _resetHidden(); }
  }
});

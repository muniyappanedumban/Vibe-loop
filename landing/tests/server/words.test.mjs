// S9.41, S9.43, S9.46 (26 Dec): what staff wrote in the admin stands in the page the server sends, for readers that run no script (AI assistants, link previews).
import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { builtQuestions, dressed, HOME_PARTS, llmsWith, sitemapAsked, wordsOf } from '../../server/words.mjs';

const ld = (...qs) => `<script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', '@type': 'FAQPage', mainEntity: qs.map(([id, q, a]) => ({ '@type': 'Question', '@id': `#q-${id}`, name: q, acceptedAnswer: { '@type': 'Answer', text: a } })) })}</script>`;
const Q = [['what', 'What is LoopVib?', 'A social app.'], ['ride', 'How do I book a ride?', 'With NXA Ride.'], ['words', 'What words?', 'Plain ones.']];
const PAGE = `<!doctype html><html lang="en-IN"><head><title>Built title</title><meta name="description" content="Built words" /><meta name="robots" content="index,follow" />`
  + `<meta property="og:title" content="Built title" /><meta property="og:description" content="Built words" /><meta name="twitter:title" content="Built title" /><meta name="twitter:description" content="Built words" />`
  + `<script type="application/ld+json">{"@type":"WebSite","name":"LoopVib"}</script>${ld(...Q)}</head><body><div id="root">built</div></body></html>`;

test('nothing set: the page, the map and the text for assistants stay exactly as built', () => {
  for (const nothing of [null, undefined, {}, 'x', [], { pages: 5, questions: 'x', faqWords: [], hideFaq: {}, homeHide: 'travel' }]) {
    const w = wordsOf(nothing); assert.equal(dressed(PAGE, '/', w), PAGE); assert.equal(dressed(PAGE, '/help', w), PAGE); assert.equal(sitemapAsked('<urlset></urlset>', w), '<urlset></urlset>'); assert.equal(llmsWith('text', builtQuestions(PAGE), w), 'text');
  }
});

test('title and description: the home page has its own, every other page by its address, and marks in the words stay words', () => {
  const w = wordsOf({ title: 'Home $& "loop" <b>', description: 'Two sides', pages: { '/features/hush': { title: 'Hush', description: '' }, '/../etc': { title: 'x' }, '/help': { title: '', description: '', hide: true } } });
  const home = dressed(PAGE, '/', w), hush = dressed(PAGE, '/features/hush', w), help = dressed(PAGE, '/help', w);
  for (const tag of ['<title>Home $&amp; &quot;loop&quot; &lt;b&gt;</title>', 'og:title" content="Home $&amp; &quot;loop&quot; &lt;b&gt;"', 'twitter:title" content="Home', 'name="description" content="Two sides"', 'og:description" content="Two sides"', 'content="index,follow"']) assert.ok(home.includes(tag), tag);
  assert.ok(hush.includes('<title>Hush</title>') && hush.includes('name="description" content="Built words"'), 'an empty field keeps the built words');
  assert.ok(help.includes('<title>Built title</title>') && help.includes('name="robots" content="noindex,follow"')); assert.equal(dressed(PAGE, '/about', w), PAGE);
  assert.deepEqual(Object.keys(w.pages), ['/features/hush', '/help']); assert.ok(dressed(PAGE, '/about', wordsOf({ hideFromSearch: true })).includes('noindex,follow'));
});

test('questions: staff\'s words, hidden ones left out, own ones behind; the home page never gets the help page\'s', () => {
  const w = wordsOf({ hideFaq: ['ride'], faqWords: { what: { q: '', a: 'One app, </script> two sides.' } }, questions: [{ q: 'Is it free?', a: 'Yes.', page: 'home' }, { q: 'Where is my bill?', a: 'In Hush.', page: 'help' }, { q: 'WHAT WORDS?', a: 'Ours.', page: 'home' }, { q: 'No answer', a: '' }] });
  const home = dressed(PAGE, '/', w), help = dressed(PAGE, '/help', w);
  assert.deepEqual(builtQuestions(home).map(x => [x.id, x.q, x.a]), [['what', 'What is LoopVib?', 'One app, </script> two sides.'], ['', 'Is it free?', 'Yes.'], ['', 'WHAT WORDS?', 'Ours.']]);
  assert.deepEqual(builtQuestions(help).map(x => x.q), ['What is LoopVib?', 'Is it free?', 'Where is my bill?', 'WHAT WORDS?']);
  assert.equal(home.split('</script>').length, PAGE.split('</script>').length, 'an answer can never end the script it stands in');
  assert.ok(home.includes('<style id="first-look">.faq>[data-q="ride"]{display:none}</style></head>') && home.includes('{"@type":"WebSite","name":"LoopVib"}'));
  const txt = `# Full\n\n## Frequently asked questions${Q.map(([, q, a]) => `\n\nQ: ${q}\nA: ${a}`).join('')}\n\n## All pages\n`;
  assert.equal(llmsWith(txt, builtQuestions(PAGE), w), '# Full\n\n## Frequently asked questions\n\nQ: Is it free?\nA: Yes.\n\nQ: Where is my bill?\nA: In Hush.\n\nQ: WHAT WORDS?\nA: Ours.\n\nQ: What is LoopVib?\nA: One app, </script> two sides.\n\nQ: What words?\nA: Plain ones.\n\n## All pages\n');
});

test('a hidden part of the home page is not drawn from the first paint, only there, and each part has its section in the page', async () => {
  const w = wordsOf({ homeHide: ['travel', 'join', 'offers', 'hero', 7] }); assert.deepEqual(w.homeHide, ['travel', 'join', 'offers']);
  assert.ok(dressed(PAGE, '/', w).includes('<style id="first-look">[aria-labelledby="hero-title"]~[aria-labelledby="travel-title"],[aria-labelledby="hero-title"]~[aria-labelledby="cta-title"]{display:none}</style>')); assert.equal(dressed(PAGE, '/help', w), PAGE);
  const at = f => readFile(new URL('../../' + f, import.meta.url), 'utf8'); const all = (await Promise.all(['src/pages/Home.tsx', 'src/components/ui.tsx', 'src/components/LearnRouteSection.tsx'].map(at))).join('\n');
  for (const id of Object.values(HOME_PARTS).filter(Boolean)) assert.ok(all.includes(`aria-labelledby="${id}"`), id);
  assert.ok((await at('src/lib/siteLook.ts')).includes(`HOME_PARTS = [${Object.keys(HOME_PARTS).map(k => `'${k}'`).join(', ')}]`), 'the server and the page know the same parts');
});

test('the site map: a page staff left out of search goes, the pages under it stay; a whole website left out has none', () => {
  const xml = '<urlset>\n  <url><loc>https://x.in/</loc></url>\n  <url><loc>https://x.in/features</loc></url>\n  <url><loc>https://x.in/features/hush</loc></url>\n</urlset>\n';
  assert.equal(sitemapAsked(xml, wordsOf({ pages: { '/features': { hide: true } } })), '<urlset>\n  <url><loc>https://x.in/</loc></url>\n  <url><loc>https://x.in/features/hush</loc></url>\n</urlset>\n');
  assert.equal(sitemapAsked(xml, wordsOf({ hideFromSearch: true })), '<urlset>\n</urlset>\n');
});

test('through the server: the words come with the page, hold while the API is away, and go when staff empty them', async () => {
  const { createApp, _resetHidden } = await import('../../server/index.mjs'); const dist = await mkdtemp(join(tmpdir(), 'lv-')); await mkdir(join(dist, 'help'));
  for (const f of ['index.html', 'help/index.html', '404.html']) await writeFile(join(dist, f), PAGE);
  await writeFile(join(dist, 'llms-full.txt'), `## Frequently asked questions${Q.map(([, q, a]) => `\n\nQ: ${q}\nA: ${a}`).join('')}\n`);
  let look = { title: 'Staff title', hideFaq: ['ride'] }, up = true; const real = globalThis.fetch;
  const srv = createApp({ apiOrigin: 'http://api', dist, dataDir: dist, allowed: [] }); await new Promise(r => srv.listen(0, '127.0.0.1', r)); const base = `http://127.0.0.1:${srv.address().port}`;
  globalThis.fetch = (u, o) => !String(u).startsWith('http://api') ? real(u, o) : up ? Promise.resolve(new Response(JSON.stringify([{ key: 'landing', look }]), { status: 200 })) : Promise.reject(new Error('down'));
  const get = async (p, headers = {}) => { const r = await real(base + p, { headers }); return [r.status, await r.text(), r.headers.get('etag')]; };
  try {
    _resetHidden(); const [, home, tag] = await get('/'); assert.ok(home.includes('<title>Staff title</title>') && !home.includes('book a ride')); assert.ok(!(await get('/llms-full.txt'))[1].includes('book a ride'));
    assert.equal((await get('/', { 'if-none-match': tag }))[0], 304); assert.ok((await get('/help'))[1].includes('<title>Built title</title>'));
    up = false; _resetHidden(); assert.ok((await get('/'))[1].includes('<title>Staff title</title>'), 'a restart while the API is away keeps the last words');
    up = true; look = {}; _resetHidden(); const [, again, other] = await get('/'); assert.ok(again.includes('<title>Built title</title>') && again.includes('book a ride')); assert.notEqual(other, tag);
  } finally { srv.close(); globalThis.fetch = real; _resetHidden(); }
});

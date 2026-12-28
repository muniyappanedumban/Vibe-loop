// S9.41, S9.43, S9.46 (26 Dec): the public website's home page, questions and search words in the admin (Websites).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { asSeen, HOME_PARTS, inOrder, NEW_LOOK_ORDER, linkProblem, linksReady, moved, siteProblem, type OwnQuestion } from '../src/siteParts.ts';
import { siteBuilt } from '../scripts/site-built.mjs';

const read = (p: string) => readFileSync(new URL('../../' + p, import.meta.url), 'utf8'); const KEYS = HOME_PARTS.map(p => p[0]);
const q = (x: Partial<OwnQuestion>): OwnQuestion => ({ q: 'Is it free?', a: 'Yes.', link: '', linkText: '', page: 'home', ...x });

test('the grey words are the website\'s own (npm run site:built writes them)', async () => {
  assert.deepEqual(JSON.parse(read('admin/src/siteBuilt.json')), JSON.parse(JSON.stringify(await siteBuilt())), 'landing/src changed: run npm run site:built in admin/');
});

test('admin, website and server know the same parts and the same texts', () => {
  const server = read('backend/app/site_look.py'), list = `(${KEYS.map(k => `"${k}"`).join(', ')})`;
  assert.ok(server.includes(`HOME_PARTS = ${list}`) && server.includes(`HomePart = Literal[${list.slice(1, -1)}]`), 'site_look.py'); assert.ok(read('landing/src/lib/siteLook.ts').includes(`HOME_PARTS = [${KEYS.map(k => `'${k}'`).join(', ')}]`), 'siteLook.ts');
  const keys = (text: string, a: string, b: string) => [...text.slice(text.indexOf(a), text.indexOf(b)).matchAll(/["']((?:home|features|company)\.\w+)["']/g)].map(m => m[1]).sort(); const here = read('admin/src/pages/SiteLook.tsx');
  assert.deepEqual(keys(here, 'const TEXTS', '/** The parts the landing'), keys(server, 'COPY_KEYS = (', 'BRAND_KEYS'));
  assert.deepEqual(keys(server, 'COPY_KEYS = (', 'BRAND_KEYS'), Object.keys(JSON.parse(read('admin/src/siteBuilt.json')).texts).sort());
});

test('a part moves one place; the built order is saved as nothing; a part newer than the order stands behind the part it was built behind', () => {
  assert.deepEqual(inOrder(undefined), KEYS); assert.deepEqual(inOrder(['nothing']), KEYS);
  const up = moved([], 'faq', -1); assert.equal(up.indexOf('faq'), KEYS.indexOf('faq') - 1); assert.equal(up.length, KEYS.length); assert.deepEqual(moved(up, 'faq', 1), []);
  assert.deepEqual(moved([], 'inside', -1), []); assert.deepEqual(moved([], 'join', 1), []); assert.deepEqual(moved([], 'nothing', 1), []);
  assert.deepEqual(inOrder(['faq', ...KEYS.filter(k => k !== 'faq' && k !== 'travel')]).slice(0, 7), ['faq', 'inside', 'main', 'who', 'safety', 'travel', 'ads']);
});

test('what must be put right is said in one sentence before saving', () => {
  assert.equal(siteProblem({}), null); assert.equal(siteProblem({ questions: [q({}), q({ page: 'help' }), q({ q: 'Where?', link: '/help' }), q({ q: 'More?', link: 'https://example.in/a' })] }), null);
  assert.match(siteProblem({ questions: [q({}), q({ q: 'And this?', a: ' ' })] })!, /question 2 needs/); assert.match(siteProblem({ questions: [q({}), q({ q: ' is it FREE? ' })] })!, /there twice/);
  for (const bad of ['help', 'http://x.in', '//x.in', '/\\x.in', 'javascript:alert(1)']) assert.match(siteProblem({ questions: [q({ link: bad })] })!, /starts with \//, bad);
});

test('a long title ends at a whole word', () => {
  assert.equal(asSeen('Short', 60), 'Short'); assert.equal(asSeen('One two three four', 10), 'One two …');
});

test('the Websites page saves with one press: no "Why?" for an ordinary setting (owner, 17 Dec)', () => {
  const s = read('admin/src/pages/SiteLook.tsx'); assert.ok(!/Reason </.test(s) && s.includes('await noted(')); for (const part of ['<HomeParts', '<SiteQuestions', '<PagesInSearch']) assert.ok(s.includes(part), part);
});

test('an extra link nobody filled in is not saved; a half one is said before saving', () => {
  const ok = { text: 'Help', link: '/help' }, none = { text: ' ', link: '' }; assert.deepEqual(linksReady([ok, none]), [ok]); assert.equal(linkProblem([ok, none]), null);
  assert.match(linkProblem([{ text: 'Help', link: '' }])!, /needs both/); assert.match(linkProblem([{ text: 'Bad', link: 'http://x.in' }])!, /starts with \//);
});

test('the order of the new look holds every part once and comes only from its button', () => {
  assert.deepEqual([...NEW_LOOK_ORDER].sort(), [...KEYS].sort()); assert.deepEqual(inOrder(NEW_LOOK_ORDER), NEW_LOOK_ORDER); assert.deepEqual(inOrder(undefined), KEYS);
  assert.match(read('admin/src/pages/SiteParts.tsx'), /onClick=\{\(\) => up\(\{ homeOrder: \[\.\.\.NEW_LOOK_ORDER\] \}\)\}/);
});

test('drafts in other languages stay in the admin: known texts only, short enough, and nothing of the website or the server reads them', () => {
  const d = JSON.parse(read('admin/src/siteDrafts.json')) as Record<string, Record<string, string>>, texts = Object.keys(JSON.parse(read('admin/src/siteBuilt.json')).texts); assert.deepEqual(Object.keys(d), ['hi', 'ta', 'te']);
  const look = read('admin/src/pages/SiteLook.tsx'); const nav = [...look.matchAll(/\['(nav\.\w+)', '/g)].map(m => m[1]);      // 27 Dec: the menu and footer words (NAV_WORDS) have drafts too, 80 characters like the Ads Manager's
  assert.equal(nav.length, 48);
  for (const [c, words] of Object.entries(d)) for (const [k, v] of Object.entries(words)) { assert.ok(texts.includes(k) || k.startsWith('web.') || nav.includes(k), `${c}:${k}`); assert.ok(v.trim() && v.length <= (k.startsWith('web.') || k.startsWith('nav.') ? 80 : 600) && !/[<>|]/.test(v), `${c}:${k}`); }
  assert.deepEqual(texts.filter(k => !d.ta[k]), ['home.langLead', 'home.langTitle']);      // they say that the app is in English
  assert.deepEqual(nav.filter(k => !d.ta[k] || !d.hi[k] || !d.te[k]), []);      // every menu word has its three drafts
  assert.match(look, /Drafts, not read yet/); assert.equal(look.split("'../siteDrafts.json'").length, 2);
  for (const f of ['landing/src/lib/siteLook.ts', 'landing/server/index.mjs', 'backend/app/site_look.py']) assert.ok(!read(f).includes('siteDrafts'), f);
});

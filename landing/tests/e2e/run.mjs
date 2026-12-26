// End-to-end journeys against the BUILT site (npm run build && npm run preview). Usage: node tests/e2e/run.mjs [baseUrl] [words: only the checks with these words in their name]
// Prints PASS/FAIL per check and writes evidence/e2e-report.json. Exit code 1 if anything failed.
import { chromium, firefox, webkit } from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import { writeFileSync, mkdirSync } from 'node:fs';
import { ROUTES } from '../../scripts/routes.mjs';

const base = (process.argv[2] || 'http://localhost:5289').replace(/\/$/, '');
const ONLY = process.argv[3] ?? '';
const results = [];
const check = async (name, fn) => {
  if (!name.includes(ONLY)) return;
  try { const note = await fn(); results.push({ name, status: 'passed', note: note || '' }); console.log('PASS', name, note ? `— ${note}` : ''); }
  catch (e) { results.push({ name, status: 'failed', note: e.message.split('\n')[0] }); console.log('FAIL', name, '—', e.message.split('\n')[0]); }
};
const assert = (c, m) => { if (!c) throw new Error(m); };

const browser = await ({ firefox, webkit }[process.env.BROWSER] ?? chromium).launch(process.env.CHROME ? { channel: process.env.CHROME } : {});      // CHROME=chrome uses the installed Chrome; BROWSER=firefox or webkit (Safari, iPhone)
const desktop = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, ...(process.env.BROWSER === 'firefox' ? {} : { isMobile: true }) });
const consoleErrors = [];
// Safari's engine writes this about our own address when a page is left while it still reads: not a fault. A request to another site is still one.
const leftEarly = t => process.env.BROWSER === 'webkit' && /Fetch API cannot load/.test(t) && t.includes(new URL(base).host + '/') && t.includes('due to access control checks');
for (const ctx of [desktop, mobile]) ctx.on('page', p => { p.on('console', m => m.type() === 'error' && !leftEarly(m.text()) && consoleErrors.push(`${m.location()?.url || p.url()}: ${m.text()}`)); p.on('pageerror', e => leftEarly(String(e)) || consoleErrors.push(`${p.url()}: ${e}`)); });
const page = await desktop.newPage();

await check('J1 home explains LoopVib and where it is made', async () => {
  await page.goto(base + '/');
  assert(await page.locator('.hero').innerText().then(t => t.includes('LoopVib puts both sides')), 'hero does not explain LoopVib');
  assert(await page.locator('.pill').getByText('Made in India · Crafted in Dharmapuri').isVisible(), 'made-in line missing');
  assert(await page.locator('footer').getByText(/© \d{4} LoopVib\./).isVisible(), 'footer brand line missing');
});

await check('J2 feature pages open and navigate back', async () => {
  await page.goto(base + '/features');
  await page.locator('a.card[href="/features/hush"]').first().click();
  await page.waitForURL('**/features/hush');
  await page.waitForFunction(() => document.title.startsWith('Hush'));
  await page.goBack(); await page.waitForURL('**/features');
  await page.getByRole('navigation', { name: 'Breadcrumb' }).getByRole('link', { name: 'Home' }).click();
  await page.waitForURL(base + '/');
});

await check('J3 creators page reaches creator signup', async () => {
  await page.goto(base + '/creators');
  await page.getByRole('link', { name: 'Join as a creator' }).first().click();
  await page.waitForURL('**/signup?role=creator');
  await page.getByText('Creator sign-up').waitFor({ timeout: 5000 });
});

await check('J4 business page reaches business contact route', async () => {
  await page.goto(base + '/business');
  await page.getByRole('link', { name: 'Talk to our team' }).click();
  await page.waitForURL('**/contact?topic=business');
  await page.waitForFunction(() => document.querySelector('#c-topic')?.value === 'business', null, { timeout: 5000 });
});

await check('J5 advertiser page never leads into Admin', async () => {
  await page.goto(base + '/advertisers');
  const hrefs = await page.locator('a').evaluateAll(as => as.map(a => a.getAttribute('href')));
  assert(!hrefs.some(h => /admin/i.test(h || '')), 'admin link found');
  await page.getByRole('link', { name: 'Talk to our ads team' }).click();
  await page.waitForURL('**/contact?topic=advertising');
});

await check('J6 safety page opens with controls and helplines', async () => {
  await page.goto(base + '/');
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Safety' }).click();
  await page.waitForURL('**/safety');
  await page.getByRole('heading', { name: "If you're in danger" }).waitFor();
  assert(await page.locator('a[href="tel:112"]').count() > 0, 'helpline missing');
  assert(await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Safety' }).getAttribute('aria-current') === 'page', 'active nav state missing');
});

await check('J7 contact form: validation, then real submission to /api/contact with truthful success', async () => {
  await page.goto(base + '/contact');
  await page.getByRole('button', { name: 'Send message' }).click();
  assert(await page.getByText('Enter your name.').isVisible(), 'no validation error');
  await page.getByLabel('Your name').fill('E2E Test');
  await page.getByLabel('Email', { exact: true }).fill('e2e@example.com');
  await page.getByLabel("What's it about?").selectOption('support');
  await page.getByLabel('Message').fill('Automated test message — please ignore.');
  const [resp] = await Promise.all([page.waitForResponse(r => r.url().endsWith('/api/contact')), page.getByRole('button', { name: 'Send message' }).click()]);
  assert(resp.status() === 201, 'API returned ' + resp.status());
  await page.getByText('Message sent.').waitFor();
  return 'POST /api/contact → 201, success shown only after the server confirmed';
});

await check('J8 login/signup point to the app (no API configured in this build)', async () => {
  for (const p of ['/login', '/signup']) {
    await page.goto(base + p);
    assert(await page.getByText(/in the LoopVib app|from the LoopVib app/).first().isVisible(), p + ' missing state');
    assert(!(await page.locator('input[type=password]').count()), p + ' shows password field without API');
    assert(await page.locator('meta[name=robots]').getAttribute('content') === 'noindex,follow', p + ' indexable');
  }
});

await check('J9 mobile menu opens/closes by touch and keyboard', async () => {
  const m = await mobile.newPage();
  await m.goto(base + '/');
  await m.getByRole('button', { name: 'Open menu' }).tap();
  const dlg = m.getByRole('dialog', { name: 'Site menu' });
  await dlg.waitFor();
  await m.getByRole('button', { name: 'Close menu' }).tap();
  assert(!(await dlg.count()), 'menu did not close on tap');
  await m.getByRole('button', { name: 'Open menu' }).focus();
  await m.keyboard.press('Enter'); await dlg.waitFor();
  await m.keyboard.press('Escape');
  assert(!(await dlg.count()), 'menu did not close on Escape');
  assert(await m.evaluate(() => document.activeElement?.getAttribute('aria-label')) === 'Open menu', 'focus not returned');
  await m.getByRole('button', { name: 'Open menu' }).tap();
  await dlg.getByRole('link', { name: /Creators/ }).tap();
  await m.waitForURL('**/creators');
  assert(!(await dlg.count()), 'menu stayed open after navigation');
  await m.close();
});

await check('J10 every route works on direct load + refresh, with its own title', async () => {
  const titles = new Set();
  for (const r of ROUTES) {
    const res = await page.goto(base + r.path);
    assert([200, 304].includes(res.status()), `${r.path} → ${res.status()}`);      // 304: Firefox asks whether its copy is still right
    await page.reload();
    const t = await page.title(); assert(t === r.title, `${r.path} title "${t}"`); titles.add(t);
  }
  const nf = await page.goto(base + '/definitely-missing');
  assert(nf.status() === 404, 'missing route not 404');
  return `${ROUTES.length} routes, ${titles.size} unique titles, unknown URL → 404`;
});

await check('Keyboard: skip link and visible focus', async () => {
  let first = '';      // Safari on a Mac goes to links with Option and Tab
  for (const keys of ['Tab', 'Alt+Tab']) { await page.goto(base + '/'); await page.keyboard.press(keys); first = await page.evaluate(() => document.activeElement?.textContent); if (first === 'Skip to content') break; }
  assert(first === 'Skip to content', 'skip link not first');
  const shadow = await page.evaluate(() => getComputedStyle(document.activeElement).boxShadow);
  assert(shadow && shadow !== 'none', 'no focus ring');
  await page.keyboard.press('Enter');
  assert(await page.evaluate(() => location.hash) === '#main', 'skip link did not move to main');
});

await check('Every #anchor link points at an element that exists', async () => {
  const anchors = new Set();
  for (const r of ROUTES) {
    await page.goto(base + r.path);
    for (const h of await page.locator('a[href*="#"]').evaluateAll(as => as.map(a => a.getAttribute('href')))) anchors.add(h.startsWith('#') ? r.path + h : h);
  }
  const bad = [];
  for (const h of anchors) {
    const [path, id] = h.split('#'); if (!id || /^https?:/.test(path)) continue;
    await page.goto(base + (path || '/'));
    if (!(await page.locator(`[id="${id}"]`).count())) bad.push(h);
  }
  assert(!bad.length, bad.join(', '));
  return `${anchors.size} anchor links checked`;
});

await check('No broken internal links', async () => {
  const seen = new Set(); const bad = [];
  for (const r of ROUTES) {
    await page.goto(base + r.path);
    for (const h of await page.locator('a[href^="/"]').evaluateAll(as => as.map(a => a.getAttribute('href')))) seen.add(h.split('#')[0]);
  }
  for (const h of seen) { const res = await page.request.get(base + h); if (res.status() !== 200) bad.push(`${h} ${res.status()}`); }
  assert(!bad.length, bad.join(', '));
  return `${seen.size} unique internal links checked`;
});

await check('Accessibility: axe WCAG 2.2 AA on every route (light + dark)', async () => {
  const issues = [], left = ['light', 'dark'].flatMap(theme => ROUTES.map(r => [theme, r.path]));
  await Promise.all(Array.from({ length: 4 }, async () => {      // four pages side by side: 200 scans take a quarter of the time
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }); const p = await ctx.newPage(); let now = '';
    for (let next; (next = left.shift());) {
      const [theme, path] = next;
      if (theme !== now) { await p.goto(base + '/'); await p.evaluate(t => localStorage.setItem('vl-theme', t), theme); now = theme; }
      await p.goto(base + path);
      const res = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      for (const v of res.violations) issues.push(`${theme} ${path}: ${v.id} (${v.nodes.length}) ${v.nodes[0]?.target}`);
    }
    await ctx.close();
  }));
  assert(!issues.length, issues.slice(0, 8).join(' | ') + (issues.length > 8 ? ` … +${issues.length - 8}` : ''));
  return `${ROUTES.length * 2} page scans, 0 violations`;
});

await check('SEO: unique descriptions, robots.txt blocks crawling without a verified domain', async () => {
  const descs = new Set();
  for (const r of ROUTES) { await page.goto(base + r.path); descs.add(await page.locator('meta[name=description]').getAttribute('content')); }
  assert(descs.size === ROUTES.length, `only ${descs.size} unique descriptions`);
  const robots = await (await page.request.get(base + '/robots.txt')).text();
  assert(/Disallow: \//.test(robots), 'robots.txt does not block');
  return 'robots.txt: ' + robots.split('\n')[0];
});

await check('R100 English only: every built page is lang en-IN, links no other-language version, shows no other script', async () => {
  for (const r of ROUTES) {
    const html = await (await page.request.get(base + r.path)).text();
    assert(/<html lang="en-IN"/.test(html), `${r.path}: html lang is not en-IN`);
    const alts = [...html.matchAll(/hreflang="([^"]+)"/g)].map(m => m[1]).filter(h => h !== 'en-IN' && h !== 'x-default');
    assert(!alts.length, `${r.path}: hreflang ${alts.join(', ')}`);
    assert(!/[\u0900-\u0DFF\u0600-\u06FF]/.test(html.split(/<script/i).map((part, i) => (i ? part.slice(Math.max(part.search(/<\/script/i), 0)) : part)).join('')), `${r.path}: text in an Indic or Urdu script`);
  }
  return `${ROUTES.length} routes`;
});

await check('No-JS: prerendered HTML contains real page content', async () => {
  const ctx = await browser.newContext({ javaScriptEnabled: false });
  const p = await ctx.newPage(); await p.goto(base + '/features/hoods');
  assert(await p.getByRole('heading', { level: 1 }).innerText() === 'Your crowd, with house rules.', 'no SSR content');
  await ctx.close();
});

await check('Scroll-reveal: with motion on, every revealed element ends fully visible', async () => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage(); const hidden = [];
  for (const r of ['/', '/about', '/creators', '/products/nxa-ride', '/safety']) {
    await p.goto(base + r); await p.locator('.reveal').first().waitFor({ state: 'attached', timeout: 8000 }).catch(() => {});
    const tagged = await p.locator('.reveal').count();
    await p.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 300) { window.scrollTo(0, y); await new Promise(d => requestAnimationFrame(() => requestAnimationFrame(d))); await new Promise(res => setTimeout(res, 40)); } });
    await p.waitForTimeout(900);
    const left = await p.locator('.reveal:not(.is-in)').count();
    if (!tagged || left) hidden.push(`${r}: tagged ${tagged}, still hidden ${left}`);
  }
  await ctx.close();
  assert(!hidden.length, hidden.join(' | '));
});

await check('Numbered steps stay inside the text column on a phone (/delete-account)', async () => {
  const m = await mobile.newPage(); await m.goto(base + '/delete-account');
  const r = await m.evaluate(() => { const ol = document.querySelector('.prose ol'); const p = document.querySelector('.prose p'); if (!ol || !p) return null;
    const li = ol.querySelector('li'); const box = li.getBoundingClientRect(); const cs = getComputedStyle(ol);
    return { liLeft: box.left, textLeft: p.getBoundingClientRect().left, pad: parseFloat(cs.paddingLeft) }; });
  assert(r, 'no numbered list on /delete-account');
  assert(r.pad > 0 && r.liLeft >= r.textLeft, `list item starts at ${r.liLeft}px, text at ${r.textLeft}px (padding ${r.pad}px): the numbers hang outside the column`);
  await m.close(); return `li ${r.liLeft}px ≥ text ${r.textLeft}px`;
});

await check('Partner apps are only shown: ordering and paying happen in the partner app (owner ask #81)', async () => {
  await page.goto(base + '/products/nxa-ride');
  const t = await page.locator('main').innerText();
  assert(/LoopVib only shows it here: you book and pay inside NXA Ride, with its own account/.test(t), 'the product page does not say where ordering and paying happen');
  assert(!(await page.locator('main form, main [data-checkout]').count()), 'a product page has a form or checkout of its own');
});

await check('No console errors in tested flows', async () => {
  const real = consoleErrors.filter(e => !e.includes('/definitely-missing'));
  assert(!real.length, real.slice(0, 5).join(' | '));
});

await browser.close();
mkdirSync('evidence', { recursive: true });
writeFileSync('evidence/e2e-report.json', JSON.stringify({ base, ranAt: new Date().toISOString(), results }, null, 2));
const failed = results.filter(r => r.status === 'failed').length;
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);

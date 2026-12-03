// R114 ports (from e8454ee5f): Excel / PDF downloads, the framing guide + caption check, and the Looks picker behind 'adworks.looks'.
// API stubbed in the browser. axe (WCAG 2.2 AA) on the new states and on non-default looks in light and dark.
// Usage: node web/test/r114.e2e.mjs http://127.0.0.1:5393/ads [screenshot dir]
import { chromium } from 'playwright'; import AxeBuilder from '@axe-core/playwright';
const base = (process.argv[2] || 'http://127.0.0.1:5180/ads').replace(/\/$/, ''); const shots = process.argv[3]; let fail = 0, scans = 0, viol = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
const now = Date.parse('2026-12-02T09:00:00+05:30');
const camp = { id: 'c0', name: 'Campaign <0> & "co"', type: 'post', objective: 'reach', status: 'active', pricing: 'cpm', budget: 200000, spent: 64000, remaining: 136000, impressions: 22800, reach: 12000, clicks: 412, ctr: 0.018, startAt: now, endAt: now + 864e6, targeting: { countries: ['IN'], interests: ['food'] }, placements: ['feed'], at: now, refunded: 0, metricsNote: '', creative: {}, byDay: [{ day: '2026-12-01', impressions: 10, clicks: 1, spend: 12345 }], byPlacement: [], reviewNote: null };
const acc = { id: 'a', businessName: 'Demo', status: 'verified', wallet: 250000, at: 0, policy: { minBudget: 100, minTopup: 100, cpmRate: 1, placements: ['feed'] } };
const b = await chromium.launch();
async function page(scheme, { looks = true, look = null } = {}) {
  const ctx = await b.newContext({ colorScheme: scheme, viewport: { width: 1280, height: 900 }, acceptDownloads: true }); const p = await ctx.newPage(); const posts = [];
  p.on('pageerror', e => { console.log('PAGEERR', String(e).slice(0, 160)); fail++; });
  await p.addInitScript(([l]) => { if (!location.protocol.startsWith('http')) return; sessionStorage.setItem('vibeloop.adworks.token', 'demo-token'); if (l) localStorage.setItem('adworks.look', l); }, [look]);
  await p.route(/:8787\//, async r => { const u = new URL(r.request().url()), path = u.pathname; const j = (x, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(x) });
    if (r.request().method() === 'POST') posts.push([path, r.request().postData()]);
    if (path === '/app-config') return j({ features: looks ? { 'adworks.looks': true } : {} });
    if (path === '/me') return j({ handle: '@d', name: 'D' });
    if (path === '/business/account') return j(acc);
    if (path === '/business/campaigns') return j([camp]);
    if (path === '/business/campaigns/c0/report') return j(camp);
    if (path === '/business/leads') return j({ leads: [{ id: 'l1', campaignId: 'c0', creativeId: 'cr1', fields: { name: '=HYPERLINK("x")', phone: '+919876543210' }, at: now }], retentionDays: 90 });
    if (path === '/media') return j({ id: 'm1', url: '/media/m1.png', kind: 'image' });
    if (path === '/me/sessions') return j({ items: [] });
    return j([]); });
  return { p, ctx, posts };
}
const axe = async (p, what) => { scans++; const r = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze(); viol += r.violations.length;
  if (r.violations.length) console.log('AXE', what, r.violations.map(v => `${v.id}: ${v.nodes.slice(0, 2).map(n => n.target.join(' ')).join(', ')}`).join(' | ')); };
const go = async (p, route) => { await p.goto('about:blank'); await p.goto(base + '/#' + route, { waitUntil: 'networkidle' }); await p.waitForTimeout(250); };

// 1. Excel + PDF beside the CSV exports
{ const { p, ctx } = await page('light'); await go(p, '/campaigns/c0');
  for (const n of ['Export CSV', 'Excel', 'PDF']) ok(await p.getByRole('button', { name: n, exact: true }).count() === 1, `campaign daily: "${n}" button`);
  const [dl] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Excel', exact: true }).click()]);
  const buf = await (await import('node:fs')).promises.readFile(await dl.path()); ok(dl.suggestedFilename() === 'campaign-c0-daily.xlsx' && buf[0] === 0x50 && buf[1] === 0x4b && buf.includes('xl/worksheets/sheet1.xml'), 'Excel downloads a .xlsx ZIP');
  ok(buf.includes('<v>123.45</v>'), 'spend_inr is a number cell in the xlsx');
  const [pop] = await Promise.all([p.waitForEvent('popup'), p.getByRole('button', { name: 'PDF', exact: true }).click()]); await pop.waitForLoadState();
  const h = await pop.content(); ok(/Campaign report: Campaign &lt;0&gt; &amp; "co"/.test(h) && !/<0>/.test(h) && (await pop.locator('table th').count()) >= 4, 'PDF page: escaped title, a real table');
  if (shots) await pop.screenshot({ path: `${shots}/01-pdf-printable-campaign.png` }); await pop.close();
  if (shots) await p.screenshot({ path: `${shots}/02-campaign-daily-excel-pdf.png`, fullPage: true });
  await axe(p, 'campaign detail with exports');
  await go(p, '/leads'); for (const n of ['Export CSV', 'Excel', 'PDF']) ok(await p.getByRole('button', { name: n, exact: true }).count() === 1, `leads: "${n}" button`);
  const [dl2] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Excel', exact: true }).click()]);
  const b2 = await (await import('node:fs')).promises.readFile(await dl2.path()); ok(dl2.suggestedFilename() === 'leads.xlsx' && b2.includes("'=HYPERLINK(&quot;x&quot;)") && !b2.includes('<f>'), 'leads Excel: a formula-looking value stays text');
  if (shots) await p.screenshot({ path: `${shots}/03-leads-excel-pdf.png` }); await axe(p, 'leads'); await ctx.close(); }

// 2. framing guide (preview only) + caption check
for (const scheme of ['light', 'dark']) { const { p, ctx, posts } = await page(scheme); await go(p, '/campaigns/c0');
  await p.getByRole('button', { name: 'Add creative' }).click(); await p.waitForTimeout(150);
  ok(await p.getByRole('group', { name: /Framing guide/ }).count() === 1, `${scheme}: framing guide shown`);
  const png = await p.evaluate(() => { const c = document.createElement('canvas'); c.width = 800; c.height = 500; const g = c.getContext('2d'); const gr = g.createLinearGradient(0, 0, 800, 500); gr.addColorStop(0, '#f0a'); gr.addColorStop(1, '#0af'); g.fillStyle = gr; g.fillRect(0, 0, 800, 500); return c.toDataURL('image/png').split(',')[1]; });
  await p.locator('[data-mscreen="CreativeForm"] input[type=file]').setInputFiles({ name: 'shop.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') });
  await p.waitForSelector('.frame__box', { state: 'attached', timeout: 5000 }).catch(async () => { console.log('NO FRAME', await p.locator('[data-mscreen="CreativeForm"]').innerText()); }); await p.getByRole('radio', { name: /9:16/ }).click(); await p.waitForTimeout(300);
  const box = await p.locator('.frame__box').evaluate(e => [e.style.width, e.style.height]); ok(box[1] === '100%' && parseFloat(box[0]) < 40, `${scheme}: 9:16 frame drawn over the photo (${box})`);
  await p.locator('[data-mscreen="CreativeForm"] textarea').fill('HUGE SALE TODAY ONLY AT OUR SHOP');
  ok(await p.getByText(/Mostly capital letters/).count() === 1, `${scheme}: shouting check (server rule)`);
  if (shots) await p.locator('[data-mscreen="CreativeForm"]').screenshot({ path: `${shots}/04-framing-guide-9x16-${scheme}.png` });
  await axe(p, `${scheme} creative form with framing guide`);
  await p.locator('[data-mscreen="CreativeForm"] input[type=url]').first().fill('https://example.com'); await p.getByRole('button', { name: 'Save creative' }).click(); await p.waitForTimeout(300);
  const post = posts.find(([u]) => u === '/business/campaigns/c0/creatives'); ok(!!post && !/size|aspect|crop|9:16/i.test(post[1]), `${scheme}: creative POST carries no size field`);
  await ctx.close(); }

// 3. Looks: off by default; on only with the switch; non-default looks pass axe light + dark
{ const { p, ctx } = await page('light', { looks: false, look: '{"p":"kumkum","t":"dots"}' }); await go(p, '/settings');
  ok(await p.getByRole('heading', { name: 'Look' }).count() === 0 && !(await p.evaluate(() => document.documentElement.hasAttribute('data-look'))) && await p.locator('header .logo').count() === 0, 'switch off: no picker, no look applied, no mark (even with a stored look)');
  await ctx.close(); }
{ const { p, ctx } = await page('light'); await go(p, '/settings');
  ok(await p.getByRole('heading', { name: 'Look' }).count() === 1 && !(await p.evaluate(() => document.documentElement.hasAttribute('data-look'))), 'switch on, nothing chosen: picker shown, standard look unchanged');
  ok(await p.locator('header .logo').count() === 1 && await p.locator('header .logo').getAttribute('aria-hidden') === 'true', 'mark in the top bar, decorative');
  await p.getByRole('radio', { name: 'Neem green' }).check(); await p.getByRole('radio', { name: 'Rangoli' }).check();
  ok(await p.evaluate(() => document.documentElement.getAttribute('data-look') + '|' + localStorage.getItem('adworks.look')) === 'neem.rangoli|{"p":"neem","t":"rangoli"}', 'choosing a look applies it and stores it in this browser');
  if (shots) await p.screenshot({ path: `${shots}/05-settings-look-picker-neem-rangoli.png`, fullPage: true });
  await axe(p, 'settings with picker');
  await p.getByRole('button', { name: 'Use the standard look' }).click(); ok(!(await p.evaluate(() => document.documentElement.hasAttribute('data-look'))), 'standard look resets'); await ctx.close(); }
const LOOKS = ['peacock.dots', 'saffron.aurora', 'neem.paisley', 'kumkum.grid', 'slate.checks', 'marigold.rangoli', 'lotus.waves', 'monsoon.stripes', 'indigo.diagonal', 'vibeloop.grid'];
for (const scheme of ['light', 'dark']) for (const l of LOOKS) { const [pk, tk] = l.split('.');
  const { p, ctx } = await page(scheme, { look: JSON.stringify({ p: pk, t: tk }) });
  for (const route of ['/', '/campaigns/c0', '/settings']) { await go(p, route); ok(await p.evaluate(() => document.documentElement.getAttribute('data-look')) === l, `${scheme} ${l} ${route}: applied`); await axe(p, `${scheme} ${l} ${route}`); }
  if (shots && ['peacock.dots', 'saffron.aurora', 'kumkum.grid'].includes(l)) { await go(p, '/'); await p.screenshot({ path: `${shots}/06-look-${l}-${scheme}.png` }); }
  await ctx.close(); }
await b.close(); console.log('axe scans', scans, 'violations', viol); if (viol) fail++;
console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

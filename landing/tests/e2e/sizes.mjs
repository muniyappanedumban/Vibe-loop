// Every page at 320, 360, 768 and 1280 px: nothing sticks out sideways, no words are cut off or run out of their box, every button and link does
// something, every picture loads, and controls are big enough for a thumb. Against the BUILT site (npm run build && npm run preview).
// Usage: node tests/e2e/sizes.mjs [baseUrl] [/one/page ...]      CHROME=chrome uses the installed Chrome instead of Playwright's own.
// NEW=landingRing: these switches are on, answered here and by no server (build with VITE_API_BASE_URL=http://127.0.0.1:8822).  PART=1 PARTS=3: a third of the pages.
// WORDS=ta or ml: every line is written in Tamil or Malayalam letters, as long as a translation gets (nobody reads these words; they only test the room).
// The Ads Manager too: sizes.mjs http://127.0.0.1:5180 '/ads/#/campaigns' ...  with SESSION=vibeloop.adworks.token=<token of a local account> and ALLON=1 (every switch shown as on; it stays as it is on the server).
// READER=1: also what a screen reader needs (axe) and whether something still moves by itself although the person asked for less movement.
// BROWSER=firefox or webkit (Safari's engine, and every browser on an iPhone) opens it there; Chrome's engine is Edge and Android too.
import { chromium, firefox, webkit } from 'playwright';
import { readFileSync } from 'node:fs';
import { ROUTES } from '../../scripts/routes.mjs';

const [first, ...rest] = process.argv.slice(2);
const base = (first || 'http://localhost:5289').replace(/\/$/, '');
const paths = [...(rest.length ? rest : ROUTES.map(r => r.path)), ...(rest.length ? [] : ['/definitely-missing'])];
const WIDTHS = process.env.SIZES ? process.env.SIZES.split(',').map(Number) : [360, 320, 768, 1280];
const ON = (process.env.NEW ?? '').split(',').filter(Boolean), LETTERS = process.env.WORDS, READER = !!process.env.READER;
if (process.env.PARTS) paths.splice(0, Infinity, ...paths.filter((_, i) => i % +process.env.PARTS === +process.env.PART - 1));
const AXE = READER ? readFileSync(new URL('../../node_modules/axe-core/axe.min.js', import.meta.url), 'utf8') : '';

/** Runs inside the page: the same number of words, in letters of another script and a third longer. */
function rewrite(l) {
  const L = { ta: ['உங்களுக்கான', 'செய்திகள்', 'எல்லாம்', 'பாதுகாப்பான', 'நண்பர்களுடன்', 'அழைப்புகள்', 'ஒரே', 'இடத்தில்', 'தொடங்குங்கள்'], ml: ['നിങ്ങളുടെ', 'സന്ദേശങ്ങൾ', 'എല്ലാം', 'സുരക്ഷിതമായ', 'സുഹൃത്തുക്കളുമായി', 'വിളികൾ', 'ഒരേ', 'സ്ഥലത്ത്', 'തുടങ്ങൂ'] }[l];
  document.documentElement.lang = l; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), all = []; while (w.nextNode()) all.push(w.currentNode);
  for (const n of all) {
    const t = n.textContent.trim(); if (!/[a-z]{2}/i.test(t) || /^[A-Z0-9 .:]{1,4}$/.test(t) || /^(LoopVib|VibeMap|Dendo|Nxa Ride|RAJI|Glow|Hush|Orbit)$/.test(t) || n.parentElement.closest('script,style,svg,.brand__name,[aria-hidden="true"]')) continue;
    let o = '', i = t.length; const want = t.length * 1.3; while (o.length < want) { const q = L[i++ % L.length]; if (o && o.length + q.length > want + 5) break; o += (o ? ' ' : '') + q; } n.textContent = n.textContent.replace(t, () => o);
  }
}
/** Runs inside the page: what goes on moving although less movement was asked for. */
const moving = () => [...new Set(document.getAnimations().filter(a => a.playState === 'running' && a.effect?.getComputedTiming().activeDuration > 1000).map(a => `moves although less movement was asked: ${a.animationName ?? a.transitionProperty} on ${a.effect.target?.className || a.effect.target?.tagName}`))];
const TOGETHER = 3;

/** Runs inside the page. Returns one short line per fault. */
function look() {
  const out = new Set(); const W = document.documentElement.clientWidth; const phone = W < 500;
  const name = el => { const c = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''; const t = (el.innerText || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 32); return `${el.tagName.toLowerCase()}${c}${t ? ` "${t}"` : ''}`; };
  const over = document.documentElement.scrollWidth - W;
  if (over > 1) out.add(`page is ${over}px wider than the screen`);
  const shown = el => el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true }) && !el.closest('[aria-hidden="true"], .sr-only, .visually-hidden, .skip-link, .skip:not(:focus)');
  const cuts = el => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (/auto|scroll|hidden|clip/.test(getComputedStyle(p).overflowX)) return p; return null; };
  const clear = c => /rgba\(\d+, \d+, \d+, 0\)|transparent/.test(c);
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg') && el.tagName !== 'svg') continue;
    if (!shown(el)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if ((r.right > W + 1 || r.left < -1) && !cuts(el)) out.add(`${name(el)} sticks out of the screen (${Math.round(r.left)} to ${Math.round(r.right)} of ${W})`);
    const words = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim());
    if (words.length) {
      if (/hidden|clip/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 1) out.add(`${name(el)} words cut off at the side`);
      if (/hidden|clip/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 3) out.add(`${name(el)} words cut off at the bottom`);
      let box = el; while (box && box !== document.body) { const b = getComputedStyle(box); if (!clear(b.backgroundColor) || b.backgroundImage !== 'none' || (parseFloat(b.borderLeftWidth) && !clear(b.borderLeftColor))) break; box = box.parentElement; }
      if (box && box !== document.body && box !== document.documentElement && !/auto|scroll/.test(getComputedStyle(box).overflowX)) {
        const b = box.getBoundingClientRect(); const range = document.createRange();
        for (const n of words) { range.selectNodeContents(n); for (const t of range.getClientRects()) if (t.width > 1 && (t.right > b.right + 1.5 || t.left < b.left - 1.5)) out.add(`${name(el)} words run out of ${name(box).split(' "')[0]}`); }
      }
      if (phone && parseFloat(cs.fontSize) < 11) out.add(`${name(el)} is only ${cs.fontSize} high on a phone`);
    }
    if (el.tagName === 'IMG' && el.complete && !el.naturalWidth) out.add(`picture did not load: ${el.getAttribute('src')}`);
    if (el.matches('a, button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=tab]')) {
      const props = el[Object.keys(el).find(k => k.startsWith('__reactProps$'))] || {};
      const acts = Object.keys(props).some(k => /^on[A-Z]/.test(k)) || (el.form && /submit|reset/.test(el.type)) || el.disabled;
      if (el.tagName === 'BUTTON' && !acts) out.add(`${name(el)} does nothing when pressed`);
      if (el.tagName === 'A' && !(el.getAttribute('href') || '').replace(/^#$/, '')) out.add(`${name(el)} is a link to nowhere`);
      if (!(el.innerText || '').trim() && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby') && !el.labels?.length && !el.querySelector('img[alt]:not([alt=""]), svg title')) out.add(`${name(el)} has no name for a screen reader`);
      const inline = cs.display === 'inline' || el.closest('p, li, dd, td, label');
      const need = el.matches('button, .btn, input:not([type=checkbox], [type=radio]), select, textarea, summary') ? 44 : 32;      // a button or a box, or a plain link in a list
      if (phone && !inline && !el.matches('[type=checkbox], [type=radio]') && (r.height < need - 0.5 || r.width < Math.min(need, 40))) out.add(`${name(el)} is small for a thumb (${Math.round(r.width)}×${Math.round(r.height)})`);
    }
  }
  return [...out];
}

const started = Date.now(); const faults = new Map(); const errors = new Set(); let done = 0;
const browser = await ({ firefox, webkit }[process.env.BROWSER] ?? chromium).launch({ timeout: 120000, ...(process.env.CHROME ? { channel: process.env.CHROME } : {}) });
const queue = [...paths];
await Promise.all(Array.from({ length: TOGETHER }, async () => {
  const ctx = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: WIDTHS[0], height: 800 } });
  const page = await ctx.newPage(); let at = '';
  if (process.env.SESSION) await page.addInitScript(([k, v]) => { try { sessionStorage.setItem(k, v); } catch { /* about:blank has none */ } }, process.env.SESSION.split(/=(.*)/s));
  if (process.env.ALLON) await page.route('**/app-config*', async r => { const a = await r.fetch(), j = await a.json(); for (const k in j.features) if (j.features[k] === false && !/plan|paywall|maintenance/i.test(k)) j.features[k] = true; await r.fulfill({ response: a, json: j }); });
  if (ON.length) await page.route('http://127.0.0.1:8822/**', r => r.fulfill({ headers: { 'access-control-allow-origin': '*' }, json: new URL(r.request().url()).pathname === '/web-properties' ? [{ key: 'landing', features: Object.fromEntries(ON.map(k => [k, true])), look: {} }] : { features: Object.fromEntries(ON.map(k => [k, true])) } }));
  page.on('pageerror', e => errors.add(`${at}: ${e.message.split('\n')[0]}`));
  for (;;) {
    const path = queue.shift(); if (!path) break; at = path;
    await page.setViewportSize({ width: WIDTHS[0], height: 800 });
    if (path.includes('#')) await page.goto('about:blank');      // another page of an app with one address must start afresh
    await page.goto(base + path, { waitUntil: 'load' });
    await page.evaluate(async () => { await document.fonts.ready; for (const i of document.images) i.loading = 'eager'; await Promise.all([...document.images].map(i => i.complete || new Promise(d => { i.onload = i.onerror = d; }))); });
    if (process.env.SETTLE) await page.waitForTimeout(+process.env.SETTLE);      // a site with its app behind it: what the admin switched on comes after the page
    if (ON.includes('landingRing')) await page.waitForFunction(() => document.documentElement.dataset.ring === 'on', null, { timeout: 15000 }).catch(() => errors.add(`${path}: the new look did not come`));
    if (path.includes('#')) await page.locator('main h1').first().waitFor({ timeout: 20000 }).catch(() => {});      // still loading is no fault
    if (READER) {
      await page.evaluate(AXE);
      const bad = await page.evaluate(async () => (await window.axe.run(document, { resultTypes: ['violations'] })).violations.flatMap(v => v.nodes.map(n => `reader: ${v.id} (${v.impact}) ${n.target.join(' ')} ${(n.any[0]?.message ?? '').slice(0, 130)}`)));
      for (const k of [...bad, ...await page.evaluate(moving)]) faults.set(k, [...(faults.get(k) || []), path]);
    }
    if (LETTERS) await page.evaluate(rewrite, LETTERS);
    for (const width of WIDTHS) {
      await page.setViewportSize({ width, height: 800 });
      await page.evaluate(() => new Promise(d => requestAnimationFrame(() => requestAnimationFrame(d))));
      for (const f of await page.evaluate(look)) { const k = `${width}px ${f}`; faults.set(k, [...(faults.get(k) || []), path]); }
    }
    done++;
  }
  await ctx.close();
}));
await browser.close();
for (const [f, where] of [...faults].sort((a, b) => b[1].length - a[1].length)) console.log(`FAULT ${f} — ${where.slice(0, 3).join(' ')}${where.length > 3 ? ` and ${where.length - 3} more pages` : ''}`);
for (const e of errors) console.log(`FAULT script error ${e}`);
console.log(`\n${done} pages at ${[...WIDTHS].sort((a, b) => a - b).join(', ')} px in ${Math.round((Date.now() - started) / 1000)} s: ${faults.size + errors.size} faults`);
process.exit(faults.size + errors.size ? 1 : 0);

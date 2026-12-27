// The panel on a phone: at 320, 360 and 390 px, light and dark, nothing is cut off, the page never scrolls sideways (a wide table scrolls inside its card) and every
// button is at least 44 px to a finger. Then the same pages while the connection is broken (words and "Try again", and it works again after a press) and with nothing in them
// yet (a line that says what will stand there). Only reads: every other request is stopped here. Only for a local copy.
// API=... WEB=... SEED_PASSWORD=... [CHROME=1] node scripts/phone-check.mjs [page,page | all]      a page may name a tab: myupi?tab=plans      PART=1 PARTS=4: a quarter of the pages
import { chromium, webkit } from 'playwright'; import { existsSync, readFileSync } from 'node:fs';
const A = process.env.API ?? 'http://127.0.0.1:8000', W = process.env.WEB ?? 'http://127.0.0.1:4173', pw = process.env.SEED_PASSWORD ?? '', ONLY = process.argv[2] ?? 'adsdesk,money,myupi';
if (!/^http:\/\/(127\.0\.0\.1|localhost):/.test(A) || !/^http:\/\/(127\.0\.0\.1|localhost):/.test(W)) throw new Error('only on a local copy');
const PAGES = ONLY === 'all' ? JSON.parse(readFileSync(new URL('../../backend/app/data/admin_pages.json', import.meta.url), 'utf8')).pages.map(p => p.key).filter((_, i) => i % +(process.env.PARTS ?? 1) === +(process.env.PART ?? 1) - 1) : ONLY.split(',');
const WIDTHS = [320, 360, 390], MODES = (process.env.MODES ?? 'full,broken,empty').split(','), LOOKS = (process.env.LOOKS ?? 'light,dark').split(',');

/** Runs inside the page: one short line per fault. */
function look(mode) {
  const PICTURE = '.phone, .pcard, .tabbar, .pgprev';      // the app shown as a picture: its small letters are the point
  const out = new Set(), W = innerWidth, root = document.querySelector('.content') ?? document.body;
  const text = el => (el.innerText || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.labels?.[0]?.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 40);
  const name = el => { const c = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''; const t = text(el); return `${el.tagName.toLowerCase()}${c}${t ? ` "${t}"` : ''}`; };
  const over = [['page', document.documentElement], ['content', root]].filter(([, e]) => e.scrollWidth > e.clientWidth + 1).map(([n, e]) => `${n} scrolls sideways by ${e.scrollWidth - e.clientWidth}px`); for (const o of over) out.add(o);
  const shown = el => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !el.closest('[aria-hidden="true"], .visually-hidden, .sr-only');
  const scroller = el => { for (let p = el.parentElement; p && p !== root; p = p.parentElement) if (/auto|scroll|hidden|clip/.test(getComputedStyle(p).overflowX)) return p; return null; };
  const right = root.getBoundingClientRect().right;
  // Which one makes the page wide: what stands past the edge and is not cut by a box around it. Something absolute is cut only by a box from its own positioned parent up.
  if (over.length) { const held = el => { for (let p = getComputedStyle(el).position === 'absolute' ? el.offsetParent : el.parentElement, abs = false; p && p !== root; ) { const cs = getComputedStyle(p); if (/auto|scroll|hidden|clip/.test(cs.overflowX)) return true; abs = cs.position === 'absolute'; p = abs ? p.offsetParent : p.parentElement; } return false; };
    const wide = [...root.querySelectorAll('*')].filter(el => el.getBoundingClientRect().right > right + 1 && !held(el)); for (const el of wide.slice(-3)) out.add(`${name(el)} in ${el.closest('.card')?.querySelector('h2, h3, .card-h')?.innerText?.trim().slice(0, 40) ?? 'the page'} makes the page wide (to ${Math.round(el.getBoundingClientRect().right)}, ${getComputedStyle(el).position})`);
    // Nothing stands out by its box: then it is words longer than their box, or a box whose inside is wider than itself.
    if (!wide.length) { const t = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), long = []; for (let n; (n = t.nextNode());) { if (!n.textContent.trim()) continue; const g = document.createRange(); g.selectNodeContents(n); if ([...g.getClientRects()].some(q => q.right > right + 1) && !held(n.parentElement)) long.push(n.parentElement); }
      const inner = [...root.querySelectorAll('*')].filter(el => el.scrollWidth > el.clientWidth + 1 && el.clientWidth && getComputedStyle(el).overflowX === 'visible' && !held(el)); for (const el of [...long.slice(-2), ...inner.slice(-2)]) out.add(`${name(el)} in ${el.parentElement?.className || el.parentElement?.tagName} is wider inside than its box (${el.scrollWidth} of ${el.clientWidth})`); } }
  // Can it be read? The colour of the words against the first solid colour behind them; words over a picture or a gradient are left out.
  const rgb = c => (/^rgba?\(/.test(c) ? c.match(/[\d.]+/g).map(Number) : null), light = ([r, g, b]) => [r, g, b].map(v => v / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  const behind = el => { const over = []; for (let p = el; p; p = p.parentElement) { const s = getComputedStyle(p); if (s.backgroundImage !== 'none') return null; const c = rgb(s.backgroundColor); if (!c) return null; const a = c[3] ?? 1; if (a > 0) { over.push([c, a]); if (a >= 1) break; } } let out = [255, 255, 255]; for (const [c, a] of over.reverse()) out = out.map((v, i) => v * (1 - a) + c[i] * a); return out; };
  const contrast = (el, cs) => { const c = rgb(cs.color), b = behind(el); if (!c || !b) return 99; const a = c[3] ?? 1, f = [0, 1, 2].map(i => b[i] * (1 - a) + c[i] * a), [x, y] = [light(f), light(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  for (const el of root.querySelectorAll('*')) {
    if (el.closest('svg') && el.tagName !== 'svg') continue; if (!shown(el) || el.closest(PICTURE)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue; const cs = getComputedStyle(el);
    const box = scroller(el); if (!box && (r.right > Math.min(W, right) + 1 || r.left < -1)) out.add(`${name(el)} sticks out (to ${Math.round(r.right)} of ${W})`);
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (own && /hidden|clip/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 1) out.add(`${name(el)} words cut off at the side`);
    if (own && /hidden|clip/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 3) out.add(`${name(el)} words cut off at the bottom`);
    if (own && !el.closest(':disabled, [aria-disabled=true]')) { let fade = 1; for (let p = el; p && p !== root; p = p.parentElement) fade *= +getComputedStyle(p).opacity; const k = contrast(el, cs), need = parseFloat(cs.fontSize) >= 24 || (parseFloat(cs.fontSize) >= 18.6 && +cs.fontWeight >= 700) ? 3 : 4.5; if (k < need - 0.05 && fade > 0.95) out.add(`${name(el)} is hard to read: contrast ${k.toFixed(1)}, needs ${need}`); }
    if (own && parseFloat(cs.fontSize) < 10.5) out.add(`${name(el)} is only ${cs.fontSize} high`);
    if (el.matches('input:not([type=hidden], [type=checkbox], [type=radio], [type=range], [type=color], [type=file]), select') && el.clientWidth < 44) out.add(`${name(el)} field is only ${el.clientWidth}px wide`);
    // A long text scrolls inside its field and a long choice opens in the phone's own list: a fault only where the field could be wider.
    if (el.matches('select') && el.selectedOptions[0] && r.width < W * 0.75) { const c = document.createElement('canvas').getContext('2d'); c.font = cs.font; if (c.measureText(el.selectedOptions[0].text).width > el.clientWidth - parseFloat(cs.paddingLeft) - (cs.appearance === 'none' ? parseFloat(cs.paddingRight) - 1 : 4)) out.add(`select "${el.selectedOptions[0].text.slice(0, 40)}" chosen words cut off`); }
    if (el.matches('input[type=text], input:not([type]), input[inputmode], input[type=number]') && el.value && el.scrollWidth > el.clientWidth + 2 && (r.width < W * 0.4 || /number|date|month|time/.test(el.type) || /numeric|decimal/.test(el.inputMode))) out.add(`input value cut off: ${name(el)}`);
  }
  for (const el of root.querySelectorAll('button, a.btn, label.btn, select, summary, input:not([type=hidden], [type=range])')) {
    if (!shown(el) || el.closest('.tgw em')) continue; el.scrollIntoView({ block: 'center', inline: 'center' }); const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const mine = (x, y) => { const h = document.elementFromPoint(x, y); return !!h && (h === el || el.contains(h) || (el.labels && [...el.labels].some(l => l.contains(h))) || (h.closest('label') && h.closest('label').contains(el))); };
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2; if (cx < 0 || cx > W || !mine(cx, cy)) continue;
    let up = 0, down = 0; while (up < 43 && mine(cx, cy - up - 1)) up++; while (up + down < 43 && mine(cx, cy + down + 1)) down++;      // the whole height counts: a box needn't stand in the middle of its words
    if (up + down + 1 < 43) { const over = document.elementFromPoint(cx, up <= down ? cy - up - 1 : cy + down + 1); out.add(`${name(el)} is ${up + down + 1}px high to a finger${over && r.height > 43 ? `, ${name(over)} lies over it` : ''}`); }
  }
  for (const c of root.querySelectorAll('.card, section, details[open]')) { if (!shown(c) || c.querySelector('.card') || (c.tagName === 'DETAILS' && !c.open)) continue; const head = c.querySelector('.card-h, header, summary')?.innerText ?? ''; const rest = c.innerText.replace(head, '').trim(); if (!rest && !c.querySelector('input, svg, img, button, select, canvas')) out.add(`card "${head.trim().slice(0, 40)}" is empty`); }
  for (const t of root.querySelectorAll('table')) if (shown(t) && t.tHead && !t.classList.contains('norows') && ![...t.tBodies].some(b => b.rows.length)) out.add(`table "${text(t)}" has a heading and no line below it`);
  const words = root.innerText.trim(); if (words.length < 40) out.add('almost empty page'); if (/Loading…/.test(words)) out.add('still says Loading…');
  if (/\b(undefined|NaN|null|Infinity|\[object)\b/.test(words)) out.add('shows a computer word: ' + /.{0,30}\b(undefined|NaN|null|Infinity|\[object)\b.{0,20}/.exec(words)[0]);
  if (mode !== 'broken' && /This could not be loaded/.test(words)) out.add('a card could not be loaded: ' + /.{0,60}\s+This could not be loaded\s+.{0,60}/s.exec(words)[0].replace(/\s+/g, ' '));
  if (mode === 'broken') { const again = [...root.querySelectorAll('button')].filter(b => shown(b) && /try again/i.test(b.innerText)); if (!again.length) out.add('no "Try again"'); }
  return [...out];
}
const KEPT = process.env.SIGNED_IN ?? '', kept = KEPT && existsSync(KEPT) ? JSON.parse(readFileSync(KEPT, 'utf8')) : null;      // SIGNED_IN=file: the answer of one sign-in (made with curl) for many runs, so the server's limit on sign-ins is not reached
const l = kept ?? await (await fetch(A + '/auth/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email: 'admin@vibeloop.app', password: pw }) })).json();
if (!l.token) throw new Error('no sign-in: ' + JSON.stringify(l).slice(0, 200));
const started = Date.now(), faults = new Map(), b = await (process.env.BROWSER === 'webkit' ? webkit : chromium).launch(process.env.CHROME ? { channel: 'chrome' } : {});      // BROWSER=webkit: Safari's engine, as on an iPhone
/** An answer with nothing in it: every list of things is empty, every list of plain words stays (they are choices, not things). */
const nothing = v => Array.isArray(v) ? (v.some(x => x && typeof x === 'object') ? [] : v) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, nothing(x)])) : v;
const KEEP = /\/admin\/(me|turn-on|menu|nav)|\/me\b|\/app-config|\/plain-names|\/admin\/kv\//;
const seen = {};
for (const lookName of LOOKS) for (const mode of MODES) await Promise.all([0, 1].map(async part => {
  const c = await b.newContext({ viewport: { width: 360, height: 780 }, reducedMotion: 'reduce', hasTouch: true, isMobile: true });
  await c.addInitScript(([l, lk]) => { sessionStorage.setItem('vibeloop.admin.token', l.token); sessionStorage.setItem('vibeloop.admin.user', JSON.stringify(l.user)); localStorage.setItem('vibeloop.admin.look.' + l.user.id, lk); }, [l, lookName]);
  const p = await c.newPage(); let on = '', cut = false; const add = f => faults.set(f, [...(faults.get(f) ?? []), on]);
  p.on('pageerror', e => add(`script error: ${e.message.slice(0, 160)}`));
  await p.route(u => u.href.startsWith(A), async r => {
    try { const m = r.request().method(), u = r.request().url(); if (cut) return r.abort('internetdisconnected'); if (m !== 'GET' && m !== 'OPTIONS' && !/\/auth\/|\/me\/|client-errors/.test(u)) return r.abort();
    if (mode !== 'empty' || m !== 'GET' || KEEP.test(u.slice(A.length))) return r.continue();
    const a = await r.fetch(); if (!/json/.test(a.headers()['content-type'] ?? '') || !a.ok()) return r.fulfill({ response: a }); return await r.fulfill({ response: a, json: nothing(await a.json()) }); } catch { await r.continue().catch(() => {}); /* the page was left meanwhile, or this one read was lost: without an answer the page would say Loading… for ever */ }
  });
  const stopped = async () => { if (!await p.locator('.content .pageguard').count()) return false; add('the page stopped with an error'); return true; };
  const settle = async () => { let was = -1; for (let i = 0; i < 100; i++) { await p.waitForTimeout(250); const now = await p.evaluate(() => { const t = document.querySelector('.content')?.innerText ?? ''; return /Loading/.test(t) ? -2 : t.length; }); if (now > 0 && now === was) return; was = now; } };
  const openAgain = async key => { await p.evaluate(() => { location.hash = '#/audit'; }); await settle(); await p.evaluate(h => { location.hash = h; }, '#/' + key); await p.waitForTimeout(150); await settle(); };
  await p.goto(W + '/#/dashboard'); await settle();
  for (const key of PAGES.filter((_, i) => i % 2 === part)) {
    on = `${key} ${lookName}${mode === 'full' ? '' : ' ' + mode}`; await p.setViewportSize({ width: 360, height: 780 }); if (mode === 'broken' && key === 'dashboard') { await p.evaluate(() => { location.hash = '#/audit'; }); await settle(); }      /* it is the page we start on: leave it first */ cut = mode === 'broken';
    await p.evaluate(h => { location.hash = h; }, '#/' + key); await p.waitForTimeout(150); await settle(); const dead = await stopped();
    const tabs = mode === 'broken' || dead ? 0 : await p.locator('.content .tabs[role=tablist]').first().locator('[role=tab]').count().catch(() => 0), only = key.includes('?');
    for (let t = 0; t < Math.max(1, only ? 1 : tabs); t++) {
      if (tabs && !only) { const tab = p.locator('.content .tabs[role=tablist]').first().locator('[role=tab]').nth(t); const n = (await tab.innerText()).trim(); await tab.click(); await p.waitForTimeout(150); await settle(); on = `${key} › ${n} ${lookName}${mode === 'full' ? '' : ' ' + mode}`; if (await stopped()) { await openAgain(key); if (await tab.count() === 0) break; continue; } }      /* one broken tab: say it, open the page again and go on with the others */
      for (const width of WIDTHS) { await p.setViewportSize({ width, height: 780 }); await p.waitForTimeout(120); let found = await p.evaluate(look, mode); if (found.includes('still says Loading…')) { await settle(); found = await p.evaluate(look, mode); } for (const f of found) add(`${width}px ${f}`); }
      if (tabs && !only && await stopped()) { await openAgain(key); if (await p.locator('.content .tabs[role=tablist]').count() === 0) break; }      /* it stopped only when a late answer came: say which tab, and the next one is there to be pressed */
      if (process.env.WORDS && lookName === LOOKS[0]) seen[on] = await p.locator('.content').innerText();
    }
    if (mode === 'broken') {      // the connection is back: one press and the page is there
      cut = false; const again = p.locator('.content button:visible', { hasText: /try again/i }); const n = await again.count(); if (n && !(await again.first().click({ timeout: 5000 }).then(() => true, () => false))) add('"Try again" cannot be pressed: something lies over it'); else if (n) { await p.waitForTimeout(200); await settle(); const left = await p.locator('.content').innerText(); if (/can’t be reached|could not be loaded/i.test(left)) add(`one press on "Try again" does not bring the whole page back: ${/.{0,60}(can’t be reached|could not be loaded)/i.exec(left)[0].replace(/\s+/g, ' ')}`); }
    }
  }
  await p.unrouteAll({ behavior: 'ignoreErrors' }); await c.close();
}));
await b.close();
for (const [k, v] of Object.entries(seen)) console.log(`\n===== ${k}\n${v.replace(/\n+/g, '\n')}`);
const by = new Map(); for (const [f, where] of faults) { const [, w, rest] = /^(\d+)px (.*)$/s.exec(f) ?? [null, '', f]; const k = rest; const x = by.get(k) ?? { w: new Set(), at: new Set() }; if (w) x.w.add(w); for (const o of where) x.at.add(o); by.set(k, x); }
for (const [f, x] of [...by].sort((a, b) => b[1].at.size - a[1].at.size)) console.log(`FAULT ${f}${x.w.size ? ` at ${[...x.w].sort().join(', ')} px` : ''} — ${[...x.at].slice(0, 40).join('; ')}${x.at.size > 40 ? ` and ${x.at.size - 40} more` : ''}`);
console.log(`\n${PAGES.length} pages at ${WIDTHS.join(', ')} px, ${LOOKS.join(' and ')}, ${MODES.join(', ')}: ${by.size} faults in ${Math.round((Date.now() - started) / 1000)} s`); process.exit(by.size ? 1 : 0);

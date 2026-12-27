// Shop inside a Hush chat, seen in a browser (vibeloop5, 27 Dec): a buyer opens a product, orders in the shop's own chat, the order card comes, and the server has the order.
// Needs a copy with the shop and shop-chat switches on, a live product (PRODUCT_ID) and a buyer who is not the store's owner (BUYER_AS, default @aanya.eats). Never a shared copy whose switches are off.
import { assertLocal, lockToLocal } from './local-only.mjs';
import { signInWeb, signOutWeb } from './web-sign-in.mjs';
import { distFile } from './dist-file.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist'); const API = process.env.API_URL || 'http://localhost:8795'; assertLocal(API);
const { chromium } = createRequire(path.join(root, 'admin/package.json'))('playwright');
const srv = http.createServer((q, r) => { const p = distFile(dist, q.url); r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : 'text/html' }); fs.createReadStream(p).pipe(r); }).listen(4181);
const base = 'http://localhost:4181'; const who = process.env.BUYER_AS || '@aanya.eats'; const pid = process.env.PRODUCT_ID; if (!pid) { console.error('Set PRODUCT_ID to a live product'); process.exit(2); }
const api = async (m, p, b, t) => (await fetch(API + p, { method: m, headers: { 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) }, body: b && JSON.stringify(b) })).json();
const T = (await api('POST', '/auth/login', { email: process.env.BUYER_EMAIL || 'u1@demo.vibeloop.app', password: process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })() })).token;
let fail = 0; const ok = (c, m) => { console.log(`${c ? '✓' : '✗'} ${m}`); if (!c) fail++; };
const b = await chromium.launch({ channel: 'chrome' }); const pg = await b.newPage({ viewport: { width: 390, height: 844 } }); const base_ = base; await lockToLocal(pg);
const text = async () => (await pg.evaluate(() => document.body.innerText).catch(() => '')).replace(/\s+/g, ' ');
const buttons = () => pg.evaluate(() => [...document.querySelectorAll('[role=button]')].filter(e => e.getBoundingClientRect().width).map(e => (e.getAttribute('aria-label') || e.innerText || '?').replace(/\s+/g, ' ').slice(0, 30)).join(' | ').slice(0, 900)).catch(() => '');
const press = async (name) => { await pg.getByRole('button', { name }).filter({ visible: true }).first().click({ timeout: 12000 }); await pg.waitForTimeout(1200); };
// The first visit shows a short tour over the page (Start / Skip / Don't show again): it is closed first, as a person would, or no button under it can be pressed.
const noTour = async () => { for (let i = 0; i < 3; i++) { const b = pg.getByRole('button', { name: /^(Don.t show again|Skip|Got it|Close)$/ }).filter({ visible: true }).first(); if (!(await b.isVisible().catch(() => false))) return; await b.click({ timeout: 3000 }).catch(() => {}); await pg.waitForTimeout(600); } };
try {
  await signInWeb(pg, base_, API, { who }); ok(true, `signed in as ${who}`);
  const beforeList = (await api('GET', '/shop/orders', null, T)).items ?? []; const before = beforeList.length;
  const product = await api('GET', `/shop/products/${encodeURIComponent(pid)}`, null, T); const conv = (await api('POST', `/shop/stores/${product.store.id}/chat`, {}, T)).convId;      // the store's chat, to come back to at the end; opened empty, it gets no card
  await pg.goto(`${base}/?s=ShopProduct&id=${encodeURIComponent(pid)}`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500);
  ok(/Order in the shop.s chat/.test(await text()), `the product page offers "Order in the shop's chat" (page: ${(await text()).slice(0, 160)})`);
  await noTour(); await press(/Order in the shop.s chat/); await noTour();
  ok(await pg.getByRole('button', { name: /, Order$/ }).filter({ visible: true }).count() > 0, `the chat shows the store's cards (buttons: ${await buttons()})`);
  await noTour(); await press(/, Order$/); await pg.waitForTimeout(2000);
  // From the card: the sheet's "Order now" (shopChatCart) or the product page's "Buy now"; then the Shop's own cart and pay page, as any order goes. Cash is the one way that needs no gateway.
  const steps = []; let orders = () => api('GET', '/shop/orders', null, T).then(r => r.items ?? []);
  for (let i = 0; i < 7 && (await orders()).length === before; i++) {
    let b = null; for (const re of [/^Place the order/, /^Order now$/, /^Buy now$/, /^Continue$/, /^Cash on delivery(?!.*Chosen)/]) { const c = pg.getByRole('button', { name: re }).filter({ visible: true }); if (await c.count()) { b = c.first(); break; } }      // the step that goes on first; a pay way already chosen is not pressed again
    if (!b) { steps.push(`stop: ${await buttons()}`); break; }
    const name = await b.textContent(); steps.push((name || '?').trim().slice(0, 30)); await b.click({ timeout: 12000 }); await pg.waitForTimeout(2200); await noTour();
  }
  const after = await orders(); ok(after.length === before + 1, `the server has one more order for the buyer (${before} -> ${after.length}; tapped: ${steps.join(' > ')})`);
  // Back in the store's chat (a chat room opens by tapping its line, not by address): the order is a card there, for the buyer and the store.
  await pg.goto(`${base}/?space=hush&s=Chats`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500); await noTour(); await press(new RegExp('^' + (product.store.name === 'Selvi Foods' ? 'Riya' : product.store.name))); await pg.waitForTimeout(2000);
  const t = await text(); const cards = (await api('GET', `/conv/${conv}/messages`, null, T)); const list = Array.isArray(cards) ? cards : cards.items ?? [];
  ok(list.some(m => m.ref?.k === 'order') && /Order \w+: |My order/.test(t), `the chat shows the order card (server: ${list.filter(m => m.ref?.k === 'order').length} order card; page: ${t.slice(-200)})`);
  const fresh = after.find(o => !beforeList.some(x => x.id === o.id)); ok(!!fresh && (fresh.parts ?? []).some(p => (p.lines ?? []).some(l => l.productId === pid || l.name === product.name)), 'the order holds the product that was ordered in the chat');
  // The store's side: its owner opens the same chat, sees the order card, opens the order and says yes; the buyer's card then shows "Store said yes".
  await signOutWeb(pg, API); const ctx2 = await b.newContext({ viewport: { width: 390, height: 844 } }); const p2 = await ctx2.newPage(); await lockToLocal(p2);
  const b2 = () => p2.evaluate(() => [...document.querySelectorAll('[role=button]')].filter(e => e.getBoundingClientRect().width).map(e => (e.getAttribute('aria-label') || e.innerText || '?').replace(/\s+/g, ' ').slice(0, 30)).join(' | ').slice(0, 700)).catch(() => '');
  const noTour2 = async () => { for (let i = 0; i < 3; i++) { const x = p2.getByRole('button', { name: /^(Don.t show again|Skip|Got it)$/ }).filter({ visible: true }).first(); if (!(await x.isVisible().catch(() => false))) return; await x.click({ timeout: 3000 }).catch(() => {}); await p2.waitForTimeout(600); } };
  const press2 = async (name, last = false) => { const all = p2.getByRole('button', { name }).filter({ visible: true }); await (last ? all.last() : all.first()).click({ timeout: 12000 }); await p2.waitForTimeout(1500); };
  try {
    await signInWeb(p2, base, API, {}); ok(true, 'the store\'s owner signed in (sample person)');
    await p2.goto(`${base}/?space=hush&s=Chats`, { waitUntil: 'networkidle' }); await p2.waitForTimeout(1500); await noTour2(); await press2(/^Aanya Rao/); await noTour2();
    const card = p2.getByRole('button', { name: /^(Open order|Order \w+)/ }).filter({ visible: true }); ok((await card.count()) > 0, `the store sees the order card in the same chat (buttons: ${await b2()})`);
    await card.last().click({ timeout: 12000 }); await p2.waitForTimeout(2500); await noTour2();
    const yes = p2.getByRole('button', { name: /^(Accept|Say yes|Yes)$/ }).filter({ visible: true }); ok((await yes.count()) > 0, `the store's order page offers Accept (buttons: ${await b2()})`);
    await yes.first().click({ timeout: 12000 }); await p2.waitForTimeout(3000);
    const again = await api('GET', `/conv/${conv}/messages`, null, T); const cards2 = (Array.isArray(again) ? again : again.items ?? []).filter(m => m.ref?.k === 'order' && m.ref?.order === fresh?.id);
    ok(cards2.some(m => (m.ref.steps ?? []).some(st => st.state === 'accepted')), `the buyer's card in the chat shows the store said yes (steps: ${JSON.stringify(cards2.map(m => (m.ref.steps ?? []).map(st => st.state)))})`);
  } finally { await signOutWeb(p2, API).catch(() => {}); await ctx2.close(); }
} catch (e) { ok(false, `${e.message.split('\n')[0]} Buttons: ${await buttons()} Page: ${(await text()).slice(0, 400)}`); }
finally { await signOutWeb(pg, API).catch(() => {}); await b.close(); srv.close(); }
console.log(fail ? `${fail} failed` : 'all passed'); process.exit(fail ? 1 : 0);

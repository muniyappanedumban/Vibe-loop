// End-to-end: drive the mobile web build against the live API and assert the server state changed.
import { assertLocal, lockToLocal } from './local-only.mjs';
import { signInWeb, signOutWeb } from './web-sign-in.mjs';
import { reachable } from './web-target.mjs';
import { distFile } from './dist-file.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const dist = path.join(root, 'mobile/dist'); const API = process.env.API_URL || 'http://localhost:8787';
const { chromium } = createRequire(path.join(root, 'admin/package.json'))('playwright');
const srv = http.createServer((q, r) => { const p = distFile(dist, q.url); r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : 'text/html' }); fs.createReadStream(p).pipe(r); }).listen(4177);
const api = async (m, p, b, t) => (await fetch(API + p, { method: m, headers: { 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) }, body: b && JSON.stringify(b) })).json();
assertLocal(API);
const T = (await api('POST', '/auth/login', { email: 'riya@vibeloop.app', password: process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })() })).token;
let fail = 0; const ok = (c, m) => { console.log(`${c ? '✓' : '✗'} ${m}`); if (!c) fail++; };
const b = await chromium.launch({ channel: 'chrome' }); const pg = await b.newPage({ viewport: { width: 390, height: 844 } }); const base = 'http://localhost:4177'; const lock = await lockToLocal(pg);
await signInWeb(pg, base, API, { wrong: async () => { await pg.getByLabel('Code input').fill('000000'); await pg.getByText(/Wrong code|invalid|incorrect/i).first().waitFor({ timeout: 8000 }); ok(true, 'wrong OTP is rejected by the server'); } });
ok(true, 'OTP sign-in (@ID, no phone number) loads Home from /bootstrap');
// Screens that write or pay don't open by address any more (mobile/src/lib/webTarget.ts): `tap` gets there by tapping, as a person does. What nobody taps to yet
// is named as not covered and never counted as a pass.
const missed = []; const buttons = () => pg.evaluate(() => [...document.querySelectorAll('[role=button],[role=tab],[role=switch],input,textarea')].filter(e => e.getBoundingClientRect().width && getComputedStyle(e).visibility !== 'hidden').map(e => (e.getAttribute('aria-label') || e.placeholder || e.innerText || '?').replace(/\s+/g, ' ').slice(0, 30)).join(' | ').slice(0, 1800)).catch(() => '');
const press = async (name, last = false) => { const all = pg.getByRole('button', { name }).filter({ visible: true }); await (last ? all.last() : all.first()).click({ timeout: 12000 }); await pg.waitForTimeout(1200); };
const tap = async (name, go) => { try { await go(); } catch (e) { ok(false, `${name}: ${e.message.split('\n')[0]} Buttons: ${await buttons()}`); } };
const part = async (name, query, go) => { if (!reachable(name, query)) return missed.push(name); try { await go(); } catch (e) { ok(false, `${name}: ${e.message.split('\n')[0]} The page says: ${(await pg.evaluate(() => document.body.innerText).catch(() => '')).replace(/\s+/g, ' ').slice(0, 600)}`); } };
// Tap the way to a screen that no address opens: from a tab, by the buttons a person sees. `at` is checked on the page that comes.
const noTour = async (page) => { for (let i = 0; i < 3; i++) { const t = page.getByRole('button', { name: /^(Don.t show again|Skip)$/ }).filter({ visible: true }); if (!(await t.count())) return; await t.first().click({ timeout: 3000 }).catch(() => {}); await page.waitForTimeout(500); } };      // a first-visit tour sits over the page on a fresh copy: it is closed as a person would
const walk = async (page, from, names) => { await page.goto(`${base}/?s=${from}`, { waitUntil: 'networkidle' }); await page.waitForTimeout(1500); await noTour(page); for (const n of names) { const all = page.getByRole('button', { name: n }).filter({ visible: true }); await all.first().click({ timeout: 12000 }); await page.waitForTimeout(1200); } };
const says = async (page, re) => (await page.getByText(re).filter({ visible: true }).count()) > 0;
const toLoop = async (page, title, then) => { await walk(page, 'Spaces', [/^(Loops|Posts[, ]*Releases)/, new RegExp(title.slice(0, 14).replace(/[^\w ]/g, '.')), then]); };
await tap('fan reaction', async () => {
const before = (await api('GET', '/loops/l1', null, T)); const n = before.reactions.length;
// The sample person made this Loop and its creator never reacts: a member (seed m0, @aanya.fan, MEMBER_AS for another) reacts in a browser of their own.
const ctx2 = await b.newContext({ viewport: { width: 390, height: 844 } }); const p2 = await ctx2.newPage(); await lockToLocal(p2);
try {
  await signInWeb(p2, base, API, { who: process.env.MEMBER_AS || '@aanya.fan' });
  const title = new RegExp(before.title.slice(0, 14).replace(/[^\w ]/g, '.'));      // a member finds a Loop they are in on Explore (its Loops section) or on Home; the Loop page shows them the fan view
  let found = false; for (const from of ['Explore', 'Home', 'Inbox']) { try { await walk(p2, from, [title]); found = true; break; } catch { /* not on this page */ } }      // or the notice that put them in the Loop
  if (!found) { try { await walk(p2, 'Spaces', [/^(Loops|Posts[, ]*Releases)/, title]); found = true; } catch { /* not under Spaces either */ } }      // or under Spaces, where the Loops one joined are listed
  if (!found) { missed.push(`fan reaction (the member sees no way to the Loop on Explore, Home, Inbox or Spaces on this copy. Buttons: ${await p2.evaluate(() => [...document.querySelectorAll('[role=button]')].map(e => e.getAttribute('aria-label') || e.innerText).filter(Boolean).map(t => t.replace(/\s+/g, ' ').slice(0, 24)).join(' | ').slice(0, 500))})`); return; }
  if (await says(p2, /This is what your members see/)) { missed.push('fan reaction (the member sees the creator view: the Loop is not theirs on this copy)'); return; }
  await p2.getByLabel('Would share').click({ timeout: 12000 }); await p2.getByPlaceholder('Tell the creator why (helps quality score)').fill('E2E: love this cold open');
  await p2.getByLabel('Send reaction').click(); await p2.getByText(/Reaction sent as/).waitFor({ timeout: 8000 });
  ok((await api('GET', '/loops/l1', null, T)).reactions.length === n + 1, 'fan reaction by a member stored on server');
} finally { await signOutWeb(p2, API); await ctx2.close(); }
});
await tap('ReleaseGate', async () => {
if (reachable('ReleaseGate', 'id=l1')) await pg.goto(`${base}/?s=ReleaseGate&id=l1`, { waitUntil: 'networkidle' }); else await toLoop(pg, (await api('GET', '/loops/l1', null, T)).title, 'Release gate');
if (await says(pg, /Already released/)) { missed.push('ReleaseGate (Loop l1 was released in an earlier run on this copy; the gate shows "Already released" and no hold button)'); return; }
if (await says(pg, /Loops are turned off/)) { missed.push('ReleaseGate (Loops are off on this copy)'); return; }
for (const sw of await pg.getByRole('switch').filter({ visible: true }).all()) if ((await sw.getAttribute('aria-checked')) !== 'true') await sw.click({ timeout: 5000 });      // the three checks, and the fourth when a draft has AI-made parts
await pg.waitForTimeout(600);
if (!(await pg.getByRole('button', { name: 'Hold to sign & release' }).filter({ visible: true }).count())) { const why = (await pg.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').match(/(Score too low to release|Complete the checklist|NEEDS \d+[^.]*)/)?.[0] ?? 'no hold button'; missed.push(`ReleaseGate (this copy's Loop l1 cannot be released: ${why})`); return; }
const btn = pg.getByRole('button', { name: 'Hold to sign & release' }); const bb = await btn.boundingBox();
await pg.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await pg.mouse.down(); await pg.waitForTimeout(1300); await pg.mouse.up();
await pg.getByText(/server token|Released|too low|checklist|again|not |can.t|only|wait/i).first().waitFor({ timeout: 8000 }).catch(() => {}); await pg.waitForTimeout(800);
const st = (await api('GET', '/loops/l1', null, T)).status; ok(st === 'released', `release gate publishes via one-time server approval token (Loop status: ${st}; the page says: ${(await pg.evaluate(() => [...document.querySelectorAll('[role=alert],[aria-live]')].map(e => e.innerText).join(' | ')).catch(() => '')).replace(/\s+/g, ' ').slice(0, 240) || (await pg.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(-240)})`);
});
await tap('Payout', async () => {
// Money pages open from the creator's Bag Check (Earnings), never by address. Payments stay hidden unless the admin switched them on: then this is named, not failed.
if (reachable('Payout', '')) await pg.goto(`${base}/?s=Payout`, { waitUntil: 'networkidle' });
else {
  // Earnings (Bag Check) is under the creator hub; older copies had a Payouts row in Settings. Each way is tried as a person would tap it.
  let there = false; for (const [from, names] of [['CreatorHub', [/^(Bag Check|Earnings)/]], ['Me', [/^(Creator hub|Creator Hub|Studio)/, /^(Bag Check|Earnings)/]], ['Me', ['Settings', /^Payouts/]]]) { try { await walk(pg, from, names); there = true; break; } catch { /* not this way on this copy */ } }
  if (!there) { missed.push(`Payout (no way to Earnings by tapping on this copy: payments are hidden until the admin switches them on. Buttons: ${await buttons()})`); return; }
  if (await says(pg, /Cash-out opens at/)) { missed.push('Payout (the balance on this copy is below the minimum: "Cash-out opens at" is shown, no request button)'); return; }
  await press('Request payout');
}
if (await says(pg, /payouts are on hold|Couldn.t load your balance/)) { missed.push(`Payout (the page says: ${(await pg.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').match(/(on hold[^.]*|Couldn.t load[^.]*)/)?.[0] ?? 'held'})`); return; }
await pg.getByLabel('Custom amount').fill('500').catch(async () => { await pg.locator('input').last().fill('500'); });
const hold = pg.getByRole('button', { name: 'Hold to sign request' }); if ((await hold.getAttribute('aria-disabled')) === 'true') { missed.push('Payout (500 cannot be requested on this copy: the hold button stays off, balance or minimum)'); return; }
const pb = await hold.boundingBox();
await pg.mouse.move(pb.x + pb.width / 2, pb.y + pb.height / 2); await pg.mouse.down(); await pg.waitForTimeout(1300); await pg.mouse.up();
await pg.getByText(/Payout requested|exceeds|Minimum/).first().waitFor({ timeout: 8000 });
const pays = (await api('GET', '/bootstrap', null, T)).payouts; ok(pays.some(p => p.amount === 500 && p.status === 'pending_review' && p.tokenId !== 'apr_seed2'), 'payout request created on server with approval token');
});
const said = `E2E moment ${Date.now() % 1e6} from the app #e2e`; let post = null;
await tap('new post', async () => {
await pg.goto(`${base}/?s=Me`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500); await noTour(pg); await press('New post');
const words = pg.getByRole('button', { name: 'Words', exact: true }).or(pg.getByRole('tab', { name: 'Words', exact: true })).or(pg.getByText('Words', { exact: true })).filter({ visible: true });      // the camera-first composer: the words-only post is behind "Words" (a button, a tab or plain text)
if (await words.count()) { await words.first().click({ timeout: 12000 }); await pg.waitForTimeout(1200); }
const box = pg.getByPlaceholder(/Say something real|^Caption/).filter({ visible: true }); await (await box.count() ? box.first() : pg.getByRole('textbox').filter({ visible: true }).first()).fill(said, { timeout: 12000 }); await press(/^(Publish|Share|Post)$/, true);      // the words box of this copy's composer, whatever it is called
if (await pg.getByRole('button', { name: 'Keep editing' }).filter({ visible: true }).count()) await press(/^Post$/, true); await pg.waitForTimeout(2500);      // the last look before it goes out
post = (await api('GET', '/users/me/posts', null, T)); post = (Array.isArray(post) ? post : post.items ?? post.posts ?? []).find(p => p.text === said) ?? null;
ok(!!post && (post.tags ?? []).includes('#e2e'), 'a post written by tapping is saved on server, with its #tag');
});
// ---- Chat module ----
await part('Home', '', async () => {
await pg.goto(`${base}/?s=Home`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(800); await noTour(pg);
const dsw = pg.getByRole('tab', { name: /^(Chat module|Hush)/ }).filter({ visible: true }); if (await dsw.count()) await dsw.first().click(); else await press(/^Hush/);      // the D-Switch tab, or the Hush tile of the hub Home await pg.getByText('Chats').first().waitFor({ timeout: 8000 }); ok(true, 'D-Switch opens the Chat module');
});
const chats = async () => { const r = await api('GET', '/conv/cv_u1/messages', null, T); return Array.isArray(r) ? r : r.items ?? r.messages ?? []; }; const newest = l => l.filter(m => m.from === 'me').reduce((a, m) => (m.at > (a?.at ?? 0) ? m : a), null);
let noChat = false;
await tap('chat', async () => {
await pg.goto(`${base}/?space=hush&s=Chats`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500); await noTour(pg); await press(/^Aanya Rao/);
const old = newest(await chats()), words = `E2E chat hello ${Date.now() % 1e6}`; await pg.getByLabel('Message', { exact: true }).fill(words, { timeout: 12000 }); await pg.getByLabel('Send', { exact: true }).click(); const refused = await pg.getByText(/this wasn't sent/).first().waitFor({ timeout: 4000 }).then(() => true, () => false); await pg.waitForTimeout(1800);
if (refused) { noChat = true; missed.push('a chat message (Sealed is on and this chat cannot be encrypted in this browser, so the app rightly sends nothing unsealed)'); return; }
const sent = newest(await chats()); ok(!!sent && sent.id !== old?.id && (sent.text === words || (!!sent.enc && !JSON.stringify(sent).includes(words))), sent?.enc ? 'chat message saved via Chat module, sealed: the server has no words of it' : 'chat message saved via Chat module');
const n = (await chats()).filter(m => m.kind === 'image' && m.from === 'me').length; await press(/^Attach$/); await press(/^Photos & files/);
if (await pg.getByText(/only text is sealed for now/).filter({ visible: true }).count()) { missed.push('a picture in a chat (this chat is sealed, and the page says that pictures wait)'); return; }
const waits = pg.getByText(/[Oo]nly text is sealed for now/).first().waitFor({ timeout: 12000 }).then(() => true, () => false);      // said before the picture is chosen, or when it is sent
const [pick] = await Promise.all([pg.waitForEvent('filechooser', { timeout: 15000 }), press(/^Gallery/)]); await pick.setFiles(path.join(root, 'mobile/assets/icon.png')); await pg.waitForTimeout(3000); const chosen = await buttons();
if (await pg.getByRole('button', { name: /^Send/ }).filter({ visible: true }).count()) await press(/^Send/, true).catch(() => {});
let more = 0; for (let i = 0; i < 10 && more < 1; i++) { await pg.waitForTimeout(1500); more = (await chats()).filter(m => m.kind === 'image' && m.from === 'me').length - n; }      // the upload takes its time on a shared Mac
if (!more && await waits) { missed.push('a picture in a chat (this chat is sealed, and the app says that pictures wait)'); return; }
ok(more === 1, `a picture sent in a chat is saved on server${more === 1 ? '' : ` (${more} new picture messages after 15 s; buttons after choosing the file: ${chosen.slice(0, 500)}; the page ends: ${(await pg.evaluate(() => document.body.innerText).catch(() => '')).replace(/\s+/g, ' ').slice(-200)})`}`);
});
await tap('share to a chat', async () => {
if (!post) throw new Error('there is no post to share');
if (noChat) { missed.push('a post shared into a chat (the same sealed chat)'); return; }
await pg.goto(`${base}/?s=PostDetail&id=${post.id}`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500); await press(/^Send to chat/); 
if (await pg.getByRole('button', { name: /^Forward in Hush/ }).filter({ visible: true }).count()) await press(/^Forward in Hush/);
await press(/^Aanya Rao/); await pg.waitForTimeout(1500);
ok((await chats()).some(m => m.kind === 'post' && m.ref?.id === post.id), 'Post2Chat shares a Social post into a chat');
});
await part('Friends', '', async () => {
await pg.goto(`${base}/?space=hush&s=Friends`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500);
const inc = (await api('GET', '/friends', null, T)).incoming.length; if (!inc) return missed.push('Friends (nobody asks at the moment)'); await pg.getByRole('button', { name: 'Accept', exact: true }).filter({ visible: true }).first().click(); await pg.waitForTimeout(1200);
ok((await api('GET', '/friends', null, T)).incoming.length === inc - 1, 'accepting a friend request saved on server');
});
if (missed.length) console.log(`NOT COVERED, these can't be opened by address: ${missed.join(', ')}`);
const local = lock.check(); await signOutWeb(pg, API); await b.close(); srv.close(); process.exit(!local ? 2 : fail ? 1 : missed.length && process.env.REACHABLE_ONLY !== '1' ? 2 : 0);

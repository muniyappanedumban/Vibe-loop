// End-to-end: drive the mobile web build against the live API and assert the server state changed.
import { assertLocal, lockToLocal } from './local-only.mjs';
import { signInWeb } from './web-sign-in.mjs';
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
// Screens that write or pay don't open by address any more (mobile/src/lib/webTarget.ts), so those parts are named as not covered and never counted as a pass.
const missed = []; const part = async (name, query, go) => { if (!reachable(name, query)) return missed.push(name); try { await go(); } catch (e) { ok(false, `${name}: ${e.message.split('\n')[0]} The page says: ${(await pg.evaluate(() => document.body.innerText).catch(() => '')).replace(/\s+/g, ' ').slice(0, 600)}`); } };
await part('FanReact', 'id=l1', async () => {
const before = (await api('GET', '/loops/l1', null, T)).reactions.length;
await pg.goto(`${base}/?s=FanReact&id=l1`, { waitUntil: 'networkidle' });
await pg.getByLabel('Would share').click(); await pg.getByPlaceholder('Tell the creator why (helps quality score)').fill('E2E: love this cold open');
await pg.getByLabel('Send reaction').click(); await pg.getByText(/Reaction sent as/).waitFor({ timeout: 8000 });
ok((await api('GET', '/loops/l1', null, T)).reactions.length === before + 1, 'fan reaction stored on server');
});
await part('ReleaseGate', 'id=l1', async () => {
await pg.goto(`${base}/?s=ReleaseGate&id=l1`, { waitUntil: 'networkidle' });
for (const l of ['I own or have rights to all footage', 'Music & sounds are licensed', 'Everyone shown has consented']) await pg.getByRole('switch', { name: l }).click();
const btn = pg.getByRole('button', { name: 'Hold to sign & release' }); const bb = await btn.boundingBox();
await pg.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await pg.mouse.down(); await pg.waitForTimeout(1300); await pg.mouse.up();
await pg.getByText(/server token/).waitFor({ timeout: 8000 });
ok((await api('GET', '/loops/l1', null, T)).status === 'released', 'release gate publishes via one-time server approval token');
});
await part('Payout', '', async () => {
await pg.goto(`${base}/?s=Payout`, { waitUntil: 'networkidle' });
await pg.getByLabel('Custom amount').fill('500').catch(async () => { await pg.locator('input').last().fill('500'); });
const pb = await pg.getByRole('button', { name: 'Hold to sign request' }).boundingBox();
await pg.mouse.move(pb.x + pb.width / 2, pb.y + pb.height / 2); await pg.mouse.down(); await pg.waitForTimeout(1300); await pg.mouse.up();
await pg.getByText(/Payout requested|exceeds|Minimum/).first().waitFor({ timeout: 8000 });
const pays = (await api('GET', '/bootstrap', null, T)).payouts; ok(pays.some(p => p.amount === 500 && p.status === 'pending_review' && p.tokenId !== 'apr_seed2'), 'payout request created on server with approval token');
});
await part('NewPost', '', async () => {
await pg.goto(`${base}/?s=NewPost`, { waitUntil: 'networkidle' });
await pg.getByPlaceholder(/Say something real/).fill('E2E moment from the app #e2e'); await pg.getByRole('button', { name: 'Lens Festival' }).click(); await pg.getByRole('button', { name: 'Circle only' }).click(); await pg.getByRole('button', { name: 'Publish' }).click(); await pg.waitForTimeout(1800);
ok((await api('GET', '/bootstrap', null, T)).social.posts.some(p => p.text === 'E2E moment from the app #e2e' && p.mine && p.lens === 'festival' && p.audience === 'circle' && p.tags.includes('#e2e')), 'Creation Studio post (lens, #tag, Circle only) saved on server');
});
// ---- Chat module ----
await part('Home', '', async () => {
await pg.goto(`${base}/?s=Home`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(800);
await pg.getByRole('tab', { name: /^(Chat module|Hush)/ }).first().click(); await pg.getByText('Chats').first().waitFor({ timeout: 8000 }); ok(true, 'D-Switch opens the Chat module');
});
await part('ChatRoom', 'id=cv_u1', async () => {
await pg.goto(`${base}/?s=ChatRoom&id=cv_u1`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500);
await pg.getByLabel('Message', { exact: true }).fill('E2E chat hello'); await pg.getByLabel('Send', { exact: true }).click(); await pg.waitForTimeout(1500);
const msgs = await api('GET', '/conv/cv_u1/messages', null, T); ok(msgs.some(m => m.text === 'E2E chat hello' && m.from === 'me'), 'chat message saved via Chat module');
});
await part('ShareToChat', 'type=post&id=p2&title=x', async () => {
await pg.goto(`${base}/?s=ShareToChat&type=post&id=p2&title=x`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500);
await pg.locator('text=Aanya Rao >> visible=true').first().click(); await pg.waitForTimeout(1500);
ok((await api('GET', '/conv/cv_u1/messages', null, T)).some(m => m.kind === 'post' && m.ref?.id === 'p2'), 'Post2Chat shares a Social post into a chat');
});
await part('Friends', '', async () => {
await pg.goto(`${base}/?space=hush&s=Friends`, { waitUntil: 'networkidle' }); await pg.waitForTimeout(1500);
const inc = (await api('GET', '/friends', null, T)).incoming.length; if (!inc) return missed.push('Friends (nobody asks at the moment)'); await pg.getByRole('button', { name: 'Accept', exact: true }).filter({ visible: true }).first().click(); await pg.waitForTimeout(1200);
ok((await api('GET', '/friends', null, T)).incoming.length === inc - 1, 'accepting a friend request saved on server');
});
if (missed.length) console.log(`NOT COVERED, these can't be opened by address: ${missed.join(', ')}`);
const local = lock.check(); await b.close(); srv.close(); process.exit(!local ? 2 : fail ? 1 : missed.length && process.env.REACHABLE_ONLY !== '1' ? 2 : 0);

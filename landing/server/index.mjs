// Production server for the LoopVib website — zero dependencies (Node ≥ 20).
// - Serves the prerendered dist/ with production routing: /path → dist/path/index.html, unknown → 404.html (HTTP 404)
// - Security headers + Content-Security-Policy (hash of the inline theme script is computed at startup)
// - gzip / brotli compression and long-lived caching for hashed assets
// - POST /api/contact: validated, rate-limited, honeypot-protected contact form; stored as JSON lines and optionally
//   forwarded to a webhook (CONTACT_WEBHOOK_URL)
// - /api/vibeloop/*: same-origin proxy to the LoopVib API (VIBELOOP_API_ORIGIN) so web login works without CORS changes
// - GET /healthz
// Env: PORT, HOST, DIST_DIR, DATA_DIR, VIBELOOP_API_ORIGIN, CONTACT_WEBHOOK_URL, ALLOWED_ORIGINS (comma list), TRUST_PROXY=1
import { createServer, request as httpRequest } from 'node:http';
import { request as httpsRequest } from 'node:https';
import { readFile, appendFile, mkdir, open, rename, writeFile } from 'node:fs/promises';
import { createHash, randomUUID } from 'node:crypto';
import { extname, join, normalize, resolve } from 'node:path';
import { brotliCompressSync, gzipSync, constants as zc } from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { builtQuestions, dressed, llmsWith, sitemapAsked, wordsOf } from './words.mjs';

const HERE = fileURLToPath(new URL('.', import.meta.url));
export const config = () => ({
  port: Number(process.env.PORT || 8080),
  host: process.env.HOST || '0.0.0.0',
  dist: resolve(process.env.DIST_DIR || join(HERE, '../dist')),
  dataDir: resolve(process.env.DATA_DIR || join(HERE, '../data')),
  apiOrigin: (process.env.VIBELOOP_API_ORIGIN || '').replace(/\/$/, ''),
  webhook: process.env.CONTACT_WEBHOOK_URL || '',
  allowedOrigins: (process.env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).filter(Boolean),
  trustProxy: process.env.TRUST_PROXY === '1',
});

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.xml': 'application/xml; charset=utf-8', '.txt': 'text/plain; charset=utf-8', '.ico': 'image/x-icon', '.woff2': 'font/woff2' };
const COMPRESSIBLE = /^(text\/|application\/(json|xml|manifest)|image\/svg)/;

// ---------- contact validation (mirrors src/lib/validation.ts) ----------
export const TOPICS = new Set(['support', 'creators', 'business', 'advertising', 'safety', 'press', 'partners', 'other']);      // the same list as the form's (tests/server/contact_topics.test.mjs)
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
export function validateContact(b) {
  const e = {};
  const str = v => (typeof v === 'string' ? v.trim() : '');
  const name = str(b?.name), email = str(b?.email), topic = str(b?.topic), message = str(b?.message);
  if (!name || name.length > 80) e.name = 'Enter your name (up to 80 characters).';
  if (!EMAIL.test(email) || email.length > 200) e.email = 'Enter a valid email address.';
  if (!TOPICS.has(topic)) e.topic = 'Choose a topic.';
  if (message.length < 10 || message.length > 2000) e.message = 'Message must be 10–2,000 characters.';
  return { ok: Object.keys(e).length === 0, errors: e, value: { name, email, topic, message } };
}

// ---------- rate limiting (per IP, sliding window, in memory) ----------
const hits = new Map();
export function rateLimited(ip, limit = 5, windowMs = 10 * 60_000, now = Date.now()) {
  const arr = (hits.get(ip) || []).filter(t => now - t < windowMs);
  arr.push(now); hits.set(ip, arr);
  if (hits.size > 10_000) for (const [k, v] of hits) if (now - v[v.length - 1] > windowMs) hits.delete(k);
  return arr.length > limit;
}

function json(res, status, body, extra = {}) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...extra });
  res.end(JSON.stringify(body));
}

async function readBody(req, max = 16_384) {
  let size = 0; const chunks = [];
  for await (const c of req) { size += c.length; if (size > max) throw Object.assign(new Error('too large'), { status: 413 }); chunks.push(c); }
  return Buffer.concat(chunks).toString('utf8');
}

function clientIp(req, cfg) {
  if (cfg.trustProxy) { const f = req.headers['x-forwarded-for']; if (f) return String(f).split(',').pop().trim(); }      // the last one is what our own proxy saw; the ones before it are the caller's words
  return req.socket.remoteAddress || 'unknown';
}

function sameOrigin(req, cfg) {
  const origin = req.headers.origin;
  if (!origin) return true; // non-browser clients; still rate-limited and validated
  const host = req.headers['x-forwarded-host'] || req.headers.host;
  try { const o = new URL(origin); return o.host === host || cfg.allowedOrigins.includes(o.origin); } catch { return false; }
}

async function handleContact(req, res, cfg) {
  if (req.method !== 'POST') return json(res, 405, { detail: 'Method not allowed' }, { Allow: 'POST' });
  if (await sectionOff(cfg, 'contact')) return json(res, 404, { detail: 'Not found' });
  if (!sameOrigin(req, cfg)) return json(res, 403, { detail: 'Forbidden' });
  if (!String(req.headers['content-type'] || '').includes('application/json')) return json(res, 415, { detail: 'Send JSON' });
  if (rateLimited(clientIp(req, cfg))) return json(res, 429, { detail: 'Too many messages. Please try again in a few minutes.' }, { 'Retry-After': '600' });
  let body;
  try { body = JSON.parse(await readBody(req)); } catch (e) { return json(res, e.status || 400, { detail: e.status === 413 ? 'Message too large' : 'Invalid JSON' }); }
  if (typeof body?.company === 'string' && body.company.trim()) return json(res, 400, { detail: 'Your message could not be sent' }); // honeypot
  const v = validateContact(body);
  if (!v.ok) return json(res, 422, { detail: Object.values(v.errors)[0], errors: v.errors });
  const record = { id: randomUUID(), receivedAt: new Date().toISOString(), ...v.value, page: String(body.page || '').slice(0, 100), ipHash: createHash('sha256').update(clientIp(req, cfg)).digest('hex').slice(0, 16) };
  try {
    await mkdir(cfg.dataDir, { recursive: true });
    await appendFile(join(cfg.dataDir, 'contact-messages.jsonl'), JSON.stringify(record) + '\n', { mode: 0o600 });
  } catch (e) {
    console.error('[contact] store failed', e.message);
    return json(res, 503, { detail: 'We couldn\'t save your message. Please email us instead.' });
  }
  if (cfg.webhook) {
    fetch(cfg.webhook, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: `New LoopVib contact (${record.topic}) from ${record.name} <${record.email}>:\n${record.message}`, record }) })
      .catch(err => console.error('[contact] webhook failed', err.message));
  }
  console.log(`[contact] ${record.id} topic=${record.topic}`);
  return json(res, 201, { ok: true, id: record.id });
}

// CodeQL js/request-forgery: the outbound host is only ever the configured API origin (allow-list of one); http(s) only.
// Every address the website's own pages ask for, by method (tests/server/proxy_paths.test.mjs reads them from src/): an address missing here answers 404, and
// the page then quietly falls back to its built-in words, so a staff switch or text would never reach the live site (found live, 15 Dec 2026).
const PROXY_GET = ['/app-config', '/_site/apps.json', '/plain-names', '/web-properties', '/legal/company', '/public/legal', '/public/promos/web', '/public/learn-route/categories', '/public/help/ask', '/public/help/ask/status', '/public/taglines', '/public/member-count', '/public/festival', '/health/ready', '/status/public', '/ads/web/web_landing'];      // vl9: member-count (landingCounter) and health (landingStatus), both OFF. status/public: the parts on /status (statusPage, OFF).      // taglines: the headline line, only when the admin's switch is on (19 Dec)
const PROXY_POST = ['/auth/login', '/auth/signup', '/auth/logout', '/auth/mfa/verify', '/public/help/ask/vote', '/public/site/visit', '/public/promos/count', '/client-errors', '/ads/web/event'];      // website faults reach the error desk (deep test 20 Dec: was 404 through this proxy)
const POLICY = ['/pages/privacy', '/pages/terms'];      // the two policies staff publish; the pages keep their own words as the fallback
// The small picture beside the festival line (/public/festival names it): one file of one folder, letters and digits only, nothing after it. {mark} is the fingerprint of the set, so it may be kept long.
const FEST_PIC = /^\/live-engine\/([A-Za-z0-9]{4,64})\/fest\/([A-Za-z0-9_-]{1,64})\.webp$/;
export const proxied = (method, path) => (method === 'GET' && FEST_PIC.test(path)) || (method === 'GET' ? [...PROXY_GET, ...POLICY] : method === 'POST' ? PROXY_POST : []).includes(path);
const PROXY_PATHS = [...PROXY_GET, ...PROXY_POST, ...POLICY];
export function proxyTarget(path, apiOrigin) {
  let base;
  try { base = new URL(apiOrigin); } catch { return null; }
  if (!['http:', 'https:'].includes(base.protocol)) return null;
  const s = String(path); const q = s.indexOf('?');
  const pic = FEST_PIC.exec(s); if (pic) return new URL(`/live-engine/${pic[1]}/fest/${pic[2]}.webp`, base.origin);
  const fixed = PROXY_PATHS.find(p => p === (q < 0 ? s : s.slice(0, q)));   // the path is one of our own constants, never the caller's text
  if (!fixed) return null;
  const out = new URL(fixed, base.origin);
  if (q >= 0) out.search = s.slice(q);
  return out;
}

// The answers every visitor gets alike, on every page. Asked once for all of them and kept 15 seconds, so a busy day asks our API a few times a minute and
// not once per visitor. While the API restarts or fails, the last good answer (at most 10 minutes old) stays. A signed-in request is never answered from here.
export const SHARED = ['/app-config', '/web-properties', '/plain-names', '/legal/company', '/public/legal', '/_site/apps.json', '/public/taglines?place=website', '/public/help/ask/status', '/public/festival'];
const SHARED_MS = 15_000, LAST_GOOD_MS = 10 * 60_000, PAUSE_MS = 5_000;      // PAUSE: after a failure nobody waits for the next try
const answers = new Map();      // address → { last, good, failed, asking }
export const _resetShared = () => answers.clear();
/** The website reads two things from the app's settings: the assistant's words, and which switches are on. The whole answer is 130 KB; this is 8. */
export function smallConfig(text) {
  try { const j = JSON.parse(text); return JSON.stringify({ assistant: j.assistant, features: Object.fromEntries(Object.entries(j.features ?? {}).filter(([, v]) => v === true)) }); } catch { return text; }
}
async function askShared(address, cfg) {
  const r = await fetch(proxyTarget(address, cfg.apiOrigin), { headers: { accept: 'application/json' }, signal: AbortSignal.timeout(8000) });
  const text = await r.text();
  return { at: Date.now(), status: r.status, type: r.headers.get('content-type') || 'application/json', text: r.ok && address === '/app-config' ? smallConfig(text) : text };
}
export async function sharedAnswer(address, cfg, now = Date.now()) {
  const k = `${cfg.apiOrigin} ${address}`; const a = answers.get(k) ?? {}; answers.set(k, a);
  if (a.last && now - a.last.at < SHARED_MS) return a.last;
  const lastGood = () => (a.good && now - a.good.at < LAST_GOOD_MS ? a.good : null);
  if (a.failed && now - a.failed < PAUSE_MS) return lastGood();
  a.asking ??= askShared(address, cfg).finally(() => { a.asking = null; });
  let got = null; try { got = await a.asking; } catch { /* no answer */ }
  if (!got || got.status >= 500 || got.status === 429 || !/json/.test(got.type)) { a.failed = now; return lastGood(); }
  a.last = got; a.failed = 0; if (got.status < 300) a.good = got;
  return got;
}

async function proxyApi(req, res, cfg) {
  if (!cfg.apiOrigin) return json(res, 503, { detail: 'LoopVib accounts are not connected on this site.' });
  const path = req.url.replace(/^\/api\/vibeloop/, '') || '/';
  const bare = path.split('?')[0];
  if (!proxied(req.method, bare)) return json(res, 404, { detail: 'Not found' });
  const part = { '/auth/login': 'login', '/auth/mfa/verify': 'login', '/auth/signup': 'signup' }[bare];
  if (part && await sectionOff(cfg, part)) { req.resume(); return json(res, 404, { detail: 'Not found' }); }
  const target = proxyTarget(path, cfg.apiOrigin);
  if (!target) return json(res, 404, { detail: 'Not found' });
  if (req.method === 'GET' && !req.headers.authorization && SHARED.includes(path)) {
    const a = await sharedAnswer(path, cfg);
    if (!a) return json(res, 502, { detail: 'LoopVib is having trouble right now. Please try again shortly.' });
    res.writeHead(a.status, { 'Content-Type': a.type, 'Cache-Control': 'no-store' }); return res.end(a.text);
  }
  const headers = { 'content-type': req.headers['content-type'] || 'application/json', accept: 'application/json', 'x-forwarded-for': clientIp(req, cfg) };
  if (req.headers.authorization) headers.authorization = req.headers.authorization;
  const fwd = (target.protocol === 'https:' ? httpsRequest : httpRequest)(target, { method: req.method, headers, timeout: 15_000 }, r => {
    res.writeHead(r.statusCode || 502, { 'Content-Type': r.headers['content-type'] || 'application/json', 'Cache-Control': (FEST_PIC.test(path) && r.statusCode === 200 && r.headers['cache-control']) || 'no-store' });
    r.pipe(res);
  });
  fwd.on('timeout', () => fwd.destroy(new Error('timeout')));
  fwd.on('error', () => { if (!res.headersSent) json(res, 502, { detail: 'LoopVib is having trouble right now. Please try again shortly.' }); });
  req.pipe(fwd);
}

// A member's post, profile or invite link, and the two files phones read to open such links in the installed app, live on the API's public pages (/_site).
// The marketing pages have none of them, so before this every shared link answered "page not found" (found live, 15 Dec 2026).
// The blog and the price page are public pages of the API too (staff write the posts and set the plans in admin); switched off or empty, they answer 404.
const MEMBER = [/^\/pricing$/, /^\/blog(?:\/[a-z0-9-]{1,80})?$/, /^\/p\/[A-Za-z0-9_-]{1,64}(?:\/captions\.vtt)?$/, /^\/@[A-Za-z0-9._-]{1,64}$/, /^\/qr\/[A-Za-z0-9_-]{10,64}$/, /^\/form\/[A-Za-z0-9_-]{8,40}$/, /^\/embed\/p\/[A-Za-z0-9_-]{1,64}$/, /^\/player\.js$/, /^\/\.well-known\/(?:assetlinks\.json|apple-app-site-association)$/,
  // 26 Dec: what those pages load and link to, and every other page people are given an address of (a business's page, a member's site, an invitation, the notes of a call).
  // Here they all ended in "page not found": also the picture and the tab icon of a shared link, and its search box. backend/tests/test_site_addresses.py holds this list against the API's own pages.
  /^\/(?:site\.js|og\.png|manifest\.webmanifest|sitemap-pages\.xml)$/, /^\/(?:search|watch|flicks|trending|categories|communities|calm|videos|ad-library|transparency)$/, /^\/(?:c|festival)\/[A-Za-z0-9-]{1,60}$/,
  /^\/help\/[a-z0-9-]{1,80}$/, /^\/(?:l|call|invitation)\/[A-Za-z0-9_-]{1,64}$/, /^\/open\/[pu]\/[A-Za-z0-9._-]{1,64}$/, /^\/b\/[A-Za-z0-9_-]{1,64}(?:\/ad\/[A-Za-z0-9_-]{1,64})?$/, /^\/s\/[A-Za-z0-9_-]{1,64}(?:\/file\/[a-z0-9]{2,8})?$/];
// What a visitor sends from them: an ad that was seen, a report, an answer to an invitation, a message to a site's owner.
const SENT = [/^\/ad$/, /^\/report\/[A-Za-z0-9_-]{1,64}$/, /^\/invitation\/[A-Za-z0-9_-]{1,64}\/(?:reply|report)$/, /^\/s\/[A-Za-z0-9_-]{1,64}\/form$/];
// The settings in an address that go along, each only in its own shape. exp and sig open a private file for a few minutes; without them it stays closed.
const ASK = { look: /^(?:light|dark|glass)$/, get: /^1$/, q: /^[^\u0000-\u001f]{1,60}$/, type: /^(?:all|videos|people)$/, tab: /^[a-z]{2,10}$/, page: /^\d{1,2}$/, part: /^1$/, lang: /^[a-z]{2,3}$/, state: /^[A-Z]{2,3}$/, exp: /^\d{1,12}$/, sig: /^[0-9a-f]{1,64}$/, w: /^\d{1,5}$/, e: /^\d{1,12}$/, end: /^\d{1,6}(?:\.\d{1,2})?$/, t: /^(?:\d{1,6}(?:\.\d{1,2})?|[0-9a-f]{16,64})$/ };
// The photos and videos on those pages: the API decides who may see a file (a visitor gets only what is open to everybody); here it only passes through.
const FILES = [/^\/media\/[A-Za-z0-9_-]{6,64}\.[a-z0-9]{2,5}$/, /^\/hls\/[A-Za-z0-9_-]{6,64}\/(?:master|\d{3,4})(?:_\d{3,5})?\.(?:m3u8|ts)$/];
const fileOf = path => FILES.some(r => r.test(path));
export const memberPath = (path, method = 'GET') => method === 'POST' ? SENT.some(r => r.test(path)) : MEMBER.some(r => r.test(path)) || fileOf(path);
const KEEP = ['content-length', 'content-range', 'accept-ranges', 'etag', 'last-modified', 'location', 'content-type', 'cache-control', 'x-robots-tag', 'referrer-policy', 'vary', 'content-language'];
async function memberPage(req, res, cfg) {
  const [path, q] = req.url.split('?'); const asks = new URLSearchParams(q || ''), sends = req.method === 'POST', size = Number(req.headers['content-length'] ?? NaN);
  if (sends && !(size >= 0 && size <= 8192)) return json(res, 413, { detail: 'Too much text' });
  const file = fileOf(path); const api = new URL(cfg.apiOrigin).origin;
  const safe = path.split('/').map(x => encodeURIComponent(x).replace(/%40/g, '@')).join('/');
  const to = new URL(`${api}${file ? '' : '/_site'}${safe}`);   // the host is always ours, and no part of the path can leave its place
  if (to.origin !== api) return json(res, 404, { detail: 'Not found' });
  for (const [k, shape] of Object.entries(ASK)) if (shape.test(asks.get(k) ?? '')) to.searchParams.set(k, asks.get(k));
  const fwd = (to.protocol === 'https:' ? httpsRequest : httpRequest)(to, { method: req.method, timeout: 15_000, headers: { 'user-agent': req.headers['user-agent'] || '', accept: '*/*', 'x-forwarded-for': clientIp(req, cfg), ...(sends ? { 'content-type': req.headers['content-type'] || 'application/json', 'content-length': size } : {}), ...(file ? Object.fromEntries(['range', 'if-range', 'if-none-match'].filter(k => req.headers[k]).map(k => [k, req.headers[k]])) : {}) } }, r => {
    const h = Object.fromEntries(KEEP.filter(k => r.headers[k]).map(k => [k, r.headers[k]]));
    if (/html/.test(h['content-type'] || '')) h['Content-Security-Policy'] = `default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' https: ${to.origin}; media-src 'self' https: ${to.origin}; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors ${path.startsWith('/embed/') ? '*' : "'none'"}`;
    if (file) { h['Content-Security-Policy'] = "default-src 'none'; sandbox"; h['X-Content-Type-Options'] = 'nosniff'; }
    // An address nobody has (an old or mistyped shared link): the API says so in a machine's words. A visitor gets the website's own "not found" page (live walk, 27 Dec).
    if (r.statusCode === 404 && !sends && !file && !/html/.test(h['content-type'] || '') && !/^\/\.well-known\/|\.(?:js|json|xml|vtt|png|webmanifest)$/.test(path)) { r.resume(); return void lost(req, res, cfg).catch(() => { if (!res.headersSent) json(res, 404, { detail: 'Not found' }); }); }
    res.writeHead(r.statusCode || 502, h); r.pipe(res); res.on('close', () => r.destroy());
  });
  fwd.on('timeout', () => fwd.destroy(new Error('timeout')));
  fwd.on('error', () => { if (!res.headersSent) json(res, 502, { detail: 'LoopVib is having trouble right now. Please try again shortly.' }); });
  if (sends) req.pipe(fwd); else fwd.end();
}

/** The website's own "not found" page, for an address that is handed on and that nobody has. */
async function lost(req, res, cfg) {
  const f = await loadFile(join(cfg.dist, '404.html')); if (!f) return json(res, 404, { detail: 'Not found' });
  res.writeHead(404, { 'Content-Type': f.type, 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex', 'Content-Security-Policy': await csp(cfg), 'Content-Length': f.body.length }); res.end(req.method === 'HEAD' ? undefined : f.body);
}

let cspCache;
export const _resetCsp = () => { cspCache = undefined; };
export async function csp(cfg) {
  if (cspCache) return cspCache;
  let hashes = [];
  try {
    const html = await readFile(join(cfg.dist, 'index.html'), 'utf8');
    hashes = [...html.matchAll(/<script(\s[^>]*)?>([\s\S]*?)<\/script[^>]*>/gi)].filter(m => !/\bsrc\s*=/i.test(m[1] || '')).map(m => [m[0], m[2]]).map(m => `'sha256-${createHash('sha256').update(m[1]).digest('base64')}'`);
  } catch { /* no build yet */ }
  const api = (() => { try { const u = cfg.apiOrigin ? new URL(cfg.apiOrigin) : null; return u?.protocol === 'https:' ? u.origin : ''; } catch { return ''; } })();
  return (cspCache = [
    "default-src 'self'", `script-src 'self' ${hashes.join(' ')}`.trim(), "style-src 'self' 'unsafe-inline'", `img-src 'self' data: ${api}`.trim(),
    // The pages call the API through this server's own proxy (/api/vibeloop, same origin: VITE_API_BASE_URL=/api/vibeloop in both compose files),
    // so 'self' covers them. The API origin is added only when it is a public https address (never the inner name http://api:8000, which no browser can open) for a build whose VITE_API_BASE_URL is a full https address.
    "font-src 'self'", `connect-src 'self' ${api}`.trim(),
    "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self' mailto:", "object-src 'none'",
  ].join('; '));
}

// R160: pages staff hid in admin Websites (site_look hidePages, landing only). The built files still exist, so the server answers 404 for them and leaves
// them out of sitemap.xml, as the app does: search engines drop them. Asked from the API at most once a minute; no API, or it fails: the last answer stays.
export const HIDEABLE = ['features', 'products', 'creators', 'business', 'advertisers', 'about'];
// Admin Switch Desk (features.landingContact/Login/Signup/Tour/Faq/OtherApps, released, ON): parts the admin switched off. Contact, login and signup
// are pages too: hidden like the pages above, and their form posts are refused here (the API's own sign-in and sign-up rules still apply to the app).
export const SECTIONS = ['contact', 'login', 'signup', 'tour', 'faq', 'otherApps'];
const SECTION_PAGES = ['contact', 'login', 'signup'];
/** The products behind the admin's main switches, with their pages (same list in src/lib/siteLook.ts). Off: the pages answer 404 and leave the sitemap. */
export const PRODUCTS = {
  glow: ['/features/glow', '/features/blinks', '/features/loops', '/features/vibe-studio', '/features/festcraft', '/features/feed-dial', '/creators', '/login/glow'],
  hush: ['/features/hush', '/features/vault', '/features/moods', '/features/hoods', '/login/hush'],
  raji: ['/features/raji'],
  myDay: ['/features/my-day'],
  ads: ['/advertisers'],
  adsApp: [],
  adsWeb: [],
  statePages: ['/in'],      // next phase 57: one page per state, OFF
  // Pages with a switch of their own, all OFF. Before 26 Dec they answered 200 with "We couldn't find that page" and stood in the sitemap.
  compare: ['/compare'],
  press: ['/press'],
  status: ['/status'],
  accessibility: ['/accessibility'],
  stories: ['/stories'],
  partners: ['/partners'],
  search: ['/find'],
  enterprise: ['/enterprise'],
};
// Owner 19 Dec: "admin off, not shown; not shown by default". Until the API has answered once, every product behind a main switch is
// treated as OFF (its pages 404 and leave the sitemap); after that the last answer stays, as before.
const CLOSED = () => ({ at: 0, pages: Object.values(PRODUCTS).flat().map(x => x.slice(1)), staff: [], off: [], gone: Object.keys(PRODUCTS), words: wordsOf(null) });
let hidden = CLOSED();
/** Is this address inside one of the hidden pages ("features" hides "/features/hush", "features/raji" only itself)? */
export const isHidden = (rel, pages) => { const p = rel.replace(/^[/\\]+/, '').replace(/\\/g, '/').replace(/\/index\.html$/i, ''); return pages.some(h => p === h || p.startsWith(h + '/')); };
/** Is this part switched off? Asks with hiddenPages (at most once a minute; no answer: the last one stays). */
export async function sectionOff(cfg, part, now = Date.now()) { await hiddenPages(cfg, now); return hidden.off.includes(part); }
export async function hiddenPages(cfg, now = Date.now()) {
  // No admin address set (a build check or a copy without the app): the build's own pages are shown. With one set, nothing of a product shows until it answers.
  if (!cfg.apiOrigin) { if (!hidden.at) hidden = { at: 1, pages: [], staff: [], off: [], gone: [], words: wordsOf(null) }; return hidden.pages; }
  if (now - hidden.at < 60_000) return hidden.pages;
  const first = !hidden.at; hidden.at = now;
  if (first) await remembered(cfg);
  let known = false;
  try {
    const r = await fetch(`${cfg.apiOrigin}/web-properties`, { headers: { accept: 'application/json' }, signal: AbortSignal.timeout(3000) });
    const j = r.ok ? await r.json() : null; const l = Array.isArray(j) ? j.find(x => x?.key === 'landing')?.look : null;
    const p = Array.isArray(j) ? j.find(x => x?.key === 'landing') : null;
    if (r.ok) {
      hidden.off = (Array.isArray(p?.off) ? p.off : []).filter(x => typeof x === 'string' && SECTIONS.includes(x));
      hidden.gone = (Array.isArray(p?.modulesOff) ? p.modulesOff : []).filter(x => typeof x === 'string' && Object.hasOwn(PRODUCTS, x));
      hidden.staff = (Array.isArray(l?.hidePages) ? l.hidePages : []).filter(x => typeof x === 'string' && HIDEABLE.includes(x));
      hidden.words = wordsOf(l);
      hidden.ring = p?.ring === true && !hidden.gone.some(x => x === 'glow' || x === 'hush');      // features.landingRing; the page itself decides again (lib/siteLook.ts ringOn)
      hidden.pages = pagesOf(hidden); known = true;
      await remember(cfg);
    }
  } catch { /* the last answer stays */ }
  if (!known) hidden.at = now - 55_000;      // no answer: asked again in 5 seconds, not in a minute
  return hidden.pages;
}
const pagesOf = h => [...h.staff, ...h.off.filter(x => SECTION_PAGES.includes(x)), ...h.gone.flatMap(k => PRODUCTS[k]).map(x => x.slice(1))];
/** The last answer, kept in DATA_DIR. A release starts this website and the API together, and the API takes longer: without it every product page answered
 *  "not found" until the API was up, to visitors and to search engines. Names we don't know are left out, as in an answer from the API. */
const KEPT = 'last-switches.json', NONE = JSON.stringify(wordsOf(null)); let written = '';
async function remembered(cfg) {
  try {
    const k = JSON.parse(await readFile(join(cfg.dataDir, KEPT), 'utf8')); const list = (v, ok) => (Array.isArray(v) ? v : []).filter(x => typeof x === 'string' && ok(x));
    if (!Array.isArray(k?.gone) || !Array.isArray(k.off) || !Array.isArray(k.staff)) return;
    hidden.staff = list(k.staff, x => HIDEABLE.includes(x)); hidden.off = list(k.off, x => SECTIONS.includes(x)); hidden.gone = list(k.gone, x => Object.hasOwn(PRODUCTS, x)); hidden.words = wordsOf(k.words); hidden.pages = pagesOf(hidden);
  } catch { /* nothing kept yet: every product stays closed until the first answer */ }
}
async function remember(cfg) {
  const text = JSON.stringify({ staff: HIDEABLE.filter(x => hidden.staff.includes(x)), off: SECTIONS.filter(x => hidden.off.includes(x)), gone: Object.keys(PRODUCTS).filter(x => hidden.gone.includes(x)), ...(JSON.stringify(hidden.words) === NONE ? {} : { words: hidden.words }) }); if (text === written || !cfg.dataDir) return;
  try { await mkdir(cfg.dataDir, { recursive: true }); const to = join(cfg.dataDir, KEPT), part = `${to}.${process.pid}`; await writeFile(part, text, { mode: 0o600 }); await rename(part, to); written = text; } catch { /* a read-only copy: asked again after the next restart */ }
}
export const _resetHidden = () => { hidden = CLOSED(); written = ''; made.clear(); };
/** sitemap.xml without the hidden pages' entries. */
const esc = p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
/** sitemap.xml without the hidden pages: whole <url> blocks whose <loc> is the page or under it, on one line or many (vibeloop5). */
export const sitemapWithout = (xml, pages) => !pages.length ? xml
  : xml.replace(new RegExp(`[ \\t]*<url>(?:(?!</url>)[\\s\\S])*?<loc>[^<]*/(?:${pages.map(esc).join('|')})(?:/[^<]*)?</loc>[\\s\\S]*?</url>[ \\t]*\\n?`, 'g'), '');
/** llms.txt without the lines that name a hidden page (a link to it or its address). */
export const llmsWithout = (txt, pages) => { if (!pages.length) return txt;
  const names = new RegExp(`(?:\\]\\(|https?://[^\\s)]*)/(?:${pages.map(esc).join('|')})(?:[/)\\s#?]|$)`), lines = txt.split('\n'), out = [];
  // llms-full.txt tells about a part under "### name" with its address on a "URL:" line: the whole part goes, not only that line (live walk, 27 Dec: RAJI and My Day stood there while off)
  for (let i = 0; i < lines.length; i++) { if (lines[i].startsWith('### ') && lines[i + 1]?.startsWith('URL: ') && names.test(lines[i + 1])) { i++; while (i + 1 < lines.length && !/^#{2,3} /.test(lines[i + 1])) i++; continue; } if (!names.test(lines[i])) out.push(lines[i]); }
  return out.join('\n'); };

const fileCache = new Map();
async function loadFile(path) {
  const fh = await open(path, 'r').catch(() => null);     // open first, then ask the open file: no gap between the check and the read
  if (!fh) return null;
  let s, body;
  try {
    s = await fh.stat();
    if (!s.isFile()) return null;
    const hit = fileCache.get(path);
    if (hit && hit.mtime === s.mtimeMs) return hit;
    body = await fh.readFile();
  } finally { await fh.close(); }
  const type = TYPES[extname(path)] || 'application/octet-stream';
  const entry = { ...packed(body, type), mtime: s.mtimeMs };
  if (fileCache.size < 500) fileCache.set(path, entry);
  return entry;
}
/** A body with its name for "not changed" and its compressed copies. */
function packed(body, type) {
  const entry = { body, type, etag: `"${createHash('sha1').update(body).digest('base64url')}"` };
  if (COMPRESSIBLE.test(type) && body.length > 1024) {
    entry.br = brotliCompressSync(body, { params: { [zc.BROTLI_PARAM_QUALITY]: 10 } });
    entry.gz = gzipSync(body, { level: 9 });
  }
  return entry;
}

/** "/x" without slashes (or %2f) at the end and with exactly one at the start. A loop, not a pattern: a pattern takes seconds on an address with thousands of slashes. */
/** The page address for a request that names the page's file (/features/index.html → /features, /index.html → /); null for anything else. */
export function pageAddress(pathname) {
  const m = /^(.*)\/index\.html$/i.exec(pathname);
  return m ? oneSlash(m[1] + '/') : null;
}
export function oneSlash(p) {
  let a = 0, b = p.length;
  while (a < b && (p[a] === '/' || p[a] === '\\')) a++;
  for (;;) { if (b > a && p[b - 1] === '/') b--; else if (b - a >= 3 && p.slice(b - 3, b).toLowerCase() === '%2f') b -= 3; else break; }
  return '/' + p.slice(a, b);
}

/** Short addresses people type or that older links use, and the page each one means. Only used when the website has no page of its own there. */
const SHORT = { '/hush': '/features/hush', '/glow': '/features/glow', '/app': '/download', '/ads': '/advertisers', '/legal/privacy': '/privacy', '/legal/terms': '/terms' };
export const shortAddress = p => (Object.hasOwn(SHORT, p.toLowerCase()) ? SHORT[p.toLowerCase()] : null);

/** The file with what staff set in the admin: the products that are off, hidden pages, search words and questions. Made once for each change, not for each visitor; the file as built stays in fileCache. */
const made = new Map();
async function asStaffHaveIt(cfg, file, rel, hide) {
  const key = JSON.stringify([file.etag, hide, hidden.gone, hidden.words, hidden.ring]); const hit = made.get(rel); if (hit?.key === key) return hit.file;
  const was = file.body.toString('utf8'); let text = was;
  if (rel === '/sitemap.xml') text = sitemapAsked(sitemapWithout(was, hide), hidden.words);
  else if (rel === '/llms.txt') text = llmsWithout(was, hide);
  else if (rel === '/llms-full.txt') { const help = await loadFile(join(cfg.dist, 'help/index.html')); text = llmsWith(llmsWithout(was, hide), help ? builtQuestions(help.body.toString('utf8')) : [], hidden.words); }
  else {      // the page is built once with every product: say which are off, so the styles hide them before the script has run
    if (hidden.gone.length) text = text.replace(/<html([^>]*)>/, (_, a) => `<html${a} data-off="${hidden.gone.join(' ')}">`);
    if (hidden.ring && (rel === '/' || rel === '/index.html')) text = text.replace(/<html([^>]*)>/, (_, a) => `<html${a} data-ring="soon">`);      // the new look: no flash of the present first screen
    text = dressed(text, rel, hidden.words);
  }
  const now = text === was ? file : packed(Buffer.from(text), file.type);
  if (made.size < 500 || made.has(rel)) made.set(rel, { key, file: now });
  return now;
}

async function serveStatic(req, res, cfg) {
  if (req.method !== 'GET' && req.method !== 'HEAD') { res.writeHead(405, { Allow: 'GET, HEAD' }); return res.end(); }
  const url = new URL(req.url, 'http://x');
  let rel;
  try { rel = normalize(decodeURIComponent(url.pathname)).replace(/^(\.\.[/\\])+/, ''); } catch { rel = '/'; }
  const abs = join(cfg.dist, rel);
  if (!abs.startsWith(cfg.dist)) { res.writeHead(400); return res.end(); }
  // Trailing-slash URLs redirect to the canonical form (/about/ → /about).
  if (rel.length > 1 && rel.endsWith('/')) {      // the address as it was sent, behind exactly one slash: "/%5Cevil.example/" must never become "/\\evil.example", which a browser reads as another site
    res.writeHead(301, { Location: oneSlash(url.pathname) + url.search }); return res.end();
  }
  // A page has one address: /features/index.html goes to /features (the file's own address made the page draw twice, with a script error).
  const plain = pageAddress(url.pathname);
  if (plain) { res.writeHead(301, { Location: plain + url.search }); return res.end(); }
  const hide = await hiddenPages(cfg);
  let file = isHidden(rel, hide) ? null : await loadFile(abs) || await loadFile(join(abs, 'index.html'));
  if (!file && rel === '/favicon.ico') file = await loadFile(join(cfg.dist, 'favicon.png'));      // browsers and readers ask for this name by themselves; it answered "not found" (live walk, 27 Dec)
  const meant = file ? null : shortAddress(url.pathname);
  if (meant && !isHidden(meant, hide) && await loadFile(join(cfg.dist, meant, 'index.html'))) { res.writeHead(302, { Location: meant + url.search }); return res.end(); }
  let status = 200;
  if (file && (rel === '/sitemap.xml' || rel === '/llms.txt' || rel === '/llms-full.txt' || file.type.startsWith('text/html'))) file = await asStaffHaveIt(cfg, file, rel, hide);
  if (!file) { file = await loadFile(join(cfg.dist, '404.html')); status = 404; }
  if (!file) { res.writeHead(404, { 'Content-Type': 'text/plain' }); return res.end('Not found'); }
  const immutable = rel.startsWith('/assets/');
  const headers = {
    'Content-Type': file.type, ETag: file.etag, Vary: 'Accept-Encoding',
    'Cache-Control': immutable ? 'public, max-age=31536000, immutable' : file.type.startsWith('text/html') ? 'public, max-age=0, must-revalidate' : 'public, max-age=86400',
  };
  if (file.type.startsWith('text/html')) headers['Content-Security-Policy'] = await csp(cfg);
  if (status === 200 && req.headers['if-none-match'] === file.etag) { res.writeHead(304, headers); return res.end(); }
  const enc = String(req.headers['accept-encoding'] || '');
  let body = file.body;
  if (file.br && /\bbr\b/.test(enc)) { body = file.br; headers['Content-Encoding'] = 'br'; }
  else if (file.gz && /\bgzip\b/.test(enc)) { body = file.gz; headers['Content-Encoding'] = 'gzip'; }
  headers['Content-Length'] = body.length;
  res.writeHead(status, headers);
  res.end(req.method === 'HEAD' ? undefined : body);
}

const SECURITY = {
  'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin', 'X-Frame-Options': 'DENY',
  'Strict-Transport-Security': 'max-age=63072000; includeSubDomains; preload', 'Cross-Origin-Opener-Policy': 'same-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(), interest-cohort=()',
};

export function createApp(cfg = config()) {
  return createServer(async (req, res) => {
    for (const [k, v] of Object.entries(SECURITY)) res.setHeader(k, v);
    try {
      const path = (req.url || '/').split('?')[0];
      if (path === '/healthz') return json(res, 200, { ok: true });
      if (path === '/get/app.json') return json(res, 200, {});      // no app file put here (the real one is served in front of us): the page says so
      if (path === '/api/contact') return await handleContact(req, res, cfg);
      if (path.startsWith('/api/vibeloop/')) return await proxyApi(req, res, cfg);
      if (path.startsWith('/api/')) return json(res, 404, { detail: 'Not found' });
      if (cfg.apiOrigin && ['GET', 'HEAD', 'POST'].includes(req.method) && memberPath(path, req.method)) return await memberPage(req, res, cfg);
      return await serveStatic(req, res, cfg);
    } catch (e) {
      console.error('[server]', e);
      if (!res.headersSent) json(res, 500, { detail: 'Server error' });
    }
  });
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const cfg = config();
  createApp(cfg).listen(cfg.port, cfg.host, () => console.log(`LoopVib website on http://${cfg.host}:${cfg.port} (dist: ${cfg.dist})`));
}

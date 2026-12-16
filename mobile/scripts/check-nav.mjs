// EM-24-007 navigation check (static, runs in CI next to the type check): every screen the app navigates to is
// registered, and every screen in src/navigation/routes.ts (the screenshot / web-crawl list) is registered.
// Registered = keys of STACK, SOCIAL_TABS, CHAT_TABS in App.tsx + explicit <X.Screen name="…"> + ADDON_SCREENS
// (every extras module's `export const SCREENS = {…}` + the extra names merged in src/screens/extras/index.ts).
// Usage (from mobile/): node scripts/check-nav.mjs   — exit 1 lists the broken names.
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const read = p => readFileSync(p, 'utf8');
const walk = d => readdirSync(d).flatMap(f => {
  const p = join(d, f);
  return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(f) ? [p] : [];
});
// Top-level keys of an object literal body: `Key: value` or shorthand `Key`.
function keysOf(body) {
  const out = new Set(); let depth = 0, tok = '';
  const flush = () => { const m = tok.trim().match(/^([A-Z][A-Za-z0-9]*)\s*(?::|$)/); if (m) out.add(m[1]); tok = ''; };
  for (const ch of body) {
    if ('({['.includes(ch)) depth++;
    if (')}]'.includes(ch)) depth--;
    if (depth === 0 && (ch === ',' || ch === '\n')) { flush(); continue; }
    if (depth === 0) tok += ch;
  }
  flush(); return out;
}
function block(src, start) {
  const at = src.indexOf(start); if (at < 0) return '';
  const i = src.indexOf('{', at); let d = 0;
  for (let j = i; j < src.length; j++) { if (src[j] === '{') d++; if (src[j] === '}' && --d === 0) return src.slice(i + 1, j); }
  return '';
}

const app = read('App.tsx');
const reg = new Set([...keysOf(block(app, 'const STACK')), ...keysOf(block(app, 'const SOCIAL_TABS')), ...keysOf(block(app, 'const CHAT_TABS'))]);
for (const m of app.matchAll(/\.Screen\s+name="([A-Za-z0-9]+)"/g)) reg.add(m[1]);
const files = walk('src');
for (const f of files.filter(f => f.includes(join('screens', 'extras')))) {
  const s = read(f);
  if (s.includes('export const SCREENS')) for (const k of keysOf(block(s, 'export const SCREENS'))) reg.add(k);
}
const ixPath = ['src/screens/extras/index.ts', 'src/screens/extras/index.tsx'].find(existsSync);
if (ixPath) {
  const ix = read(ixPath);
  for (const m of ix.matchAll(/\.\.\.ALL\.map\([^)]*\),\s*\{([^}]*)\}/g)) for (const k of keysOf(m[1])) reg.add(k);
  for (const m of ix.matchAll(/ADDON_SCREENS(?:\.|\[')([A-Z][A-Za-z0-9]+)'?\]?\s*=/g)) reg.add(m[1]);
  for (const m of ix.matchAll(/Object\.assign\(ADDON_SCREENS,\s*\{([^}]*)\}\)/g)) for (const k of keysOf(m[1])) reg.add(k);
}

const src = [app, ...files.map(read)].join('\n');
const targets = new Set([...src.matchAll(/navigate\(\s*'([A-Z][A-Za-z0-9]+)'/g)].map(m => m[1]));
// navigate(cond ? 'A' : 'B'): both names, or a wrong one hides behind the condition
for (const m of src.matchAll(/navigate\(([^,()]*\?[^,()]*)[,)]/g)) for (const x of m[1].matchAll(/[?:]\s*'([A-Z][A-Za-z0-9]+)'/g)) targets.add(x[1]);
const listed = new Set([...read('src/navigation/routes.ts').matchAll(/name: '([A-Za-z0-9]+)'/g)].map(m => m[1]));
// Screens named in data (route: 'X', screen: 'X') are opened the same way. OPTIONAL: rows whose screen hides them when it isn't registered.
const OPTIONAL = { 'NavV2Hubs.tsx': ['ProHome', 'Jobs', 'MyReceipts'] };
const inData = new Map();
for (const f of files) for (const m of read(f).matchAll(/(?<![\w$])['"]?(?:route|screen)['"]?\s*:\s*(['"`])([A-Z][A-Za-z0-9]+)\1/g)) if (!(OPTIONAL[f.split(/[\\/]/).pop()] ?? []).includes(m[2])) inData.set(m[2], f);
for (const t of inData.keys()) targets.add(t);
// Screens the server names in notices and pushes (route="X", "route": "X"): a wrong name is a notification that opens nothing.
// A name in pushOpen's ROUTE_ALIAS counts as the screen it opens. ELSEWHERE: the screen is written in another kept branch (480ee30ce, 178d558cc) and joins later; then take it out.
const ELSEWHERE = ['OrgInvites', 'Internships', 'Chat', 'New'];      // New: the word for an open support ticket, not a screen.  Chat: not a notice; the ad's answer, which the app opens by its convId
const alias = Object.fromEntries([...(existsSync('src/lib/pushOpen.ts') ? block(read('src/lib/pushOpen.ts'), 'ROUTE_ALIAS') : '').matchAll(/([A-Z]\w+): '([A-Z]\w+)'/g)].map(m => [m[1], m[2]]));
const py = d => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? py(p) : f.endsWith('.py') ? [p] : []; });
if (existsSync('../backend/app')) for (const f of py('../backend/app')) for (const m of [...read(f).matchAll(/(?<![\w$])(?:route=|["'](?:route|open)["']\s*:\s*)f?["']([A-Z][A-Za-z0-9]+)["']/g), ...read(f).matchAll(/\b(?:chat_notice|notify)\(.*, ["']([A-Z][a-z]\w*)["'](?=, ?\{|, by=|\))/g)]) if (!ELSEWHERE.includes(m[1])) targets.add(alias[m[1]] ?? m[1]);
const badTargets = [...targets].filter(t => !reg.has(t)).sort();
const badListed = [...listed].filter(t => !reg.has(t)).sort();
// Web: every listed screen opens from a web link (src/lib/webTarget.ts) unless it is on the reviewed list of screens that
// must NOT open from a link (calls, camera, account, security…: scripts/web-excluded.json). A new screen missing from both fails.
const wt = read('src/lib/webTarget.ts');
const webOk = new Set([...wt.matchAll(/'([A-Z][A-Za-z0-9]+)'/g)].map(m => m[1]));
for (const m of wt.matchAll(/\b([A-Z][A-Za-z0-9]+):\s*\{/g)) webOk.add(m[1]);
let exText = '[]'; try { exText = read('scripts/web-excluded.json'); } catch { /* no list yet */ }
const ex = new Set(JSON.parse(exText));
const notOnWeb = [...listed].filter(t => !webOk.has(t) && !ex.has(t)).sort();
if (process.argv.includes('--write-web-excluded')) { const all = [...listed].filter(t => !webOk.has(t)).sort(); (await import('node:fs')).writeFileSync('scripts/web-excluded.json', JSON.stringify(all, null, 0).replace(/,/g, ',\n') + '\n'); }
// Owner 16 Dec: staff can switch every page (admin/src/appScreens.ts); a new page that isn't on that list fails here.
const adminList = existsSync('../admin/src/appScreens.ts') ? read('../admin/src/appScreens.ts') : null;
const notInAdmin = adminList ? [...reg].filter(t => !adminList.includes(`'${t}'`)).sort() : [];
console.log(JSON.stringify({ notInAdmin, registered: reg.size, navigateTargets: targets.size, listed: listed.size, unregisteredTargets: badTargets, unregisteredListed: badListed, notOnWebAndNotExcluded: notOnWeb }, null, 1));
process.exit(notInAdmin.length || badTargets.length || badListed.length || (notOnWeb.length && !process.argv.includes('--write-web-excluded')) ? 1 : 0);

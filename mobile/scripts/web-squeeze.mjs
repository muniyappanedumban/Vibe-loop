// After `expo export --platform web`: node scripts/web-squeeze.mjs dist
// 1. Joins the many small files that Home always needs into one, and those that Chats needs besides into another: one request instead of eighty, and a
//    quarter smaller. A file that the sign-in or the first-visit pages need too stays on its own. Every list that names a joined file is changed with it,
//    and a changed file gets a new name, because browsers keep a file for a year under its name.
// 2. Puts a .br beside every .js, .css and .json: about a fifth smaller than what the web server squeezes by itself. Caddy sends it to browsers that take
//    it (file_server precompressed br); others get what they got before.
// Node only, no package. Run twice, it changes nothing more.
import { createHash } from 'node:crypto'; import { readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'; import { basename, join } from 'node:path';
import { pathToFileURL } from 'node:url'; import { brotliCompressSync, constants } from 'node:zlib';
export const GROUPS = [['home', 'Social'], ['chats', 'Chats']], APART = ['SignIn', 'Onboarding', 'PhoneFirst'];
const LIST = /\[((?:"[^"\]]*\/_expo\/static\/js\/web\/[^"]+\.js",?)+)\]/g, hash = s => createHash('sha256').update(s).digest('hex').slice(0, 32);
const END = /\n?\(function\(\)\{var s=typeof document!=="undefined"&&document\.currentScript;[\s\S]*$/;      // "this file has arrived", one per file
const nameOf = u => basename(u).replace(/-[0-9a-f]{32}\.js$/, '');

/** files: Map of file name (without folder) -> text, index.html among them. Changed in place; returns what was joined. */
export function joinFiles(files) {
  const js = [...files.keys()].filter(f => f.endsWith('.js')), done = [];
  if (js.some(f => GROUPS.some(([g]) => f.startsWith(g + '-')))) return done;
  const lists = new Map(); for (const f of js) for (const m of files.get(f).matchAll(LIST)) { const l = JSON.parse(`[${m[1]}]`); if (!lists.has(nameOf(l[0]))) lists.set(nameOf(l[0]), l.map(u => basename(u))); }
  const main = new Set(js.filter(f => files.get('index.html').includes(f))), taken = new Set(APART.flatMap(p => lists.get(p) ?? [])), to = new Map();
  for (const [g, page] of GROUPS) {
    const mine = (lists.get(page) ?? []).filter(f => files.has(f) && !taken.has(f) && !main.has(f)); if (mine.length < 2) continue; mine.forEach(f => taken.add(f));
    const bodies = mine.map(f => { const t = files.get(f), b = t.replace(END, ''); if (b === t) throw new Error(`${f}: its end is not what this script knows`); return b; });
    const url = [...lists.values()].length && files.get(mine[0]).match(END)[0].match(/\(function[\s\S]*?\}\)\(\);/)[0];
    const text = bodies.join('\n') + '\n' + url + '\n', name = `${g}-${hash(text)}.js`; files.set(name, text); for (const f of mine) { to.set(f, name); files.delete(f); files.delete(f + '.map'); } done.push({ name, files: mine.length });
  }
  if (!to.size) return done;
  const fix = t => t.replace(LIST, (_, l) => JSON.stringify([...new Set(JSON.parse(`[${l}]`).map(u => (to.has(basename(u)) ? u.replace(basename(u), to.get(basename(u))) : u)))]));
  const salt = hash([...to.values()].join()); let turn = [...files.keys()].filter(f => f.endsWith('.js') && fix(files.get(f)) !== files.get(f));
  for (const f of turn) files.set(f, fix(files.get(f)));
  const renamed = new Map();      // who names a file that changed has changed too: all of them, until nothing more changes
  while (turn.length) { for (const f of turn) renamed.set(f, f.replace(/[0-9a-f]{32}(?=\.js$)/, h => hash(h + salt)));
    turn = [...files.keys()].filter(f => /\.(js|html)$/.test(f) && !renamed.has(f) && f !== 'index.html' && turn.some(x => files.get(f).includes(x))); }
  const old = [...renamed.keys()]; if (old.length) { const any = new RegExp(old.map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|'), 'g');
    for (const [f, t] of [...files]) { if (/\.(js|html)$/.test(f)) files.set(f, t.replace(any, x => renamed.get(x))); }
    for (const [a, b] of renamed) { files.set(b, files.get(a)); files.delete(a); if (files.has(a + '.map')) { files.set(b + '.map', files.get(a + '.map')); files.delete(a + '.map'); } } }
  // Short names: the main file lists every page's files, and 32 signs each don't squeeze. 12 are enough to tell them apart (checked).
  const short = f => f.replace(/^__shared-[0-9a-f]+-/, 's-').replace(/-([0-9a-f]{12})[0-9a-f]{20}\.js/, '-$1.js'), names = [...files.keys()].filter(f => /[0-9a-f]{32}\.js(\.map)?$/.test(f));
  if (new Set(names.map(short)).size === names.length) { for (const [f, t] of [...files]) if (/\.(js|html)$/.test(f)) files.set(f, t.replace(/[\w.$-]+-[0-9a-f]{32}\.js/g, x => (files.has(x) ? short(x) : x)));
    for (const f of names) { files.set(short(f), files.get(f)); files.delete(f); } }
  return done;
}

const look = (f, none) => { try { return f(); } catch (e) { if (e.code === 'ENOENT') return none; throw e; } };      // not there: none; nothing is asked first and read later
function run(dir) {
  const web = join(dir, '_expo/static/js/web'), page = join(dir, 'index.html');
  const there = look(() => readdirSync(web), null), html = look(() => readFileSync(page, 'utf8'), null);
  if (there && html !== null) {
    const before = there.filter(f => !f.endsWith('.br')), files = new Map(before.map(f => [f, readFileSync(join(web, f), 'utf8')])), was = new Map(files); files.set('index.html', html); was.set('index.html', files.get('index.html'));
    const done = joinFiles(files);
    for (const f of before) if (!files.has(f)) { rmSync(join(web, f)); rmSync(join(web, f + '.br'), { force: true }); }
    for (const [f, t] of files) if (was.get(f) !== t) writeFileSync(f === 'index.html' ? page : join(web, f), t);
    for (const d of done) console.log(`${d.name}: ${d.files} files in one`);
  }
  let n = 0, was = 0, now = 0;
  for (const f of readdirSync(dir, { recursive: true, withFileTypes: true })) { const p = join(f.parentPath ?? f.path, f.name); if (!/\.(js|css|json)$/.test(p) || !f.isFile()) continue; const a = readFileSync(p); if (a.length < 1024) continue;
    const b = brotliCompressSync(a, { params: { [constants.BROTLI_PARAM_QUALITY]: 11, [constants.BROTLI_PARAM_SIZE_HINT]: a.length } }); writeFileSync(p + '.br', b); n++; was += a.length; now += b.length; }
  console.log(`${n} files, ${Math.round(was / 1024)} KB -> ${Math.round(now / 1024)} KB`);
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) { if (!process.argv[2]) { console.error('Which folder?'); process.exit(2); } run(process.argv[2]); }

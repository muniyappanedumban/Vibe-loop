// R84/R90 translations: moves visible English text in the app into the shared catalogue, so other languages can be added later.
// Deterministic codemod (TypeScript AST, not regex): safe to re-run on any tip; it only touches
//   1. JSX text that starts with a letter (>Save changes<)  →  >{$t('app.<file>.<slug>', "Save changes")}<
//   2. string props title / label / sub / placeholder / hint / accessibilityLabel / accessibilityHint ("…")  →  prop={$t('<key>', "…")}
// $t is lib/config's t(): the language pack's text when the admin switched a REVIEWED pack on, else the English fallback.
// English stays the fallback, so the app reads exactly the same until a reviewed language pack exists (owner decision).
// It never touches template strings, expressions, style props, keys, test ids or text that is only symbols/numbers.
// Usage: node scripts/extract-strings.mjs [--write] [files…]   (no files = all of src/). Prints a summary; --write edits files
// and writes ../backend/app/i18n_packs/_app_strings.json (key → English) for the catalogue.
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
const require = createRequire(import.meta.url); const ts = require('typescript');
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const PROPS = new Set(['title', 'label', 'sub', 'placeholder', 'hint', 'accessibilityLabel', 'accessibilityHint']);
const write = process.argv.includes('--write');
const files = process.argv.slice(2).filter(a => !a.startsWith('--'));
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : e.name.endsWith('.tsx') ? [path.join(d, e.name)] : []);
const list = files.length ? files.map(f => path.resolve(f)) : walk(path.join(ROOT, 'src'));
const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 40) || 'text';
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0' }; const plainEnt = s => s.replace(/&(amp|lt|gt|quot|apos|nbsp);/g, (_m, e) => ENT[e]);      // JSX reads &amp; as &, a string does not
const worth = s => /[A-Za-z]{2,}/.test(s) && /^[A-Za-z]/.test(s.trim());
const catalogue = {}; let total = 0, changed = 0; const touched = [];      // names of the files this run changed
const split = [];      // text cut by an expression ('Only ', {n}, ' left'): word order differs by language, so these want one key with {n} by hand (vibeloop7)
const isT = e => e && ts.isCallExpression(e) && e.expression.getText() === '$t';
for (const f of list) {
  const src = fs.readFileSync(f, 'utf8'); const sf = ts.createSourceFile(f, src, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const base = path.relative(path.join(ROOT, 'src'), f).replace(/\.tsx$/, '').replace(/[\\/]/g, '.');
  const edits = []; const used = new Map();
  const key = text => { const k0 = `app.${base}.${slug(text)}`; const prev = used.get(k0); if (prev === undefined || prev === text) { used.set(k0, text); return k0; }
    let i = 2; while (used.has(`${k0}_${i}`) && used.get(`${k0}_${i}`) !== text) i++; used.set(`${k0}_${i}`, text); return `${k0}_${i}`; };
  const visit = n => {
    if (ts.isJsxText(n)) {
      const raw = n.getFullText(sf); const text = plainEnt(raw.replace(/\s+/g, ' ').trim());
      if (text && worth(text) && !/[{}<>]/.test(text)) {
        const a = n.getFullStart() + raw.search(/\S/), b = n.getFullStart() + raw.replace(/\s+$/, '').length;   // only the words; spacing kept
        const k = key(text); catalogue[k] = text;
        if (n.parent && 'children' in n.parent && n.parent.children.some(c => ts.isJsxExpression(c) && c.expression && !isT(c.expression))) split.push(`${path.relative(ROOT, f)}:${sf.getLineAndCharacterOfPosition(a).line + 1} ${text}`);
        edits.push([a, b, `{$t(${JSON.stringify(k)}, ${JSON.stringify(text)})}`]);
      }
    } else if (ts.isJsxExpression(n) && isT(n.expression) && ts.isJsxElement(n.parent) && n.parent.children.some(c => ts.isJsxExpression(c) && c.expression && !isT(c.expression))) {
      split.push(`${path.relative(ROOT, f)}:${sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1} ${n.expression.arguments[1]?.getText(sf)}`);      // already wrapped, still cut
    } else if (ts.isJsxAttribute(n) && n.initializer && ts.isStringLiteral(n.initializer) && PROPS.has(n.name.getText(sf))) {
      const text = n.initializer.text;
      if (worth(text)) { const k = key(text); catalogue[k] = text; edits.push([n.initializer.getStart(sf), n.initializer.end, `{$t(${JSON.stringify(k)}, ${JSON.stringify(text)})}`]); }
    }
    ts.forEachChild(n, visit);
  };
  visit(sf);
  if (!edits.length) continue;
  total += edits.length; changed++;
  if (!write) continue;
  let out = src; for (const [a, b, r] of edits.sort((x, y) => y[0] - x[0])) out = out.slice(0, a) + r + out.slice(b);
  if (!/^import .*\bt as \$t\b/m.test(out)) {      // also when it stands beside other names: import { feature, t as $t }
    const rel = path.relative(path.dirname(f), path.join(ROOT, 'src/lib/config')).replace(/\\/g, '/'); const spec = rel.startsWith('.') ? rel : './' + rel;
    const firstImport = out.search(/^import /m); const at = firstImport < 0 ? 0 : firstImport;
    out = out.slice(0, at) + `import { t as $t } from '${spec}';\n` + out.slice(at);   // $t: no clash with local t / tr names
  }
  fs.writeFileSync(f, out); touched.push(path.basename(f, '.tsx'));
}
// Tests that read screen source with regexes must keep seeing the English text: wrap their file reads in untr() (test/untr.ts).
if (write) for (const tf of fs.readdirSync(path.join(ROOT, 'test')).filter(n => n.endsWith('.test.ts'))) {
  const p = path.join(ROOT, 'test', tf); let s = fs.readFileSync(p, 'utf8');
  if (!touched.some(n => s.includes(n))) continue;      // only a test that names a page this run changed
  if (!/readFileSync\(/.test(s) || s.includes('const __RFS =') || s.includes("from './untr'")) continue;      // a test that already uses untr reads $t calls on purpose
  s = s.replace(/(?<![\w.])readFileSync\(/g, '__RFS(').replace(/\bfs\.readFileSync\(/g, '__RFS(');
  const lines = s.split('\n'); const i = lines.reduce((m, l, k) => (l.startsWith('import ') ? k : m), -1);
  lines.splice(i + 1, 0, "import { untr } from './untr';\nimport * as __fs from 'node:fs';\nconst __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran");
  fs.writeFileSync(p, lines.join('\n'));
}
if (write) { const p = path.join(ROOT, '../backend/app/i18n_packs/_app_strings.json'); const old = fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : {};
  fs.writeFileSync(p, JSON.stringify({ ...old, ...catalogue }, Object.keys({ ...old, ...catalogue }).sort(), 1) + '\n'); }
console.log(JSON.stringify({ files: changed, strings: total, keys: Object.keys(catalogue).length, write, split: split.length }));
if (split.length) console.error(`WARN ${split.length} texts are cut by an expression; give each one key with {n} by hand:\n` + split.join('\n'));

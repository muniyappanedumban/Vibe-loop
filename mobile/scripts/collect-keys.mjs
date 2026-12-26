// Every $t('key', 'English') of the app in the catalogue the translators work from (backend/app/i18n_packs/_app_strings.json). extract-strings.mjs only knows the texts it
// wraps itself; a call written by hand with a prefix ($t(K + 'title', 'Your posts')) was missing there, so nobody could translate it. Reads the code, changes no screen.
// Usage: node scripts/collect-keys.mjs [--write]      Without --write: prints how many are missing. A key with two different English texts keeps the first and is named.
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const ts = createRequire(import.meta.url)('typescript');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const OUT = path.join(ROOT, '../backend/app/i18n_packs/_app_strings.json');
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : /\.tsx?$/.test(e.name) && !/\.gen\.ts$/.test(e.name) ? [path.join(d, e.name)] : []);

/** {key: English} of one file, and the calls whose key can't be read from the code (built while running). */
export function keysOf(src, name = 'x.tsx', dir = '') {
  const sf = ts.createSourceFile(name, src, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX); const consts = new Map(); const wraps = new Map(); const got = {}; const open = [], twice = [];
  const text = (n, env) => {      // the text of an expression, or null
    if (!n) return null;
    if (ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n)) return n.text;
    if (ts.isIdentifier(n)) return env?.has(n.text) ? env.get(n.text) : consts.get(n.text) ?? null;
    if (ts.isParenthesizedExpression(n) || ts.isAsExpression(n) || ts.isSatisfiesExpression(n) || ts.isNonNullExpression(n)) return text(n.expression, env);
    if (ts.isBinaryExpression(n) && n.operatorToken.kind === ts.SyntaxKind.PlusToken) { const a = text(n.left, env), b = text(n.right, env); return a === null || b === null ? null : a + b; }
    if (ts.isTemplateExpression(n)) { let s = n.head.text; for (const p of n.templateSpans) { const x = text(p.expression, env); if (x === null) return null; s += x + p.literal.text; } return s; }
    return null;
  };
  const names = new Set(['$t']);      // `t as $t` nearly everywhere; some files import t itself
  sf.forEachChild(n => {      // import { K } from '../lib/family': the prefix stands in the other file
    if (!dir || !ts.isImportDeclaration(n) || !n.moduleSpecifier.text?.startsWith('.')) return; let from = null;
    for (const e of n.importClause?.namedBindings?.elements ?? []) { const orig = (e.propertyName ?? e.name).text; if (!/^[A-Z][A-Z0-9_]*$/.test(orig)) continue;
      from ??= ['.ts', '.tsx', ''].map(x => path.resolve(dir, n.moduleSpecifier.text + x)).filter(p => fs.existsSync(p) && fs.statSync(p).isFile()).map(p => fs.readFileSync(p, 'utf8'))[0] ?? '';
      const m = from.match(new RegExp(`export const ${orig} = ['"]([^'"]*)['"]`)); if (m) consts.set(e.name.text, m[1]); }
  });
  sf.forEachChild(n => { if (ts.isImportDeclaration(n) && /(^|\/)config(\.ts)?$/.test(n.moduleSpecifier.text ?? '')) for (const e of n.importClause?.namedBindings?.elements ?? []) if ((e.propertyName ?? e.name).text === 't') names.add(e.name.text); });
  const first = n => {      // const K = 'app.x.'; and const w = (k, en) => $t(K + k, en)
    if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && n.initializer) {
      const s = text(n.initializer); if (s !== null) consts.set(n.name.text, s);
      const f = n.initializer; if (ts.isArrowFunction(f) && f.parameters.length >= 2 && ts.isCallExpression(f.body) && names.has(f.body.expression.getText(sf)) && f.parameters.slice(0, 2).every(p => ts.isIdentifier(p.name)) && f.body.arguments[1]?.getText(sf) === f.parameters[1].name.text) wraps.set(n.name.text, { arg: f.parameters[0].name.text, key: f.body.arguments[0], body: f.body });
    }
    ts.forEachChild(n, first);
  };
  first(sf); const inside = new Set([...wraps.values()].map(w => w.body));
  const visit = n => {
    if (ts.isCallExpression(n) && !inside.has(n)) {
      const f = n.expression.getText(sf); const w = wraps.get(f);
      if ((names.has(f) || w) && n.arguments.length >= 2) {
        const a = text(n.arguments[0]); const key = w ? (a === null ? null : text(w.key, new Map([[w.arg, a]]))) : a; const en = text(n.arguments[1]);
        if (key && en !== null) { if (key in got && got[key] !== en) twice.push(`${key}: "${got[key]}" and "${en}"`); else got[key] = en; } else if (en !== null || key) open.push(`${sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1} ${n.getText(sf).slice(0, 90)}`);
      }
    }
    ts.forEachChild(n, visit);
  };
  visit(sf); return { got, open, twice };
}

export function collect() {
  const all = {}, twice = [], open = [];
  for (const f of walk(path.join(ROOT, 'src'))) {
    const src = fs.readFileSync(f, 'utf8'); if (!/\bt\b/.test(src) || !/config/.test(src)) continue;
    const r = keysOf(src, f, path.dirname(f)); open.push(...r.open.map(x => `${path.relative(ROOT, f)}:${x}`)); twice.push(...r.twice.map(x => `${x} (${path.relative(ROOT, f)}, both)`));
    for (const [k, v] of Object.entries(r.got)) { if (k in all && all[k] !== v) twice.push(`${k}: "${all[k]}" and "${v}" (${path.relative(ROOT, f)})`); else all[k] = v; }
  }
  return { all, twice, open };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { all, twice, open } = collect(); const old = JSON.parse(fs.readFileSync(OUT, 'utf8')); const missing = Object.keys(all).filter(k => !(k in old));
  const changed = Object.keys(all).filter(k => k in old && old[k] !== all[k]);
  if (process.argv.includes('--write')) { const now = { ...old, ...all }; fs.writeFileSync(OUT, JSON.stringify(now, null, 2) + '\n'); }      // the order as it is, new ones last: small differences to read and to join
  console.log(JSON.stringify({ keys: Object.keys(all).length, missing: missing.length, changedEnglish: changed.length, twoTexts: twice.length, notReadable: open.length, written: process.argv.includes('--write') }));
  if (process.argv.includes('--list')) console.log([...missing.slice(0, 40).map(k => 'missing ' + k), ...changed.slice(0, 40).map(k => `changed ${k}: "${old[k]}" -> "${all[k]}"`), ...twice.slice(0, 60).map(x => 'two texts ' + x), ...open.slice(0, 100).map(x => 'not readable ' + x)].join('\n'));
}

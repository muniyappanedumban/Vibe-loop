// Pull-to-refresh inventory + gate, read from the syntax tree (not grep). Every component that shows server data in a
// scrolling container (store-fed ones count too: a GET in the component is not required) must pass onRefresh, or be listed with a reason in scripts/refresh-exempt.json.
//   node scripts/check-refresh.mjs            gate (exit 1 on a screen without refresh or reason, or a stale exemption)
//   node scripts/check-refresh.mjs --table    markdown table
import ts from 'typescript'; import fs from 'node:fs'; import path from 'node:path';
const ROOT = path.resolve(import.meta.dirname, '..'), SRC = path.join(ROOT, 'src');
const files = fs.readdirSync(SRC, { recursive: true }).filter(f => f.endsWith('.tsx')).map(f => path.join(SRC, f));
const LIST = new Set(['Screen', 'CScreen', 'FlatList', 'SectionList', 'ScrollView']), INPUT = new Set(['TextInput', 'Field', 'CInput', 'NumField']);
export function scan(file, text) {
  const sf = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX), out = [];
  // Names of this file's data hooks that really register with the shared scope (lib/refreshScope).
  const shared = new Set(sf.statements.filter(s => ts.isFunctionDeclaration(s) && s.name && /^use/.test(s.name.text) && /\buseRefreshable\(/.test(s.body?.getText(sf) ?? '')).map(s => s.name.text));
  const comp = (name, body) => {
    const r = { name, lists: 0, refresh: 0, plain: 0, scoped: 0, off: 0, get: 0, form: 0, horizontalOnly: true, loaders: new Set() };
    const walk = n => {
      if (ts.isJsxOpeningElement(n) || ts.isJsxSelfClosingElement(n)) {
        const t = n.tagName.getText(sf), props = n.attributes.properties.filter(ts.isJsxAttribute), has = k => props.some(p => p.name.getText(sf) === k);
        if (INPUT.has(t)) r.form++;
        if (LIST.has(t) && !has('horizontal')) { const real = t !== 'ScrollView' || has('refreshControl') || has('onRefresh'); r.lists++; r.horizontalOnly = false; if (t === 'Screen' || t === 'CScreen' || t === 'FlatList' || t === 'SectionList') r.main = t; else r.main ??= t; if ((t === 'Screen' || t === 'CScreen') && props.some(p => p.name.getText(sf) === 'refresh' && p.initializer?.getText(sf) === '{false}')) r.off++; if ((t === 'Screen' || t === 'CScreen')) r.box = 1; if (has('onRefresh') || has('refreshControl')) r.refresh++; else if (real || t === 'ScrollView') r.plain++; }
      }
      if (ts.isCallExpression(n)) {
        const c = n.expression.getText(sf), a = n.arguments[0]; if (shared.has(c) || c === 'useRefreshable') r.scoped++;
        if (/^(call|apiCall|api)$/.test(c) && a && ts.isStringLiteralLike(a) && a.text === 'GET') r.get++;
        if (/^use\w*Load\w*$/.test(c)) { r.get++; r.loaders.add(c); }
        if (/^chat\.(load|refresh|open|ensure)\w*$/.test(c)) { r.get++; r.loaders.add(c); }
      }
      if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && /^(load|reload|refresh|fetch)\w*$/.test(n.name.text)) r.loaders.add(n.name.text);
      ts.forEachChild(n, walk);
    };
    walk(body); if (r.box && r.scoped && !r.off) r.refresh++; if (r.lists) out.push(r);
  };
  for (const s of sf.statements) {
    if (ts.isFunctionDeclaration(s) && s.name && /^[A-Z]/.test(s.name.text) && s.body) comp(s.name.text, s.body);
    if (ts.isVariableStatement(s)) for (const d of s.declarationList.declarations) if (ts.isIdentifier(d.name) && /^[A-Z]/.test(d.name.text) && d.initializer && (ts.isArrowFunction(d.initializer) || ts.isFunctionExpression(d.initializer))) comp(d.name.text, d.initializer.body);
  }
  return out;
}
const ex = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts/refresh-exempt.json'), 'utf8'));
const rows = files.flatMap(f => scan(f, fs.readFileSync(f, 'utf8')).map(r => ({ ...r, id: `${path.relative(SRC, f)}#${r.name}` }))).sort((a, b) => a.id.localeCompare(b.id));
for (const r of rows) r.state = r.refresh ? 'HAS' : ex[r.id] ? 'EXEMPT' : r.form ? 'NEEDS (has text input)' : 'NEEDS';
const n = {}; rows.forEach(r => n[r.state] = (n[r.state] ?? 0) + 1);
if (process.argv.includes('--table')) { console.log('| Screen | Container | Reads | Inputs | Loaders found | State | Reason |\n|---|---|---|---|---|---|---|'); for (const r of rows) console.log(`| ${r.id} | ${r.main} | ${r.get} | ${r.form} | ${[...r.loaders].join(', ')} | ${r.state} | ${ex[r.id] ?? ''} |`); }
const bad = rows.filter(r => r.state.startsWith('NEEDS')), stale = Object.keys(ex).filter(k => !rows.some(r => r.id === k && !r.refresh));
console.error(JSON.stringify({ screens: rows.length, ...n, stale: stale.length }));
if (!process.argv.includes('--table')) { bad.forEach(r => console.error('NO REFRESH', r.id)); stale.forEach(k => console.error('STALE EXEMPTION', k)); process.exit(bad.length || stale.length ? 1 : 0); }

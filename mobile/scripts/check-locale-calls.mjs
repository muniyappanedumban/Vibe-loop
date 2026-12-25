// UX gap 38 (owner, 26 Dec): dates, times and numbers go through src/lib/locale (num, inr, date, clockTime, dateTime, ist), which writes them
// the Indian way (en-IN grouping, India time). This lists the places that still call toLocaleString / toLocaleDateString / toLocaleTimeString
// or new Intl.DateTimeFormat / Intl.NumberFormat themselves. Some stay on purpose (a date key in 'en-CA', a time built on the phone clock, a
// language picked by the person, a money style lib/locale has no helper for); the count may only go down (test/localeCalls.test.ts).
//   node scripts/check-locale-calls.mjs              list them (file:line), most first
//   node scripts/check-locale-calls.mjs --baseline   write today's counts to scripts/locale-calls-baseline.json
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const ts = createRequire(import.meta.url)('typescript');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const BASELINE = path.join(ROOT, 'scripts', 'locale-calls-baseline.json');
/** The counts the test holds the app to: { total, files: { 'screens/X.tsx': n } }. */
export const baseline = () => JSON.parse(fs.readFileSync(BASELINE, 'utf8'));
const HOME = 'lib/locale.ts';   // the one place allowed to call them

/** Lines of the raw calls in one file's source. */
export function scanSource(src, file = 'x.tsx') {
  const sf = ts.createSourceFile(file, src, ts.ScriptTarget.Latest, true, file.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS); const out = [];
  const intl = e => ts.isPropertyAccessExpression(e) && e.expression.getText(sf) === 'Intl' && /^(DateTimeFormat|NumberFormat)$/.test(e.name.text);
  const visit = n => {
    if ((ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression) && /^toLocale(Date|Time)?String$/.test(n.expression.name.text)) ||
        ((ts.isNewExpression(n) || ts.isCallExpression(n)) && intl(n.expression))) out.push(sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1);
    ts.forEachChild(n, visit);
  };
  visit(sf); return out;
}
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => (e.isDirectory() ? walk(path.join(d, e.name)) : /\.tsx?$/.test(e.name) && !e.name.endsWith('.d.ts') ? [path.join(d, e.name)] : []));
/** { 'screens/X.tsx': [lines…] } for every file of src/ (but lib/locale.ts) with at least one. */
export function scan(src = path.join(ROOT, 'src')) {
  const out = {};
  for (const f of walk(src).sort()) {
    const rel = path.relative(src, f).split(path.sep).join('/'); if (rel === HOME) continue;
    const text = fs.readFileSync(f, 'utf8'); if (!/toLocale|Intl\./.test(text)) continue;
    const lines = scanSource(text, f); if (lines.length) out[rel] = lines;
  }
  return out;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const found = scan(); const total = Object.values(found).reduce((n, l) => n + l.length, 0);
  if (process.argv.includes('--baseline')) fs.writeFileSync(BASELINE, JSON.stringify({ total, files: Object.fromEntries(Object.entries(found).map(([f, l]) => [f, l.length])) }, null, 1) + '\n');
  else for (const [f, l] of Object.entries(found).sort((a, b) => b[1].length - a[1].length)) console.log(`${l.length}\t${f}:${l.join(',')}`);
  console.log(`raw toLocale / Intl calls outside lib/locale: ${total} in ${Object.keys(found).length} files`);
}

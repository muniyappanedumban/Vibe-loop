// UX gap 38 (owner, 26 Dec): dates, times and numbers go through src/lib/locale (num, inr, date, clockTime, dateTime, ist), which writes them
// the Indian way (en-IN grouping, India time). This lists the places that still call toLocaleString / toLocaleDateString / toLocaleTimeString
// or new Intl.DateTimeFormat / Intl.NumberFormat themselves. The ones that stay on purpose are in ALLOW below, each with its reason, and are
// not counted; the count of the rest may only go down (test/localeCalls.test.ts).
//   node scripts/check-locale-calls.mjs              list them (file:line), most first, then the kept ones with their reasons
//   node scripts/check-locale-calls.mjs --baseline   write today's counts to scripts/locale-calls-baseline.json
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const ts = createRequire(import.meta.url)('typescript');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const BASELINE = path.join(ROOT, 'scripts', 'locale-calls-baseline.json');
/** The counts the test holds the app to: { total, files: { 'screens/X.tsx': n } }. */
export const baseline = () => JSON.parse(fs.readFileSync(BASELINE, 'utf8'));
const HOME = 'lib/locale.ts';   // the one place allowed to call them
const PHONE = 'built on the phone clock; India time would move it a day';
/** Calls that stay on purpose: [file, a piece of the call's own text, why]. One entry keeps one call; a second match is counted. */
export const ALLOW = [
  ['chat/CallPlanCard.tsx', 'new Date(Date.now() + n * DAY).toLocaleDateString', `day chips of the call planner, whose times are set with setHours: ${PHONE}`],
  ['chat/CallPlanCard.tsx', 'new Date(on(0, h, m)).toLocaleTimeString', 'time chips of the call planner: the hour shown is the hour setHours picks on the phone'],
  ['chat/ChatExtras.tsx', 'new Date(at.y, at.m, 1).toLocaleDateString', `month title of the jump-to-date calendar, ${PHONE}`],
  ['chat/ChatExtras.tsx', 'new Date(at.y, at.m, d).toLocaleDateString', `day of the jump-to-date calendar, ${PHONE}`],
  ['screens/MyDayRest.tsx', 'new Date(at.y, at.m, 1).toLocaleDateString', `month title of the My Day calendar, ${PHONE}`],
  ['screens/LifeReel.tsx', 'new Date(y, mo - 1, 1).toLocaleDateString', `month name of a yyyy-mm key, ${PHONE}`],
  ['screens/shop/Buy.tsx', 'new Date(t).toLocaleDateString', `day row of the booking slots, grouped with setHours: ${PHONE}`],
  ['lib/story3d.ts', 'x.toLocaleDateString(tag', 'date of a 3D story in the language the person picked, built from its own day'],
  ['lib/story3d.ts', 'x.toLocaleTimeString(tag', 'time of a 3D story in the language the person picked, built from its own time'],
  ['components/OwnLook.tsx', 'toLocaleDateString(`${lang', 'weekday in the language the person reads the app in'],
  ['lib/smartFilters.ts', "d.toLocaleString('en-IN', { timeZone: tz", 'filter text in the time zone the filter carries (India unless set)'],
  ['screens/MyDayExtra.tsx', 'd.toLocaleTimeString', 'prayer times of a place the person picked, which may be outside India'],
  ['screens/PostMedia.tsx', "toLocaleDateString('en-IN', { day: 'numeric', month: 'long', timeZone: 'UTC' })", 'a yyyy-mm-dd key read at noon UTC so the day shown is the key itself'],
  ['chat/screens/CatchMeUp.tsx', "toLocaleDateString('en-CA')", 'a yyyy-mm-dd key for the daily limit, never shown'],
  ['screens/pro/Pro.tsx', "toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })", 'a yyyy-mm-dd key in India time to build a booking time, never shown'],
  ['chat/QuoteCard.tsx', "toLocaleString('en-IN', { minimumFractionDigits: 2 })", 'a price quote always shows paise (₹500.00); rupees() drops .00'],
  ['lib/util.ts', 'new Intl.NumberFormat', 'money(n, cur) writes any currency code; lib/locale writes rupees only'],
];

/** The raw calls in one file's source: { line, text } each. */
export function callsIn(src, file = 'x.tsx') {
  const sf = ts.createSourceFile(file, src, ts.ScriptTarget.Latest, true, file.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS); const out = [];
  const intl = e => ts.isPropertyAccessExpression(e) && e.expression.getText(sf) === 'Intl' && /^(DateTimeFormat|NumberFormat)$/.test(e.name.text);
  const visit = n => {
    if ((ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression) && /^toLocale(Date|Time)?String$/.test(n.expression.name.text)) ||
        ((ts.isNewExpression(n) || ts.isCallExpression(n)) && intl(n.expression))) out.push({ line: sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1, text: n.getText(sf) });
    ts.forEachChild(n, visit);
  };
  visit(sf); return out;
}
/** Lines of the raw calls in one file's source. */
export const scanSource = (src, file = 'x.tsx') => callsIn(src, file).map(c => c.line);
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => (e.isDirectory() ? walk(path.join(d, e.name)) : /\.tsx?$/.test(e.name) && !e.name.endsWith('.d.ts') ? [path.join(d, e.name)] : []));
/** { 'screens/X.tsx': [lines…] } for every file of src/ (but lib/locale.ts) with at least one call ALLOW does not keep. Pass an object as
 *  `kept` to get the kept calls ({ file, line, why }) and the ALLOW entries that no longer match anything (`stale`). */
export function scan(src = path.join(ROOT, 'src'), kept = null, allow = ALLOW) {
  const out = {}; const used = new Set(); const keep = [];
  for (const f of walk(src).sort()) {
    const rel = path.relative(src, f).split(path.sep).join('/'); if (rel === HOME) continue;
    const text = fs.readFileSync(f, 'utf8'); if (!/toLocale|Intl\./.test(text)) continue;
    for (const c of callsIn(text, f)) {
      const i = allow.findIndex((a, k) => !used.has(k) && a[0] === rel && c.text.includes(a[1]));
      if (i >= 0) { used.add(i); keep.push({ file: rel, line: c.line, why: allow[i][2] }); } else (out[rel] ??= []).push(c.line);
    }
  }
  if (kept) Object.assign(kept, { kept: keep, stale: allow.filter((_, k) => !used.has(k)) });
  return out;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const k = {}; const found = scan(undefined, k); const total = Object.values(found).reduce((n, l) => n + l.length, 0);
  if (process.argv.includes('--baseline')) fs.writeFileSync(BASELINE, JSON.stringify({ total, files: Object.fromEntries(Object.entries(found).map(([f, l]) => [f, l.length])) }, null, 1) + '\n');
  else {
    for (const [f, l] of Object.entries(found).sort((a, b) => b[1].length - a[1].length)) console.log(`${l.length}\t${f}:${l.join(',')}`);
    for (const x of k.kept) console.log(`kept\t${x.file}:${x.line}\t${x.why}`);
    for (const a of k.stale) console.log(`stale ALLOW entry (matches nothing now, remove it)\t${a[0]}\t${a[1]}`);
  }
  console.log(`raw toLocale / Intl calls outside lib/locale: ${total} in ${Object.keys(found).length} files (${k.kept.length} more kept on purpose, see ALLOW)`);
}

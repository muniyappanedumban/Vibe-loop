// The list behind admin > Screen switches > Buttons: every button of the app (src/**) and of the Ads Manager website (../web/src), by screen, in
// English. Run `node scripts/list-buttons.mjs` after adding buttons; it writes backend/app/data/app_buttons.json. A button that isn't on the
// list still shows and works, it just can't be switched off from the page yet.
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const babel = createRequire(import.meta.url)('@babel/core');
// Keys: a page's name, or "*:<part>" for buttons of a part that sits on many pages (switched off everywhere at once).
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), ANY = '*', WEB = 'AdsWebsite';
const files = d => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? (n === 'node_modules' ? [] : files(p)) : p.endsWith('.tsx') ? [p] : []; });
const parse = f => babel.parseSync(readFileSync(f, 'utf8'), { filename: f, babelrc: false, configFile: false, parserOpts: { plugins: ['typescript', 'jsx'] } }).program;
const kids = n => Object.entries(n).filter(([k]) => !['loc', 'start', 'end', 'leadingComments', 'trailingComments', 'innerComments'].includes(k)).flatMap(([, v]) => (Array.isArray(v) ? v : [v])).filter(v => v && typeof v.type === 'string');
const walk = (n, f) => { if (f(n) === false) return; for (const c of kids(n)) walk(c, f); };
const name = n => (n?.type === 'JSXIdentifier' || n?.type === 'Identifier' ? n.name : '');
const tidy = s => s.replace(/\s+/g, ' ').trim();
const good = s => /[A-Za-z]{2}/.test(s) && s.length <= 80 && !s.endsWith('…');   // "Saving…" is a button at work, not one of its own

/** The English words a piece of code can show: plain text, and the second argument of $t(). */
function said(n) {
  if (!n) return [];
  switch (n.type) {
    case 'StringLiteral': return [n.value];
    case 'JSXText': return [n.value];
    case 'JSXExpressionContainer': case 'TSAsExpression': case 'TSNonNullExpression': case 'ParenthesizedExpression': return said(n.expression);
    case 'ConditionalExpression': return [...said(n.consequent), ...said(n.alternate)];
    case 'LogicalExpression': return [...(n.operator === '&&' ? [] : said(n.left)), ...said(n.right)];
    case 'CallExpression': return ['$t', 't', 'T', 'tr'].includes(name(n.callee)) && n.arguments[1]?.type === 'StringLiteral' ? [n.arguments[1].value] : [];
    default: return []; } }
const attr = (el, k) => el.openingElement.attributes.find(a => a.type === 'JSXAttribute' && a.name.name === k)?.value;
/** The first words inside a button (components/Press.tsx reads them the same way when there is no label). */
function inside(el) { for (const c of el.children) { if (c.type === 'JSXElement' || c.type === 'JSXFragment') { const s = c.type === 'JSXElement' && attr(c, 's') ? said(attr(c, 's')) : inside(c); if (s.length) return s; } else { const s = said(c).map(tidy).filter(Boolean); if (s.length) return s; } } return []; }
const WORDS = { Btn: 'title', CBtn: 'title', Row: 'title', CRow: 'title', IconBtn: 'label', CIconBtn: 'label', Chip: 'label', CChip: 'label', Pressable: 'accessibilityLabel', PressScale: 'accessibilityLabel', TouchableOpacity: 'accessibilityLabel' };
function words(el, web) {
  const tag = name(el.openingElement.name);
  if (web) return tag === 'button' ? (attr(el, 'aria-label') ? said(attr(el, 'aria-label')) : inside(el)) : [];
  if (!WORDS[tag] || ['switch', 'checkbox', 'radio', 'tab'].includes(said(attr(el, 'accessibilityRole'))[0])) return [];
  if ((tag === 'Row' || tag === 'CRow') && !attr(el, 'onPress')) return [];
  const a = attr(el, WORDS[tag]); return a ? said(a) : tag === 'Pressable' || tag === 'PressScale' || tag === 'TouchableOpacity' ? inside(el) : []; }

// Which page each component is: STACK and the two tab lists of App.tsx, and the add-on pages.
const routes = new Map();   // component -> page names
const put = (comp, route) => { if (comp) routes.set(comp, [...(routes.get(comp) ?? []), route]); };
const comp = v => (v?.type === 'Identifier' ? v.name : v?.type === 'MemberExpression' ? v.property.name : v?.type === 'CallExpression' ? comp(v.arguments.at(-1)) : '');
for (const f of [join(root, 'App.tsx'), ...files(join(root, 'src')).filter(x => /_SCREENS\b/.test(readFileSync(x, 'utf8')))])
  walk(parse(f), n => { if (n.type === 'VariableDeclarator' && /^(STACK|SOCIAL_TABS|CHAT_TABS|\w*_SCREENS)$/.test(name(n.id)) && n.init) { const o = n.init.type === 'ObjectExpression' ? n.init : n.init.expression; for (const p of o?.properties ?? []) if (p.type === 'ObjectProperty') put(comp(p.value), p.key.name ?? p.key.value); } });

const out = {};
const add = (screen, s) => { s = tidy(s); if (good(s)) (out[screen] ??= new Set()).add(s); };
function scan(file, web) {
  const top = parse(file).body.flatMap(n => { const d = n.declaration ?? n; return d.type === 'FunctionDeclaration' ? [[name(d.id), d]] : d.type === 'VariableDeclaration' ? d.declarations.map(x => [name(x.id), x]) : [[name(d.id), d]]; });
  const own = [...new Set(top.flatMap(([n]) => routes.get(n) ?? []))]; const part = `${ANY}:${file.split('/').pop().replace(/\.tsx$/, '')}`; const pages = new Set(top.filter(([n]) => routes.has(n)).map(([n]) => n));
  for (const [n, d] of top) walk(d, x => { if (x.type !== 'JSXElement') return; for (const s of words(x, web)) for (const r of web ? [WEB] : routes.get(n)?.slice(0, 1) ?? (pages.size === 1 ? own.slice(0, 1) : [part])) add(r, s); });
}
for (const f of files(join(root, 'src'))) scan(f, false);
for (const f of files(join(root, '..', 'web', 'src'))) scan(f, true);
const sorted = Object.fromEntries(Object.keys(out).sort().map(k => [k, [...out[k]].sort((a, b) => a.localeCompare(b, 'en'))]));
writeFileSync(join(root, '..', 'backend', 'app', 'data', 'app_buttons.json'), JSON.stringify(sorted, null, 1) + '\n');
console.log(Object.keys(sorted).length, 'screens,', Object.values(sorted).reduce((n, v) => n + v.length, 0), 'buttons');

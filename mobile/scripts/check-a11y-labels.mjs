// UX gap 40 (owner, 26 Dec): a button a screen reader can only call "button". A touchable (Pressable, Touchable*, PressScale, RipplePress) needs
// words: an accessibilityLabel, or readable text inside it. Icon-only buttons (close, back, more, send, like, play…) are the usual ones.
// The app's own buttons (Btn, IconBtn, Chip, Row and the chat ones) say their title or label, so for them only an empty one ("") counts;
// a Card or CCard with onPress is a button that says what is inside it.
// Not counted, because the words come from elsewhere or the button is hidden on purpose: a {...spread} of props, accessible={false},
// accessibilityElementsHidden, importantForAccessibility "no"/"no-hide-descendants", and anything inside we can't read for sure (children passed
// in, a call, a component of our own other than an icon or a picture). A symbol or emoji alone (✕, ‹, +, ❤) is not a word.
//   node scripts/check-a11y-labels.mjs              list them (file:line), most first
//   node scripts/check-a11y-labels.mjs --strict     also list the ones we can't tell, to read by hand
//   node scripts/check-a11y-labels.mjs --baseline   write today's counts to scripts/a11y-labels-baseline.json (after fixing; the test lets a
//                                                   file's count go down, never up)
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const ts = createRequire(import.meta.url)('typescript');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const BASELINE = path.join(ROOT, 'scripts', 'a11y-labels-baseline.json');
/** The counts the test holds the app to: { total, files: { 'screens/X.tsx': n } }. */
export const baseline = () => JSON.parse(fs.readFileSync(BASELINE, 'utf8'));
const TOUCH = /^(Pressable|TouchableOpacity|TouchableHighlight|TouchableWithoutFeedback|TouchableNativeFeedback|PressScale|RipplePress|APressable)$/;
const TEXTY = /(^|\.)(Text|T|B|H|Lx|Lbl|Head|Pill|Mark|MojiInline|MojiText|CountText)$|Text$/;
const PICTURE = /(Icon|Ico|Glyph|Image|Img|Avatar|Photo|Picture|Logo|Svg|Path|Circle|Rect|Gradient|Blur|Spinner|ActivityIndicator|Dot|Swatch|Video|Lottie)$/;
const OURS = { Btn: 'title', CBtn: 'title', Row: 'title', CRow: 'title', IconBtn: 'label', CIconBtn: 'label', Chip: 'label', CChip: 'label' };
const CARD = /^(Card|CCard)$/;
const NAMED = new Set(['accessibilityLabel', 'aria-label', 'aria-labelledby', 'accessibilityLabelledBy']);
const words = s => /[\p{L}\p{N}]/u.test(s);
let STRICT = false;   // --strict: also list what we can't tell (a value outside a Text, our own component), for reading by hand
const tagName = n => (ts.isJsxElement(n) ? n.openingElement : n).tagName.getText();
const attrs = n => (ts.isJsxElement(n) ? n.openingElement : n).attributes.properties;
const attr = (n, k) => attrs(n).find(a => ts.isJsxAttribute(a) && a.name.getText() === k);
const kids = n => (ts.isJsxElement(n) || ts.isJsxFragment(n) ? [...n.children] : []);

/** true when a screen reader has words here, or we can't tell (a value we can't see). */
function said(e, inText = false) {
  if (!e) return false;
  if (ts.isParenthesizedExpression(e) || ts.isAsExpression(e) || ts.isNonNullExpression(e)) return said(e.expression, inText);
  if (ts.isStringLiteral(e) || ts.isNoSubstitutionTemplateLiteral(e)) return words(e.text);
  if (ts.isTemplateExpression(e)) return true;
  if (e.kind === ts.SyntaxKind.NullKeyword || e.kind === ts.SyntaxKind.FalseKeyword || e.kind === ts.SyntaxKind.TrueKeyword || (ts.isIdentifier(e) && e.text === 'undefined')) return false;
  if (ts.isNumericLiteral(e)) return true;
  if (ts.isConditionalExpression(e)) return said(e.whenTrue, inText) || said(e.whenFalse, inText);
  if (ts.isBinaryExpression(e)) { const op = e.operatorToken.kind;
    if (op === ts.SyntaxKind.AmpersandAmpersandToken) return said(e.right, inText);
    if (op === ts.SyntaxKind.BarBarToken || op === ts.SyntaxKind.QuestionQuestionToken) return said(e.left, inText) || said(e.right, inText);
    return true; }
  if (ts.isJsxElement(e) || ts.isJsxSelfClosingElement(e) || ts.isJsxFragment(e)) return readable(e);
  if (ts.isCallExpression(e) && ts.isPropertyAccessExpression(e.expression) && e.expression.name.text === 'map' && e.arguments[0] && (ts.isArrowFunction(e.arguments[0]) || ts.isFunctionExpression(e.arguments[0]))) return said(body(e.arguments[0]), inText);
  return inText || !STRICT;   // a name, a call, a property: words inside a Text; elsewhere we can't see them
}
const body = f => (ts.isBlock(f.body) ? (f.body.statements.filter(ts.isReturnStatement).map(r => r.expression)[0] ?? null) : f.body);
/** Text: has it any words (a value counts; a symbol alone doesn't)? */
const textSays = el => (attr(el, 's') || attr(el, 'children') ? true : kids(el).some(c => (ts.isJsxText(c) ? words(c.text) : ts.isJsxExpression(c) ? said(c.expression, true) : readable(c))));
function readable(n) {
  if (ts.isJsxText(n)) return words(n.text);
  if (ts.isJsxExpression(n)) return said(n.expression);
  if (ts.isJsxFragment(n)) return kids(n).some(readable);
  if (!ts.isJsxElement(n) && !ts.isJsxSelfClosingElement(n)) return false;
  const tag = tagName(n);
  if (TEXTY.test(tag)) return textSays(n);
  if (attrs(n).some(x => ts.isJsxAttribute(x) && NAMED.has(x.name.getText()))) return true;
  if (PICTURE.test(tag)) return ['label', 'title', 'text'].some(k => attr(n, k)) || kids(n).some(readable);   // a picture that draws its own words says them
  if (/^(View|Animated\.View|ScrollView|SafeAreaView|KeyboardAvoidingView|React\.Fragment|Fragment)$/.test(tag)) return kids(n).some(readable);
  if (/^[a-z]/.test(tag)) return kids(n).some(readable);      // web tags (div, span) say their text
  return STRICT ? kids(n).some(readable) : true;   // a component of our own: it may draw its own words
}
const hidden = n => attrs(n).some(a => ts.isJsxSpreadAttribute(a)) ||
  [...NAMED, 'accessibilityElementsHidden'].some(k => attr(n, k)) ||
  /^\{?\s*false\s*\}?$/.test(attr(n, 'accessible')?.initializer?.getText() ?? '') ||
  /no(-hide-descendants)?['"]/.test(attr(n, 'importantForAccessibility')?.initializer?.getText() ?? '');

const pressed = n => attr(n, 'onPress') || attr(n, 'onLongPress');
const empty = a => !!a?.initializer && /^(""|''|\{\s*(""|''|``)\s*\})$/.test(a.initializer.getText());
/** A button with nothing to say: a raw touchable or a Card with onPress and no words inside, or one of ours with an empty title or label. */
function silent(n) {
  const tag = tagName(n);
  if (OURS[tag]) return !!pressed(n) && empty(attr(n, OURS[tag]));
  if (!TOUCH.test(tag) && !(CARD.test(tag) && pressed(n))) return false;
  return !hidden(n) && !kids(n).some(readable);
}
/** Lines of the touchables in one file's source that a screen reader can't name. */
export function scanSource(src, file = 'x.tsx') {
  const sf = ts.createSourceFile(file, src, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX); const out = [];
  const visit = n => {
    if ((ts.isJsxElement(n) || ts.isJsxSelfClosingElement(n)) && silent(n)) out.push(sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1);
    ts.forEachChild(n, visit);
  };
  visit(sf); return out;
}
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => (e.isDirectory() ? walk(path.join(d, e.name)) : e.name.endsWith('.tsx') ? [path.join(d, e.name)] : []));
/** { 'screens/X.tsx': [lines…] } for every file of src/ with at least one. */
export function scan(src = path.join(ROOT, 'src')) {
  const out = {};
  for (const f of walk(src).sort()) { const lines = scanSource(fs.readFileSync(f, 'utf8'), f); if (lines.length) out[path.relative(src, f).split(path.sep).join('/')] = lines; }
  return out;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  STRICT = process.argv.includes('--strict');
  const found = scan(); const total = Object.values(found).reduce((n, l) => n + l.length, 0);
  if (process.argv.includes('--baseline')) {
    const counts = Object.fromEntries(Object.entries(found).map(([f, l]) => [f, l.length]));
    fs.writeFileSync(BASELINE, JSON.stringify({ total, files: counts }, null, 1) + '\n');
  } else for (const [f, l] of Object.entries(found).sort((a, b) => b[1].length - a[1].length)) console.log(`${l.length}\t${f}:${l.join(',')}`);
  console.log(`touchables with no words for a screen reader: ${total} in ${Object.keys(found).length} files`);
}

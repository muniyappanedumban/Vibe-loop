// Owner 26 Dec ("lots of alignment issues"): three things that made rows look crooked, kept away for good.
// 1) an icon or a button beside words with no alignItems: the words stay at the top; 2) words in a row that cannot shrink: a long name pushes the rest off
// a small phone; 3) a text box with its button beside it placed by hand: use components/FieldRow, which stands the button on the middle of the box.
// 4) sheets: the last button stays above the phone's own buttons. MoModal does it for a sheet that slides up, or that says `low`; nobody adds that room twice.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
const ts = createRequire(import.meta.url)('typescript');

const ROOT = path.join(import.meta.dirname, '..', 'src');
const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : e.name.endsWith('.tsx') ? [path.join(d, e.name)] : []);
const ICON = /^(Icon|ChatIcon|Svg|MarkOr|SkyGlyph|ShopIcon|VibeMoji|BubbleMoji|SpeakerIcon)$/, TALL = /^(Avatar|CAvatar|MoodAvatar|Toggle|CToggle|Btn|CBtn|IconBtn|CIconBtn|Chip|CChip|Switch|Tag)$/, BOX = /^(View|Pressable|PressScale|TouchableOpacity|Animated\.View|LinearGradient)$/;
const crooked: string[] = [], floats: string[] = [], pushes: string[] = [], byHand: string[] = [], hidden: string[] = [], twice: string[] = [];

for (const f of walk(ROOT)) {
  const text = fs.readFileSync(f, 'utf8'); if (!text.includes("'row'") && !text.includes('<MoModal')) continue; const sf = ts.createSourceFile(f, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX); const name = path.relative(ROOT, f), named: Record<string, any> = {};
  const props = (o: any) => { const r: any = {}; for (const p of o.properties) if (ts.isPropertyAssignment(p) || ts.isShorthandPropertyAssignment(p)) r[p.name.getText().replace(/['"]/g, '')] = p.initializer ? p.initializer.getText() : '?'; return r; };
  const seek = (n: any) => {
    if (ts.isVariableDeclaration(n) && n.initializer) {
      if (/StyleSheet\.create|liveSheet/.test(n.initializer.getText().slice(0, 120))) { const v = (m: any) => { if (ts.isPropertyAssignment(m) && ts.isObjectLiteralExpression(m.initializer)) named[m.name.getText()] = props(m.initializer); ts.forEachChild(m, v); }; v(n.initializer); }
      else { let i = n.initializer; while (ts.isAsExpression(i) || ts.isParenthesizedExpression(i)) i = i.expression; if (ts.isObjectLiteralExpression(i)) named['$' + n.name.getText()] = props(i); }
    }
    ts.forEachChild(n, seek);
  }; seek(sf);
  let unknown = false;      // a style this check cannot read: no opinion
  const read = (e: any): any => {
    if (!e) return {}; if (ts.isJsxExpression(e) || ts.isParenthesizedExpression(e) || ts.isAsExpression(e)) return read(e.expression); if (ts.isObjectLiteralExpression(e)) return props(e);
    if (ts.isArrayLiteralExpression(e)) return Object.assign({}, ...e.elements.map(read)); if (ts.isConditionalExpression(e)) return { ...read(e.whenTrue), ...read(e.whenFalse) }; if (ts.isBinaryExpression(e)) return read(e.right); if (ts.isArrowFunction(e)) return read(e.body);
    const r = ts.isPropertyAccessExpression(e) ? named[e.name.text] : ts.isIdentifier(e) ? named['$' + e.text] : undefined; if (!r) unknown = true; return r ?? {};
  };
  const open = (n: any) => ts.isJsxElement(n) ? n.openingElement : n, tag = (n: any): string => open(n).tagName.getText(), at = (n: any) => sf.getLineAndCharacterOfPosition(n.getStart()).line + 1;
  const style = (n: any) => { const a = open(n).attributes.properties.find((x: any) => ts.isJsxAttribute(x) && x.name.getText() === 'style'); return a ? read(a.initializer) : {}; };
  const kids = (n: any) => { const r: any[] = []; const add = (c: any) => { if (!c) return; if (ts.isJsxElement(c) || ts.isJsxSelfClosingElement(c)) r.push(c); else if (ts.isJsxFragment(c)) c.children.forEach(add); else if (ts.isJsxExpression(c) || ts.isParenthesizedExpression(c)) add(c.expression);
    else if (ts.isConditionalExpression(c)) { add(c.whenTrue); add(c.whenFalse); } else if (ts.isBinaryExpression(c)) add(c.right); else if (ts.isCallExpression(c)) c.arguments.forEach((a: any) => { if (ts.isArrowFunction(a)) add(a.body); }); }; n.children.forEach(add); return r; };
  const box = (n: any): boolean => /^(Field|CInput)$/.test(tag(n)) || (ts.isJsxElement(n) && tag(n) === 'View' && (k => k.length === 1 && box(k[0]))(kids(n)));
  const visit = (n: any) => {
    if (ts.isJsxElement(n) && tag(n) === 'MoModal') {
      const how = open(n).attributes.getText(), inside = n.children.map((c: any) => c.getText()).join(''), first = n.children.find((c: any) => ts.isJsxElement(c)), room = /\b(ins|safe|insets)\.bottom/.test(inside);
      const up = /animationType="slide"/.test(how) || /(^|\s)low(\s|$)/.test(how);
      if (/\btransparent\b/.test(how) && !up && !room && first && /'flex-end'/.test(open(first).attributes.getText()) && !/'row'/.test(open(first).attributes.getText())) hidden.push(`${name}:${at(n)}`);
      if (/\btransparent\b/.test(how) && up && room) twice.push(`${name}:${at(n)}`);
    }
    if (ts.isJsxElement(n) && BOX.test(tag(n))) {
      unknown = false; const st = style(n), dim = unknown;
      if (/row/.test(st.flexDirection ?? '')) {
        const ks = kids(n), names = ks.map(tag), words = ks.filter(k => tag(k) === 'Text');
        if (!dim && !st.alignItems && words.length && names.some(x => ICON.test(x) || TALL.test(x))) crooked.push(`${name}:${at(n)}`);
        if (!dim && /flex-start/.test(st.alignItems ?? '') && ks.length > 1 && names.some(x => /^(Icon|ChatIcon|SkyGlyph)$/.test(x))) floats.push(`${name}:${at(n)}`);
        if (ks.some(box) && names.some(x => /^(C?Btn|C?IconBtn|C?Chip)$/.test(x))) byHand.push(`${name}:${at(n)}`);
        if (!/wrap/.test(st.flexWrap ?? '') && ks.length > 1) for (const t of words) {
          unknown = false; const own = style(t); if (unknown || ['flex', 'flexShrink', 'width', 'maxWidth', 'minWidth', 'position'].some(k => k in own)) continue;
          const say = (ts.isJsxElement(t) ? t.children.map((c: any) => c.getText()).join('') : '').replace(/\{\$t\([^,]+,\s*(['"])(.*?)\1\)\}/g, '$2');
          if (/\{/.test(say) ? /name|title|label|text|\bt\b|sub|handle|place|note|desc|city/i.test(say) : say.length > 22) pushes.push(`${name}:${at(t)} ${say.slice(0, 60).replace(/\s+/g, ' ')}`);
        }
      }
    }
    ts.forEachChild(n, visit);
  }; visit(sf);
}
test('an icon or a button stands on one middle with the words beside it', () => assert.deepEqual(crooked, []));
test('beside words of several lines the icon stands on the middle of the first line: <FirstLine of={letter size}> from components/Glyph', () => assert.deepEqual(floats, []));
test('words in a row shrink before they push the rest off the screen', () => {
  // short by themselves: a count, a clock time
  const short = /reactionText\(|toFixed\(|E\.clock\(|rain_n|spanText\(/; assert.deepEqual(pushes.filter(x => !short.test(x)), []);
});
test('a box and its button on one line go through FieldRow', () => assert.deepEqual(byHand, []));
test('a sheet at the bottom keeps its last button above the buttons of the phone, once', () => {
  assert.deepEqual(hidden.filter(x => !x.startsWith('navigation/ElevenBar.tsx')), []);   // its bars bring their own room
  assert.deepEqual(twice, []);
});
test("the mark under the chosen tab lies over the tab, so its icon stays on the line of the others", () => {
  const read = (f: string) => fs.readFileSync(path.join(ROOT, 'navigation', f), 'utf8'), flat = [...(read('SkylineTabBar.tsx') + read('GlowBar.tsx')).matchAll(/\{[^{}]*width: 14, height: 3[^{}]*\}/g)].map(m => m[0]);
  assert.equal(flat.length, 3); for (const x of flat) assert.match(x, /position: 'absolute', bottom: \d/);
});

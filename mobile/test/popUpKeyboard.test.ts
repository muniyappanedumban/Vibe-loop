// Owner 26 Dec, best experience: the phone's keyboard never lies over the box a person types in, nor over the button under it, and the first tap on a button counts.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs'; import ts from 'typescript';
const root = new URL('../src/', import.meta.url); const files = (readdirSync(root, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx')); const src: Record<string, string> = Object.fromEntries(files.map(f => [f, readFileSync(new URL(f, root), 'utf8')]));
const trees = Object.fromEntries(files.map(f => [f, ts.createSourceFile(f, src[f], ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)]));
type Part = { f: string; t: string }; const parts: Record<string, Part[]> = {}; let at = ''; const add = (n: string, t: string) => { (Object.hasOwn(parts, n) ? parts[n] : (parts[n] = [])).push({ f: at, t }); };
/** A name means the part of its own file first; only else one of the same name elsewhere (two files may each have a Sheet). */
const named = (n: string, f: string): Part[] => { const all = Object.hasOwn(parts, n) ? parts[n] : [], own = all.filter(p => p.f === f); return own.length ? own : all; };
for (const f of files) { at = f; for (const s of trees[f].statements) { if (ts.isFunctionDeclaration(s) && s.name) add(s.name.text, s.getText()); if (ts.isVariableStatement(s)) for (const d of s.declarationList.declarations) if (ts.isIdentifier(d.name)) add(d.name.text, d.getText()); } }
const memo = new Map<string, boolean>(); const inside = (t: string) => [...new Set([...t.matchAll(/<([A-Z]\w+)/g)].map(x => x[1]))].filter(x => x !== 'MoModal' && x !== 'LookPicker' /* its box is in a page of its own */);
const holds = (n: string, f: string, re: RegExp, deep = 0): boolean => { const k = n + ' ' + (named(n, f)[0]?.f === f ? f : '') + re.source; if (memo.has(k)) return memo.get(k)!; memo.set(k, false); const y = named(n, f).some(b => re.test(b.t) || (deep < 3 && inside(b.t).some(x => x !== n && holds(x, b.f, re, deep + 1)))); memo.set(k, y); return y; };
const any = (t: string, f: string, re: RegExp) => re.test(t) || inside(t).some(x => holds(x, f, re)); const BOX = /<(TextInput|EmojiInput)\b/, OWN = /KeyboardAvoidingView|useKeyboardLift/;
const each = (tag: RegExp, go: (f: string, open: string, whole: string, line: number) => void) => { for (const f of files) { const v = (n: ts.Node) => { if (ts.isJsxElement(n) || ts.isJsxSelfClosingElement(n)) { const o = ts.isJsxElement(n) ? n.openingElement : n; if (tag.test(o.tagName.getText())) go(f, o.getText(), n.getText(), trees[f].getLineAndCharacterOfPosition(n.getStart()).line + 1); } ts.forEachChild(n, v); }; v(trees[f]); } };
test('every pop-up rises with the keyboard, in one place', () => {
  const m = src['lib/motion.tsx']; assert.match(m, /const up = useKeyboardLift\(\(over \|\| typed === true\) && p\.visible !== false, !rm\); const room = up \|\| \(sheet \? ins\.bottom : 0\);/); assert.match(m, /<View style=\{\{ flex: 1, paddingBottom: room \}\}>\{over \? at\.kids : p\.children\}/);
  const twice: string[] = [], under: string[] = []; let seen = 0;
  each(/^MoModal$/, (f, open, whole, line) => { seen++; const over = /\btransparent\b/.test(open), own = any(whole, f, OWN); if (over && own) twice.push(`${f}:${line}`); if (!over && !/\btyped\b/.test(open) && !own && any(whole, f, BOX)) under.push(`${f}:${line}`); });
  assert.ok(seen > 50, String(seen)); assert.deepEqual(twice, [], 'a pop-up that rises by itself as well: it would stand too high'); assert.deepEqual(under, [], 'a whole page over the page with a text box: say `typed`');
});
test('the first tap on a button counts while the keyboard is open', () => {
  const bad: string[] = []; each(/^(ScrollView|FlatList|SectionList|Animated\.ScrollView)$/, (f, open, whole, line) => { if (!/keyboardShouldPersistTaps/.test(open) && !/\bhorizontal\b/.test(open) && any(whole, f, BOX)) bad.push(`${f}:${line}`); });
  assert.deepEqual(bad.filter(x => !x.startsWith('screens/Social.tsx:')), [], 'add keyboardShouldPersistTaps="handled"');      // Social: the Videos page, no text box of its own in the list
});
test('a full-screen page keeps its top buttons out of the phone’s clock, notch and camera hole', () => {
  const bad = files.flatMap(f => src[f].split('\n').flatMap((l, i) => (/position: 'absolute'/.test(l) && /\btop: ?(4[0-9]|5[0-9])\b/.test(l) && /right: ?\d|left: ?\d|alignSelf/.test(l) && /close|Close|label|Text|style=\{\{/.test(l) && !/ins\.|pointerEvents="none"|topEdge/.test(l) ? [`${f}:${i + 1}`] : [])));
  assert.deepEqual(bad.filter(x => !/^(screens\/TripStory|components\/VideoClip)/.test(x)), [], 'use topEdge(…) from lib/topEdge');
  assert.match(readFileSync(new URL('lib/topEdge.ts', root), 'utf8'), /Math\.max\(was, Math\.round\(\(initialWindowMetrics\?\.insets\.top \?\? 0\) \+ 4\)\)/);
});

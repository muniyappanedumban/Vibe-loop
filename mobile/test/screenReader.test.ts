// 043: every button a screen reader reaches has a name, and buttons inside a pressable area can be reached on an iPhone (lib/holds.ts).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs'; import ts from 'typescript';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const root = new URL('../', import.meta.url); const files = (readdirSync(new URL('src', root), { recursive: true }) as string[]).filter(f => f.endsWith('.tsx')).map(f => 'src/' + f);
const PRESS = /^(Pressable|PressScale|TouchableOpacity)$/, CARD = /^(Card|CCard)$/, SAYS = /<(\w*Text|Tag|Row|CRow|Stat|Chip|Label)\b|accessibilityLabel|\{children\}|\{inner\}/, BTN = /<(Pressable|PressScale|Btn|CBtn|IconBtn|Chip|CChip|Toggle|TextInput|Segmented)\b/;
const bad: { name: string[]; inside: string[] } = { name: [], inside: [] };
for (const f of files) {
  const sf = ts.createSourceFile(f, __RFS(new URL(f, root), 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const visit = (n: ts.Node): void => {
    if (ts.isJsxElement(n) || ts.isJsxSelfClosingElement(n)) {
      const o = ts.isJsxElement(n) ? n.openingElement : n, tag = o.tagName.getText(sf), has = o.attributes.properties.map(a => (ts.isJsxSpreadAttribute(a) ? '...' : a.name!.getText(sf)));
      const body = ts.isJsxElement(n) ? n.children.map(c => c.getText(sf)).join('') : '', at = `${f}:${sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1}`;
      if (has.includes('onPress') && !has.includes('...') && !has.includes('accessible')) {
        if (PRESS.test(tag) && !has.includes('accessibilityLabel') && !SAYS.test(body)) bad.name.push(at);
        if ((PRESS.test(tag) || (CARD.test(tag) && !has.includes('holds'))) && BTN.test(body)) bad.inside.push(at);
      } }
    ts.forEachChild(n, visit); };
  visit(sf); }
test('043: no button without a name', () => assert.deepEqual(bad.name, []));
test('043: a pressable area with buttons inside says so ({...HOLDS}, or holds on a card)', () => assert.deepEqual(bad.inside, []));
test('045: the keyboard ring is OFF by default and web only', () => { const r = (p: string) => __RFS(new URL(p, root), 'utf8');
  assert.match(r('../backend/app/config_resolver.py'), /\["focusRing"\] = False/); assert.match(r('src/lib/focusRing.ts'), /Platform\.OS === 'web'/); assert.match(r('App.tsx'), /startFocusRing\(\)/); });

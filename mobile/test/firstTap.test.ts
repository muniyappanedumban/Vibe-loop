import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { letTapsThrough } from '../src/lib/firstTap.ts';

const Native = Object.assign(() => null, { Context: { c: 1 } }); let asked = 0;
const rn: any = { get ScrollView() { asked++; return Native; }, get View() { return 'View'; } };
letTapsThrough(rn, (type, props) => ({ type, props }));

test('a list lets the first tap through while the keyboard is open', () => {
  const el = rn.ScrollView({ horizontal: true, children: ['a'] }); assert.equal(el.type, Native); assert.deepEqual(el.props, { horizontal: true, children: ['a'], keyboardShouldPersistTaps: 'handled' });
});
test('a list that says what it wants is left alone, and the ref goes on to the list', () => {
  for (const v of ['never', 'always', 'handled']) assert.equal(rn.ScrollView({ keyboardShouldPersistTaps: v }).props.keyboardShouldPersistTaps, v);
  const ref = () => {}; assert.equal(rn.ScrollView({ ref }).props.ref, ref);
});
test('it is the same part each time, with what other parts read from it; nothing else changes', () => {
  assert.equal(rn.ScrollView, rn.ScrollView); assert.equal(rn.ScrollView.Context, Native.Context); assert.equal(rn.ScrollView.displayName, 'ScrollView'); assert.equal(rn.View, 'View'); assert.equal(asked, 1);
});
test('it is switched on before the first page, and React Native still offers its parts the way this needs', () => {
  const src = readFileSync(new URL('../index.ts', import.meta.url), 'utf8'); const at = src.indexOf("import './src/lib/firstTapOn'"); assert.ok(at > 0 && at < src.indexOf('./src/theme/applyTheme'));
  const list = readFileSync(new URL('../node_modules/react-native/index.js', import.meta.url), 'utf8'); assert.match(list, /module\.exports = \{/); assert.match(list, /get ScrollView\(\) \{/); assert.doesNotMatch(list, /Object\.freeze\(module\.exports/);
});

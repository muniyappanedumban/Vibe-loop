// R44 #375: a switch with no admin control is a switch nobody can turn off. The Switch Desk lists every key the server's registry
// returns (never a hard-coded list), and every change it can make sends a reason; this pins both, so neither can quietly regress.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { is3d } from '../src/easyAdmin.ts';
import { yesLine } from '../src/noted.ts';

const src = readFileSync('src/pages/SwitchDesk.tsx', 'utf8');
const app = readFileSync('src/App.tsx', 'utf8');

test('the desk lists what the server knows, not a fixed list', () => {
  assert.match(src, /useApi<Reg\[\][^(]*>\('\/admin\/features\/registry'\)/);
  assert.doesNotMatch(src, /FEATURE_KEYS/);
});
test('it is a page staff can reach, with the config permission', () => {
  assert.match(app, /\['switchdesk', 'Switch desk'\]/); assert.match(app, /switchdesk: 'config\.read'/); assert.match(app, /switchdesk: SwitchDesk/);
});
test('easy (owner, 27 Dec): no typed word, no asked reason; one Yes at most; every change still writes its line in the history', () => {
  assert.doesNotMatch(src, /typed\(|\bask\(|\.length < 5/); assert.match(src, /reason: 'Changed together from Switch desk'/); assert.match(src, /'Changed from Switch desk'/);
  assert.equal((src.match(/await sure\(/g) ?? []).length, 1); assert.match(src, /pressOn\(k, 'Switch desk'\)/);
  assert.equal((src.match(/body: body\(/g) ?? []).length, 5);
});
test('Undo takes back one press, and all that is shown goes on from one list that says what stays off', () => {
  assert.match(src, /undoPress\(id\)/); assert.match(src, /undo=\{undoAll\}/); assert.match(src, /keys: offShown, dryRun: true/); assert.match(src, /no: x\.why/);
});
test('3D and avatars are one press away', () => { assert.ok(is3d('story3d', '') && is3d('myAvatar', '') && is3d('x', 'Fly around in 3D') && !is3d('polls', 'Polls')); });
test('one Yes names what is money or protection; nothing to name, nothing asked', () => {
  assert.equal(yesLine('a', 'A', []), null); assert.equal(yesLine('a', 'A', undefined), null);
  assert.equal(yesLine('a', 'A', [{ key: 'a', name: 'A', why: 'money' }, { key: 'b', name: 'B', why: 'protection' }]), 'Turn on A? It is about money. It also turns on B (protection).');
});

// R44 #375: a switch with no admin control is a switch nobody can turn off. The Switch Desk lists every key the server's registry
// returns (never a hard-coded list), and every change it can make sends a reason; this pins both, so neither can quietly regress.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = readFileSync('src/pages/SwitchDesk.tsx', 'utf8');
const app = readFileSync('src/App.tsx', 'utf8');

test('the desk lists what the server knows, not a fixed list', () => {
  assert.match(src, /useApi<Reg\[\][^(]*>\('\/admin\/features\/registry'\)/);
  assert.doesNotMatch(src, /FEATURE_KEYS/);
});
test('it is a page staff can reach, with the config permission', () => {
  assert.match(app, /\['switchdesk', 'Switch desk'\]/); assert.match(app, /switchdesk: 'config\.read'/); assert.match(app, /switchdesk: SwitchDesk/);
});
test('every change sends a reason and nothing can be sent without one', () => {
  const calls = src.match(/method: '(PUT|POST|DELETE)'/g) ?? [];
  assert.equal(calls.length, 8);      // five for one switch, one for several at once, one for the big switch in the list, one that turns it on with what it needs (turn_on.py, which writes its own line in the history)
  assert.match(src, /why\.trim\(\)\.length < 5\) \{ setNote\('Not changed/); assert.match(src, /body: \{ on, reason: why\.trim\(\) \}/);
  assert.match(src, /body: \{ keys, mode: m, reason: why\.trim\(\) \}/); assert.equal((src.match(/!many\.length \|\| why\.trim\(\)\.length < 5/g) ?? []).length, 2);
  assert.equal((src.match(/body: body\(/g) ?? []).length, 5);
  assert.equal((src.match(/disabled=\{busy \|\| !ok/g) ?? []).length, 5);
});

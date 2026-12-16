import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { pickLaunch, proofProblem, type LaunchRow } from '../src/launch.ts';
const r = (id: string, state: LaunchRow['state']): LaunchRow => ({ id, name: id, line: null, module: 'core', state, why: state === 'needs' ? 'No test recorded yet' : 'x', proof: null, alone: false });
test('the tabs and the search pick the right rows', () => { const a = [r('voice', 'ready'), r('scan', 'needs'), r('songs', 'no'), r('posts', 'on')];
  assert.equal(pickLaunch(a, 'all', '').length, 4); assert.deepEqual(pickLaunch(a, 'ready', '').map(x => x.id), ['voice']); assert.deepEqual(pickLaunch(a, 'all', 'no test').map(x => x.id), ['scan']); });
test('a proof needs real words and a reason', () => { assert.ok(proofProblem('ready', 'ok', 'test')); assert.ok(proofProblem('needs', '', 'test')); assert.ok(proofProblem('ready', 'Tested on a phone, all fine', '')); assert.equal(proofProblem('ready', 'Tested on a phone, all fine', 'checked'), null); });
test('all on is checked first, asks, and sends only what was shown', () => { const s = readFileSync(new URL('../src/pages/LaunchControl.tsx', import.meta.url), 'utf8');
  assert.ok(s.indexOf('dryRun: true') < s.indexOf('await sure(') && s.indexOf('await sure(') < s.indexOf('keys: on.map')); const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); assert.match(app, /launch: LaunchControl/); assert.match(app, /launch: 'config\.read'/); });

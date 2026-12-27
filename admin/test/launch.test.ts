import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { firstWords, pickLaunch, proofProblem, type LaunchRow } from '../src/launch.ts';
const r = (id: string, state: LaunchRow['state']): LaunchRow => ({ id, name: id, line: null, module: 'core', state, why: state === 'needs' ? 'No test recorded yet' : 'x', proof: null, alone: false, mark: 'pending' });
test('the tabs and the search pick the right rows', () => { const a = [r('voice', 'ready'), r('scan', 'needs'), r('songs', 'no'), r('posts', 'on')];
  assert.equal(pickLaunch(a, 'all', '').length, 4); assert.deepEqual(pickLaunch(a, 'ready', '').map(x => x.id), ['voice']); assert.deepEqual(pickLaunch(a, 'all', 'no test').map(x => x.id), ['scan']); });
test('a proof needs real words and a reason', () => { assert.ok(proofProblem('ready', 'ok', 'test')); assert.ok(proofProblem('needs', '', 'test')); assert.ok(proofProblem('ready', 'Tested on a phone, all fine', '')); assert.equal(proofProblem('ready', 'Tested on a phone, all fine', 'checked'), null); });
test('all on is checked first, asks, and sends only what was shown', () => { const s = readFileSync(new URL('../src/pages/LaunchControl.tsx', import.meta.url), 'utf8');
  assert.match(s, /dryRun: true[\s\S]*setReady\(\{ on: c\.on/); assert.match(s, /<BulkPanel verb="Turn on for everyone:" rows=\{ready\.on\.map\(x => \(\{ id: x\.id/); assert.match(s, /sendAll = async \(keys: string\[\]\)[^\n]*reason: await noted\([^\n]*, keys \}/);      // the window sends the ids it listed, no others
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); assert.match(app, /launch: LaunchControl/); assert.match(app, /launch: 'config\.read'/); });
test('the completion mark filters beside the tab', () => { const a = [{ ...r('voice', 'on'), mark: 'new' as const }, r('scan', 'on')]; assert.deepEqual(pickLaunch(a, 'on', '', 'new').map(x => x.id), ['voice']); assert.deepEqual(pickLaunch(a, 'all', '', 'pending').map(x => x.id), ['scan']); assert.equal(pickLaunch(a, 'all', '').length, 2); });
test('what the builders show is offered for a person to check, never over their own words', () => {
  assert.equal(firstWords({ proof: 'Tried on a phone, all fine', built: 'Tests: test_a.py.' }), 'Tried on a phone, all fine'); assert.equal(firstWords({ proof: null, built: 'Tests: test_a.py.' }), 'Tests: test_a.py.');
  assert.equal(firstWords({ proof: null, built: null }), ''); assert.equal(firstWords({ proof: null, built: 'x'.repeat(400) }).length, 300); });

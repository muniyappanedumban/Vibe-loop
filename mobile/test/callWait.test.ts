import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { askAgain, joinHelp, mediaWhy } from '../src/lib/callWait';
const at = { phase: 'joining', lobby: false, failed: false, slow: false };
test('a slow or failed try to join offers Try again; waiting for the host, being in or having left does not', () => {
  assert.equal(joinHelp(at), null); assert.equal(joinHelp({ ...at, slow: true }), 'slow'); assert.equal(joinHelp({ ...at, slow: true, failed: true }), 'failed');
  assert.equal(joinHelp({ ...at, lobby: true, slow: true }), null);
  for (const phase of ['ring', 'in', 'ended']) assert.equal(joinHelp({ ...at, phase, failed: true, slow: true }), null);
});
test('when the line is back only an unanswered wish to join is sent again', () => {
  const x = { phase: 'joining', lobby: false, waitsForLine: false, asked: false };
  assert.equal(askAgain(x), false); assert.equal(askAgain({ ...x, asked: true }), true); assert.equal(askAgain({ ...x, waitsForLine: true }), true);
  assert.equal(askAgain({ ...x, phase: 'ring', waitsForLine: true }), true); assert.equal(askAgain({ ...x, phase: 'ring', asked: true }), false);   // it rings: nobody pressed Join yet
  assert.equal(askAgain({ ...x, lobby: true, asked: true }), false);
  for (const phase of ['in', 'ended']) assert.equal(askAgain({ ...x, phase, asked: true, waitsForLine: true }), false);
});
test('a closed microphone or camera is said in plain words; other faults keep their own', () => {
  assert.equal(mediaWhy({ name: 'NotAllowedError' }), 'not_allowed'); assert.equal(mediaWhy(new Error('Permission denied')), 'not_allowed');
  assert.equal(mediaWhy({ name: 'NotFoundError' }), 'none'); assert.equal(mediaWhy({ name: 'NotReadableError' }), 'in_use');
  assert.equal(mediaWhy(new Error('The call has ended')), null); assert.equal(mediaWhy(undefined), null);
});
test('the call screen asks once at a time and the Studio parts never stay on Looking…', () => {
  const g = readFileSync('src/chat/screens/GroupCall.tsx', 'utf8'); assert.match(g, /if \(going\.current\) return; going\.current = true/); assert.match(g, /finally \{ going\.current = false; \}/);
  const s = readFileSync('src/components/StudioSmart.tsx', 'utf8'); assert.equal((s.match(/<LoadState err=\{bad\} onRetry=/g) ?? []).length, 2);
});
test('a page that could not be read says so: it never shows an empty kit, an empty library or a blank call link', () => {
  const kit = readFileSync('src/screens/StudioExtras.tsx', 'utf8'); assert.match(kit, /logo: string \} \| null>\(null\)/); assert.match(kit, /brandKit === true && kit \?/);   // an empty kit would be saved over the real one
  assert.match(readFileSync('src/screens/AudioStudio.tsx', 'utf8'), /!busy && !bad && !items\.length/);
  assert.match(readFileSync('src/chat/screens/CallLinks.tsx', 'utf8'), /!err && !p \? <ActivityIndicator/);
});

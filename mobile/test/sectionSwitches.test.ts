import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SECTION_SWITCH, NEVER_SWITCHED, sectionOn } from '../src/lib/sectionSwitches';
test('a section is on unless its switch is explicitly off', () => {
  assert.equal(sectionOn('Duet', {}), true);
  assert.equal(sectionOn('Duet', { duets: false }), false);
  assert.equal(sectionOn('SignIn', { duets: false }), true);
  assert.equal(sectionOn('Unknown', undefined), true);
});
test('account, safety and money-owed screens are never behind a switch', () => {
  for (const r of NEVER_SWITCHED) assert.equal(SECTION_SWITCH[r], undefined, r);
});
test('every switched route is a real stack route, and Gate reads the switch', () => {
  const app = readFileSync('App.tsx', 'utf8') + readFileSync('src/screens/extras/index.ts', 'utf8');
  for (const r of Object.keys(SECTION_SWITCH)) assert.match(app, new RegExp(`[{ ,]${r}[,:\\s}]`), r);
  assert.match(readFileSync('src/components/Gate.tsx', 'utf8'), /sectionOn\(key/);
});

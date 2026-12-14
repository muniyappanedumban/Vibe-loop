import test from 'node:test';
import assert from 'node:assert/strict';
import { switchNote, type MainSwitch } from '../src/mainSwitchNote.ts';

const s = (o: Partial<MainSwitch>): MainSwitch => ({ key: 'hush', label: 'Hush', on: false, offMeans: 'Chat is hidden.', store: 'modules.chat', address: null, needsAddress: false, heldOff: false, ...o });

test('the note says what is true now', () => {
  assert.equal(switchNote(s({ on: true })), 'On');
  assert.equal(switchNote(s({ on: true, address: 'https://x.in/ads/' })), 'On at https://x.in/ads/');
  assert.equal(switchNote(s({})), 'Off. Chat is hidden.');
  assert.match(switchNote(s({ needsAddress: true })), /Add its address/);
  assert.match(switchNote(s({ heldOff: true })), /another switch/);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { matchLine } from '../src/lib/gameHistory.ts';

test('match history in words', () => {
  assert.equal(matchLine({ game: 'chess', name: 'Chess', at: 1, result: 'lost', against: 'computer' }), 'Chess: You lost against the computer');
  assert.equal(matchLine({ game: 'badminton4', name: 'Badminton', at: 1, result: 'won', against: 'people' }), 'Badminton: You won');
});

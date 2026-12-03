import { test } from 'node:test'; import assert from 'node:assert/strict';
import { colourKey } from '../src/lib/colourKey';
test('a colour is said by its name', () => {
  for (const [hex, name] of [['#FFFFFF', 'white'], ['#0B1F24', 'black'], ['#808080', 'grey'], ['#D7263D', 'red'], ['#FF8A1F', 'orange'], ['#FFC23D', 'yellow'], ['#2FB67C', 'green'], ['#00B39B', 'teal'], ['#14A8E6', 'blue'], ['#7B5CFF', 'purple'], ['#E5488A', 'pink']]) assert.equal(colourKey(hex), name, hex);
});

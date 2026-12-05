import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanCuts, makeCutsOn, withCuts } from '../src/lib/makeCuts';

test('make cuts: strict switch; cuts cleaned inside the clip and joined', () => {
  assert.equal(makeCutsOn({ makeCuts: 'true' }), false); assert.equal(makeCutsOn({ makeCuts: true }), true);
  assert.deepEqual(cleanCuts([{ at: 5.5, until: 3 }, { at: 5, until: 6 }, { at: 9, until: 9.1 }, { at: -1, until: 0.5 }], 0, 8), [{ at: 0, until: 0.5 }, { at: 3, until: 6 }]);
});

test('withCuts adds cut items on the video track and keeps the other tracks', () => {
  const old = [{ id: 'captions', kind: 'captions', items: [{ id: 'c1', at: 0, until: 1, text: 'hi' } as any] }];
  const t = withCuts(10, [{ at: 3, until: 5.5 }], old);
  assert.ok(t.some(x => x.kind === 'captions'));
  const v = t.find(x => x.kind === 'video')!; assert.equal(v.items.length, 1);
  assert.equal((v.items[0] as any).cut, true); assert.equal((v.items[0] as any).at, 3); assert.equal((v.items[0] as any).until, 5.5);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { CameraReady, dualLayout, handPair, isDual, stillPair, takePair } from '../src/lib/dual';

const f = (...u: string[]) => u.map(uri => ({ file: { uri } }));
test('the pair is handed over once', () => { handPair(['a', 'b']); assert.deepEqual(takePair(), ['a', 'b']); assert.equal(takePair(), null); });
test('only the two photos as they were taken stay one picture', () => {
  assert.equal(stillPair(['a', 'b'], f('a', 'b')), true);
  for (const x of [f('b', 'a'), f('a'), f('a', 'b', 'c'), f('a', 'c')]) assert.equal(stillPair(['a', 'b'], x), false);
  assert.equal(stillPair(null, f('a', 'b')), false);
});
test('shown as one picture only when marked and made of two photos', () => {
  const i = { kind: 'image' }, v = { kind: 'video' };
  assert.equal(isDual({ dual: true }, [i, i]), true);
  for (const [c, m] of [[null, [i, i]], [{ dual: 1 }, [i, i]], [{ dual: true }, [i, v]], [{ dual: true }, [i]], [{ dual: true }, null]] as any[]) assert.equal(isDual(c, m), false);
});
test('the layouts; an unknown one is an ordinary Drop', () => {
  const i = { kind: 'image' };
  for (const [d, want] of [[true, 'corner'], ['side', 'side'], ['stack', 'stack'], ['corner', null], ['x', null], [undefined, null]] as any[]) assert.equal(dualLayout({ dual: d }, [i, i]), want);
  assert.equal(dualLayout({ dual: 'side' }, [i, i, i]), null);
});
test('waits for the turned camera, and not for ever', async () => {
  const r = new CameraReady(); let t = Date.now(); const p = r.wait(2000); r.ready(); await p; assert.ok(Date.now() - t < 500);
  t = Date.now(); await r.wait(30); assert.ok(Date.now() - t >= 25); r.ready();
});

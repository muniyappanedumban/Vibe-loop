// The Stories engines: the six digits of the countdown, and that each part stands behind its own switch in the screen it belongs to.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { flipDigits } from '../src/lib/flipDigits';
const H = 3_600_000; const read = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('hours, minutes and seconds under a day; days, hours and minutes from one day on', () => {
  assert.deepEqual(flipDigits(0), { digits: '000000', days: false }); assert.deepEqual(flipDigits(-5), { digits: '000000', days: false });
  assert.deepEqual(flipDigits(5 * H + 7 * 60_000 + 9_400), { digits: '050709', days: false }); assert.deepEqual(flipDigits(24 * H - 1000), { digits: '235959', days: false });
  assert.deepEqual(flipDigits(24 * H), { digits: '010000', days: true }); assert.deepEqual(flipDigits(75 * H + 61_000), { digits: '030301', days: true });
});
test('each one replaces the old part only when its switch is on', () => {
  const social = read('screens/Social.tsx'), stick = read('components/BlinkStickers.tsx'), more = read('components/StoryMore.tsx');
  assert.match(social, /sp\.poll && livePoll \? <LivePoll/); assert.match(social, /turns \? <StoryTurn/); assert.match(stick, /'slider' && hype\) return <HypeSlider/); assert.match(stick, /'countdown' && flip\) return <FlipClock/); assert.match(more, /wall \? <PhotoWall/);
});

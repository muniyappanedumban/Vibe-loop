import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pressFault } from '../src/lib/pressFault.ts';

const G = 'That didn’t work. Try again.'; const api = (status: number, m: string) => Object.assign(new Error(m), { status });
test('the server’s own words are shown', () => { for (const [s, m] of [[409, 'You already joined'], [0, 'You’re offline'], [500, 'The payment page is away']] as const) assert.deepEqual(pressFault(api(s, m), G), { say: m, report: false }); });
test('words the app wrote itself are shown', () => assert.deepEqual(pressFault(new Error('No UPI app on this phone opened. Install one, or pay another way.'), G), { say: 'No UPI app on this phone opened. Install one, or pay another way.', report: false }));
test('words for programmers never reach a person; the crash report gets them', () => {
  for (const e of [new TypeError('x.map is not a function'), new Error("Call to function 'ExpoCamera.open' has been rejected. Caused by: java.lang.X"), new Error('Could not open URL https://x.in'), new Error(''), null, undefined, 'x']) assert.deepEqual(pressFault(e, G), { say: G, report: true });
  assert.equal(pressFault(api(500, '<html>502</html>'), G).say, G);
});
test('closing something, or being signed out, is no fault', () => { assert.equal(pressFault(Object.assign(new Error('Share canceled'), { name: 'AbortError' }), G).say, null); assert.equal(pressFault(api(401, 'Sign in again'), G).say, null); });
test('a screen that said it and fails on marks it as told: no second message', () => {
  assert.equal(pressFault(Object.assign(api(409, 'Full'), { told: true }), G).say, null);
  for (const f of ['B14', 'B15', 'B16']) assert.match(readFileSync(new URL(`../src/screens/extras/${f}.tsx`, import.meta.url), 'utf8'), /show\(e\.message, 'err'\); e\.told = true; throw e;/);
});
test('the shared buttons of Glow and Hush use it', () => { for (const f of ['components/UI.tsx', 'chat/ui.tsx']) assert.match(readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'), /r\.then\(\(\) => \{ busy\.current = Date\.now\(\) \+ 300; \}, \(e: any\) => \{ busy\.current = 0; tellPress\(e\); \}\)/); });

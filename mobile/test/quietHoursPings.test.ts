// R72 quiet hours on the Pings screen (vibeloop8 contract 1df194dd3): same setting as Hush, on/off here; moon motion wired.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const s = __RFS(new URL('../src/screens/System.tsx', import.meta.url), 'utf8');
const body = s.slice(s.indexOf('export const quietWords = '), s.indexOf('\n', s.indexOf('export const quietWords = ')));
const quietWords = new Function('return ' + body.replace('export const quietWords = ', '').replace(/: \{[^)]*\} \| null \| undefined\)/, ')').replace(/;$/, ''))();
test('the window reads as 22:00–07:00, or Off', () => {
  assert.equal(quietWords({ on: true, from: 22, to: 7 }), '22:00–07:00'); assert.equal(quietWords({ on: false, from: 22, to: 7 }), 'Off'); assert.equal(quietWords(null), '');
});
test('reads and writes the existing Hush setting, sends only {on}, and the moon Mo stays mounted', () => {
  assert.match(s, /hushSettings<any>\(\)/); assert.match(s, /patchHush<any>\(\{ quietHours: \{ on: v \} \}\)/);   // GET/PATCH /me/hush-settings via the shared getter
  assert.match(s, /<Mo motionKey="both\.r72_shared_quiet_hours_moon" trigger=\{n\}><Toggle/); assert.match(s, /<QuietHoursRow show=\{show\} \/>/);
});

// R190 Skyline sign-in: the code step (owner 12 Dec: number shown once, modern boxes).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('code step: six boxes over one hidden input, the masked destination once, and the demo code only when the server sends one', () => {
  const v = readFileSync(new URL('../src/screens/SkySignIn.tsx', import.meta.url), 'utf8');
  const n = readFileSync(new URL('../src/screens/NewSignIn.tsx', import.meta.url), 'utf8');
  assert.match(v, /\[0, 1, 2, 3, 4, 5\]\.map\(i =>/); assert.match(v, /<CodeEntry boxes/); assert.match(readFileSync(new URL("../src/components/CodeEntry.tsx", import.meta.url), "utf8"), /textContentType="oneTimeCode" autoComplete=/);
  assert.match(v, /code to \{x\}'\), p\.sentTo \?\? p\.ident\)\}/); assert.match(v, /\{p\.demoCode \? <Fx/);
  assert.match(n, /setSent\(\{ to: t\?\.to \?\? ident\.trim\(\), demoCode: t\?\.demoCode \?\? null/);
});
test('legacy code step names the number once: "for <id>" only when the person typed an @ID', () => {
  const s = readFileSync(new URL('../src/screens/SignIn.tsx', import.meta.url), 'utf8');
  assert.match(s, /\{identifier\.trim\(\)\.startsWith\('@'\) \? <> \{\$t\("app\.screens\.SignIn\.for", "for"\)\}/);
});
test('full sign-in and sign-up under Skyline: the active code box lifts and glows; the Sign in / Create account tabs react to hover', () => {
  const s = readFileSync(new URL('../src/screens/SignIn.tsx', import.meta.url), 'utf8');
  assert.match(s, /sky \? skyBox\(sky, code\.length === i, !!code\[i\]\) : null/);
  assert.match(s, /transform: \[\{ translateY: active \? -3 : 0 \}\]/);
  assert.match(s, /onHoverIn=\{\(\) => setHov\(m\)\}/);
});

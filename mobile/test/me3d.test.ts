// My 3D person (owner 27 Dec, OFF): the page address, and the engine row that opens it only with its switch.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { me3dAddress } from '../src/lib/me3d';
test('the page is our own server\'s, one address', () => { assert.equal(me3dAddress('https://a.example/'), 'https://a.example/me3d'); assert.equal(me3dAddress('http://10.0.0.2:8000'), 'http://10.0.0.2:8000/me3d'); });
test('the engines list has the row, under its own switch', () => {
  const s = readFileSync(new URL('../src/screens/Engines.tsx', import.meta.url), 'utf8');
  assert.match(s, /\{ key: 'me3d', title: \$t\(K \+ 'me3d', 'My 3D person'\)[^\n]*page: Me3d, own: true, mine: 'me3d' \}/);
  const v = readFileSync(new URL('../src/components/engines/Me3d.tsx', import.meta.url), 'utf8');
  for (const w of ['incognito', 'allowFileAccess={false}', 'mediaCapturePermissionGrantType="deny"', 'r.url === src', 'originWhitelist']) assert.ok(v.includes(w), w);
});

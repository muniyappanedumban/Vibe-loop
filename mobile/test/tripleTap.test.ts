import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spotHidden } from '../src/lib/vaultRules.ts';
import { inTextBox, tripleTap } from '../src/lib/tripleTap.ts';
const run = (taps: [number, number, number][]) => { let t = 0; const f = tripleTap(() => t); return taps.map(([at, x, y]) => { t = at; return f(x, y); }); };
test('three quick taps in one place; not slow ones, not ones far apart, and it starts again after', () => {
  assert.deepEqual(run([[0, 10, 10], [200, 12, 9], [400, 11, 14], [500, 11, 14]]), [false, false, true, false]);
  assert.deepEqual(run([[0, 10, 10], [500, 10, 10], [1000, 10, 10]]), [false, false, false]);
  assert.deepEqual(run([[0, 10, 10], [100, 300, 10], [200, 10, 400]]), [false, false, false]);
});
test('the vault: strict switch, only while something hidden is shown, never in a call, locked before it leaves, and no way back to it', () => {
  const s = readFileSync('src/components/VaultGate.tsx', 'utf8');
  assert.match(s, /vaultTap === true/); assert.match(s, /const hides = tapOn && !inside && !covered && !!v\.open && \(!!chat \|\| screen === 'HushVault'\)/); assert.match(s, /!inCall\(\)/);
  assert.match(s, /useVault\.getState\(\)\.lock\(\); useSession\.getState\(\)\.setModule\('chat'\); let n = navigation; while \(n\?\.getParent\?\.\(\)\) n = n\.getParent\(\); n\?\.reset\?\.\(\{ index: 0, routes: \[\{ name: 'ChatMain' \}\] \}\)/);
});
test('going back to Hush never lands on the PIN page of a locked vault', () => {
  const v = (open: any, on = true) => ({ on, open, ids: ['cv_secret'] }); const room = { screen: 'ChatRoom', params: { id: 'cv_secret' } };
  assert.equal(spotHidden(v(null), room), true); assert.equal(spotHidden(v(null), { screen: 'HushVault' }), true);
  assert.equal(spotHidden(v('decoy'), room), true); assert.equal(spotHidden({ ...v('decoy'), dec: ['cv_secret'] }, room), false);
  for (const [a, b] of [[v('real'), room], [v(null, false), room], [v(null), { screen: 'ChatRoom', params: { id: 'cv_other' } }], [v(null), undefined]] as const) assert.equal(spotHidden(a, b), false);
  assert.match(readFileSync('src/components/ModuleSwitch.tsx', 'utf8'), /!spotHidden\(vaultNow\(\), lastSpot\[m\], chatOfMessage\)/);
});
test('reading aloud stops when the chat closes and when it is covered, also after its menu was closed', () => {
  const s = readFileSync('src/chat/screens/Chats.tsx', 'utf8'); const room = s.slice(s.indexOf('function ChatRoomScreen'), s.indexOf("withVault('ChatRoom'"));
  assert.match(room, /useEffect\(\(\) => \(\) => \{ Speech\.stop\(\); \}, \[\]\)/); assert.match(room, /if \(hushed\) Speech\.stop\(\)/);
});
test('three clicks in a text box select its text: they never hide the vault', () => {
  const box = { closest: (q: string) => (/textarea/.test(q) ? {} : null) }, spot = { closest: () => null };
  assert.equal(inTextBox(box), true); for (const x of [spot, 42, null, undefined, {}]) assert.equal(inTextBox(x), false);
  assert.match(readFileSync('src/components/VaultGate.tsx', 'utf8'), /hides && !inTextBox\(e\.target\) && taps\(/);
});

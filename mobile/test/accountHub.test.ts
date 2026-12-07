// The Account hub (owner order, 7 Dec) is shown only while newAuthUI is ON, links only to screens that already exist,
// and adds no server call and no emoji.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('Settings shows the Account row only while newAuthUI is ON', () => {
  assert.match(src('src/screens/System.tsx'), /const newAuth = useSwitch\('newAuthUI'\)/);
  assert.match(src('src/screens/System.tsx'), /\{newAuth \? <Row[\s\S]*?navigate\('AccountHub'\)/);
});

test('the hub links only to existing screens and makes no server call', () => {
  const s = src('src/screens/AccountHub.tsx');
  for (const to of ['SecurityCenter', 'Devices', 'TwoFactor', 'AccountActivity', 'MyData', 'AccountStanding', 'DeleteAccount']) {
    assert.match(s, new RegExp(`to: '${to}'`));
    assert.match(src('App.tsx'), new RegExp(`\\b${to}\\b`));
  }
  assert.doesNotMatch(s, /\bcall\(|fetch\(|\/me\//);
});

test('the hub is registered on the stack and has no emoji or ©', () => {
  assert.match(src('App.tsx'), /AccountHub: needs\('newAuthUI', AccountHub\), SecurityCenter/);
  assert.doesNotMatch(src('src/screens/AccountHub.tsx'), /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}©]/u);
});

test('the hub route is wrapped in the newAuthUI switch, like other gated screens', () => {
  assert.match(src('App.tsx'), /AccountHub: needs\('newAuthUI', AccountHub\)/);
});

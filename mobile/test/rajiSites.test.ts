import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { fillScript, filledOf, homeOf, mayOpen } from '../src/lib/rajiSites.ts';

test('the window stays on the one website', () => {
  assert.equal(homeOf('https://www.Hall.example.org/rent?x=1'), 'hall.example.org');
  for (const ok of ['https://hall.example.org/', 'https://www.hall.example.org/a', 'about:blank']) assert.equal(mayOpen(ok, 'hall.example.org'), true, ok);
  for (const no of ['http://hall.example.org/', 'https://hall.example.org.evil.org/', 'https://hall.example.org@evil.org/', 'https://evil.org/hall.example.org', 'upi://pay?pa=x', 'javascript:alert(1)', 'intent://x', 'https://hall.example.org:8443/', ''])
    assert.equal(mayOpen(no, 'hall.example.org'), false, no);
  assert.equal(mayOpen('https://maps.example.com/', 'hall.example.org', false), true); assert.equal(mayOpen('', ''), false);
});

function page(hostname: string, els: any[]) {
  const said: string[] = []; const pressed: string[] = [];
  class In { _v = ''; get value() { return this._v; } set value(v: string) { this._v = v; } } class Ta extends In {}
  const made = els.map(e => Object.assign(new (e.tagName === 'TEXTAREA' ? Ta : In)(), { disabled: false, readOnly: false, offsetParent: {}, auto: '', ...e, getAttribute(k: string) { return k === 'autocomplete' ? (this as any).auto : null; }, dispatchEvent() {}, click() { pressed.push(e.name); }, submit() { pressed.push(e.name); } }));
  const proto = (c: any) => { const p = c.prototype; if (!Object.getOwnPropertyDescriptor(p, 'value')) Object.defineProperty(p, 'value', Object.getOwnPropertyDescriptor(In.prototype, 'value')!); return c; };
  const win = { ReactNativeWebView: { postMessage: (m: string) => said.push(m) } };
  return { made, said, pressed, ctx: { location: { protocol: 'https:', hostname }, document: { getElementsByName: (n: string) => made.filter(m => (m as any).name === n) }, window: win, Event: class {}, HTMLInputElement: proto(In), HTMLTextAreaElement: proto(Ta), JSON, Object } };
}
test('types only into harmless boxes, presses nothing', () => {
  const p = page('www.hall.example.org', [{ name: 'full_name', tagName: 'INPUT', type: 'text' }, { name: 'msg', tagName: 'TEXTAREA', type: 'textarea' }, { name: 'pw', tagName: 'INPUT', type: 'password' }, { name: 'cc', tagName: 'INPUT', type: 'text', auto: 'cc-number' }, { name: 'go', tagName: 'INPUT', type: 'submit' }, { name: 'gone', tagName: 'INPUT', type: 'text', offsetParent: null }]);
  const evil = '</script><script>alert(1)// "\'';
  const s = fillScript('hall.example.org', ['full_name', 'pw', 'cc', 'go', 'gone'].map(name => ({ name, value: 'x' })).concat({ name: 'msg', value: evil }));
  assert.ok(!s.includes('</script>') && !s.includes(' ')); vm.runInNewContext(s, p.ctx);
  assert.deepEqual(p.made.map((m: any) => m._v), ['x', evil, '', '', '', '']); assert.deepEqual(p.said, ['{"filled":2}']); assert.deepEqual(p.pressed, []);
});
test('nothing is typed on another website', () => {
  const p = page('evil.org', [{ name: 'full_name', tagName: 'INPUT', type: 'text' }]); vm.runInNewContext(fillScript('hall.example.org', [{ name: 'full_name', value: 'x' }]), p.ctx);
  assert.equal((p.made[0] as any)._v, ''); assert.deepEqual(p.said, []);
});
test('what the page says back is only a number', () => {
  assert.equal(filledOf('{"filled":3}', 4), 3);
  for (const m of ['{"filled":9}', '{"filled":-1}', '{"filled":"1"}', 'x', null, '{}']) assert.equal(filledOf(m, 4), null);
});

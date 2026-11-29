import test from 'node:test';
import assert from 'node:assert/strict';
import { parseIncoming, holder } from '../src/lib/incoming.ts';
const none = (u: any) => assert.equal(parseIncoming(u), null, String(u));

test('screens that act, take money or load a url never open from outside', () => {
  for (const r of ['Call', 'GroupCall', 'SnapView', 'Payout', 'PayoutDetails', 'DeleteAccount', 'ShareToChat', 'LiveCamera', 'Devices', 'SecurityCenter', 'ChatRoom', 'PostDetail', 'constructor', '__proto__', 'toString'])
    { none(`vibeloop://open/${r}`); none(`vibeloop://open/${r}?orderId=ord_1&peer=u1&url=https://evil.example`); }
});
test('a payment return opens the status screen with the order id and nothing else', () => {
  assert.deepEqual(parseIncoming('vibeloop://open/PaymentResult?orderId=ord_1&status=paid&route=Call'), { kind: 'open', target: { route: 'PaymentResult', params: { orderId: 'ord_1' } } });
  for (const q of ['', '?', '?orderId=', '?orderId=a%2Fb', '?orderId=a/b', '?orderId=' + 'x'.repeat(65), '?orderid=ord_1', '?orderId=ord_1&orderId=../x']) none('vibeloop://open/PaymentResult' + q);
});
test('QR invites open the preview; malformed ones are ignored, not resolved', () => {
  assert.deepEqual(parseIncoming('vibeloop://qr/abcdefghij'), { kind: 'open', target: { route: 'QrJoin', params: { token: 'abcdefghij' } } });
  for (const u of ['vibeloop://qr/short', 'vibeloop://qr/abcdefghij/../x', 'vibeloop://qr', 'vibeloop://open', 'vibeloop://open/', 'VIBELOOP://OPEN/Call', 'vibeloop://open/Call/x', 'vibeloop://openX/Call']) none(u);
});
test('only https and vibeloop links go to the server; the rest is ignored', () => {
  for (const u of ['https://site.example/p/1', 'vibeloop://p/1', 'vibeloop://@riya']) assert.deepEqual(parseIncoming(u), { kind: 'resolve', url: u });
  for (const u of [null, undefined, '', 'http://site.example/p/1', 'javascript:alert(1)', 'file:///etc/hosts', 'intent://x', ' https://a', 'https://a/' + 'x'.repeat(600)]) none(u);
});
test('a held link opens once and expires', () => {
  let t = 0; const h = holder(() => t, 1000); const p = parseIncoming('vibeloop://open/PaymentResult?orderId=o1');
  h.put(p); assert.deepEqual(h.take(), p); assert.equal(h.take(), null);
  h.put(p); t = 1000; assert.equal(h.take(), null);
  h.put(p); h.put(parseIncoming('vibeloop://p/2')); assert.deepEqual(h.take(), { kind: 'resolve', url: 'vibeloop://p/2' });
});
test('a fragment does not lose a payment return', () => {
  assert.deepEqual(parseIncoming('vibeloop://open/PaymentResult?orderId=o1#_=_'), { kind: 'open', target: { route: 'PaymentResult', params: { orderId: 'o1' } } });
  none('vibeloop://open/Call#?orderId=o1');
});
test('only post and profile app links are resolved, and never with a query', () => {
  for (const u of ['vibeloop:///open/Call', 'vibeloop://user@open/Call', 'vibeloop://x/open/Call', 'vibeloop://p/a/b', 'vibeloop://p/', 'vibeloop://@', 'https://', 'https://?x']) none(u);
  assert.deepEqual(parseIncoming('https://s.example/p/1?token=secret#x'), { kind: 'resolve', url: 'https://s.example/p/1' });
  assert.deepEqual(parseIncoming('vibeloop://p/1?token=secret'), { kind: 'resolve', url: 'vibeloop://p/1' });
});

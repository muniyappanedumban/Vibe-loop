import { test } from 'node:test';
import assert from 'node:assert/strict';
import { example, fieldsOf, ipList, keyProblem, planLine, tplProblem } from '../src/bizApiModel.ts';

test('a new key needs a name, a scope, a sane limit and real addresses', () => {
  assert.equal(keyProblem('Billing', ['send'], '1000', ''), null);
  assert.match(keyProblem('B', ['send'], '1000', '')!, /name/);
  assert.match(keyProblem('Billing', [], '1000', '')!, /at least one/);
  assert.match(keyProblem('Billing', ['send'], '0', '')!, /per day/);
  assert.match(keyProblem('Billing', ['send'], '10', 'my office')!, /IP/);
  assert.equal(keyProblem('Billing', ['send'], '10', '203.0.113.7\n203.0.113.0/24'), null);
  assert.deepEqual(ipList(' 1.2.3.4, 5.6.7.8 \n'), ['1.2.3.4', '5.6.7.8']);
});
test('templates: a plain name, and fields written {{like_this}}', () => {
  assert.equal(tplProblem('order_ready', 'Hi {{name}}, order {{order}} is ready.'), null);
  assert.match(tplProblem('Order Ready', 'x x x')!, /Name/);
  assert.match(tplProblem('order_ready', 'Hi {{first name}}')!, /field/);
  assert.deepEqual(fieldsOf('{{a}} {{b}} {{a}}'), ['a', 'b']);
});
test('the plan line never invents a price', () => {
  assert.equal(planLine({ model: 'message', msgPaise: null, monthPaise: null }), 'Per message: not set yet');
  assert.equal(planLine({ model: 'both', msgPaise: 25, monthPaise: 49900 }), 'Per month ₹499 plus per message ₹0.25');
});
test('the example is a request a developer can copy, with the template fields', () => {
  const e = example('https://api.example', { id: 't', name: 'order_ready', lang: 'en', kind: 'update', text: 'Hi {{name}}', status: 'ok', reason: '', at: 0 });
  assert.match(e, /\/v1\/business-api\/messages/); assert.match(e, /Idempotency-Key/); assert.match(e, /"fields":\{"name":"..."\}/); assert.doesNotMatch(e, /lvb_/);
});

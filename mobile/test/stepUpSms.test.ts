import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const s = __RFS(new URL('../src/components/StepUpHost.tsx', import.meta.url), 'utf8');
test('a person with a phone only can be asked: a code by SMS is sent and answered by SMS', () => { assert.match(s, /sms_code: 'SMS code'/); assert.equal(s.split("channel: method === 'sms_code' ? 'sms' : 'email'").length - 1, 1); assert.match(s, /body\.channel = method === 'sms_code' \? 'sms' : 'email'/); assert.doesNotMatch(s, /channel: 'email'|channel = 'email'/); });
test('the code has to be asked for, by mail as by SMS; another way chosen asks again', () => { assert.match(s, /const byCode = method === 'email_code' \|\| method === 'sms_code'/); assert.match(s, /byCode && !sent/); assert.match(s, /!byCode \|\| sent/); assert.match(s, /setHow\(m\);[^}]*setSent\(false\)/); });
test('an answer that comes late closes only its own question', () => { const i = s.indexOf('const done ='), d = s.slice(i, i + 300); assert.ok(d.indexOf('getState().ask !== ask) return;') > 0 && d.indexOf('getState().ask !== ask) return;') < d.indexOf('setState({ ask: null })')); assert.ok(d.indexOf('ask.resolve(tok)') < d.indexOf('getState().ask !== ask')); });

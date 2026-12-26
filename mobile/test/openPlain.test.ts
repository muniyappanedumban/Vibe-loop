import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { kindOf, openPlain } from '../src/lib/openPlain.ts';

const settle = () => new Promise(r => setTimeout(r, 5));
const make = (fails: boolean) => { const told: string[] = [], asked: string[] = []; const go = openPlain(async u => { asked.push(u); if (fails) throw new Error(`Could not open URL '${u}': No Activity found`); return true; }, k => `no ${k}`, s => told.push(s)); return { go, told, asked }; };

test('a link nobody waits for: the person is told when nothing opens', async () => {
  const { go, told, asked } = make(true); void go('tel:112'); await settle(); assert.deepEqual(told, ['no phone']); assert.deepEqual(asked, ['tel:112']);
});
test('a screen that waits gets plain words and shows them itself, once', async () => {
  const { go, told } = make(true);
  await assert.rejects(async () => { await go('upi://pay?pa=a@b'); }, { message: 'no upi' });
  let said = ''; go('mailto:a@b.in').catch((e: Error) => { said = e.message; }); await settle(); assert.equal(said, 'no mail');
  await assert.rejects(Promise.resolve().then(() => go('https://x.in')), { message: 'no link' }); assert.deepEqual(told, []);
});
test('when it opens nothing is said', async () => { const { go, told } = make(false); assert.equal(await go('upi://pay'), true); void go('https://x.in'); await settle(); assert.deepEqual(told, []); });
test('an opener that throws at once is a refusal too', async () => { const told: string[] = []; void openPlain(() => { throw new Error('Invalid URL'); }, () => 'no', s => told.push(s))(''); await settle(); assert.deepEqual(told, ['no']); });
test('each kind of address has its own words', () => assert.deepEqual(['upi://pay', 'phonepe://pay', 'tel:1', 'sms:1', 'mailto:a', 'https://upi.in', undefined].map(kindOf), ['upi', 'upi', 'phone', 'phone', 'mail', 'link', 'link']));
test('it is put in before the app loads', () => { const s = readFileSync('index.ts', 'utf8'); assert.ok(s.indexOf("./src/lib/openWords'") > 0 && s.indexOf("./src/lib/openWords'") < s.indexOf('function Boot')); });

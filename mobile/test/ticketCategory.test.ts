// R71 #47: ticket topic suggested on the phone from keywords; the person's pick wins; OFF unless exactly true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { suggestCategory, CATS } from '../src/lib/ticketCategory.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('suggests by keywords in English and Hinglish', () => {
  assert.equal(suggestCategory('Money deducted from UPI but plan not active'), 'payment');
  assert.equal(suggestCategory('OTP nahi aa raha, cannot sign in'), 'login');
  assert.equal(suggestCategory('app crash ho raha hai when I open video'), 'technical');
  assert.equal(suggestCategory('my ads campaign wallet is wrong'), 'ads_billing');
  assert.equal(suggestCategory('hi'), null); assert.equal(suggestCategory('nothing relevant written here'), null);
});
test('only the server\'s categories', () => { for (const t of ['refund please', 'please add dark mode feature', 'delete my data privacy']) { const c = suggestCategory(t); assert.ok(c && (CATS as readonly string[]).includes(c), t); } });
test('screen: OFF unless exactly true; a tap stops suggesting', () => {
  const s = __RFS(new URL('../src/screens/SupportTickets.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.ticketAutoCategory === true/); assert.match(s, /autoOn && !picked \? suggestCategory/); assert.match(s, /setCat\(k\); setPicked\(true\)/);
});

test('supportKinds: a topic shows only the things that fit it', async () => {
  const { isSupport, thingsFor } = await import('../src/lib/ticketCategory');
  const all = [{ type: 'order', id: 'a' }, { type: 'ride', id: 'b' }, { type: 'booking', id: 'c' }].map(x => ({ ...x, title: '', sub: '', state: '', at: 1 })) as any[];
  if (thingsFor('food', all).map(x => x.id).join() !== 'a' || thingsFor('ride', all).map(x => x.id).join() !== 'b' || thingsFor('account', all).length) throw new Error('wrong things');
  if (!isSupport('table') || !isSupport('login') || isSupport('scam')) throw new Error('wrong kind');
});

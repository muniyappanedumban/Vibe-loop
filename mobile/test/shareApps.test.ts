import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SHARE_APPS, appsOn, copies, ourList, wordsOf } from '../src/lib/shareApps';
const by = (id: string) => SHARE_APPS.find(a => a.id === id)!;
test('only the apps the admin switched on are shown', () => {
  assert.deepEqual(appsOn({}), []); assert.deepEqual(appsOn({ shareWhatsapp: true, shareYoutube: false, shareMail: 'yes' }).map(a => a.id), ['whatsapp']);
});
test('every app has a switch on the server', () => {
  const src = readFileSync(new URL('../../backend/app/ideas26.py', import.meta.url), 'utf8'); for (const a of SHARE_APPS) assert.ok(src.includes(`"${a.needs}"`), a.needs);
});
test('off, or a file: the phone answers as before', () => {
  assert.equal(ourList({}, { message: 'a' }), false); assert.equal(ourList({ shareApps: true }, { message: 'a' }), true);
  assert.equal(ourList({ shareApps: true }, { url: 'file:///bill.pdf' }), false); assert.equal(ourList({ shareApps: true }, {}), false);
});
test('the words arrive whole', () => {
  const t = 'Tea & cake, 50% off — https://loopvib.com/p/a1.';
  assert.equal(by('whatsapp').open(t), 'https://wa.me/?text=' + encodeURIComponent(t));
  assert.equal(by('facebook').open(t), 'https://www.facebook.com/sharer/sharer.php?u=' + encodeURIComponent('https://loopvib.com/p/a1'));
  assert.ok(by('telegram').open(t).startsWith('https://t.me/share/url?url=' + encodeURIComponent('https://loopvib.com/p/a1') + '&text=Tea'));
  assert.equal(copies(by('instagram'), t), true); assert.equal(copies(by('facebook'), t), false); assert.equal(copies(by('facebook'), 'only words'), true);
  assert.equal(wordsOf({ message: 'x', url: 'https://a.in' }), 'x\nhttps://a.in');
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { askOf, canMake, leftLine, svgOf } from '../src/adPicturesModel.ts';
import { mayOpen } from '../src/roleMenu.ts';
test('the layouts are the app’s own files, letter for letter', () => {
  for (const f of ['adPicture', 'designKinds', 'photoLooks', 'cardLines']) { const a = new URL(`../../mobile/src/lib/${f}.ts`, import.meta.url);
    assert.ok(existsSync(a), f); assert.equal(readFileSync(new URL(`../src/adpic/${f}.ts`, import.meta.url), 'utf8'), readFileSync(a, 'utf8'), `${f}.ts differs: copy it from mobile/src/lib`); }
  for (const f of ['engines/palette', 'lib/contrast']) assert.equal(readFileSync(new URL(`../src/${f}.ts`, import.meta.url), 'utf8'), readFileSync(new URL(`../../mobile/src/${f}.ts`, import.meta.url), 'utf8'), `${f}.ts differs: copy it from mobile/src`);
});
test('words are written as words, and a missing photo leaves no empty picture', () => {
  const s = svgOf([{ t: 'rect', x: 0, y: 0, w: 10, h: 10, fill: '#fff' }, { t: 'text', x: 1, y: 2, size: 3, fill: '#000', text: '<b>"Idli" & co' }, { t: 'photo', x: 0, y: 0, w: 5, h: 5 }], 10, 10);
  assert.ok(s.includes('&lt;b&gt;&quot;Idli&quot; &amp; co') && !s.includes('<image') && !s.includes('<b>'));
  assert.match(svgOf([{ t: 'photo', x: 0, y: 0, w: 5, h: 5 }], 10, 10, 'data:image/png;base64,AA', { width: 20, height: 20 }), /width="20".*<image [^>]*href="data:image\/png;base64,AA"/);
});
test('a price is asked only when the server names one; used-up free ones stop', () => {
  assert.deepEqual(askOf(402, { paise: 900, balancePaise: 100 }), { paise: 900, balancePaise: 100 }); for (const x of [[429, { paise: 9 }], [402, 'no'], [402, { paise: 0 }]] as const) assert.equal(askOf(x[0], x[1]), null);
  const s = { on: true, unlimited: false, freeLeft: 0, paid: true, buyReady: false, nextPaise: 900 }; assert.equal(canMake(s), false); assert.equal(canMake({ ...s, buyReady: true }), true); assert.equal(canMake({ ...s, freeLeft: 2 }), true); assert.equal(canMake(undefined), false);
  assert.equal(leftLine({ ...s, freeLeft: 2 }, String), '2 free left today'); assert.match(leftLine({ ...s, buyReady: true }, p => `₹${p / 100}`), /₹9/);
});
test('only somebody who may write ads opens the page', () => { assert.equal(mayOpen(['campaigns.read'], '/ad-pictures'), false); assert.equal(mayOpen(['campaigns.write'], '/ad-pictures'), true); });

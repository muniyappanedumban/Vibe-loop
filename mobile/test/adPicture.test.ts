import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AD_DESIGNS, AD_SIZES, EFFECTS, LOOKS, marksOf, factsOf, newDraftId, PHOTO_LOOKS, SIZES, adParts, allOps, asText, pixels, problem } from '../src/lib/adPicture.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const W = { title: 'Millet cookies made at home in small batches', facts: ['150 g', 'Ragi, jaggery and peanut', 'No maida'], price: '₹1,260', unit: 'for a big box', shop: 'Selvi Foods' };
test('every size, design and colour keeps all parts inside the picture and the words off each other', () => {
  for (const s of AD_SIZES) for (const d of AD_DESIGNS) for (const c of LOOKS) for (const photo of [true, false]) {
    const p = adParts(s, d.key, c.key, W, photo), { w, h } = SIZES[s], at = `${s} ${d.key} ${c.key} ${photo}`;
    for (const o of allOps(p)) { if (o.t === 'rect' || o.t === 'photo') assert.ok(o.x >= 0 && o.y >= 0 && o.x + o.w <= w + 1 && o.y + o.h <= h + 1, at); if (o.t === 'text') assert.ok(o.y - o.size * .8 > 0 && o.y < h, `${at} ${o.text}`); }
    const rows = [...p.words.filter(o => o.t === 'text').map((o: any) => [o.y - o.size * .8, o.y + o.size * .22, o.text]), ...p.price.filter(o => o.t === 'rect').map((o: any) => [o.y, o.y + o.h, 'price'])].sort((a: any, b: any) => a[0] - b[0]);
    rows.forEach((r: any, i) => { if (i) assert.ok(rows[i - 1][1] <= r[0] + 1, `${at}: "${rows[i - 1][2]}" over "${r[2]}" ${rows[i - 1][1]} ${r[0]}`); });
    const ph: any = p.photo[0]; if (ph && d.key !== 'full' && s !== 'wide') for (const r of rows as any) assert.ok(r[1] <= ph.y + 1 || r[0] >= ph.y + ph.h - 1, `${at}: photo under "${r[2]}"`);
  }
});
test('nothing is added: no price, no price badge; no photo, no photo part', () => {
  const p = adParts('post', 'shelf', 'sky', { ...W, price: '', unit: '' }, false); assert.equal(p.price.length, 0); assert.equal(p.photo.length, 0);
  assert.equal(asText({ title: ' Tea ', facts: [], price: '₹10', unit: '', shop: '' }), 'Tea\n₹10'); assert.ok(problem({ ...W, title: ' ' })); assert.deepEqual(pixels('story'), { width: 1080, height: 1920 });
});
test('sizes, effects and looks are the same as the server', () => {
  const py = __RFS(new URL('../../backend/app/ad_pictures.py', import.meta.url), 'utf8');
  for (const s of AD_SIZES) assert.ok(py.includes(`"${s}": (${SIZES[s].w}, ${SIZES[s].h})`), s);
  assert.ok(py.includes(`EFFECTS = (${EFFECTS.map(e => `"${e[0]}"`).join(', ')})`)); assert.ok(py.includes(`Literal[${PHOTO_LOOKS.map(e => `"${e[0]}"`).join(', ')}]`));
});
test('touch-up marks stay within what the server takes; draft names too', () => {
  const m = marksOf([{ points: Array.from({ length: 2000 }, (_, i) => (i % 100) / 100), size: .06 }]); assert.equal(m.length, 300); assert.deepEqual(marksOf([{ points: [.1, .2], size: .03 }]), [{ x: .1, y: .2, r: .03 }]);
  assert.deepEqual(factsOf('150 g, Ragi,, No maida'), ['150 g', 'Ragi', 'No maida']); assert.match(newDraftId(), /^[A-Za-z0-9-]{8,40}$/);
});

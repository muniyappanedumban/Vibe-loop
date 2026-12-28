// Design library: every template drawn with nothing, short, long and Tamil words: all stays on the page, and only words that cannot fit are cut.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LOOKS, lookOf } from '../src/lib/designKinds.ts';
import { drawTemplate, fit, pagePath, templateFile, templateReady } from '../src/lib/designLibrary.ts';

const D = JSON.parse(readFileSync(new URL('../../backend/app/data/design_templates.json', import.meta.url), 'utf8'));
const fill = (set: any, word: string) => Object.fromEntries(set.fields.map((f: any) => [f.key, word.repeat(200).slice(0, f.max)]));
test('200 and more; every one draws in every colour with all words on the page', () => {
  assert.ok(D.templates.length >= 200);
  for (const t of D.templates) { const set = D.sets[t.set];
    for (const v of [{}, fill(set, 'word and '), fill(set, 'திருமண அழைப்பிதழ் '), fill(set, 'Abcdefghijklmnopqrstuvwxyz')]) for (const L of [LOOKS[0], LOOKS[4]])
      for (const o of drawTemplate(t, set, v, L, true) as any[]) if (o.t === 'text') { assert.ok(o.size >= 4.5, `${t.id} ${o.size}`); assert.ok(o.y - o.size > -2 && o.y <= set.h + 1, `${t.id} y ${o.y}`); assert.ok(o.x >= 0 && o.x <= set.w, t.id); } }
});
test('ordinary words are never cut', () => {
  const V = { title: 'Asha weds Kiran', names: 'Asha Nair and Kiran Rao', when: 'Sunday 20 December, 6 pm', where: 'Town Hall, Gandhi Road, Kochi', from: 'The Nair family', role: 'Tailor and designer', phone: '98765 43210', email: 'shop@example.com', address: '12 Market Road, Kochi', line: 'With love from all of us at home', price: 'Rs 499 only', by: 'Head teacher', to: 'Dear Amma' };
  for (const t of D.templates) for (const o of drawTemplate(t, D.sets[t.set], V, LOOKS[0]) as any[]) if (o.t === 'text') assert.ok(!o.text.endsWith('…'), `${t.id}: ${o.text}`);
});
test('a quote of full length is readable and whole', () => {
  const q = 'Do small things every day and one morning you will look back and see how far the road behind you goes, longer than you dared to hope at all.';
  for (const t of D.templates.filter((x: any) => x.set === 'quote')) { const o = drawTemplate(t, D.sets.quote, { title: q }, LOOKS[0]).filter((x: any) => x.t === 'text') as any[]; assert.equal(o.map(x => x.text).join(' '), q, t.id); assert.ok(o[0].size >= 12, `${t.id} ${o[0].size}`); }
});
test('a menu puts prices at the right and drops nothing silently', () => {
  const t = D.templates.find((x: any) => x.set === 'menu'); const o = drawTemplate(t, D.sets.menu, { title: 'Shop', items: 'Masala dosa - 60\nTea: ₹15\nFilter coffee' }, LOOKS[0]) as any[];
  assert.ok(o.some(x => x.text === '60' && x.anchor === 'end') && o.some(x => x.text === '₹15') && o.some(x => x.text === 'Filter coffee'));
  const many = drawTemplate(t, D.sets.menu, { title: 'Shop', items: Array.from({ length: 60 }, (_, i) => `Item ${i}`).join('\n') }, LOOKS[0]) as any[]; assert.ok(many.some(x => x.text === '…'));
});
test('saving needs the first line, and the photo on a photo card; the address is safe', () => {
  assert.equal(templateReady(D.sets.photo, { title: 'Hello' }, false), false); assert.equal(templateReady(D.sets.photo, { title: 'Hello' }, true), true); assert.equal(templateReady(D.sets.invite, {}, true), false);
  assert.equal(pagePath('', ' tea & coffee ', 12), '/maker/templates?start=12&q=tea%20%26%20coffee'); assert.equal(templateFile(D.sets.offer, { title: '20% off' }), 'shop-offer-20-off');
  assert.equal(lookOf(D.templates[0].look).key, D.templates[0].look); assert.ok(fit('one two', 100, 20, 10, true).lines.length >= 1);
});
test('800 and more designs in every kind, with Hindi and Tamil sample words, filters in the path', () => {
  assert.ok(D.templates.length >= 800); assert.equal(new Set(D.templates.map((t: any) => t.id)).size, D.templates.length);
  for (const k of ['resume', 'poster', 'letter', 'invite', 'certificate', 'menu']) assert.ok(D.templates.filter((t: any) => t.set === k).length >= 60, k);
  for (const l of ['hi', 'ta']) { const ts = D.templates.filter((t: any) => t.lang === l); assert.ok(ts.length >= 250, l); for (const t of ts) assert.ok(t.say?.title && t.tags.includes(l === 'hi' ? 'hindi' : 'tamil'), t.id); }
  for (const t of D.templates.filter((x: any) => x.say)) for (const o of drawTemplate(t, D.sets[t.set], t.say, LOOKS[0]) as any[]) if (o.t === 'text') assert.ok(!o.text.endsWith('…'), `${t.id}: ${o.text}`);
  assert.equal(pagePath('resume', '', 0, 'ta'), '/maker/templates?start=0&kind=resume&lang=ta');
});

test('a hero poster has a photoreal page: no drawn figures, lighting layers, the same words', () => {
  const heroes = D.templates.filter((t: any) => t.set === 'hero' || t.set === 'herostory'); assert.equal(heroes.length, 20);
  for (const t of heroes) {
    assert.ok(Array.isArray(t.real) && t.real.length > t.ops.length, t.id);
    assert.ok(!t.real.some((o: any) => o[0] === 'c'), 'no drawn heads: the photo is the only person');
    assert.deepEqual(t.real.filter((o: any) => o[0] === 't').map((o: any) => o[1]).filter((k: string, i: number, a: string[]) => a.indexOf(k) === i), t.ops.filter((o: any) => o[0] === 't').map((o: any) => o[1]).filter((k: string, i: number, a: string[]) => a.indexOf(k) === i));
    const set = D.sets[t.set]; const v = { title: 'Mass', top: 'A film', line: 'Now', from: 'Us' };
    const plain = drawTemplate(t, set, v, lookOf('saffron')), real = drawTemplate(t, set, v, lookOf('saffron'), false, true);
    assert.ok(real.length > plain.length && real.filter(o => o.t === 'photo').length === 1 && real.filter(o => o.t === 'text').length > plain.filter(o => o.t === 'text').length);
    assert.deepEqual(drawTemplate(t, set, v, lookOf('saffron'), false, false), plain);
  }
});

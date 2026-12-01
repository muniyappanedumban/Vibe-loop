import { test } from 'node:test';
import assert from 'node:assert/strict';
import { learnOn, learnSections, paragraphs } from '../src/learnModel.ts';
test('the Learn tab is OFF unless the admin switch is exactly true', () => {
  assert.equal(learnOn(undefined), false); assert.equal(learnOn({}), false); assert.equal(learnOn({ 'adworks.learn': 'true' }), false); assert.equal(learnOn({ 'adworks.learn': true }), true);
});
test('only the two Learn categories, in order, empty ones dropped', () => {
  const a = (slug: string) => ({ slug, title: slug });
  const h = { categories: [{ id: 'billing', name: 'Billing', articles: [a('x')] }, { id: 'ads-guide', name: 'Ads & promotion guide', articles: [a('g')] }, { id: 'ads-learn', name: 'Ads Manager Learning Centre', articles: [] }] };
  assert.deepEqual(learnSections(h).map(s => s.id), ['ads-guide']);
  h.categories[2].articles = [a('l')]; assert.deepEqual(learnSections(h).map(s => s.id), ['ads-learn', 'ads-guide']);
  assert.deepEqual(learnSections(null), []);
});
test('articles render as plain paragraphs and lists, never HTML', () => {
  assert.deepEqual(paragraphs('Hello\nworld\n\n- one\n- two\n\n<script>x</script>'), [{ kind: 'p', text: 'Hello world' }, { kind: 'li', text: 'one' }, { kind: 'li', text: 'two' }, { kind: 'p', text: '<script>x</script>' }]);
  assert.deepEqual(paragraphs(null), []);
});

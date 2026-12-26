import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { named, says, waits, type CareText } from '../src/careTexts.ts';
const r = (o: Partial<CareText>): CareText => ({ key: 'urgent', lang: 'hi', english: 'E', text: 'T', mark: 'm', reader: null, by: null, at: null, changed: false, ...o });
test('unread, read and changed texts are told apart', () => {
  assert.equal(waits([r({}), r({ key: 'care', reader: 'A B' }), r({ lang: 'ta' })], 'hi'), 1);
  assert.match(says(r({})), /Nobody has read it yet/); assert.match(says(r({ changed: true })), /changed/); assert.match(says(r({ reader: 'Asha Rao', by: 'riya', at: 1 })), /Read by Asha Rao. Kept by riya, .*1970/);
  assert.ok(named('ஆஷா') && named('Asha') && !named('  7. ') && !named('A'));
});
test('the card stands on the page for languages, asks once more, and sends the mark of the words that were read', () => {
  const s = readFileSync(new URL('../src/pages/CareTextsCard.tsx', import.meta.url), 'utf8'); assert.match(s, /mark: r\.mark/); assert.match(s, /!named\(reader\)/); assert.match(s, /await sure\(/); assert.match(s, /Take it back/);
  assert.match(readFileSync(new URL('../src/pages/Translations.tsx', import.meta.url), 'utf8'), /<CareTextsCard \/>/);
});

// The list of free software (scripts/gen_third_party_notices.py): the page's numbers and the list are made together, and the parts everybody would look for are in it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = f => readFileSync(new URL('../../' + f, import.meta.url), 'utf8');

test('the list of free software holds what its page says', () => {
  const list = read('public/licences.txt'), { parts, kinds } = JSON.parse(read('src/content/licences.json'));
  assert.ok(list.includes(`\n${parts} parts of the phone app`)); assert.equal(kinds.reduce((n, [, x]) => n + x, 0), parts);
  for (const name of ['react', 'react-dom', 'react-native', '@notifee/react-native', 'qrcode-generator']) assert.ok(new RegExp(`^${name} \\d`, 'm').test(list), name);
  assert.ok(list.includes('Permission is hereby granted, free of charge') && list.includes('SIL OPEN FONT LICENSE')); assert.ok(!list.includes('Vibe' + 'Loop'), 'the old name');
});

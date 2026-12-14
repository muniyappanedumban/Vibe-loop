import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { shown, type Home } from '../src/lib/businessHub';

const h: Home = { on: true, note: null, parts: [{ id: 'page', name: 'Business profile', sub: '', open: 'BusinessPage', on: true }, { id: 'inbox', name: 'Shared inbox', sub: '', open: 'BizInbox', on: false }] };
test('only parts that are on are listed', () => { assert.deepEqual(shown(h).map(p => p.id), ['page']); });
test('a person who switched Business off sees no parts', () => { assert.deepEqual(shown({ ...h, on: false }), []); });
test('the screen and its entry are behind the master switch', () => {
  const s = fs.readFileSync(new URL('../src/screens/BusinessHub.tsx', import.meta.url), 'utf8'); assert.match(s, /loopvibBusiness === true/); assert.match(s, /if \(!on\) return/);
  assert.match(fs.readFileSync(new URL('../src/screens/MeSections.tsx', import.meta.url), 'utf8'), /route: 'BusinessHub'[^}]*needs: 'loopvibBusiness'/);
});

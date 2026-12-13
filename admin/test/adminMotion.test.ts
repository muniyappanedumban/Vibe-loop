import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ADMIN_KEYS, cls, enabledAdminKeys, clickKey } from '../src/motion.ts';

test('admin motions are OFF unless the place is exactly true; area and master switch them all off', () => {
  assert.deepEqual(enabledAdminKeys(null), []); assert.deepEqual(enabledAdminKeys({ places: { 'admin.save': 'true' } }), []);
  assert.deepEqual(enabledAdminKeys({ places: { 'admin.save': true, 'admin.splash_art': true } }), ['admin.save']);
  assert.deepEqual(enabledAdminKeys({ places: { 'admin.save': true }, areas: { 'admin-panel-web': false } }), []);
  assert.deepEqual(enabledAdminKeys({ places: { 'admin.save': true }, master: false }), []);
});
test('the eight keys match the catalogue area, and each has a rule behind its own class, only without reduced motion', () => {
  const cat = JSON.parse(readFileSync(new URL('../../backend/app/data/motion_catalogue.json', import.meta.url), 'utf8')) as { key: string; area: string; default: boolean }[];
  const area = cat.filter(e => e.area === 'admin-panel-web');
  assert.deepEqual(area.map(e => e.key).sort(), [...ADMIN_KEYS].sort()); assert.ok(area.every(e => e.default === false));
  const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8'); const block = css.slice(css.indexOf('@media (prefers-reduced-motion: no-preference) {\n  html.mo-admin'));
  for (const k of ADMIN_KEYS) assert.ok(block.includes(`html.${cls(k)} `), k);
});
test('Publish and Roll back clicks are the publish and rollback moments', () => {
  assert.equal(clickKey(' Publish the new version'), 'admin.publish'); assert.equal(clickKey('Roll back now'), 'admin.rollback');
  assert.equal(clickKey('Restore'), 'admin.rollback'); assert.equal(clickKey('Restore post'), null); assert.equal(clickKey('Save'), null);
});

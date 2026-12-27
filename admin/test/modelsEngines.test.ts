// 27 Dec Models and engines: the page is read-only, reads one route, shows present/waiting, the switch state and who may use it, and is in the menu.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('Models and engines reads one route, changes nothing and names what waits', () => {
  const s = read('../src/pages/ModelsEngines.tsx');
  assert.match(s, /useApi<Data>\('\/admin\/models-engines'\)/);
  assert.ok(!/api\.(put|post|del|patch)\(/.test(s), 'the page must not write');
  assert.match(s, /'present' : .*'not allowed' : 'waiting'/); assert.match(s, /x\.waits \?/); assert.match(s, /whoLine\(x\.rule\)/); assert.match(s, /x\.on \? 'on' : 'off'/);
  assert.match(s, /Nothing is downloaded or installed from here/);
});
test('it is registered in the menu, the routes and the helper page list', () => {
  const app = read('../src/App.tsx'); const pages = JSON.parse(read('../../backend/app/data/admin_pages.json')).pages as { key: string; section: string }[];
  assert.match(app, /\['modelsengines', 'Models and engines'\]/); assert.match(app, /modelsengines: 'config\.read'/); assert.match(app, /modelsengines: ModelsEngines/);
  const p = pages.find(x => x.key === 'modelsengines'); assert.ok(p && p.section, 'missing in admin_pages.json: run npm run helper:pages');
});

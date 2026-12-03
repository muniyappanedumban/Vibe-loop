import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const root = fileURLToPath(new URL('..', import.meta.url)); const src = __RFS(root + 'src/components/Blueprint.tsx', 'utf8');
test('every screen the app goes to is registered (the check CI runs)', () => { const r = spawnSync(process.execPath, ['scripts/check-nav.mjs'], { cwd: root, encoding: 'utf8' }); assert.equal(r.status, 0, r.stdout); });
test('a lead form opens with the code its screen reads, and shows the fields the server sends', () => {
  assert.match(src, /navigate\('LeadFormFill', \{ code: formId \}\)/); assert.match(__RFS(root + 'src/screens/LeadFormFill.tsx', 'utf8'), /route\?\.params\?\.code/); assert.match(src, /f\.name[^\n]*f\.purpose/);
});
test('a card without a screen cannot be tapped', () => { for (const f of ['BusinessCardB', 'JobCardB']) { const b = src.slice(src.indexOf(`function ${f}`)); assert.doesNotMatch(b.slice(0, b.indexOf('\n}')), /onPress|navigate/); } });

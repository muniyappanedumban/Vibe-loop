import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
// r236 API map (vibeloop4): every call path is readable; no path ends in a variable action segment like `/${action}`.
test('no api() path builds its action segment from a variable', () => {
  const dir = new URL('../src/', import.meta.url);
  const hits = readdirSync(dir).filter(f => /\.tsx?$/.test(f)).flatMap(f => readFileSync(new URL(f, dir), 'utf8').split('\n').map((l, i) => /api\([^)]*\/\$\{action\}/.test(l) ? `${f}:${i + 1}` : '').filter(Boolean));
  assert.deepEqual(hits, []);
  const pages = readFileSync(new URL('pages.tsx', dir), 'utf8');
  for (const a of ['pause', 'resume', 'archive', 'unarchive', 'cancel', 'submit'])   // each action is a whole literal api() call the map can read
    assert.match(pages, new RegExp('api\\(`/business/campaigns/\\$\\{id\\}/' + a + '`, \\{ method: \'POST\' \\}\\)'), a);
  assert.doesNotMatch(pages, /api\(CAMPAIGN_ACTION/);
});

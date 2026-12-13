// Roadmap M83: anyone who isn't a Hood's admin can report the Hood, through the one report queue (target town:<id>).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('Report this Hood goes to /reports with a town target, for non-admins', () => {
  const s = readFileSync(new URL('../src/chat/screens/People.tsx', import.meta.url), 'utf8');
  assert.match(s, /\{!admin \? <CBtn small kind="ghost"(?: style=\{\{[^}]*\}\})? title=\{(?:simple \? \$t\("[^"]+", "Report this group"\) : )?\$t\("app\.chat\.screens\.People\.report_hood"/);
  assert.match(s, /call\('POST', '\/reports', \{ target: `town:\$\{id\}`, reason: 'Reported Hood' \}\)/);
});

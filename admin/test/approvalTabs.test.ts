// LEDGER-11: every state the server gives an approval request has a tab on the Approvals page ('approved' was never one of them).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('the Approvals page lists carried-out, failed and unclear requests', () => {
  const s = readFileSync(new URL('../src/pages/Approvals.tsx', import.meta.url), 'utf8');
  const tabs = /\{\(\[([^\]]+)\] as const\)\.map\(s =>/.exec(s)![1]!.replace(/['\s]/g, '').split(',');
  assert.deepEqual(tabs, ['pending', 'executing', 'unclear', 'executed', 'failed', 'rejected', 'expired', 'closed']);
  assert.match(s, /requests\?status=\$\{status\}/); assert.match(s, /r\.status === 'executed' \? 'green'/);
});

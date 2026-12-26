import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { fileWords, mimeOf, safeName, saidBy } from '../src/lib/fileSay.ts';
const root = new URL('../src/', import.meta.url), src = (p: string) => readFileSync(new URL(p, root), 'utf8'), t = (_: string, en: string) => en;

test('a file that did not come says why, in words a person can use', () => {
  assert.match(fileWords(0, '', t), /internet/); assert.match(fileWords(401, '', t), /Sign in again/); assert.match(fileWords(429, 'x', t), /Wait a minute/); assert.equal(fileWords(404, 'This file is not ready yet.', t), 'This file is not ready yet.'); assert.match(fileWords(404, '', t), /not open for you/);
  for (const s of [500, 502, 503, 504]) assert.doesNotMatch(fileWords(s, 'Traceback: KeyError', t), /Traceback|KeyError|50\d/, String(s));
});
test('the reason is the server\'s own sentence; the page of a proxy is not a reason', () => {
  assert.match(saidBy('{"detail":"This file is not ready yet."}'), /not ready yet/); assert.match(saidBy('{"detail":{"message":"Nothing in this month."}}'), /Nothing in this month/);
  for (const b of ['<html><h1>502 Bad Gateway</h1></html>', '', 'null', '{"detail":[{"msg":"x"}]}', '{}']) assert.equal(saidBy(b), '', b);
});
test('a file name holds no folder and keeps its ending, in every script', () => {
  assert.equal(safeName('../../etc/passwd.pdf'), 'etc-passwd.pdf'); assert.equal(safeName('बिल 12.pdf'), 'बिल-12.pdf'); assert.equal(safeName('///.pdf'), 'file.pdf'); assert.equal(safeName('a'.repeat(300) + '.xlsx').length, 85); assert.doesNotMatch(safeName('a/b\\c:d.csv'), /[/\\:]/);
  assert.equal(mimeOf('a.PDF'), 'application/pdf'); assert.match(mimeOf('a.xlsx'), /spreadsheetml/); assert.equal(mimeOf('a.bin'), 'application/octet-stream');
});
test('no payment paper is saved with a message that goes away: useFiles keeps the reason on the page, with Try again', () => {
  const money = /invoices|receipt|bill|statement|earnings|wallet|refund|store\/.*money|reportPath/i;
  const files = (readdirSync(root, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx'));
  for (const f of files) {
    const s = src(f);
    for (const m of s.matchAll(/\b(downloadFile|downloadPdf|saveBill|shareBill)\(([^]{0,140})/g)) {
      if (m[1].startsWith('download') && !money.test(m[2])) continue;                       // a calendar file, a yearbook: not a payment
      if (f === 'components/useFiles.tsx') continue;
      assert.match(s, /useFiles\(/, `${f}: ${m[0].slice(0, 80)} goes through useFiles`); assert.match(s, /\.note\b/, `${f}: shows files.note`);
    }
    const names = [...s.matchAll(/const (\w+) = useFiles\(/g)].map(m => m[1]); for (const n of new Set(names)) assert.ok(s.includes(`${n}.note`), `${f}: ${n}.note is never shown`);
  }
});
test('the reason has a Try again button, is read out, and a sign-in that ended is renewed once', () => {
  assert.match(src('components/useFiles.tsx'), /accessibilityRole="alert"[^]*onRetry=/); assert.match(src('lib/downloadPdf.ts'), /status === 401 && !again && await refreshAccess\(\)/);
});

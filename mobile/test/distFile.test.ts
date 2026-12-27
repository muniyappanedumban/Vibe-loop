import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { distFile } from '../../scripts/dist-file.mjs';

test('the test pages give only files of the built site', () => {
  const box = fs.mkdtempSync(path.join(os.tmpdir(), 'vl-dist-')); const dist = path.join(box, 'dist'), next = path.join(box, 'dist-other');
  try {
    for (const d of [path.join(dist, 'a b'), next]) fs.mkdirSync(d, { recursive: true });
    for (const f of [path.join(dist, 'index.html'), path.join(dist, 'a b', 'x.js'), path.join(next, 'mine.txt'), path.join(box, 'mine.txt')]) fs.writeFileSync(f, 'x');
    const first = path.join(dist, 'index.html');
    assert.equal(distFile(dist, '/a%20b/x.js?v=1'), path.join(dist, 'a b', 'x.js'));
    for (const u of ['/', '/a%20b', '/Home', '/%', '/../mine.txt', '/%2e%2e/mine.txt', '/../dist-other/mine.txt', '//etc/hosts', '/a%00']) assert.equal(distFile(dist, u), first, u);
  } finally { fs.rmSync(box, { recursive: true, force: true }); }
});

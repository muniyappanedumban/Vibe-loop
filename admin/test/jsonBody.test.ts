// api() turns the body into JSON itself. A page that does it too sends a quoted text and the server refuses every save.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

test('no admin page turns the body into JSON before api() does', () => {
  const dir = new URL('../src/', import.meta.url);
  const bad = (fs.readdirSync(dir, { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f) && f !== 'api.ts' && /\bapi(<[^(]*>)?\([^\n]*\bbody: JSON\.stringify\(/.test(fs.readFileSync(new URL(f, dir), 'utf8')));
  assert.deepEqual(bad, []);
});

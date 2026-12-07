import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
test('questions use VibeLoop’s own dialog, never the browser’s pop-up (owner, 3 Dec)', () => {
  const dir = new URL('../src/', import.meta.url);
  for (const f of fs.readdirSync(dir).filter(f => /\.tsx?$/.test(f))) {
    const s = fs.readFileSync(new URL(f, dir), 'utf8');
    assert.doesNotMatch(s, /window\.(confirm|prompt|alert)\(|(?<![\w.])(alert|prompt)\(/, f);
    assert.doesNotMatch(s, /(?<!await )\bask\((?!text)/, `${f}: an answer nobody waits for is always "yes"`);
  }
});

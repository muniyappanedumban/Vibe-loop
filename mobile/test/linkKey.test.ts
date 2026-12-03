import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { linkKey } from '../src/lib/linkKey';

test('Enter opens a link once and the message around it does not hear it; other keys pass', () => {
  let opened = 0, stopped = 0; const k = (linkKey(() => { opened++; }) as any).onKeyDown; const ev = (key: string, repeat = false) => ({ key, repeat, preventDefault() {}, stopPropagation() { stopped++; } });
  k(ev('Tab')); k(ev('Enter', true)); assert.deepEqual([opened, stopped], [0, 0]); k(ev('Enter')); assert.deepEqual([opened, stopped], [1, 1]);
});
test('every link written inside a text has it', () => {
  const bad: string[] = [];
  for (const f of readdirSync('src', { recursive: true }) as string[]) if (f.endsWith('.tsx')) readFileSync(`src/${f}`, 'utf8').split('\n').forEach((l, i) => {
    for (const tag of l.split('<').filter(x => /^Text\b/.test(x))) if (/accessibilityRole="link"/.test(tag) && !tag.includes('linkKey(')) bad.push(`${f}:${i + 1}`);
  });
  assert.deepEqual(bad, []);
});

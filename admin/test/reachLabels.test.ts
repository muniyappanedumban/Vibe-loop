// Owner, 27 Dec (enterprise grade): a field whose only name was its grey hint has a name for the screen reader too; a table row that opens on a click opens with Enter.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

const dir = new URL('../src/', import.meta.url);
const files = [...readdirSync(new URL('pages/', dir)).filter(f => f.endsWith('.tsx')).map(f => 'pages/' + f), ...readdirSync(dir).filter(f => f.endsWith('.tsx'))];
const tagEnd = (s: string, from: number): number => { let d = 0, q = ''; for (let i = from; i < s.length; i++) { const c = s[i]; if (q) { if (c === q) q = ''; } else if (d === 0 && (c === '"' || c === "'")) q = c; else if (c === '{') d++; else if (c === '}') d--; else if (c === '>' && d === 0) return i; } return -1; };

test('every field has a name for the screen reader: a label around it, aria-label or an id', () => {
  const bad: string[] = [];
  for (const f of files) { const s = readFileSync(new URL(f, dir), 'utf8');
    for (const m of s.matchAll(/<(input|select|textarea)\b/g)) { const e = tagEnd(s, m.index! + m[0].length); if (e < 0) continue; const t = s.slice(m.index!, e + 1);
      if (/aria-label|aria-labelledby|\bid=|\{\.\.\.|type="(checkbox|radio|hidden|file|range|color)"/.test(t)) continue;
      const before = s.slice(Math.max(0, m.index! - 400), m.index!), lo = before.lastIndexOf('<label'); if (lo >= 0 && !before.slice(lo).includes('</label>')) continue;
      bad.push(`${f}: ${t.slice(0, 80)}`); } }
  assert.deepEqual(bad, []);
});
test('a table row that opens on a click can be reached and opened with the keys', () => {
  for (const f of files) { const s = readFileSync(new URL(f, dir), 'utf8'); for (const m of s.matchAll(/<tr\b[^>]*?onClick=/g)) { const e = tagEnd(s, m.index! + 3); assert.match(s.slice(m.index!, e + 1), /tabIndex=\{0\}[\s\S]*onKeyDown=|onKeyDown=[\s\S]*tabIndex=\{0\}/, f); } }
});

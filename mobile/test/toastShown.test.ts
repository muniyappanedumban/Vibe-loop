// A screen that asks useToast() for `show` and never draws `toast` says nothing: not "Saved", and not why something failed.
// Five parts did that until 26 Dec (My links, three of LoopVib Sites, the sticker shop). Code only.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const SRC = join(dirname(fileURLToPath(import.meta.url)), '..', 'src');
const files = (readdirSync(SRC, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx'));

/** Where a text asks for the message part and never draws it. */
export function silent(text: string): number[] {
  const asks = [...text.matchAll(/const\s+\{([^}]*)\}\s*=\s*useToast\(\)/g)]; const out: number[] = [];
  asks.forEach((m, i) => {
    const name = m[1].split(',').map(x => x.trim()).find(x => x === 'toast' || x.startsWith('toast:'))?.split(':').pop()?.trim();
    const rest = text.slice(m.index! + m[0].length, asks[i + 1]?.index ?? text.length);
    if (!name || !new RegExp(`\\b${name}\\b`).test(rest)) out.push(text.slice(0, m.index).split('\n').length);
  });
  return out;
}

test('the check sees a part that asks and does not draw', () => {
  assert.deepEqual(silent("const { show } = useToast();\nreturn <View />;"), [1]);
  assert.deepEqual(silent("const { toast, show } = useToast();\nreturn <View />;"), [1]);
  assert.deepEqual(silent("const { toast, show } = useToast();\nreturn <View>{toast}</View>;"), []);
});
test('every screen draws the message it can say', () => {
  assert.ok(files.length > 300);
  const bad = files.flatMap(f => silent(readFileSync(join(SRC, f), 'utf-8')).map(n => `${f}:${n}`));
  assert.deepEqual(bad, [], 'draw {toast} from useToast(), or take `show` from the part above');
});

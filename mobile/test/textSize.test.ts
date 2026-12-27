// Curated 041: inline text sizes follow the in-app text size; normal size = exactly as written.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const req = createRequire(import.meta.url); const babel = req('@babel/core'); const plugin = req('../scripts/babel-text-size.js');
const run = (src: string, file = '/x/src/chat/ui.tsx') => { const code = babel.transformSync(src, { filename: file, plugins: [plugin], babelrc: false, configFile: false }).code; return (fz?: any) => new Function('globalThis', 'small', code.replace('module.exports =', 'return'))({ __fz: fz }, true); };
const big = (n: number, limit: number) => (n <= limit ? Math.round(n * 1.3) : n);
test('reading text grows with its line height; normal size and big decorative text are unchanged', () => {
  const f = run('module.exports = { a: { fontSize: 13, lineHeight: 20 }, b: { fontSize: small ? 14 : 16 }, c: { fontSize: 56, height: 13 } }');
  assert.deepEqual(f(), { a: { fontSize: 13, lineHeight: 20 }, b: { fontSize: 14 }, c: { fontSize: 56, height: 13 } });
  assert.deepEqual(f(big), { a: { fontSize: 17, lineHeight: 26 }, b: { fontSize: 18 }, c: { fontSize: 56, height: 13 } });
});
test('Hush messages: the larger of the chat\'s and the app\'s text size', () => {
  assert.match(readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), /const fs = Math\.max\(FONT_SCALE\[hp\.fontSize\] \?\? 1, appTextScale\(\)\)/);
});
test('games, text drawn on photos, shared T styles (scaled by applyA11y) and other packages keep their sizes', () => {
  for (const p of ['/x/src/screens/games16/Ludo.tsx', '/x/src/screens/Games5c.tsx', '/x/src/components/CanvasText.tsx', '/x/src/theme/tokens.ts', '/x/node_modules/p/src/a.tsx'])
    assert.deepEqual(run('module.exports = { fontSize: 13 }', p)(big), { fontSize: 13 }, p);
});
test('sizes that go through the size dial, vfs(13) and fs(13), follow the text size too; normal size is exactly as written', () => {
  const f = run('const vfs = n => n * 0.9, fs = vfs; module.exports = { a: { fontSize: vfs(10) }, b: { fontSize: fs(20), lineHeight: vfs(40) }, c: { fontSize: vfs(x) } }'.replace('vfs(x)', 'vfs(30)'));
  assert.deepEqual(f(), { a: { fontSize: 9 }, b: { fontSize: 18, lineHeight: 36 }, c: { fontSize: 27 } });
  assert.deepEqual(f(big), { a: { fontSize: 12 }, b: { fontSize: 23, lineHeight: 36 }, c: { fontSize: 27 } });
});

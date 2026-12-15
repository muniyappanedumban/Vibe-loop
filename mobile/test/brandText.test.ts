import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { contrast } from '../src/lib/contrast.ts';
// A11Y-2 (owner yes, 15 Dec): the brand pink, coral and orange are a little darker wherever white words sit on them, or they are the words.
test('white text on the brand pink and coral reads at 4.5 or more', () => {
  const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
  const pick = (f: string, re: RegExp) => { const m = src(f).match(re); assert.ok(m, f); return m!.slice(1); };
  const all = [...pick('theme/tokens.ts', /VIVID = \['(#\w{6})', '(#\w{6})'\]/), ...pick('chat/theme.ts', /coral: '(#\w{6})'/), ...pick('screens/LiveLane.tsx', /colors=\{\['(#\w{6})', '(#\w{6})'\]\}/)];
  for (const c of all) assert.ok(contrast('#FFFFFF', c) >= 4.5, c);
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const s = readFileSync(new URL('../src/screens/System.tsx', import.meta.url), 'utf8');

test('Notifications draws 30 at a time as you scroll, starts again on a filter change, and offers older ones only once all on hand are drawn', () => {
  assert.ok(s.includes("const [drawn, setDrawn] = useState(30); useEffect(() => setDrawn(30), [f, side]);"));
  assert.ok(s.includes("for (const n of list.slice(0, drawn))"));
  assert.ok(s.includes('onEndReached={() => setDrawn(n => (n < list.length ? n + 30 : n))}'));
  assert.ok(s.includes("{more && online() && drawn >= list.length ? <Btn small kind=\"ghost\""));
});

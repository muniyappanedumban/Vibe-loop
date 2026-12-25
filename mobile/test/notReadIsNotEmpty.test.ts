import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

// A list that could not be read is not an empty list (vibeloop7, 26 Dec). Two faults came from mixing them up:
// 1. words like "You have answered everyone" or "No views yet" after an error or before the answer;
// 2. forms that send the whole list on Save (trusted contacts, share groups, colours, chapters, a private note, a cart): after an error they stood empty, and one tap saved over the real one.
const root = join(import.meta.dirname, '..');
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
const src = (f: string) => readFileSync(join(root, 'src', f), 'utf8');

/** `.catch(() => setX([]))`, and further down in the same component words shown because X is empty. */
function falseEmpty(s: string): string[] {
  const out: string[] = [];
  for (const m of s.matchAll(/\.catch\(\s*\(?\w*(?:: any)?\)?\s*=>\s*(?:\{\s*)?(set\w+)\((\[\]|\{ ?\w+: ?\[\][^)]*\})\)/g)) {
    if (/message/.test(m[2])) continue;                                                     // the reason is kept with it and shown
    const x = s.match(new RegExp(`\\[(\\w+), ${m[1]}\\]`))?.[1]; if (!x) continue;
    const rest = s.slice(m.index).split(/\n(?:export )?(?:default )?function /)[0];
    if (new RegExp(`(?:!${x}\\??(?:\\.\\w+)?\\??\\.length|\\b${x}\\??(?:\\.\\w+)?\\??\\.length === 0)(?: && [^?]{1,40})? \\? <(?:Text|Empty|EmptyNote|LoadState|CNotReady)\\b`).test(rest)) out.push(`${s.slice(0, m.index).split('\n').length} ${x}`);
  }
  return out;
}

test('no page says "nothing here" about a list it could not read', () => {
  const bad = files(join(root, 'src')).flatMap(f => falseEmpty(readFileSync(f, 'utf8')).map(x => `${relative(root, f)}:${x}`));
  assert.deepEqual(bad, [], 'keep the list null, keep the error, and show LoadState with onRetry');
});
test('the check sees the fault, and lets a hidden section and a kept reason pass', () => {
  const page = (c: string, v: string) => `export function A() {\n const [rows, setRows] = useState<any[] | null>(null);\n call('GET', '/x').then(setRows).catch(${c});\n return <View>${v}</View>;\n}`;
  assert.equal(falseEmpty(page('() => setRows([])', '{rows && !rows.length ? <Text>None yet.</Text> : null}')).length, 1);
  assert.equal(falseEmpty(page('() => setRows([])', '{rows?.length ? <Section title="X" /> : null}')).length, 0);
  assert.equal(falseEmpty(page('(e: any) => setRows({ items: [], why: e.message })', '{rows && !rows.items.length ? <Text>None</Text> : null}')).length, 0);
});
test('every read of the pages with one shared loader keeps its error, except parts that only add something', () => {
  // [x, , again] or [x] drops the error: the page then waits for ever, or hides the part without a word
  const EXTRA = ['src/screens/Personal.tsx: w', 'src/screens/extras/B2.tsx: r', 'src/screens/extras/B3.tsx: areas', 'src/screens/extras/B8.tsx: convs'];
  const found = files(join(root, 'src')).flatMap(f => [...readFileSync(f, 'utf8').matchAll(/const \[(\w+)(?:, , \w+)?\] = useLoad\b/g)].map(m => `${relative(root, f)}: ${m[1]}`));
  assert.deepEqual(found.sort(), EXTRA.sort());
});
test('a form that saves a whole list opens only when the list was read', () => {
  const [trusted, groups, colours, chapters, note, points, cart] = ['screens/TrustedContacts.tsx', 'components/ChosenPicker.tsx', 'components/HubParts.tsx', 'components/PostChapters.tsx', 'screens/GlowCreator.tsx', 'chat/NextParts.tsx', 'chat/screens/BizChatTools.tsx'].map(src);
  assert.match(trusted, /\[mine, setMine\] = useState<string\[\] \| null>\(null\)/); assert.match(trusted, /\{mine && friends\?\.map\(/);
  assert.match(groups, /\[groups, setGroups\] = useState<Group\[\] \| null>\(null\)/); assert.match(groups, /\{groupsOn && groups && value\.people\.length \?/);
  assert.match(colours, /if \(on && !vs && bad\) return <LoadState/); assert.match(colours, /if \(!on \|\| !vs \|\| /);
  assert.match(chapters, /mine && !xs && bad\) return <LoadState/); assert.doesNotMatch(chapters, /setXs\(\[\]\)/);
  assert.match(note, /\{!on \? <Off \/> : !d \? <LoadState/);
  assert.match(points, /: caller && pts /);
  assert.match(cart, /const have = cart \?\? await call<Cart>\('GET', `\$\{base\}\/cart`\)/);
});
test("a colour keeps its own price, stock and file when another colour is added", () => {
  const save = src('components/HubParts.tsx').match(/const save = \(next[^\n]+/)![0];
  for (const k of ['price', 'stock', 'fileUrl', 'previewUrl']) assert.match(save, new RegExp(`${k}: v\\.${k} \\?\\? null`));
});

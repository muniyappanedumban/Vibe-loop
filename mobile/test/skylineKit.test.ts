// R190 full rebuild: the shared kit (Header, Card, Btn, Chip, Section, Field, Row) draws the preview's layout when Skyline is on,
// from the Skyline tokens only, and keeps today's look when it is off. One place; screens do not make their own Sky* primitives.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const ui = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
const body = (name: string) => { const i = ui.search(new RegExp(`export function ${name}[(<]`)); assert.ok(i > 0, name); const j = ui.indexOf('\nexport ', i + 10); return ui.slice(i, j < 0 ? undefined : j); };
for (const n of ['Header', 'Card', 'Btn', 'Chip', 'Section', 'Field', 'Row', 'Segmented', 'Toggle', 'ToggleRow']) test(`${n} has a Skyline shape`, () => {
  const b = body(n); assert.match(b, /useSkyline\('glow'\)/); assert.match(b, /sky\.(c|radius|space|type)\./);
});
test('Skyline text is left-aligned in Header, Section, Field and Row', () => { for (const n of ['Header', 'Section', 'Field', 'Row']) assert.match(body(n), /textAlign: 'left'/); });
test('Skyline buttons are pills with one line of text; a long title gets a second line before it is cut', () => { const b = body('Btn'); assert.match(b, /sky\.radius\.pill/); assert.match(b, /numberOfLines=\{sky \? lines : undefined\}/); });
test('no screen or component declares its own SkyScreen/SkyHeader/SkyCard/SkyRow', () => {
  const walk = (d: URL): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(new URL(e.name + '/', d)) : /\.tsx?$/.test(e.name) ? [new URL(e.name, d).pathname] : []);
  const bad = walk(new URL('../src/', import.meta.url)).filter(f => /export (function|const) Sky(Screen|Header|Card|Row|Section|Field|Btn)\b/.test(__RFS(f, 'utf8')));
  assert.deepEqual(bad, []);
});
test('Skyline sets the preview text scale on T.* at start-up', async () => {
  const { skylineType, SKY_TYPE } = await import('../src/theme/skyline.ts');
  const T: any = { h1: { fontSize: 28, color: 'x' }, h2: { fontSize: 21 }, h3: { fontSize: 16 }, body: { fontSize: 15 }, small: { fontSize: 13 }, tiny: { fontSize: 11, letterSpacing: 0.4 } };
  skylineType(T, SKY_TYPE as any);
  assert.equal(T.h2.fontSize, 20); assert.equal(T.h2.lineHeight, 28); assert.equal(T.h1.color, 'x'); assert.equal(T.small.fontSize, 12.5);   // round D: tighter scale (owner 19 Dec) assert.equal(T.small.fontWeight, '500'); assert.equal(T.tiny.letterSpacing, 0);
  assert.match(__RFS(new URL('../index.ts', import.meta.url), 'utf8'), /skylineType\(T, SKY_TYPE as any\); \}/);
});
test('glass ground on the web: gradients only in background-image, the base as background-color', () => {
  const g = __RFS(new URL('../src/components/SkyGlassGround.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(g, /\+ `, \$\{base\}`/); assert.match(g, /backgroundColor: base, backgroundImage: bg/);
});
test('skyWords: leading tick/cross/star becomes an icon, a trailing arrow goes, ratings stay', async () => {
  const { skyWords } = await import('../src/theme/skyline.ts');
  assert.deepEqual(skyWords('✓ Verified'), { text: 'Verified', icon: 'check' }); assert.deepEqual(skyWords('✗ Declined'), { text: 'Declined', icon: 'close' });
  assert.deepEqual(skyWords('★ Featured'), { text: 'Featured', icon: 'star' }); assert.deepEqual(skyWords('See all ›'), { text: 'See all', icon: undefined });
  assert.equal(skyWords('4.5★').text, '4.5★'); assert.equal(skyWords('✓').text, '✓'); assert.equal(skyWords('Plain').text, 'Plain');
});

test('Skyline switch: in dark and glass the knob of an ON switch is the dark on-accent ink, not white on a light track', () => {
  const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  const body = s.slice(s.indexOf('export function Toggle('), s.indexOf('export function ToggleRow('));
  assert.match(body, /backgroundColor: value && sky\.mode !== 'light' \? sky\.c\.onAccent : '#fff'/);
});

test('an error in a list is the Skyline danger colour (readable in dark and glass), and Settings in glass keeps the glass ground', () => {
  const ui = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.equal(ui.split('color: sky ? sky.c.danger : C.danger').length, 3);
  const vc = __RFS(new URL('../src/screens/VibeControl.tsx', import.meta.url), 'utf8');
  assert.ok(vc.includes('background={sky.glass ? undefined : '));
});

test('the intro under Skyline: no face stickers, plain names in the points and the body', () => {
  const ob = __RFS('src/screens/Onboarding.tsx', 'utf8');
  assert.match(ob, /\{sky \? null : <><View style=\{\[s\.vibe/); assert.match(ob, /\{sky \? skyName\(t\) : t\}/); assert.match(ob, /replace\(\/\\btints\\b\/, 'looks'\)/);
});

test('StatStrip never splits a word and the AI tag is sentence case under Skyline', () => {
  const ui = __RFS('src/components/UI.tsx', 'utf8');
  assert.match(ui, /seg\.statL, items\.length > 3 && \{ fontSize: vfs\(12\) \}, Platform\.OS === 'web' \? \(\{ overflowWrap: 'normal'/); assert.match(ui, /"AI-generated"/);
});

test('conform check 13 Dec: chips and small buttons are 44 high, and the glass card blurs what is behind it on the web', () => {
  const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes('height: tall(44, 1.4), borderWidth: 0') && s.includes('sky ? (small ? 44 : 50)'));
  assert.ok(s.includes('backdropFilter: `blur(${sky.glass.blur}px)`'));
});
test('Btn still works out its control style: no code sits behind a comment on the same line (it crashed every button, 13 Dec)', () => {
  const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'); const btn = s.slice(s.indexOf('export function Btn('), s.indexOf('export function Chip('));
  assert.match(btn, /^[^/\n]*const k = ctl\(\);/m); assert.doesNotMatch(btn, /\/\/[^\n]*const \w+ = \w+\(/);
});

test('conform check 13 Dec: a main button that is off is a flat quiet pill with soft ink, not a dimmed gradient', () => {
  const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes("const off = !!sky && !!disabled && kind === 'prism';") && s.includes('off ? sky.c.inkSoft') && s.includes("kind === 'prism' && !off ? <LinearGradient"));
});

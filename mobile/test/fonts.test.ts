// The person's own font: the phone's fonts only, OFF until the admin turns it on, and never over a font a screen sets.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
import { cleanFont, fontChoices, fontStyle } from '../src/theme/fonts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const req = createRequire(import.meta.url); const babel = req('@babel/core'); const plugin = req('../scripts/babel-text-size.js');
const out = (src: string, file = '/x/src/screens/A.tsx') => babel.transformSync(src, { filename: file, plugins: [plugin], presets: [], parserOpts: { plugins: ['jsx', 'typescript'] }, babelrc: false, configFile: false }).code as string;
const RN = "import { Text, TextInput } from 'react-native';\n";
test('each phone offers the fonts it has; the standard one changes nothing', () => {
  assert.deepEqual(fontChoices('ios').map(f => f.key), ['standard', 'rounded', 'serif']); assert.deepEqual(fontChoices('android').map(f => f.key), ['standard', 'serif', 'narrow']);
  assert.equal(cleanFont('rounded', 'android'), 'standard'); assert.equal(cleanFont('x', 'ios'), 'standard');
  assert.equal(fontStyle('standard', 'ios', true), undefined); assert.equal(fontStyle('serif', 'ios', false), undefined); assert.deepEqual(fontStyle('serif', 'android', true), { fontFamily: 'serif' });
});
test('the font comes first, so a text that sets its own keeps it', () => {
  assert.match(out(`${RN}const a = <Text style={s.x}>a</Text>;`), /style=\{\[globalThis\.__ff, s\.x\]\}/);
  assert.match(out(`${RN}const a = <Text numberOfLines={1}>a</Text>;`), /style=\{globalThis\.__ff\}/);
  assert.match(out(`${RN}const a = <TextInput style={[s.x, s.y]} />;`), /\[globalThis\.__ff, \[s\.x, s\.y\]\]/);
});
test('other people’s Text, spread styles, games and text on photos are left alone', () => {
  assert.doesNotMatch(out("import { Text } from 'react-native-svg';\nconst a = <Text>a</Text>;"), /__ff/); assert.doesNotMatch(out(`${RN}const a = <Text {...p}>a</Text>;`), /__ff/);
  assert.doesNotMatch(out(`${RN}const a = <Text>a</Text>;`, '/x/src/screens/games16/Ludo.tsx'), /__ff/);
});
test('it needs the admin switch, at start and in the settings', () => {
  const r = (f: string) => __RFS(new URL(f, import.meta.url), 'utf8');
  assert.match(r('../src/screens/Extras.tsx'), /features\.fontChoice === true/); assert.match(r('../index.ts'), /allowFont\(f\.fontChoice === true\)/);
  assert.match(r('../../backend/app/config_resolver.py'), /BASE\["features"\]\["fontChoice"\] = False/);
});

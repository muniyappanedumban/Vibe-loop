import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module';
import { buttonOff, rememberWords } from '../src/lib/buttons';
const req = createRequire(import.meta.url); const babel = req('@babel/core'); const plugin = req('../scripts/babel-press.js');
const run = (code: string, filename: string) => babel.transformSync(code, { filename, babelrc: false, configFile: false, plugins: [plugin], parserOpts: { plugins: ['jsx', 'typescript'] } }).code as string;

test('a button goes off on its own page, or everywhere with *', () => {
  const cfg = { Home: { 'Find people': false, Ask: true }, '*': { Share: false } };
  assert.equal(buttonOff(cfg, 'Home', 'Find people'), true); assert.equal(buttonOff(cfg, 'Profile', 'Find people'), false); assert.equal(buttonOff(cfg, 'Home', 'Ask'), false);
  assert.equal(buttonOff(cfg, 'Profile', 'Share'), true); assert.equal(buttonOff(cfg, undefined, 'Share'), true);
  for (const none of [undefined, {}]) assert.equal(buttonOff(none, 'Home', 'Share'), false);
  assert.equal(buttonOff(cfg, 'Home', undefined), false);
});
test('a list line with its note, a count, and another language are the same button', () => {
  const cfg = { '*': { Alerts: false, 'Find people': false } };
  assert.equal(buttonOff(cfg, 'Home', 'Alerts, 3 new'), true); assert.equal(buttonOff(cfg, 'Home', 'My alerts'), false);
  rememberWords('लोग खोजें', 'Find people'); assert.equal(buttonOff(cfg, 'Home', 'लोग खोजें'), true);
});
test('every Pressable of a screen goes through Press, and Press itself does not', () => {
  const src = "import { View, Pressable, type PressableProps } from 'react-native';\nexport const A = () => <Pressable />;";
  const out = run(src, '/x/mobile/src/chat/screens/A.tsx'); assert.match(out, /import \{ Pressable \} from "\.\.\/\.\.\/components\/Press"/); assert.match(out, /View/);
  assert.match(run(src, '/x/mobile/src/components/A.tsx'), /from "\.\.\/components\/Press"/);
  for (const f of ['/x/mobile/src/components/Press.tsx', '/x/mobile/node_modules/y/src/A.tsx']) assert.doesNotMatch(run(src, f), /components\/Press/);
  assert.ok((req('../babel.config.js')({ cache() {} }).plugins as string[]).includes('./scripts/babel-press.js'));
});

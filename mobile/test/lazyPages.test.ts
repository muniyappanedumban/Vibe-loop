import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs'; import { fileURLToPath } from 'node:url';
import { calm, pick } from '../src/lib/lazyPages.ts';
const req = createRequire(import.meta.url), babel = req('@babel/core'), root = fileURLToPath(new URL('..', import.meta.url));
const make = (code: string, file = 'App.tsx'): string => babel.transformSync(code, { filename: root + file, configFile: false, babelrc: false, parserOpts: { plugins: ['jsx', 'typescript'] }, plugins: [root + 'scripts/babel-lazy-pages.js'] }).code;
test('a page that is only registered or drawn comes when it is opened', () => {
  const out = make("import { Trips } from './src/screens/Trips';\nconst STACK = { Trips };");
  assert.match(out, /lazyPage\(\(\) => import\(['"]\.\/src\/screens\/Trips['"]\), ['"]Trips['"], false\)/); assert.doesNotMatch(out, /import \{ Trips \}/); });
test('wrapped by a gate, under another name, or as an object of pages', () => {
  assert.match(make("import { MyPlan } from './src/screens/MyPlan';\nconst S = { Subscription: needs('x', MyPlan) };"), /import\(/);
  assert.match(make("import { adsScreens } from './src/ads/adsScreens';\nconst S = { AdsMore: adsScreens.AdsMore };"), /['"]adsScreens\.AdsMore['"]/);
  assert.match(make("import SignIn from './src/screens/SignIn';\nconst x = <Stack.Screen name=\"SignIn\" component={SignIn} />;"), /['"]default['"]/); });
test('an engine drawn by App comes when its page opens (27 Dec: 780 KB of engines stood in the first file)', () => {
  assert.match(make("import { HandWrite } from './src/engines/Write';\nconst S = { HandWrite: needs('handWrite', HandWrite) };"), /import\(['"]\.\/src\/engines\/Write['"]\)/);
  assert.match(make("import { WalkHost } from './src/components/engines/live27/cityWalk';\nexport default function App() { return <WalkHost />; }"), /import\(.*cityWalk.*true\)/);
  assert.doesNotMatch(make("import { shakeNow } from './src/engines/Touch';\nshakeNow();"), /lazyPage/); });      // a function that is called stays as written
test('anything else keeps the import as written: a function that is called, a value, a ref', () => {
  for (const c of ["import { Trips, tripsOf } from './src/screens/Trips';\nconst S = { Trips }; tripsOf();", "import { Trips } from './src/screens/Trips';\nconst t = [Trips];", "import { Trips } from './src/screens/Trips';\nconst x = <Trips ref={r} />;"]) assert.doesNotMatch(make(c), /lazyPage/);
  assert.doesNotMatch(make("import { useConfig } from './src/lib/config';\nconst S = { useConfig };"), /lazyPage/); });
test('a piece inside a page is marked as a piece: nothing is drawn while it comes; a call above all pages is a page', () => {
  assert.match(make("import { CityMap } from './CityMap';\nexport const A = () => <CityMap />;", 'src/screens/Travel.tsx'), /true\)/);
  assert.match(make("import { HostedCall } from './screens/Parity';\nexport const A = () => <HostedCall />;", 'src/chat/CallHost.tsx'), /false\)/); });
test('what App draws beside the pages is a piece: a pile of wheels must not push the page away', () => {
  const code = (body: string) => `import { PlayerHost } from './src/components/PlayerHost';\n${body}`;
  assert.match(make(code('export default function App() { return <PlayerHost />; }')), /true\)/);
  assert.match(make(code('const Tab = () => <PlayerHost />;')), /false\)/); assert.match(make(code('export default function App() { return <Stack.Screen component={PlayerHost} />; }')), /false\)/); });
test('only the website does this', () => { const conf = req('../babel.config.js'); const of = (platform: string) => conf({ cache() {}, caller: (f: any) => f({ platform }) }).plugins;
  assert.equal(of('web')[0], './scripts/babel-lazy-pages.js'); for (const p of ['ios', 'android']) assert.ok(!of(p).includes('./scripts/babel-lazy-pages.js')); });
test('a page out of a fetched file', () => { assert.equal(pick({ A: 1 }, 'A'), 1); assert.equal(pick({ a: { B: 2 } }, 'a.B'), 2); assert.equal(pick({}, 'a.B'), null); });
test('the other pages are fetched quietly only on a good connection', () => { assert.ok(calm({ onLine: true })); assert.ok(calm({ onLine: true, connection: { effectiveType: '4g' } }));
  for (const n of [{ onLine: false }, { connection: { saveData: true, effectiveType: '4g' } }, { connection: { effectiveType: '2g' } }, { connection: { effectiveType: '3g' } }]) assert.ok(!calm(n)); });
test('the list of batches 2-17 names pages that exist', () => { const ix = readFileSync(root + 'src/screens/extras/index.ts', 'utf8'); let n = 0;
  for (const [, name, file] of ix.matchAll(/\b(\w+): (B\d+)\.\1\b/g)) { n++; assert.match(readFileSync(`${root}src/screens/extras/${file}.tsx`, 'utf8'), new RegExp(`export (function|const) ${name}\\b`), name); }
  assert.ok(n >= 100, String(n));
  const en = readFileSync(root + 'src/screens/extras/entries.ts', 'utf8'); for (const [, r] of en.matchAll(/route: '(\w+)'/g)) assert.ok(ix.includes(`${r}: B`), r); });

const { joinFiles } = await import('../scripts/web-squeeze.mjs');
const h = (c: string) => c.repeat(32), U = '/app/_expo/static/js/web/', END = '\n(function(){var s=typeof document!=="undefined"&&document.currentScript;if(s&&s.src){done.add(s.src);}})();\n//# sourceMappingURL=x.map';
const site = () => new Map([['index.html', `<script src="${U}index-${h('a')}.js">`],
  [`index-${h('a')}.js`, `d(1,{"paths":{"2":["${U}Social-${h('b')}.js","${U}__shared-1-${h('c')}.js","${U}__shared-2-${h('d')}.js"],"3":["${U}SignIn-${h('e')}.js","${U}__shared-2-${h('d')}.js"],"4":["${U}Trips-${h('f')}.js","${U}__shared-1-${h('c')}.js"]}})`],
  [`Social-${h('b')}.js`, 'SOCIAL' + END], [`__shared-1-${h('c')}.js`, 'ONE' + END], [`__shared-2-${h('d')}.js`, 'TWO' + END], [`SignIn-${h('e')}.js`, 'SIGN' + END], [`Trips-${h('f')}.js`, `TRIPS{"2":["${U}Social-${h('b')}.js","${U}__shared-1-${h('c')}.js","${U}__shared-2-${h('d')}.js"]}` + END]]);
test('the files Home always needs become one; what the sign-in needs stays apart; every list follows', () => {
  const f = site(), done = joinFiles(f); assert.equal(done.length, 1); assert.equal(done[0].files, 2); const home = [...f.keys()].find(x => x.startsWith('home-'))!;
  assert.match(f.get(home)!, /^SOCIAL\nONE\n\(function/); assert.equal(f.get(home)!.match(/currentScript/g)!.length, 1);
  const all = [...f.keys()], main = all.find(x => x.startsWith('index-'))!; assert.notEqual(main, `index-${'a'.repeat(12)}.js`); assert.ok(f.get('index.html')!.includes(main));      // a changed file has a new name
  assert.ok(all.includes(`SignIn-${'e'.repeat(12)}.js`) && all.includes(`s-${'d'.repeat(12)}.js`)); assert.ok(!all.includes(`Trips-${'f'.repeat(12)}.js`));      // Trips names Home's files, so it changed
  for (const t of f.values()) for (const [, u] of t.matchAll(/web\/([\w-]+\.js)"/g)) assert.ok(f.has(u), u);      // nothing points at a file that is gone
  assert.deepEqual(joinFiles(f), []); });
test('a file with another end is refused, not cut in the middle', () => { const f = site(); f.set(`__shared-1-${h('c')}.js`, 'ONE'); assert.throws(() => joinFiles(f)); });

test('what the five files use of phone notifications is all in the small web file', () => {
  const has = readFileSync('src/lib/notifyNone.ts', 'utf8');
  for (const f of ['chat/importantDigest', 'lib/myDayReminders', 'lib/styleWeekly', 'lib/appPin', 'lib/push', 'lib/notifyRule']) { let s = ''; try { s = readFileSync(`src/${f}.ts`, 'utf8'); } catch { continue; }
    for (const [, n] of s.matchAll(/Notifications\.(\w+)/g)) assert.ok(new RegExp(`\\b${n} =|\\b${n}\\b`).test(has), `${f}: ${n}`); } });

test('code that comes between the drawing and the effect is still drawn; a page that is there is drawn once', async () => {
  const ts = req('typescript'); const js = ts.transpileModule(readFileSync(root + 'src/lib/lazyPage.tsx', 'utf8'), { compilerOptions: { module: 1, jsx: 2, target: 9, esModuleInterop: true } }).outputText;
  let effects: (() => any)[] = [], redrawn = 0;
  const React = { createElement: (type: any) => ({ type }), useState: (v: any) => [v, (x: any) => { if (typeof x === 'function') redrawn += 1; }], useEffect: (f: () => any) => { effects.push(f); } };
  const mod: any = {}; const need = (n: string) => (n === 'react' ? { __esModule: true, default: React, ...React } : n.endsWith('lazyPages') ? { calm, pick, pause: 1 } : n === 'react-native' ? { Platform: { OS: 'ios' } } : { C: {}, vfs: Number, vsp: Number, t: String });
  new Function('require', 'exports', js)(need, mod);
  const Real = () => null; const Piece = mod.lazyPage(async () => ({ Real }), 'Real', true);
  assert.equal(Piece({}), null); assert.equal(Piece({}), null);      // two places draw it before it has come
  const [first, second] = effects; first(); await new Promise(r => setTimeout(r, 5)); assert.equal(redrawn, 1);
  second(); assert.equal(redrawn, 2);      // its effect runs only now: it must draw again
  effects = []; assert.equal(Piece({}).type, Real); effects[0](); assert.equal(redrawn, 2); });
test('the frame around the content of every page never comes apart', () => { assert.doesNotMatch(make("import { Sections } from './OwnSections';\nexport const A = () => <Sections />;", 'src/components/UI.tsx'), /lazyPage/); });
test('one page that cannot come says so once: guard, bars and tour never put a second message beside it', () => {
  assert.doesNotMatch(make("import { PageGuard } from './PageGuard';\nexport const g = () => <PageGuard />;", 'src/components/Gate.tsx'), /lazyPage/);
  for (const [n, f] of [['RouteTour', 'components/Tour'], ['HushTabBar', 'chat/HushTabBar'], ['ChatTabBar', 'chat/ChatTabBar'], ['PromoSlot', 'components/PromoSlot']]) assert.match(make(`import { ${n} } from './src/${f}';\nconst Beside = () => <${n} />;`), /true\)/, n); });

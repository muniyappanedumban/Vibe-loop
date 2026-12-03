// R151 (owner): no made-up people, posts, chats or money, no offline demo and no "coming soon" in the app.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { withoutOldDemo } from '../src/lib/oldDemo.ts';
import { topicsOf } from '../src/lib/brainMap.ts';
import { untr } from './untr';
const at = (f: string) => new URL('../' + f, import.meta.url);
const files = [...(readdirSync(at('src'), { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f)).map(f => 'src/' + f), 'App.tsx'];
const raw = new Map(files.map(f => [f, readFileSync(at(f), 'utf8')] as const));
const code = (f: string) => untr(raw.get(f)!).replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '$1');
const hits = (re: RegExp, skip: string[] = []) => files.filter(f => !skip.includes(f) && re.test(code(f)));

test('both stores start with empty lists', () => {
  const so = code('src/store/useSocial.ts'); const st = code('src/store/useStore.ts');
  for (const k of ['creators', 'tribes', 'lives', 'posts', 'sparks', 'chats', 'following', 'saved', 'joined']) assert.match(so, new RegExp(`\\b${k}: \\[\\],`), k);
  for (const k of ['loops', 'txns', 'payouts', 'notices', 'assets', 'clips', 'insights', 'published', 'neverIdeas']) assert.match(st, new RegExp(`\\b${k}: \\[\\],`), k);
  assert.match(st, /user: \{ name: '', handle: '', role: 'creator' \}/); assert.match(so, /bio: ''/);
  assert.deepEqual(hits(/\bSEED_[A-Z]+\b|store\/seed'/), []);
});
test('no made-up person is named anywhere in the app', () => {
  assert.deepEqual(hits(/Riya Kapoor|riya\.makes|aanya\.eats|dev\.codes|Aanya Rao|Kabir Shah|Meera Iyer|Zoya Khan|Rohan Das|Tara Menon/, ['src/lib/oldDemo.ts']), []);
});
test('there is no offline demo, and a phone that was in it starts at the welcome screen', () => {
  assert.deepEqual(hits(/setMode\('demo'\)|=== 'demo'/, ['src/lib/api.ts']), []); assert.deepEqual(hits(/demo data|Offline demo/i, ['src/components/UI.tsx']   /* the tag on rows the server itself marks as demo */), []);
  assert.match(code('src/lib/api.ts'), /if \(p\?\.mode === 'demo'\) p = \{ \.\.\.p, mode: 'none' \};/);
});
test('nothing says coming soon', () => { assert.deepEqual(hits(/coming soon|Coming soon|"SOON"|'SOON'|"PLANNED"/), []); });
test('What’s In lists only screens the app has', () => {
  const app = code('App.tsx'); const extras = code('src/screens/extras/index.ts') + raw.get('src/navigation/routes.ts')!; const reg = app + extras; const cat = code('src/screens/Catalog.tsx');
  assert.match(cat, /f\.route !== 'Admin' && screens\?\.\[f\.route\] !== false/); assert.doesNotMatch(cat, /id: '(u|l)1'|prod_u1/);
  const routes = new Set<string>(); for (const f of ['src/data/genz.ts', 'src/data/prd.ts']) for (const m of raw.get(f)!.matchAll(/\|([A-Z][A-Za-z0-9]+)$/gm)) routes.add(m[1]);
  for (const m of raw.get('src/data/features.ts')!.matchAll(/\|([A-Z][A-Za-z0-9]+)'/g)) routes.add(m[1]);
  assert.ok(routes.size > 20); for (const r of routes) if (r !== 'Admin') assert.match(reg, new RegExp(`\\b${r}\\b`), r);
});
test('an updated phone drops the old made-up rows and keeps everything real', () => {
  const real = { id: 'post_8f2a11', by: 'usr_77' };
  const old: any = { posts: [{ id: 'p1' }, real], chats: [{ id: 'c4' }], following: ['u1', 'usr_9'], saved: ['p3'], joined: ['t1'], loops: [{ id: 'l2' }, { id: 'loop_1' }], txns: [{ id: 't6' }], published: [{ tokenId: 'tok_seed' }, { tokenId: 'tok_1' }], user: { name: 'Riya Kapoor', handle: '@riya.makes', role: 'creator' }, bio: 'Comedy shorts about office chai life · testing everything in Loops first', settings: { dark: true }, privacy: { hideLikes: true } };
  assert.deepEqual(withoutOldDemo(old), { posts: [real], chats: [], following: ['usr_9'], saved: [], joined: [], loops: [{ id: 'loop_1' }], txns: [], published: [{ tokenId: 'tok_1' }], user: { name: '', handle: '', role: 'creator' }, bio: '', settings: { dark: true }, privacy: { hideLikes: true } });
  const mine = { posts: [real], user: { name: 'Asha', handle: '@asha' }, bio: 'Hi' }; assert.deepEqual(withoutOldDemo(mine), mine);
  for (const x of [null, undefined, 'x', { posts: 'broken', following: [null] }] as any[]) assert.deepEqual(withoutOldDemo(x), x);
  assert.match(code('src/lib/ownedStore.ts'), /withoutOldDemo\(rest\)/);
});
test('Brain Map draws the person’s own topics', () => {
  assert.deepEqual(topicsOf([]), []); assert.deepEqual(topicsOf([{ template: null }, {} as any]), []);
  const t = topicsOf([{ template: 'Travel' }, { template: 'Comedy short' }, { template: 'Travel' }]); assert.deepEqual(t.map(x => [x.label, x.count]), [['Travel', 2], ['Comedy short', 1]]); assert.ok(t[0].r > t[1].r);
  assert.equal(topicsOf('abcdefgh'.split('').map(template => ({ template }))).length, 5);
});

// An answer shared by several places may come between the drawing of a place and its effect. That place must still show it (27 Dec: empty web pages).
import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const ts = createRequire(import.meta.url)('typescript'); const tick = () => new Promise(r => setTimeout(r, 5));
/** A module on its own, with hooks that only write down what they are asked. */
function alone(file: string, given: Record<string, any>) {
  const js = ts.transpileModule(readFileSync(new URL(`../${file}`, import.meta.url), 'utf8'), { compilerOptions: { module: 1, jsx: 2, target: 9, esModuleInterop: true } }).outputText;
  const effects: (() => any)[] = [], set: any[] = []; const any: any = new Proxy(() => any, { get: (_, k) => (k === 'then' ? undefined : any) });
  const react = { useState: (v: any) => [typeof v === 'function' ? v() : v, (x: any) => { set.push(x); }], useEffect: (f: any) => { effects.push(f); } };
  const out: any = {}; new Function('require', 'exports', js)((n: string) => (n === 'react' ? { __esModule: true, default: react, ...react } : given[Object.keys(given).find(k => n.endsWith(k)) ?? ''] ?? any), out); return { out, effects, set };
}
test('read aloud and translate: the second place gets what the server can do', async () => {
  const CAN = { speak: true, voices: [], translate: true }; const m = alone('src/components/ReadTranslate.tsx', { 'lib/api': { call: async () => CAN, useSession: {} } });
  m.out.useCaps(); m.out.useCaps(); m.effects[0](); await tick(); m.set.length = 0; m.effects[1](); assert.deepEqual(m.set, [CAN]); });
test('a font that came meanwhile is drawn, and one that is there is not drawn twice', async () => {
  const m = alone('src/lib/textFonts.ts', { 'react-native': { Platform: { OS: 'web' } }, './api': { call: async () => ({}), online: () => true, useSession: { getState: () => ({ apiUrl: '', token: '' }) } }, 'expo-font': { loadAsync: async () => {} } });
  const g = globalThis as any, f = g.fetch, u = URL.createObjectURL; g.fetch = async () => ({ ok: true, blob: async () => ({}) }); URL.createObjectURL = () => 'blob:x';
  try { assert.equal(m.out.useTextFont('anek'), undefined); m.out.useTextFont('anek'); m.effects[0](); await tick(); assert.equal(m.set.length, 1); m.effects[1](); assert.equal(m.set.length, 2);
    assert.equal(m.out.useTextFont('anek'), 'vl-anek'); m.effects[2](); assert.equal(m.set.length, 2); } finally { g.fetch = f; URL.createObjectURL = u; } });
test('a video plays its own sizes: also when they came meanwhile, and never those of the video before', async () => {
  const A = 'http://x/media/aaaaaaaaaaaa.mp4', B = 'http://x/media/bbbbbbbbbbbb.mp4'; const got = (n: string) => ({ status: 'done', master: `/${n}.m3u8`, playlists: {}, renditions: ['240p'] });
  const m = alone('src/lib/stream.ts', { 'async-storage': { __esModule: true, default: { getItem: async () => null, setItem: async () => {} } }, './api': { call: async (_: string, p: string) => got(p.includes('aaaa') ? 'a' : 'b'), useSession: { getState: () => ({ apiUrl: '' }) } }, './config': { useConfig: (f: any) => f({ cfg: { features: { hlsRenditions: true } } }) }, './soundPrefs': { useSound: () => [null, {}] }, 'live/speed': { dietSize: () => null } });
  const own = () => m.effects.splice(0).at(-1)!;      // the first effect of each drawing is the chosen quality's
  assert.equal(m.out.useStream(A).src, A); const first = own(); m.out.useStream(A); const second = own(); first(); await tick(); m.set.length = 0; second(); assert.equal(m.set.length, 1);
  assert.equal(m.out.useStream(A).src, '/a.m3u8'); assert.equal(m.out.useStream(B).src, B); });
test('the wave of a voice note, a made voice and our own apps show what is known already', () => {
  const has = (f: string, w: string) => assert.ok(readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8').includes(w), f);
  has('chat/VoiceNote.tsx', 'if (WAVES.has(msgId)) { setSeen('); has('components/MadeVoice.tsx', 'if (kept !== undefined) { setV(kept)'); has('components/OurApps.tsx', '{ setData(cache.data); return; }'); });

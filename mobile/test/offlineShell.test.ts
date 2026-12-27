// The web app's offline shell follows the admin's switch: on registers the worker, off tells it to empty its store and go; a phone does nothing (27 Dec).
import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const ts = createRequire(import.meta.url)('typescript');
function load(os: string) {
  const js = ts.transpileModule(readFileSync(new URL('../src/lib/offlineShell.ts', import.meta.url), 'utf8'), { compilerOptions: { module: 1, target: 9 } }).outputText;
  const out: any = {}; new Function('require', 'exports', js)((n: string) => (n === 'react-native' ? { Platform: { OS: os } } : {}), out); return out.offlineShell;
}
test('on registers, off empties and unregisters, a phone does nothing', async () => {
  const did: string[] = []; const reg = { active: { postMessage: (m: string) => did.push('msg:' + m) }, unregister: () => did.push('gone') };
  const nav = { serviceWorker: { register: (u: string) => { did.push('reg:' + u); return Promise.resolve(); }, getRegistrations: () => Promise.resolve([reg]) } };
  const web = load('web');
  assert.equal(web(true, nav), 'on'); assert.equal(web(true, nav), 'on'); assert.deepEqual(did, ['reg:/sw.js']);      // once, not on every config load
  assert.equal(web(false, nav), 'off'); await new Promise(r => setTimeout(r, 5)); assert.deepEqual(did, ['reg:/sw.js', 'msg:lv-shell-off', 'gone']);
  assert.equal(load('android')(true, nav), 'none'); assert.equal(web(true, {}), 'none');
  const sw = readFileSync(new URL('../public/sw.js', import.meta.url), 'utf8');
  for (const p of ['/api', '/ws', '/media', '/hls']) assert.ok(sw.includes(`'${p}'`), p);      // nothing a person reads is ever kept
  assert.ok(sw.includes('lv-shell-off') && sw.includes('/_expo/static/'));
});
